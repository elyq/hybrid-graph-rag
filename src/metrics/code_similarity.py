"""
Code Similarity Metrics for ActionDesignator Reconstruction Evaluation
"""

__author__ = ["Janne Elias Gorsolke"]

import ast
import difflib
import re
from dataclasses import dataclass, field
from typing import Dict, Any, Optional, List
import numpy as np

from src.metrics.utils.code_normalization import normalize_code_for_comparison

# Module-level cache for CodeBERT model (loaded once, reused across calls)
# This prevents CUDA OOM errors by using CPU and avoids reloading overhead
_CODEBERT_MODEL_CACHE = None


# ==============================================================================
# Code Similarity Metrics Object


@dataclass
class CodeSimilarityMetrics:
    """Metrics for comparing original and reconstructed code."""

    # Exact matching
    exact_match: bool
    char_similarity: float  # Character-level similarity (0-1)

    # Structural metrics
    ast_similarity: float  # AST structure similarity (0-1)
    ast_parseable_original: bool
    ast_parseable_reconstructed: bool

    # Line-level metrics
    line_match_ratio: float  # Ratio of matching lines
    added_lines: int
    removed_lines: int

    # Semantic metrics
    embedding_similarity: Optional[float] = (
        None  # Generic embedding similarity (optional)
    )
    codebert_similarity: Optional[float] = (
        None  # Semantic code similarity via CodeBERT (optional)
    )

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "exact_match": self.exact_match,
            "char_similarity": self.char_similarity,
            "ast_similarity": self.ast_similarity,
            "ast_parseable_original": self.ast_parseable_original,
            "ast_parseable_reconstructed": self.ast_parseable_reconstructed,
            "line_match_ratio": self.line_match_ratio,
            "added_lines": self.added_lines,
            "removed_lines": self.removed_lines,
            "embedding_similarity": self.embedding_similarity,
            "codebert_similarity": self.codebert_similarity,
        }

    def summary(self) -> str:
        """Human-readable summary."""
        lines = [
            f"{'✓' if self.exact_match else '✗'} Exact Match",
            f"  Character Similarity:    {self.char_similarity:.2%}",
            f"  AST Similarity:          {self.ast_similarity:.2%}",
            f"  Line Match Ratio:        {self.line_match_ratio:.2%}",
            f"  Lines Changed:           +{self.added_lines} / -{self.removed_lines}",
        ]
        if self.embedding_similarity is not None:
            lines.append(f"  Embedding Similarity:    {self.embedding_similarity:.2%}")
        if self.codebert_similarity is not None:
            lines.append(f"  CodeBERT Similarity:     {self.codebert_similarity:.2%}")
        return "\n".join(lines)


def compute_code_similarity(
    original: str,
    reconstructed: str,
    compute_embedding: bool = False,
    embedding_fn: Optional[callable] = None,
    compute_codebert: bool = False,
    strip_imports_flag: bool = True,
    strip_docstrings_flag: bool = True,
    strip_comments_flag: bool = True,
) -> CodeSimilarityMetrics:
    """
    Compute comprehensive similarity metrics between original and reconstructed code.

    Args:
        original: Original source code
        reconstructed: Reconstructed source code
        compute_embedding: Whether to compute embedding-based similarity (generic)
        embedding_fn: Function to compute embeddings (code -> np.ndarray)
        compute_codebert: Whether to compute CodeBERT semantic similarity
        strip_imports_flag: Remove import statements before comparison
        strip_docstrings_flag: Remove docstrings before comparison
        strip_comments_flag: Remove comments before comparison

    Returns:
        CodeSimilarityMetrics with all computed metrics
    """
    # Normalize code: strip imports, docstrings, comments for fair comparison
    original_normalized = normalize_code_for_comparison(
        original,
        strip_imports_flag=strip_imports_flag,
        strip_docstrings_flag=strip_docstrings_flag,
        strip_comments_flag=strip_comments_flag,
    )
    reconstructed_normalized = normalize_code_for_comparison(
        reconstructed,
        strip_imports_flag=strip_imports_flag,
        strip_docstrings_flag=strip_docstrings_flag,
        strip_comments_flag=strip_comments_flag,
    )

    # Exact match
    exact_match = original_normalized == reconstructed_normalized

    # Character-level similarity
    char_similarity = difflib.SequenceMatcher(
        None, original_normalized, reconstructed_normalized
    ).ratio()

    # Line-level comparison (on normalized code)
    original_lines = original_normalized.splitlines()
    reconstructed_lines = reconstructed_normalized.splitlines()

    diff = difflib.unified_diff(original_lines, reconstructed_lines, lineterm="")
    added_lines = 0
    removed_lines = 0

    for line in diff:
        if line.startswith("+") and not line.startswith("+++"):
            added_lines += 1
        elif line.startswith("-") and not line.startswith("---"):
            removed_lines += 1

    line_matcher = difflib.SequenceMatcher(None, original_lines, reconstructed_lines)
    line_match_ratio = line_matcher.ratio()

    # AST-based comparison (on normalized code - docstrings already stripped)
    ast_similarity = 0.0
    ast_parseable_original = False
    ast_parseable_reconstructed = False

    try:
        original_ast = ast.parse(original_normalized)
        ast_parseable_original = True
    except SyntaxError:
        original_ast = None

    try:
        reconstructed_ast = ast.parse(reconstructed_normalized)
        ast_parseable_reconstructed = True
    except SyntaxError:
        reconstructed_ast = None

    if original_ast and reconstructed_ast:
        ast_similarity = _compare_ast_trees(original_ast, reconstructed_ast)

    # Embedding-based similarity (on normalized code - no docstrings/comments noise)
    embedding_similarity = None
    if compute_embedding and embedding_fn:
        try:
            orig_emb = embedding_fn(original_normalized)
            recon_emb = embedding_fn(reconstructed_normalized)
            embedding_similarity = float(
                np.dot(orig_emb, recon_emb)
                / (np.linalg.norm(orig_emb) * np.linalg.norm(recon_emb))
            )
        except Exception as e:
            print(f"(!)  Failed to compute embedding similarity: {e}")

    # CodeBERT semantic similarity (on normalized code)
    codebert_similarity = None
    if compute_codebert:
        codebert_similarity = compute_codebert_similarity(
            original_normalized, reconstructed_normalized
        )

    return CodeSimilarityMetrics(
        exact_match=exact_match,
        char_similarity=char_similarity,
        ast_similarity=ast_similarity,
        ast_parseable_original=ast_parseable_original,
        ast_parseable_reconstructed=ast_parseable_reconstructed,
        line_match_ratio=line_match_ratio,
        added_lines=added_lines,
        removed_lines=removed_lines,
        embedding_similarity=embedding_similarity,
        codebert_similarity=codebert_similarity,
    )


def _compare_ast_trees(tree1: ast.AST, tree2: ast.AST) -> float:
    """
    Compare two AST trees structurally.

    Returns similarity score between 0 and 1 based on:
    - Node type matching
    - Tree structure similarity
    - Attribute value matching (for literals, names, etc.)
    """
    # Convert ASTs to normalized structure representations
    struct1 = _ast_to_structure(tree1)
    struct2 = _ast_to_structure(tree2)

    # Use difflib to compare structural representations
    similarity = difflib.SequenceMatcher(None, struct1, struct2).ratio()
    return similarity


def _ast_to_structure(node: ast.AST, depth: int = 0) -> str:
    """
    Convert AST to a normalized string representation for comparison.

    Captures:
    - Node types (ClassDef, FunctionDef, etc.)
    - Names and identifiers
    - Structure (indentation shows nesting)
    """
    if not isinstance(node, ast.AST):
        return str(node)

    indent = "  " * depth
    parts = [f"{indent}{node.__class__.__name__}"]

    # Add important attributes
    if hasattr(node, "name"):
        parts.append(f"({node.name})")
    elif hasattr(node, "id"):
        parts.append(f"({node.id})")
    elif hasattr(node, "arg"):
        parts.append(f"({node.arg})")

    # Recursively process children
    for field, value in ast.iter_fields(node):
        if isinstance(value, list):
            for item in value:
                if isinstance(item, ast.AST):
                    parts.append(_ast_to_structure(item, depth + 1))
        elif isinstance(value, ast.AST):
            parts.append(_ast_to_structure(value, depth + 1))

    return "\n".join(parts)


def print_diff(original: str, reconstructed: str, context_lines: int = 3) -> None:
    """Print a unified diff between original and reconstructed code."""
    original_lines = original.splitlines(keepends=True)
    reconstructed_lines = reconstructed.splitlines(keepends=True)

    diff = difflib.unified_diff(
        original_lines,
        reconstructed_lines,
        fromfile="original",
        tofile="reconstructed",
        lineterm="",
        n=context_lines,
    )

    print("\n" + "=" * 80)
    print("DIFF (original -> reconstructed)")
    print("=" * 80)
    for line in diff:
        print(line)
    print("=" * 80 + "\n")


# ==============================================================================
# Method-Level Analysis and Exclusion Tracking


@dataclass
class MethodExclusionInfo:
    """
    Tracks which methods are excluded from evaluation and why.

    Methods in ground truth that are stubs (raise NotImplementedError) should
    not penalize generated code that provides sensible implementations.
    """

    method_name: str
    exclusion_reason: str  # "not_implemented_stub", "missing_in_ground_truth", etc.
    ground_truth_body: str = ""  # The actual stub code for reference
    generated_body: str = ""  # What was generated (for potential manual review)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "method_name": self.method_name,
            "exclusion_reason": self.exclusion_reason,
            "ground_truth_body": self.ground_truth_body,
            "generated_body": self.generated_body,
        }


@dataclass
class MethodComparisonResult:
    """Result of comparing a single method between generated and ground truth."""

    method_name: str
    included_in_evaluation: bool
    exclusion_info: Optional[MethodExclusionInfo] = None

    # Metrics (only populated if included_in_evaluation=True)
    char_similarity: float = 0.0
    ast_similarity: float = 0.0
    line_match_ratio: float = 0.0

    # Presence flags
    present_in_ground_truth: bool = False
    present_in_generated: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "method_name": self.method_name,
            "included_in_evaluation": self.included_in_evaluation,
            "exclusion_info": (
                self.exclusion_info.to_dict() if self.exclusion_info else None
            ),
            "char_similarity": self.char_similarity,
            "ast_similarity": self.ast_similarity,
            "line_match_ratio": self.line_match_ratio,
            "present_in_ground_truth": self.present_in_ground_truth,
            "present_in_generated": self.present_in_generated,
        }


@dataclass
class MethodLevelMetrics:
    """
    Method-level comparison metrics with exclusion tracking.

    Provides granular insight into which parts of the ActionDesignator
    were successfully generated vs. excluded from evaluation.
    """

    method_results: Dict[str, MethodComparisonResult] = field(default_factory=dict)
    excluded_methods: List[MethodExclusionInfo] = field(default_factory=list)

    # Aggregate metrics (only over included methods)
    avg_char_similarity: float = 0.0
    avg_ast_similarity: float = 0.0
    avg_line_match_ratio: float = 0.0

    # Coverage
    methods_evaluated: int = 0
    methods_excluded: int = 0
    methods_missing_in_generated: int = 0
    methods_extra_in_generated: int = 0

    def compute_aggregates(self) -> None:
        """Compute aggregate metrics from individual method results."""
        included = [r for r in self.method_results.values() if r.included_in_evaluation]

        self.methods_evaluated = len(included)
        self.methods_excluded = len(self.excluded_methods)

        if included:
            self.avg_char_similarity = sum(r.char_similarity for r in included) / len(
                included
            )
            self.avg_ast_similarity = sum(r.ast_similarity for r in included) / len(
                included
            )
            self.avg_line_match_ratio = sum(r.line_match_ratio for r in included) / len(
                included
            )

        self.methods_missing_in_generated = sum(
            1
            for r in self.method_results.values()
            if r.present_in_ground_truth and not r.present_in_generated
        )
        self.methods_extra_in_generated = sum(
            1
            for r in self.method_results.values()
            if r.present_in_generated and not r.present_in_ground_truth
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "method_results": {k: v.to_dict() for k, v in self.method_results.items()},
            "excluded_methods": [e.to_dict() for e in self.excluded_methods],
            "avg_char_similarity": self.avg_char_similarity,
            "avg_ast_similarity": self.avg_ast_similarity,
            "avg_line_match_ratio": self.avg_line_match_ratio,
            "methods_evaluated": self.methods_evaluated,
            "methods_excluded": self.methods_excluded,
            "methods_missing_in_generated": self.methods_missing_in_generated,
            "methods_extra_in_generated": self.methods_extra_in_generated,
        }


def is_not_implemented_stub(method_body: str) -> bool:
    """
    Check if a method body is just a NotImplementedError stub.

    Detects patterns like:
    - raise NotImplementedError()
    - raise NotImplementedError("message")
    - pass with NotImplementedError
    """
    normalized = method_body.strip()

    # Direct raise patterns
    if re.match(r"^raise\s+NotImplementedError\s*\(.*\)\s*$", normalized, re.DOTALL):
        return True

    # Just 'raise NotImplementedError' without parens
    if re.match(r"^raise\s+NotImplementedError\s*$", normalized):
        return True

    # Check via AST for more complex cases
    try:
        tree = ast.parse(normalized)
        if len(tree.body) == 1:
            stmt = tree.body[0]
            if isinstance(stmt, ast.Raise):
                exc = stmt.exc
                if isinstance(exc, ast.Call):
                    if (
                        isinstance(exc.func, ast.Name)
                        and exc.func.id == "NotImplementedError"
                    ):
                        return True
                elif isinstance(exc, ast.Name) and exc.id == "NotImplementedError":
                    return True
    except SyntaxError:
        pass

    return False


def _extract_methods_from_code(
    code: str,
    target_class_prefix: Optional[str] = None,
) -> Dict[str, str]:
    """
    Extract method definitions from Python code.

    Args:
        code: Python source code
        target_class_prefix: If provided, only extract methods from classes
                            starting with this prefix (e.g., "DetectAction")

    Returns dict mapping method_name -> method_body (as string).
    Handles nested classes (e.g., inner Action class).
    """
    methods: Dict[str, str] = {}

    try:
        tree = ast.parse(code)
    except SyntaxError:
        return methods

    def extract_from_node(
        node: ast.AST, prefix: str = "", include: bool = True
    ) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.FunctionDef) or isinstance(
                child, ast.AsyncFunctionDef
            ):
                if include:
                    method_name = f"{prefix}{child.name}" if prefix else child.name
                    # Get the method body as string
                    try:
                        method_body = ast.unparse(child)
                        methods[method_name] = method_body
                    except Exception:
                        pass
            elif isinstance(child, ast.ClassDef):
                new_prefix = f"{prefix}{child.name}." if prefix else f"{child.name}."
                # Check if this class should be included
                if target_class_prefix:
                    # Include if class name starts with target prefix
                    # or if we're already inside the target class
                    should_include = child.name.startswith(
                        target_class_prefix
                    ) or prefix.startswith(target_class_prefix)
                else:
                    should_include = True
                extract_from_node(child, new_prefix, include=should_include)

    extract_from_node(tree)
    return methods


def _extract_action_designator_class_name(code: str) -> Optional[str]:
    """
    Extract the ActionDesignator class name from code.

    Looks for class definitions that inherit from ActionDesignatorDescription.
    """
    try:
        tree = ast.parse(code)
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                for base in node.bases:
                    base_name = ""
                    if isinstance(base, ast.Name):
                        base_name = base.id
                    elif isinstance(base, ast.Attribute):
                        base_name = base.attr
                    if "ActionDesignatorDescription" in base_name:
                        return node.name
    except SyntaxError:
        pass
    return None


def extract_method_body_only(method_code: str) -> str:
    """
    Extract just the body of a method (without signature/decorators).

    Used for comparing method implementations.
    """
    try:
        tree = ast.parse(method_code)
        if tree.body and isinstance(
            tree.body[0], (ast.FunctionDef, ast.AsyncFunctionDef)
        ):
            func = tree.body[0]
            # Unparse just the body statements
            body_parts = [ast.unparse(stmt) for stmt in func.body]
            return "\n".join(body_parts)
    except SyntaxError:
        pass
    return method_code


def compute_method_level_metrics(
    generated_code: str,
    ground_truth_code: str,
    methods_to_compare: Optional[List[str]] = None,
    target_class_name: Optional[str] = None,
) -> MethodLevelMetrics:
    """
    Compute method-level comparison metrics with exclusion tracking.

    Args:
        generated_code: The generated ActionDesignator code
        ground_truth_code: The ground truth ActionDesignator code
        methods_to_compare: Optional list of specific methods to compare.
                           If None, compares all methods found in ground truth.
        target_class_name: Name of the target ActionDesignator class.
                          If None, auto-detected from ground truth.
                          Used to filter out helper/placeholder classes.

    Returns:
        MethodLevelMetrics with per-method results and exclusion info
    """
    metrics = MethodLevelMetrics()

    # Auto-detect target class name from ground truth if not provided
    if target_class_name is None:
        target_class_name = _extract_action_designator_class_name(ground_truth_code)

    # Extract methods from both, filtering to target class only
    gt_methods = _extract_methods_from_code(ground_truth_code, target_class_name)
    gen_methods = _extract_methods_from_code(generated_code, target_class_name)

    # Determine which methods to compare
    # Priority: explicit list > ground truth methods (to avoid extra generated methods noise)
    if methods_to_compare:
        all_methods = set(methods_to_compare)
    else:
        # Use ground truth as the source of truth for which methods to compare
        # Extra methods in generated code are tracked but don't inflate exclusion count
        all_methods = set(gt_methods.keys())

    for method_name in all_methods:
        gt_body = gt_methods.get(method_name, "")
        gen_body = gen_methods.get(method_name, "")

        result = MethodComparisonResult(
            method_name=method_name,
            included_in_evaluation=True,
            present_in_ground_truth=method_name in gt_methods,
            present_in_generated=method_name in gen_methods,
        )

        # Check for NotImplementedError stubs in ground truth
        if gt_body:
            body_only = extract_method_body_only(gt_body)
            if is_not_implemented_stub(body_only):
                exclusion = MethodExclusionInfo(
                    method_name=method_name,
                    exclusion_reason="not_implemented_stub",
                    ground_truth_body=gt_body,
                    generated_body=gen_body,
                )
                result.included_in_evaluation = False
                result.exclusion_info = exclusion
                metrics.excluded_methods.append(exclusion)
                metrics.method_results[method_name] = result
                continue

        # If method missing in generated code, this is a real issue (not an exclusion)
        if not gen_body:
            result.included_in_evaluation = False
            result.exclusion_info = MethodExclusionInfo(
                method_name=method_name,
                exclusion_reason="missing_in_generated",
                ground_truth_body=gt_body,
            )
            # Note: missing_in_generated is NOT added to excluded_methods
            # It counts against the generator, not as an exclusion
            metrics.method_results[method_name] = result
            continue

        # Compute similarity metrics for this method
        # Normalize both method bodies
        gt_normalized = normalize_code_for_comparison(gt_body)
        gen_normalized = normalize_code_for_comparison(gen_body)

        # Character similarity
        result.char_similarity = difflib.SequenceMatcher(
            None, gt_normalized, gen_normalized
        ).ratio()

        # Line match ratio
        gt_lines = gt_normalized.splitlines()
        gen_lines = gen_normalized.splitlines()
        result.line_match_ratio = difflib.SequenceMatcher(
            None, gt_lines, gen_lines
        ).ratio()

        # AST similarity
        try:
            gt_ast = ast.parse(gt_normalized)
            gen_ast = ast.parse(gen_normalized)
            result.ast_similarity = _compare_ast_trees(gt_ast, gen_ast)
        except SyntaxError:
            result.ast_similarity = 0.0

        metrics.method_results[method_name] = result

    # Track extra methods in generated code (informational, not exclusions)
    extra_in_generated = set(gen_methods.keys()) - set(gt_methods.keys())
    for method_name in extra_in_generated:
        gen_body = gen_methods[method_name]
        result = MethodComparisonResult(
            method_name=method_name,
            included_in_evaluation=False,
            present_in_ground_truth=False,
            present_in_generated=True,
            exclusion_info=MethodExclusionInfo(
                method_name=method_name,
                exclusion_reason="extra_in_generated",
                generated_body=gen_body,
            ),
        )
        metrics.method_results[method_name] = result

    # Compute aggregates
    metrics.compute_aggregates()

    return metrics


# ==============================================================================
# CodeBERT Semantic Similarity
# ==============================================================================


def compute_codebert_similarity(code1: str, code2: str) -> float:
    """
    Compute semantic similarity using CodeBERT-style embeddings.

    Uses sentence-transformers with a code-aware model (all-mpnet-base-v2)
    to embed code snippets and compute cosine similarity. This captures
    semantic meaning beyond structural/lexical similarity.

    Note: Code should already be normalized (imports/docstrings/comments stripped)
    before calling this function for consistent results.

    Args:
        code1: First code string (should be normalized)
        code2: Second code string (should be normalized)

    Returns:
        Cosine similarity in [0.0, 1.0] where 1.0 = identical semantics
        Returns 0.0 if computation fails or dependencies unavailable

    Example:
        >>> code1 = "def add(a, b):\\n    return a + b"
        >>> code2 = "def sum_two(x, y):\\n    result = x + y\\n    return result"
        >>> sim = compute_codebert_similarity(code1, code2)
        >>> sim  # High similarity despite different names/structure
        0.92
    """
    if not code1 or not code2:
        return 0.0

    try:
        from sentence_transformers import SentenceTransformer
        import numpy as np
        import torch
        import time

        # Use cached model to avoid reloading (memory intensive)
        global _CODEBERT_MODEL_CACHE

        if _CODEBERT_MODEL_CACHE is None:
            start = time.time()

            # Determine device (prefer CUDA if available)
            device = "cuda" if torch.cuda.is_available() else "cpu"

            # Use all-mpnet-base-v2: strong semantic model that works well for code
            _CODEBERT_MODEL_CACHE = SentenceTransformer(
                "all-mpnet-base-v2", device=device
            )

            elapsed = time.time() - start
            print(f"[PERF] CodeBERT model loaded in {elapsed:.2f}s on {device}")

        model = _CODEBERT_MODEL_CACHE

        # Encode both code snippets into dense embeddings
        start = time.time()
        with torch.no_grad():  # Disable gradient computation to save memory
            embedding1 = model.encode(
                code1,
                convert_to_numpy=True,
                show_progress_bar=False,
                batch_size=1,  # Process one at a time to minimize memory
            )
            embedding2 = model.encode(
                code2,
                convert_to_numpy=True,
                show_progress_bar=False,
                batch_size=1,
            )
        elapsed = time.time() - start

        # Compute cosine similarity using our canonical function
        from src.metrics.similarity_metrics import cosine_similarity

        similarity = cosine_similarity(
            embedding1, embedding2, handle_zero="return_zero"
        )

        return float(similarity)

    except ImportError as e:
        # Gracefully handle missing dependencies
        import warnings

        warnings.warn(
            f"sentence-transformers not available for CodeBERT similarity: {e}. "
            "Install with: pip install sentence-transformers",
            category=UserWarning,
        )
        return 0.0
    except Exception as e:
        # Handle other errors (model download, CUDA issues, etc.)
        import warnings

        warnings.warn(
            f"CodeBERT similarity computation failed: {e}", category=UserWarning
        )
        return 0.0
