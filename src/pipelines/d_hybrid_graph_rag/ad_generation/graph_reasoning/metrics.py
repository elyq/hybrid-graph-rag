"""
S3 Metrics: Code Quality and Similarity Measurement

Computes various metrics to evaluate generated ActionDesignator code:
- Character-based similarity (Levenshtein distance)
- AST-based structural similarity
- CodeBERT semantic similarity (code embeddings)
- Framework API usage analysis
- Hallucination detection (APIs not in knowledge graph)
"""

__author__ = ["Janne Elias Gorsolke"]

import ast
import difflib
from typing import Dict, List, Set, Tuple, Optional, Any
from dataclasses import dataclass
from pathlib import Path
from neo4j import Driver

# Import code normalization utility for fair comparison
from src.metrics.utils.code_normalization import normalize_code_for_comparison
from src.metrics.code_similarity import (
    compute_code_similarity,
    compute_codebert_similarity,
    is_not_implemented_stub,
    extract_method_body_only,
    _extract_methods_from_code,
)

# Import logging
import logging

logger = logging.getLogger(__name__)


@dataclass
class MetricsResult:
    """Container for all computed metrics."""

    # Similarity scores (0.0-1.0)
    char_similarity: float
    ast_similarity: float
    codebert_similarity: float  # NEW: Semantic code similarity via embeddings
    line_match_ratio: float  # NEW: Line-level matching ratio
    framework_score: float

    # API analysis
    apis_used: List[str]
    hallucinated_apis: List[str]
    valid_apis: List[str]

    # Structural metrics
    num_classes: int
    num_methods: int
    num_attributes: int
    lines_of_code: int

    # Comparison with ground truth
    missing_methods: List[str]
    extra_methods: List[str]
    complexity_ratio: float  # generated_loc / ground_truth_loc

    # Enhanced metrics (optional, populated during pipeline execution)
    retrieval_metrics: Optional[Dict] = None  # RetrievalMetrics.to_dict()
    reasoning_metrics: Optional[Dict] = None  # ReasoningMetrics.to_dict()
    method_level_metrics: Optional[Dict[str, Dict]] = None  # Per-method breakdown


@dataclass
class IterationDelta:
    """Track changes between consecutive iterations."""

    iteration: int
    char_sim_delta: float  # Change from previous iteration
    ast_sim_delta: float
    framework_score_delta: float
    hallucinations_removed: List[str]
    hallucinations_added: List[str]
    methods_added: List[str]
    methods_removed: List[str]
    convergence_score: float  # Overall improvement indicator (positive = better)


# ==============================================================================
# API Extraction
# ==============================================================================

# Python built-ins to exclude from API extraction (Issue #3 fix)
import builtins

PYTHON_BUILTINS = set(dir(builtins))

# Common standard library modules and exceptions
PYTHON_STDLIB = {
    "Exception",
    "ValueError",
    "TypeError",
    "NotImplementedError",
    "AttributeError",
    "KeyError",
    "IndexError",
    "RuntimeError",
    "ImportError",
    "ModuleNotFoundError",
    "FileNotFoundError",
    "OSError",
    "IOError",
    "StopIteration",
    "GeneratorExit",
    "SystemExit",
    "KeyboardInterrupt",
    "Warning",
    "UserWarning",
    "DeprecationWarning",
    "SyntaxWarning",
    "RuntimeWarning",
    "FutureWarning",
    "PendingDeprecationWarning",
    "ImportWarning",
    "UnicodeWarning",
    "BytesWarning",
    "ResourceWarning",
}

# Python typing module - these are NOT PyCRAM APIs!
PYTHON_TYPING = {
    "Optional",
    "List",
    "Dict",
    "Set",
    "Tuple",
    "Union",
    "Any",
    "Callable",
    "Type",
    "TypeVar",
    "Generic",
    "ClassVar",
    "Final",
    "Literal",
    "Annotated",
}

# Python standard library decorators and common modules - NOT PyCRAM APIs!
PYTHON_STDLIB_DECORATORS = {
    "dataclass",
    "dataclasses.dataclass",
    "property",
    "staticmethod",
    "classmethod",
    "abstractmethod",
    "lru_cache",
    "wraps",
    "total_ordering",
    "cached_property",
    "singledispatch",
}

# Guaranteed PyCRAM patterns - these should NEVER be marked as hallucinations
# These are fundamental ActionDesignator structure requirements
GUARANTEED_PYCRAM_PATTERNS = {
    "ActionDesignatorDescription",
    "ActionDesignatorDescription.Action",
    "ObjectDesignatorDescription",
    "ObjectDesignatorDescription.Object",
    "MotionDesignatorDescription",
    "MotionDesignatorDescription.Motion",
    "LocationDesignatorDescription",
    "LocationDesignatorDescription.Location",
}


def extract_apis_used(code: str) -> List[str]:
    """
    Extract all framework APIs used in code.

    Returns list of:
    - Class names (PascalCase identifiers)
    - Module-qualified names (e.g., "robot_description.torso_joint")
    - Imported names

    Excludes:
    - Python built-ins and standard library exceptions
    - Python typing module (Optional, List, Dict, etc.)
    - Variable method calls (e.g., obj.method() where obj is a variable)
    - Standalone method names (e.g., "perform", "resolve")
    """
    apis = []
    call_func_ids = set()  # Track Attribute nodes that are part of Call.func

    try:
        tree = ast.parse(code)
    except SyntaxError:
        return []

    # First pass: identify Attribute nodes that are Call.func (method calls)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            call_func_ids.add(id(node.func))

    # Second pass: extract APIs
    for node in ast.walk(tree):
        # Class instantiation or function call
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                # Direct call: SomeClass() or some_func()
                api_name = node.func.id
                # Filter out Python built-ins, stdlib, typing, and decorators
                if (
                    api_name not in PYTHON_BUILTINS
                    and api_name not in PYTHON_STDLIB
                    and api_name not in PYTHON_TYPING
                    and api_name not in PYTHON_STDLIB_DECORATORS
                ):
                    # Only include if PascalCase (likely a class)
                    if api_name[0].isupper():
                        apis.append(api_name)

        # Attribute access - but SKIP if it's a Call.func (already handled method calls above)
        elif isinstance(node, ast.Attribute) and id(node) not in call_func_ids:
            chain = _get_attr_chain(node)
            # Only include multi-part chains that start with lowercase_with_underscore or PascalCase
            # This includes: robot_description.torso_joint, BulletWorld.current
            # Excludes: obj.method, motion.resolve (single lowercase word at start)
            parts = chain.split(".")
            if len(parts) >= 2:
                first_part = parts[0]
                # Include if first part is: module_name (has underscore) or ClassName (PascalCase)
                if "_" in first_part or first_part[0].isupper():
                    # Exclude stdlib decorator patterns (e.g., dataclasses.dataclass)
                    if chain not in PYTHON_STDLIB_DECORATORS:
                        apis.append(chain)

        # Imports: from X import Y
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                # Exclude typing imports and stdlib decorators
                if (
                    alias.name not in PYTHON_TYPING
                    and alias.name not in PYTHON_STDLIB_DECORATORS
                ):
                    apis.append(alias.name)

    return list(set(apis))  # Unique


def _get_attr_chain(node: ast.Attribute) -> str:
    """Get full attribute chain (e.g., 'robot.manipulation.pick_up')."""
    parts = []
    current = node

    while isinstance(current, ast.Attribute):
        parts.append(current.attr)
        current = current.value

    if isinstance(current, ast.Name):
        parts.append(current.id)

    return ".".join(reversed(parts))


# ==============================================================================
# Hallucination Detection
# ==============================================================================


def detect_hallucinations(
    apis_used: List[str],
    valid_apis: Set[str],
    driver: Optional[Driver] = None,
    database: str = "neo4j",
) -> Tuple[List[str], List[str]]:
    """
    Identify which APIs are hallucinated (not in knowledge graph).

    If driver is provided, performs graph-based validation as fallback for
    APIs not found in valid_apis set. This handles:
    - Import aliases (ORMMoveTorsoAction -> MoveTorsoAction)
    - Module-qualified names
    - Common prefixes (ORM, Base, Abstract)

    Args:
        apis_used: APIs extracted from generated code
        valid_apis: Set of APIs verified in knowledge graph
        driver: Optional Neo4j driver for graph-based validation
        database: Neo4j database name

    Returns:
        (hallucinated_apis, valid_apis_found)
    """
    hallucinated = []
    valid = []

    for api in apis_used:
        # NEVER mark guaranteed PyCRAM patterns as hallucinations
        if api in GUARANTEED_PYCRAM_PATTERNS:
            valid.append(api)
            continue

        # Check if it's a nested class pattern (e.g., "ClassName.InnerClass")
        if "." in api:
            parts = api.split(".")
            # If base class is guaranteed, accept it
            if parts[0] in GUARANTEED_PYCRAM_PATTERNS:
                valid.append(api)
                continue

        # Check exact match
        if api in valid_apis:
            valid.append(api)
            continue

        # Check partial match (e.g., class name without full path)
        matched = False
        for valid_api in valid_apis:
            if api in valid_api or valid_api.endswith(f".{api}"):
                valid.append(api)
                matched = True
                break

        if not matched:
            # Final fallback: query graph directly if driver provided
            if driver:
                is_valid, node_info = validate_api_in_graph(api, driver, database)
                if is_valid:
                    valid.append(api)
                    matched = True
                    # Log the match for debugging
                    if node_info:
                        match_type = node_info.get("match_type", "unknown")
                        matched_name = node_info.get("name", api)
                        if match_type != "exact":
                            import logging

                            logging.getLogger(__name__).debug(
                                f"Graph validation: {api} -> {matched_name} ({match_type})"
                            )

        if not matched:
            hallucinated.append(api)

    return hallucinated, valid


# ==============================================================================
# Graph-Based API Validation
# ==============================================================================


def validate_api_in_graph(
    api_name: str,
    driver: Driver,
    database: str = "neo4j",
) -> Tuple[bool, Optional[Dict]]:
    """
    Validate whether an API exists in the knowledge graph using progressive search.

    Search Strategy:
    1. Exact match on node name
    2. CONTAINS match (handles aliases like ORMMoveTorsoAction -> MoveTorsoAction)
    3. Module-qualified match (e.g., orm.action_designator.MoveTorsoAction)
    4. Base name match (strip prefixes like ORM, Base, Abstract)

    Args:
        api_name: API name to validate (class, method, function)
        driver: Neo4j driver instance
        database: Neo4j database name

    Returns:
        (is_valid, node_info) tuple
        - is_valid: True if API found in graph
        - node_info: Dict with node details if found, None otherwise
    """

    # Determine expected node type from API name pattern
    expected_types = []
    if "." in api_name:
        # Could be Class.method or module.Class
        parts = api_name.split(".")
        if len(parts) == 2 and parts[0][0].isupper():
            # Likely Class.method (e.g., MoveTorsoAction.perform)
            expected_types = ["METHOD"]
        else:
            # Likely module.Class or nested.module.Class
            expected_types = ["CLASS", "METHOD", "FUNCTION"]
    elif api_name[0].isupper():
        # PascalCase: likely a class
        expected_types = ["CLASS"]
    else:
        # lowercase/snake_case: likely function or module
        expected_types = ["FUNCTION", "MODULE"]

    # Build type filter for query
    type_filter = f"n:{' OR n:'.join(expected_types)}" if expected_types else ""

    with driver.session(database=database) as session:
        # Strategy 1: Exact match
        query_exact = f"""
        MATCH (n)
        WHERE n.name = $api_name AND ({type_filter})
        RETURN n.id as node_id, n.name as name, n.type as type,
               n.content as content, n.file_path as file_path
        LIMIT 1
        """

        result = session.run(query_exact, api_name=api_name)
        record = result.single()
        if record and record["node_id"]:
            return True, {
                "node_id": record["node_id"],
                "name": record["name"],
                "type": record["type"],
                "content": record.get("content", ""),
                "file_path": record.get("file_path", ""),
                "match_type": "exact",
            }

        # Strategy 2: CONTAINS match (handles aliases)
        # Strip common prefixes to find base name
        base_name = api_name
        for prefix in ["ORM", "Base", "Abstract", "I"]:
            if api_name.startswith(prefix) and len(api_name) > len(prefix):
                potential_base = api_name[len(prefix) :]
                if potential_base[0].isupper():  # Still PascalCase after prefix
                    base_name = potential_base
                    break

        query_contains = f"""
        MATCH (n)
        WHERE (n.name CONTAINS $api_name OR n.name CONTAINS $base_name)
              AND ({type_filter})
        RETURN n.id as node_id, n.name as name, n.type as type,
               n.content as content, n.file_path as file_path,
               CASE
                   WHEN n.name = $api_name THEN 0
                   WHEN n.name = $base_name THEN 1
                   WHEN n.name ENDS WITH $api_name THEN 2
                   WHEN n.name ENDS WITH $base_name THEN 3
                   ELSE 4
               END as match_priority
        ORDER BY match_priority ASC
        LIMIT 5
        """

        result = session.run(query_contains, api_name=api_name, base_name=base_name)
        candidates = list(result)

        if candidates:
            # Return best match (lowest priority score)
            best = candidates[0]
            return True, {
                "node_id": best["node_id"],
                "name": best["name"],
                "type": best["type"],
                "content": best.get("content", ""),
                "file_path": best.get("file_path", ""),
                "match_type": "contains",
                "match_priority": best["match_priority"],
                "alternatives": (
                    [{"name": c["name"], "type": c["type"]} for c in candidates[1:4]]
                    if len(candidates) > 1
                    else []
                ),
            }

        # Strategy 3: For dotted names, try multiple interpretations
        if "." in api_name:
            parts = api_name.split(".")
            base_part = parts[0]
            attribute_part = ".".join(parts[1:])

            # 3a. Try as Class.method relationship
            query_method = f"""
            MATCH (c)-[:DEFINES]->(m:METHOD)
            WHERE (c.name CONTAINS $base_part OR c.name ENDS WITH $base_part)
                  AND (m.name CONTAINS $attribute_part OR m.name ENDS WITH $attribute_part)
            RETURN m.id as node_id, m.name as name, m.type as type,
                   m.content as content, m.file_path as file_path,
                   c.name as parent_class
            LIMIT 1
            """

            result = session.run(
                query_method, base_part=base_part, attribute_part=attribute_part
            )
            record = result.single()
            if record and record["node_id"]:
                return True, {
                    "node_id": record["node_id"],
                    "name": record["name"],
                    "type": record["type"],
                    "content": record.get("content", ""),
                    "file_path": record.get("file_path", ""),
                    "parent_class": record.get("parent_class", ""),
                    "match_type": "method_relation",
                }

            # 3b. Try as module.attribute (e.g., robot_description.torso_joint)
            # Check if base part exists as MODULE or has module-like naming
            if "_" in base_part or base_part[0].islower():
                query_module_attr = """
                MATCH (n)
                WHERE (n.name = $base_part OR n.name CONTAINS $base_part)
                      AND (n.type = 'module' OR n.type = 'class')
                RETURN n.id as node_id, n.name as name, n.type as type,
                       n.content as content, n.file_path as file_path
                LIMIT 1
                """

                result = session.run(query_module_attr, base_part=base_part)
                record = result.single()
                if record and record["node_id"]:
                    # Base module/class exists, assume attribute access is valid
                    # (runtime attributes like .torso_joint won't be in graph)
                    return True, {
                        "node_id": record["node_id"],
                        "name": api_name,  # Return original name
                        "type": "module_attribute",
                        "content": f"Attribute access on {record.get('name', base_part)}",
                        "file_path": record.get("file_path", ""),
                        "base_entity": record.get("name", base_part),
                        "match_type": "module_attribute",
                    }

    # Not found after all strategies
    return False, None


def validate_apis_batch(
    api_names: List[str],
    driver: Driver,
    database: str = "neo4j",
) -> Dict[str, Tuple[bool, Optional[Dict]]]:
    """
    Batch validate multiple APIs against the knowledge graph.

    Args:
        api_names: List of API names to validate
        driver: Neo4j driver instance
        database: Neo4j database name

    Returns:
        Dict mapping api_name -> (is_valid, node_info)
    """
    results = {}
    for api_name in api_names:
        results[api_name] = validate_api_in_graph(api_name, driver, database)
    return results


# ==============================================================================
# Framework API Score
# ==============================================================================


def compute_framework_score(
    apis_used: List[str], hallucinated: List[str], valid_apis: Set[str]
) -> float:
    """
    Score how well the code uses framework APIs.

    Components:
    - Penalty for hallucinations (-0.2 per hallucinated API)
    - Bonus for using valid APIs (+0.1 per valid API)
    - Bonus for PyCRAM-specific patterns (BulletWorld, resolve(), perform())

    Returns score in [0.0, 1.0]
    """
    if not apis_used:
        return 0.0

    score = 0.5  # Baseline

    # Penalty for hallucinations
    hallucination_penalty = min(0.5, len(hallucinated) * 0.1)
    score -= hallucination_penalty

    # Bonus for valid APIs
    valid_count = len(apis_used) - len(hallucinated)
    api_bonus = min(0.3, valid_count * 0.05)
    score += api_bonus

    # Bonus for PyCRAM patterns
    pycram_patterns = [
        "BulletWorld",
        "resolve",
        "perform",
        "Motion",
        "Designator",
        "robot_description",
        "@with_tree",
    ]

    pattern_count = sum(
        1 for api in apis_used for pattern in pycram_patterns if pattern in api
    )
    pattern_bonus = min(0.2, pattern_count * 0.05)
    score += pattern_bonus

    return max(0.0, min(1.0, score))


# ==============================================================================
# Structural Metrics
# ==============================================================================


def compute_structural_metrics(code: str) -> Dict[str, int]:
    """
    Extract basic structural metrics from code.

    Returns:
        {
            "num_classes": <int>,
            "num_methods": <int>,
            "num_attributes": <int>,
            "lines_of_code": <int>
        }
    """
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return {
            "num_classes": 0,
            "num_methods": 0,
            "num_attributes": 0,
            "lines_of_code": len(code.split("\n")),
        }

    num_classes = 0
    num_methods = 0
    num_attributes = 0

    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            num_classes += 1
        elif isinstance(node, ast.FunctionDef):
            num_methods += 1
        elif isinstance(node, ast.Assign):
            num_attributes += len(node.targets)

    lines_of_code = len(code.split("\n"))

    return {
        "num_classes": num_classes,
        "num_methods": num_methods,
        "num_attributes": num_attributes,
        "lines_of_code": lines_of_code,
    }


# ==============================================================================
# Ground Truth Comparison
# ==============================================================================


def compare_with_ground_truth(
    generated: str, ground_truth: str
) -> Dict[str, List[str]]:
    """
    Compare generated code structure against ground truth.

    EXCLUDES methods with NotImplementedError in ground truth to avoid
    unfairly penalizing generators for not implementing stub methods.

    Returns:
        {
            "missing_methods": [...],  # In GT but not in generated (excluding stubs)
            "extra_methods": [...],     # In generated but not in GT
        }
    """
    # Extract all method names from generated code (simple names like 'perform')
    try:
        gen_tree = ast.parse(generated)
        gen_methods = _extract_method_names(gen_tree)
    except SyntaxError:
        gen_methods = set()

    # Extract ground truth methods with full qualified names
    gt_methods_full = _extract_methods_from_code(ground_truth)
    gt_methods = set()

    for method_name, method_body in gt_methods_full.items():
        # Check if method is a NotImplementedError stub
        body_only = extract_method_body_only(method_body)
        if not is_not_implemented_stub(body_only):
            # Extract simple method name (last part after dots)
            # E.g., "TestAction.Action.perform" -> "perform"
            simple_name = method_name.split(".")[-1]
            gt_methods.add(simple_name)
        else:
            logger.debug(
                f"Excluding NotImplementedError stub from comparison: {method_name}"
            )

    missing = list(gt_methods - gen_methods)
    extra = list(gen_methods - gt_methods)

    return {"missing_methods": missing, "extra_methods": extra}


def _extract_method_names(tree: ast.AST) -> Set[str]:
    """Extract all method/function names from AST."""
    methods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            methods.add(node.name)
    return methods


# ==============================================================================
# Iteration Delta Tracking
# ==============================================================================


def compute_iteration_delta(
    prev_metrics: Optional[MetricsResult], curr_metrics: MetricsResult, iteration: int
) -> IterationDelta:
    """
    Compute changes between consecutive iterations.

    Args:
        prev_metrics: Metrics from previous iteration (None for first iteration)
        curr_metrics: Metrics from current iteration
        iteration: Current iteration number

    Returns:
        IterationDelta with all changes tracked
    """
    if prev_metrics is None:
        # First iteration - no delta
        return IterationDelta(
            iteration=iteration,
            char_sim_delta=0.0,
            ast_sim_delta=0.0,
            framework_score_delta=0.0,
            hallucinations_removed=[],
            hallucinations_added=[],
            methods_added=[],
            methods_removed=[],
            convergence_score=0.0,
        )

    # Compute similarity deltas
    char_delta = curr_metrics.char_similarity - prev_metrics.char_similarity
    ast_delta = curr_metrics.ast_similarity - prev_metrics.ast_similarity
    framework_delta = curr_metrics.framework_score - prev_metrics.framework_score

    # Track hallucination changes
    prev_hallucinations = set(prev_metrics.hallucinated_apis)
    curr_hallucinations = set(curr_metrics.hallucinated_apis)

    hallucinations_removed = list(prev_hallucinations - curr_hallucinations)
    hallucinations_added = list(curr_hallucinations - prev_hallucinations)

    # Track method changes
    prev_methods = set(prev_metrics.missing_methods)
    curr_methods = set(curr_metrics.missing_methods)

    # Methods added = previously missing methods that are no longer missing
    methods_added = list(prev_methods - curr_methods)
    # Methods removed = new missing methods that weren't missing before
    methods_removed = list(curr_methods - prev_methods)

    # Compute convergence score (overall improvement indicator)
    # Positive = improvement, Negative = degradation
    convergence_score = (
        char_delta * 0.3  # Character similarity improvement
        + ast_delta * 0.3  # AST similarity improvement
        + framework_delta * 0.4  # Framework score improvement (weighted higher)
        - len(hallucinations_added) * 0.1  # Penalty for new hallucinations
        + len(hallucinations_removed) * 0.1  # Bonus for removed hallucinations
    )

    return IterationDelta(
        iteration=iteration,
        char_sim_delta=char_delta,
        ast_sim_delta=ast_delta,
        framework_score_delta=framework_delta,
        hallucinations_removed=hallucinations_removed,
        hallucinations_added=hallucinations_added,
        methods_added=methods_added,
        methods_removed=methods_removed,
        convergence_score=convergence_score,
    )


def detect_convergence(
    recent_deltas: List[IterationDelta],
    window_size: int = 3,
    threshold: float = 0.01,
    min_iterations: int = 2,
) -> Tuple[bool, str]:
    """
    Detect if generation has converged (stagnated) across recent iterations.

    Convergence criteria:
    1. Must have at least min_iterations deltas
    2. All deltas in window must have absolute convergence_score < threshold
    3. Total absolute change across window < threshold

    Args:
        recent_deltas: List of recent IterationDelta objects
        window_size: Number of recent iterations to check
        threshold: Max absolute convergence score to consider stagnant
        min_iterations: Minimum iterations before convergence can be detected

    Returns:
        (is_converged, reason_message)
    """
    if len(recent_deltas) < min_iterations:
        return False, "Too few iterations to detect convergence"

    # Get last N deltas
    window = recent_deltas[-window_size:]
    if len(window) < window_size:
        return (
            False,
            f"Not enough deltas for window (have {len(window)}, need {window_size})",
        )

    # Check if all deltas in window are near-zero
    max_abs_score = max(abs(d.convergence_score) for d in window)
    total_abs_change = sum(abs(d.convergence_score) for d in window)

    if max_abs_score < threshold and total_abs_change < threshold * window_size:
        # Check that metrics are actually stable (not oscillating)
        ast_deltas = [d.ast_sim_delta for d in window]
        char_deltas = [d.char_sim_delta for d in window]

        # All AST deltas near zero AND all char deltas near zero
        if all(abs(d) < 0.005 for d in ast_deltas) and all(
            abs(d) < 0.01 for d in char_deltas
        ):
            reason = (
                f"Converged: last {window_size} iterations show no improvement "
                f"(max Δ={max_abs_score:.4f}, total Δ={total_abs_change:.4f})"
            )
            return True, reason

    return False, "Still improving or oscillating"


# ==============================================================================
# Main Metrics Computation
# ==============================================================================


def compute_all_metrics(
    generated_code: str,
    ground_truth_code: str,
    valid_apis: Set[str],
    driver: Optional[Driver] = None,
    database: str = "neo4j",
) -> MetricsResult:
    """
    Compute all metrics for a generated ActionDesignator.

    Args:
        generated_code: The generated Python code
        ground_truth_code: The actual implementation from inputs
        valid_apis: Set of API names verified in knowledge graph
        driver: Optional Neo4j driver for graph-based API validation
        database: Neo4j database name

    Returns:
        MetricsResult with all computed metrics
    """
    # Character and AST similarity using canonical metrics
    code_sim_metrics = compute_code_similarity(
        original=ground_truth_code,
        reconstructed=generated_code,
        compute_embedding=False,
        compute_codebert=True,  # Enable CodeBERT semantic similarity
        strip_imports_flag=True,
        strip_docstrings_flag=True,
        strip_comments_flag=True,
    )
    char_sim = code_sim_metrics.char_similarity
    ast_sim = code_sim_metrics.ast_similarity
    codebert_sim = code_sim_metrics.codebert_similarity or 0.0  # Default to 0 if None

    # Line match ratio (whole-class level) - use normalized version from code_sim_metrics
    # This ensures consistency: all similarity metrics use same normalization (no imports/docstrings/comments)
    line_match_ratio = code_sim_metrics.line_match_ratio

    # Extract APIs (from original unnormalized code)
    apis_used = extract_apis_used(generated_code)
    hallucinated, valid = detect_hallucinations(apis_used, valid_apis, driver, database)

    # Framework score
    framework_score = compute_framework_score(apis_used, hallucinated, valid_apis)

    # Structural metrics (from original unnormalized code)
    gen_struct = compute_structural_metrics(generated_code)
    gt_struct = compute_structural_metrics(ground_truth_code)

    # Ground truth comparison (from original unnormalized code)
    comparison = compare_with_ground_truth(generated_code, ground_truth_code)

    # Complexity ratio
    complexity_ratio = (
        gen_struct["lines_of_code"] / gt_struct["lines_of_code"]
        if gt_struct["lines_of_code"] > 0
        else 0.0
    )

    # Retrieval metrics (NEW)
    retrieval_precision = compute_retrieval_precision(set(apis_used), set(valid))
    retrieval_recall = compute_retrieval_recall(set(valid), set(apis_used))
    api_coverage = compute_api_coverage(set(apis_used), set(valid))

    return MetricsResult(
        char_similarity=char_sim,
        ast_similarity=ast_sim,
        codebert_similarity=codebert_sim,
        line_match_ratio=line_match_ratio,
        framework_score=framework_score,
        apis_used=apis_used,
        hallucinated_apis=hallucinated,
        valid_apis=valid,
        num_classes=gen_struct["num_classes"],
        num_methods=gen_struct["num_methods"],
        num_attributes=gen_struct["num_attributes"],
        lines_of_code=gen_struct["lines_of_code"],
        missing_methods=comparison["missing_methods"],
        extra_methods=comparison["extra_methods"],
        complexity_ratio=complexity_ratio,
        retrieval_metrics={
            "precision": retrieval_precision,
            "recall": retrieval_recall,
            "coverage": api_coverage,
        },
    )


def validate_inner_class_nesting(
    generated_code: str, outer_class_name: str, inner_class_name: str = "Action"
) -> Tuple[bool, str]:
    """
    Validate that inner class is properly nested inside outer class.

    Critical structural requirement for ActionDesignators:
    - Inner 'Action' class MUST be nested inside outer action class
    - NOT at module level (common LLM mistake)

    Args:
        generated_code: Generated Python code
        outer_class_name: Name of outer class (e.g., "CloseAction")
        inner_class_name: Name of inner class (default: "Action")

    Returns:
        (is_valid, error_message)
    """
    try:
        tree = ast.parse(generated_code)
    except SyntaxError as e:
        return False, f"Syntax error: {e}"

    # Find module-level classes (direct children of Module node)
    module_level_classes = {}
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            module_level_classes[node.name] = node

    # Check if outer class exists at module level
    if outer_class_name not in module_level_classes:
        return False, f"Outer class '{outer_class_name}' not found at module level"

    outer_class = module_level_classes[outer_class_name]

    # Check if inner class is at module level (ERROR)
    if inner_class_name in module_level_classes:
        return False, (
            f"❌ STRUCTURAL ERROR: '{inner_class_name}' class is at module level, "
            f"but MUST be nested inside '{outer_class_name}'. "
            f"Blueprint requires: class {outer_class_name}: ... class {inner_class_name}: ..."
        )

    # Check if inner class is nested inside outer class (CORRECT)
    has_nested_inner = any(
        isinstance(n, ast.ClassDef) and n.name == inner_class_name
        for n in outer_class.body
    )

    if not has_nested_inner:
        return (
            False,
            f"Inner class '{inner_class_name}' not found inside '{outer_class_name}'",
        )

    return True, "Inner class correctly nested"


# ==============================================================================
# Ground Truth Loading
# ==============================================================================


def load_ground_truth(action_name: str, input_query_dir: Path) -> Optional[str]:
    """
    Load ground truth implementation from inputs/action_designators/{action}.py

    Args:
        action_name: Name of action (e.g., "PickUp", "MoveTorso")
        input_query_dir: Path to inputs directory

    Returns:
        Python source code as string, or None if not found
    """
    # Try variations of the filename
    possible_names = [
        action_name.lower(),  # pickup
        action_name,  # PickUp
        action_name.replace("Action", "").lower(),  # if input is "PickUpAction"
    ]

    for name in possible_names:
        filepath = input_query_dir / "action_designators" / f"{name}.py"
        if filepath.exists():
            return filepath.read_text()

    return None


# ==============================================================================
# CodeBERT Semantic Similarity
# ==============================================================================
# Retrieval Quality Metrics (NEW)
# ==============================================================================


def compute_retrieval_precision(retrieved_apis: Set[str], used_apis: Set[str]) -> float:
    """
    Compute retrieval precision: % of retrieved APIs actually used in generation.

    Args:
        retrieved_apis: Set of API names retrieved from graph
        used_apis: Set of API names present in generated code

    Returns:
        Precision score (0.0-1.0), where 1.0 = all retrieved APIs were used
    """
    if not retrieved_apis:
        return 0.0

    relevant_retrieved = retrieved_apis.intersection(used_apis)
    return len(relevant_retrieved) / len(retrieved_apis)


def compute_retrieval_recall(
    ground_truth_apis: Set[str], retrieved_apis: Set[str]
) -> float:
    """
    Compute retrieval recall: % of ground truth APIs found in retrieval.

    Args:
        ground_truth_apis: Set of API names in ground truth code
        retrieved_apis: Set of API names retrieved from graph

    Returns:
        Recall score (0.0-1.0), where 1.0 = all GT APIs were retrieved
    """
    if not ground_truth_apis:
        return 1.0  # If no APIs needed, perfect recall

    relevant_retrieved = ground_truth_apis.intersection(retrieved_apis)
    return len(relevant_retrieved) / len(ground_truth_apis)


def compute_api_coverage(planned_apis: Set[str], verified_apis: Set[str]) -> float:
    """
    Compute API coverage: % of planned APIs verified in graph.

    Args:
        planned_apis: Set of API names from generation plan
        verified_apis: Set of API names verified in knowledge graph

    Returns:
        Coverage score (0.0-1.0), where 1.0 = all planned APIs exist
    """
    if not planned_apis:
        return 1.0  # If no APIs planned, perfect coverage

    verified_planned = planned_apis.intersection(verified_apis)
    return len(verified_planned) / len(planned_apis)


def compute_method_level_similarity(
    generated_code: str, ground_truth_code: str
) -> Dict[str, Dict[str, float]]:
    """
    Compute per-method similarity scores.

    Args:
        generated_code: Generated Python code
        ground_truth_code: Ground truth Python code

    Returns:
        Dict mapping method name to similarity scores:
        {
            "perform": {"char_similarity": 0.5, "ast_similarity": 0.7, "line_match_ratio": 0.6, "is_stub": False},
            "ground": {...}
        }
    """
    try:
        gen_tree = ast.parse(generated_code)
        gt_tree = ast.parse(ground_truth_code)
    except SyntaxError:
        return {}

    # Extract methods from both
    gen_methods = {}
    gt_methods = {}

    for node in ast.walk(gen_tree):
        if isinstance(node, ast.FunctionDef):
            method_src = ast.get_source_segment(generated_code, node)
            if method_src:
                gen_methods[node.name] = method_src

    for node in ast.walk(gt_tree):
        if isinstance(node, ast.FunctionDef):
            method_src = ast.get_source_segment(ground_truth_code, node)
            if method_src:
                gt_methods[node.name] = method_src

    # Compare common methods
    method_metrics = {}
    for method_name in gen_methods:
        if method_name in gt_methods:
            gen_method = gen_methods[method_name]
            gt_method = gt_methods[method_name]

            # Check if stub
            is_stub = "pass" in gen_method and gen_method.count("\n") <= 3

            # Compute similarities using canonical metrics (includes normalized line_match_ratio)
            method_sim = compute_code_similarity(
                original=gt_method,
                reconstructed=gen_method,
                compute_embedding=False,
                strip_imports_flag=True,
                strip_docstrings_flag=True,
                strip_comments_flag=True,
            )

            # Use normalized line match ratio from method_sim (ensures consistency)
            line_match_ratio = method_sim.line_match_ratio

            method_metrics[method_name] = {
                "char_similarity": method_sim.char_similarity,
                "ast_similarity": method_sim.ast_similarity,
                "line_match_ratio": line_match_ratio,
                "is_stub": is_stub,
                "lines_of_code": len(gen_method.split("\n")),
            }

    return method_metrics


def aggregate_reasoning_metrics_from_state(state: Any) -> Dict:
    """
    Extract reasoning process metrics from LoopState.

    Args:
        state: LoopState object with iteration history

    Returns:
        Dict with reasoning metrics (compatible with ReasoningMetrics.to_dict())
    """
    # Count decisions
    decisions = [entry["decision"] for entry in state.iteration_history]
    accept_count = decisions.count("ACCEPT")
    refine_count = decisions.count("REFINE")
    escalate_count = decisions.count("ESCALATE")

    # Compute improvement per iteration
    improvement_per_iteration = []
    # This would need to be tracked during pipeline execution
    # Placeholder for now

    return {
        "total_iterations": len(state.iteration_history),
        "iterations_to_best": state.best_iteration,
        "converged": False,  # Would need convergence detection logic
        "convergence_iteration": None,
        "escalation_count": state.escalation_count,
        "escalation_improved": False,  # Would need delta tracking
        "final_reference_rank": state.current_reference_idx,
        "references_tried": state.current_reference_idx + 1,
        "decision_distribution": {
            "accept": accept_count,
            "refine": refine_count,
            "escalate": escalate_count,
        },
        "decisions": decisions,
        "best_iteration": state.best_iteration,
        "improvement_per_iteration": improvement_per_iteration,
        "stagnation_detected": False,
        "avg_improvement_rate": 0.0,
    }
