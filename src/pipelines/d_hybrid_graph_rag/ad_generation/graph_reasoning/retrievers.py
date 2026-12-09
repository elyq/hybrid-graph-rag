"""
S3 Structural Retriever

Precise structural queries for API verification and reference retrieval.
Uses exact name matching to avoid false negatives from semantic search.
"""

import re
import math
from typing import List, Dict, Optional, Set, Tuple
from neo4j import Driver

from .data_structures import ReferenceCandidate


# ==============================================================================
# Complexity Scoring Utilities
# ==============================================================================


def compute_enhanced_complexity_score(
    content: str,
    perform_content: str,
    num_methods: int,
    num_attributes: int,
) -> Tuple[int, Dict[str, float]]:
    """
    Compute enhanced complexity score using multiple factors.

    Returns both a final score (0-100) and breakdown of contributing factors.
    This replaces the simplistic placeholder-counting approach.

    Factors:
    1. Code length (normalized)
    2. Method count
    3. Attribute count
    4. Control flow complexity (loops, conditionals)
    5. API diversity (unique class/function references)
    6. Nesting depth

    Args:
        content: Full class content
        perform_content: perform() method content specifically
        num_methods: Number of methods in class
        num_attributes: Number of dataclass fields

    Returns:
        (final_score, breakdown_dict)
    """
    breakdown = {}

    combined = (content or "") + "\n" + (perform_content or "")

    # 1. Code length score (0-25 points)
    # Log scale to prevent very long code from dominating
    code_length = len(combined)
    length_score = min(25, math.log10(max(code_length, 1)) * 5)
    breakdown["length_score"] = length_score

    # 2. Method count score (0-15 points)
    method_score = min(15, num_methods * 2.5)
    breakdown["method_score"] = method_score

    # 3. Attribute count score (0-15 points)
    attribute_score = min(15, num_attributes * 3)
    breakdown["attribute_score"] = attribute_score

    # 4. Control flow complexity (0-20 points)
    # Count loops, conditionals, try/except blocks
    control_keywords = [
        "if ",
        "elif ",
        "else:",
        "for ",
        "while ",
        "try:",
        "except",
        "with ",
    ]
    control_count = sum(combined.count(kw) for kw in control_keywords)
    control_score = min(20, control_count * 2)
    breakdown["control_flow_score"] = control_score

    # 5. API diversity (0-15 points)
    # Count unique PascalCase identifiers (likely class names)
    import re

    pascal_pattern = (
        r"\b[A-Z][a-zA-Z0-9]*(?:Motion|Action|Designator|Object|World|Robot)\b"
    )
    unique_apis = set(re.findall(pascal_pattern, combined))
    api_score = min(15, len(unique_apis) * 2)
    breakdown["api_diversity_score"] = api_score

    # 6. Nesting depth (0-10 points)
    # Estimate by counting max indentation levels
    max_indent = 0
    for line in combined.split("\n"):
        stripped = line.lstrip()
        if stripped:
            indent = len(line) - len(stripped)
            spaces_per_level = 4
            level = indent // spaces_per_level
            max_indent = max(max_indent, level)
    nesting_score = min(10, max_indent * 1.5)
    breakdown["nesting_score"] = nesting_score

    # Final score (0-100)
    final_score = int(
        length_score
        + method_score
        + attribute_score
        + control_score
        + api_score
        + nesting_score
    )

    return final_score, breakdown


def compute_semantic_similarity_to_target(
    reference_name: str,
    target_name: str,
) -> float:
    """
    Compute semantic similarity between reference and target action names.

    Uses simple heuristics based on action type relationships:
    - Pick/Place/Transport are related
    - Open/Close are related
    - Navigate/Move are related
    - Detect/LookAt are related

    Returns similarity score 0.0-1.0 (higher = more similar semantically)
    """
    # Normalize names (remove 'Action' suffix)
    ref_base = reference_name.replace("Action", "").lower()
    target_base = target_name.replace("Action", "").lower()

    # Direct match
    if ref_base == target_base:
        return 1.0

    # Define semantic groups (actions that share patterns)
    semantic_groups = [
        {"pickup", "place", "transport", "grasp"},
        {"open", "close", "opening", "closing"},
        {"navigate", "move", "movetorso", "movejoint"},
        {"detect", "lookat", "looking", "perceive"},
        {"cut", "cutting", "mix", "mixing", "pour", "pouring"},
        {"park", "parkarms", "setgripper", "gripper"},
    ]

    # Find groups containing each name
    ref_groups = [
        g
        for g in semantic_groups
        if any(ref_base in name or name in ref_base for name in g)
    ]
    target_groups = [
        g
        for g in semantic_groups
        if any(target_base in name or name in target_base for name in g)
    ]

    # Check for overlap
    for rg in ref_groups:
        for tg in target_groups:
            if rg == tg:
                return 0.7  # Same semantic group

    # Partial string overlap
    if ref_base in target_base or target_base in ref_base:
        return 0.5

    # Check for common substrings (3+ chars)
    for i in range(len(ref_base) - 2):
        substr = ref_base[i : i + 3]
        if substr in target_base:
            return 0.3

    return 0.1  # No apparent relationship


class StructuralRetriever:
    """
    Retrieves sibling references and verifies API existence.

    Key Methods:
    - retrieve_siblings_by_complexity: Get ActionDesignators ranked simple -> complex
    - verify_class_exists: Check if classes exist in graph (exact match)
    - verify_method_exists: Check if class.method combinations exist
    - retrieve_reference_apis: Extract all APIs used by a reference
    """

    def __init__(self, driver: Driver, database: str = "neo4j"):
        self.driver = driver
        self.database = database
        # Regex pattern to extract placeholders: {:METHOD:id}, {:CLASS:id}, {:FUNCTION:id}
        # Note: placeholders have format {:TYPE:id} with colon before type
        self.placeholder_pattern = re.compile(r"\{:(METHOD|CLASS|FUNCTION):([^}]+)\}")

    def retrieve_siblings_by_complexity(
        self, target_action: str, limit: int = 10
    ) -> List[ReferenceCandidate]:
        """
        Get sibling ActionDesignators ranked simple -> complex.

        Complexity is measured by:
        - Number of placeholder references in content (primary)
        - Code length of perform() method (secondary)

        Note: Graph stores method calls as placeholders (e.g., {METHOD:id})
        not as explicit CALLS relationships.

        Args:
            target_action: ActionDesignator class name to exclude (e.g., "PickUpAction")
            limit: Maximum number of references to return

        Returns:
            List of ReferenceCandidate objects sorted by complexity (ascending)
        """

        query = """
        // Find outer ActionDesignator classes (enforce correct inheritance and module)
        MATCH (base:CLASS {name: 'ActionDesignatorDescription'})
        MATCH (ad:CLASS)-[:INHERITS_FROM]->(base)
        WHERE ad.name ENDS WITH 'Action'
          AND ad.name <> $target_action
          AND ad.name <> 'Action'
          AND ad.name <> 'ActionDesignatorDescription'
          AND NOT ad.name CONTAINS '.'
          AND ad.file_path ENDS WITH 'action_designator.py'

        // Try to find inner Action class
        OPTIONAL MATCH (ad)-[:DEFINES]->(inner:CLASS)
        WHERE inner.name = ad.name + '.Action'

        // Find perform method (method names are fully qualified: ClassName.Action.perform)
        OPTIONAL MATCH (inner)-[:DEFINES]->(perform_inner:METHOD)
        WHERE perform_inner.name ENDS WITH '.perform'

        OPTIONAL MATCH (ad)-[:DEFINES]->(perform_outer:METHOD)
        WHERE perform_outer.name ENDS WITH '.perform'

        // Use whichever perform method exists
        WITH ad, inner,
             COALESCE(perform_inner, perform_outer) as perform,
             COALESCE(inner.content, ad.content) as best_content

        RETURN
            ad.id as node_id,
            ad.name as class_name,
            best_content as content,
            COALESCE(perform.content, '') as perform_content,
            CASE
              WHEN perform IS NOT NULL THEN size(perform.content)
              WHEN inner IS NOT NULL THEN size(inner.content)
              ELSE size(ad.content)
            END as code_length
        LIMIT $limit
        """

        with self.driver.session(database=self.database) as session:
            result = session.run(
                query, target_action=target_action, limit=limit * 2
            )  # Get more, then filter
            candidates = self._parse_candidates_with_complexity(result, target_action)

            # If still no results, diagnose the issue
            if not candidates:
                debug_info = self._debug_action_designators(target_action)
                print(f"\n(!)  No siblings found for {target_action}")
                print(f"Debug info: {debug_info}")

            return candidates[:limit]  # Return requested limit

    def _parse_candidates_with_complexity(
        self, result, target_action: str = ""
    ) -> List[ReferenceCandidate]:
        """
        Parse query results, expand placeholders, and calculate complexity.

        NEW: Also computes semantic similarity to target action and uses
        combined score for ranking (semantic similarity + complexity fit).
        """
        candidates = []
        for record in result:
            # Count placeholders in BOTH perform_content and content (Issue #2 fix)
            perform_content = record["perform_content"] or ""
            content = record["content"] or ""

            # Combine both sources to get full complexity picture
            combined_content = perform_content + "\n" + content

            # Count DEFINES relationships for accurate num_methods
            num_methods = combined_content.count("def ") if combined_content else 0

            # Count dataclass fields for num_attributes (look for type annotations after @dataclass)
            dataclass_match = re.search(
                r"@dataclasses\.dataclass.*?class\s+\w+.*?:",
                combined_content,
                re.DOTALL,
            )
            num_attributes = 0
            if dataclass_match:
                # Count lines with ": Type" pattern (field annotations)
                field_pattern = r"^\s+\w+:\s+\w+"
                num_attributes = len(
                    re.findall(field_pattern, combined_content, re.MULTILINE)
                )

            expanded_content = self._expand_all_placeholders(content, max_depth=2)
            expanded_perform = self._expand_all_placeholders(
                perform_content, max_depth=2
            )

            # Compute enhanced complexity score using multiple factors
            final_score, breakdown = compute_enhanced_complexity_score(
                expanded_content, expanded_perform, num_methods, num_attributes
            )

            # Compute semantic similarity to target action
            class_name = record["class_name"]
            semantic_sim = (
                compute_semantic_similarity_to_target(class_name, target_action)
                if target_action
                else 0.0
            )

            candidates.append(
                ReferenceCandidate(
                    node_id=record["node_id"] or class_name,
                    class_name=class_name,
                    complexity_score=final_score,  # Use enhanced complexity score
                    code_length=len(expanded_content) or record["code_length"] or 0,
                    content=expanded_content,  # Use expanded content
                    perform_content=expanded_perform,  # Use expanded perform
                    num_methods=num_methods,
                    num_attributes=num_attributes,
                    complexity_breakdown=breakdown,
                    semantic_similarity=semantic_sim,
                )
            )

        # Sort by COMBINED score (semantic similarity + complexity fit)
        # This prioritizes semantically similar references with moderate complexity
        candidates.sort(key=lambda c: -c.combined_score)  # Descending (higher = better)
        return candidates

    def _parse_candidates(self, result) -> List[ReferenceCandidate]:
        """Parse query results into ReferenceCandidate objects."""
        candidates = []
        for record in result:
            candidates.append(
                ReferenceCandidate(
                    node_id=record["node_id"] or record["class_name"],
                    class_name=record["class_name"],
                    complexity_score=record["complexity_score"] or 0,
                    code_length=record["code_length"] or 0,
                    content=record["content"] or "",
                    perform_content=record["perform_content"] or "",
                )
            )
        return candidates

    def _debug_action_designators(self, target_action: str) -> Dict:
        """Debug helper to understand what ActionDesignators exist in the graph."""

        # Query 1: Count all classes with 'Action' in name
        count_query = """
        MATCH (c:CLASS)
        WHERE c.name CONTAINS 'Action'
        RETURN count(c) as total_actions, collect(c.name) as action_names
        """

        # Query 2: Count classes with perform method
        perform_query = """
        MATCH (c:CLASS)-[:DEFINES]->(m:METHOD)
        WHERE c.name CONTAINS 'Action' AND m.name ENDS WITH '.perform'
        RETURN count(c) as actions_with_perform, collect(c.name) as names
        """

        with self.driver.session(database=self.database) as session:
            count_result = session.run(count_query).single()
            perform_result = session.run(perform_query).single()

            return {
                "total_actions_in_graph": (
                    count_result["total_actions"] if count_result else 0
                ),
                "action_names": (
                    count_result["action_names"][:10] if count_result else []
                ),
                "actions_with_perform": (
                    perform_result["actions_with_perform"] if perform_result else 0
                ),
                "target_being_excluded": target_action,
            }

    def verify_class_exists(self, class_names: List[str]) -> Dict[str, Optional[Dict]]:
        """
        Exact match: does this class exist in graph?

        Args:
            class_names: List of class names to verify

        Returns:
            Dict mapping class_name -> node info (or None if not found)
        """

        query = """
        UNWIND $class_names AS className
        OPTIONAL MATCH (c:CLASS {name: className})
        RETURN className, c.id as node_id, c.name as name, c.content as content
        """

        with self.driver.session(database=self.database) as session:
            result = session.run(query, class_names=class_names)

            verified = {}
            for record in result:
                class_name = record["className"]
                node_id = record.get("node_id")
                if node_id:
                    verified[class_name] = {
                        "node_id": node_id,
                        "name": record.get("name", class_name),
                        "content": record.get("content", ""),
                    }
                else:
                    verified[class_name] = None  # Not found

            return verified

    def verify_method_exists(
        self, method_specs: List[Dict[str, str]]
    ) -> Dict[str, Optional[Dict]]:
        """
        Verify class.method combinations exist.

        Args:
            method_specs: List of dicts with keys "class_name" and "method_name"

        Returns:
            Dict mapping "ClassName.method_name" -> node info (or None if not found)
        """

        query = """
        UNWIND $method_specs AS spec
        OPTIONAL MATCH (c:CLASS {name: spec.class_name})-[:DEFINES]->(m:METHOD)
        WHERE m.name = spec.method_name OR m.name ENDS WITH '.' + spec.method_name
        RETURN
            spec.class_name + '.' + spec.method_name AS key,
            m.id as node_id,
            m.name as name,
            m.content as content
        """

        with self.driver.session(database=self.database) as session:
            result = session.run(query, method_specs=method_specs)

            verified = {}
            for record in result:
                key = record["key"]
                node_id = record.get("node_id")
                if node_id:
                    verified[key] = {
                        "node_id": node_id,
                        "name": record.get("name", key),
                        "content": record.get("content", ""),
                    }
                else:
                    verified[key] = None  # Not found

            return verified

    def verify_function_exists(
        self, function_names: List[str]
    ) -> Dict[str, Optional[Dict]]:
        """
        Verify functions exist in graph.

        Args:
            function_names: List of function names to verify

        Returns:
            Dict mapping function_name -> node info (or None if not found)
        """

        query = """
        UNWIND $function_names AS funcName
        OPTIONAL MATCH (f:FUNCTION)
        WHERE f.name = funcName OR f.name CONTAINS funcName
        RETURN funcName, f.id as node_id, f.name as name, f.content as content
        LIMIT 1
        """

        with self.driver.session(database=self.database) as session:
            result = session.run(query, function_names=function_names)

            verified = {}
            for record in result:
                func_name = record["funcName"]
                node_id = record.get("node_id")
                if node_id:
                    verified[func_name] = {
                        "node_id": node_id,
                        "name": record.get("name", func_name),
                        "content": record.get("content", ""),
                    }
                else:
                    verified[func_name] = None  # Not found

            return verified

    def retrieve_method_implementations_from_similar_actions(
        self, target_action: str, method_names: List[str], limit: int = 3
    ) -> Dict[str, List[Dict]]:
        """
        Retrieve method implementations from semantically similar ActionDesignators.

        This provides the LLM with concrete examples of how methods like perform(),
        __init__(), ground(), etc. are typically implemented in similar actions.

        Args:
            target_action: The target action we're generating (e.g., "PickUpAction")
            method_names: List of method names to retrieve (e.g., ["perform", "__init__", "ground"])
            limit: Max implementations per method

        Returns:
            Dict mapping method_name -> list of implementation dicts with code and context
        """
        # First get sibling references ranked by semantic similarity
        candidates = self.retrieve_siblings_by_complexity(target_action, limit=10)

        # Sort by semantic similarity (higher = more similar)
        candidates.sort(key=lambda c: -c.semantic_similarity)

        method_examples = {name: [] for name in method_names}

        for method_name in method_names:
            # Query for this method across similar ActionDesignators
            query = """
            MATCH (base:CLASS {name: 'ActionDesignatorDescription'})
            MATCH (ad:CLASS)-[:INHERITS_FROM]->(base)
            WHERE ad.name ENDS WITH 'Action'
              AND ad.name <> $target_action
              AND ad.name <> 'Action'
              AND NOT ad.name CONTAINS '.'
              AND ad.file_path ENDS WITH 'action_designator.py'

            // Find method in either outer class or inner Action class
            OPTIONAL MATCH (ad)-[:DEFINES]->(inner:CLASS)
            WHERE inner.name = ad.name + '.Action'

            OPTIONAL MATCH (inner)-[:DEFINES]->(m_inner:METHOD)
            WHERE m_inner.name ENDS WITH '.' + $method_name

            OPTIONAL MATCH (ad)-[:DEFINES]->(m_outer:METHOD)
            WHERE m_outer.name ENDS WITH '.' + $method_name

            WITH ad, COALESCE(m_inner, m_outer) as method
            WHERE method IS NOT NULL AND method.content IS NOT NULL
              AND size(method.content) > 20  // Skip trivial stubs

            RETURN
                ad.name as action_name,
                method.name as method_full_name,
                method.content as method_code,
                size(method.content) as code_length
            ORDER BY code_length DESC  // Prefer more substantial implementations
            LIMIT $limit
            """

            with self.driver.session(database=self.database) as session:
                result = session.run(
                    query,
                    target_action=target_action,
                    method_name=method_name,
                    limit=limit,
                )

                for record in result:
                    method_code = record["method_code"]

                    # Expand placeholders in the method code
                    expanded_code = self._expand_all_placeholders(
                        method_code, max_depth=2
                    )

                    # Get semantic similarity for this action
                    action_name = record["action_name"]
                    sem_sim = compute_semantic_similarity_to_target(
                        action_name, target_action
                    )

                    method_examples[method_name].append(
                        {
                            "action_name": action_name,
                            "method_full_name": record["method_full_name"],
                            "code": expanded_code,
                            "code_length": len(expanded_code),
                            "semantic_similarity": sem_sim,
                        }
                    )

            # Sort by semantic similarity
            method_examples[method_name].sort(key=lambda x: -x["semantic_similarity"])

        return method_examples

    def retrieve_reference_apis(self, reference_class: str) -> Dict[str, List[Dict]]:
        """
        Extract all APIs used by reference ActionDesignator.

        Extracts placeholders from code content and resolves them to actual nodes.
        Graph stores references as {METHOD:id}, {CLASS:id}, {FUNCTION:id} in content.

        Args:
            reference_class: Class name of reference AD (e.g., "PlaceAction")

        Returns:
            Dict with keys "classes" and "functions", each mapping to list of node info
        """

        # Step 1: Get the inner Action class content (contains placeholders)
        # Enforce inheritance and filepath to avoid ORM classes
        query = """
        MATCH (base:CLASS {name: 'ActionDesignatorDescription'})
        MATCH (ref:CLASS {name: $reference_class})-[:INHERITS_FROM]->(base)
        WHERE ref.file_path ENDS WITH 'action_designator.py'

        OPTIONAL MATCH (ref)-[:DEFINES]->(inner:CLASS)
        WHERE inner.name = ref.name + '.Action'

        WITH COALESCE(inner, ref) as target_class
        WHERE target_class IS NOT NULL

        RETURN target_class.content as code, target_class.name as class_name
        """

        with self.driver.session(database=self.database) as session:
            result = session.run(query, reference_class=reference_class)
            record = result.single()

            # DIAGNOSTIC LOGGING (Issue #1 fix)

            if not record or not record["code"]:
                print(f"[ERROR] No content returned for {reference_class}")
                return {"classes": [], "functions": []}

            code = record["code"]

            # Step 2: Extract placeholder IDs from content
            placeholder_ids = self._extract_placeholders(code)

            if not placeholder_ids:
                print(
                    f"[WARNING] No placeholders found in content for {reference_class}"
                )
                return {"classes": [], "functions": []}

            # Step 3: Resolve placeholders to actual nodes
            apis = self._resolve_placeholder_nodes(placeholder_ids)

            # Get imports from reference class
            imported_classes = self._extract_imports_from_reference(reference_class)
            if imported_classes:
                imported_verified = self.verify_class_exists(imported_classes)
                for cls_name, node_info in imported_verified.items():
                    if node_info and not any(
                        c.get("name") == cls_name for c in apis.get("classes", [])
                    ):
                        apis.setdefault("classes", []).append(node_info)

            # Get common motion designators
            motion_designators = self._retrieve_motion_designators()
            for cls_name, node_info in motion_designators.items():
                if node_info and not any(
                    c.get("name") == cls_name for c in apis.get("classes", [])
                ):
                    apis.setdefault("classes", []).append(node_info)

            # Get common object designators
            object_designators = self._retrieve_object_designators()
            for cls_name, node_info in object_designators.items():
                if node_info and not any(
                    c.get("name") == cls_name for c in apis.get("classes", [])
                ):
                    apis.setdefault("classes", []).append(node_info)

            return apis

    def _extract_placeholders(self, content: str) -> List[str]:
        """
        Extract placeholder IDs from content.

        Example: "{METHOD:PlaceMotion.perform_abc123}" -> ["PlaceMotion.perform_abc123"]

        Args:
            content: Code content potentially containing placeholders

        Returns:
            List of extracted placeholder IDs
        """
        matches = self.placeholder_pattern.findall(content)
        # matches is list of tuples: [(type, id), ...]
        return [node_id for _, node_id in matches]

    def _count_unique_placeholders(self, content: str) -> int:
        """
        Count unique placeholder references in content.

        Used as complexity metric: more placeholders = more method calls = higher complexity.

        Args:
            content: Code content potentially containing placeholders

        Returns:
            Number of unique placeholders found
        """
        placeholder_ids = self._extract_placeholders(content)
        return len(set(placeholder_ids))

    def _resolve_placeholder_nodes(
        self, placeholder_ids: List[str], max_depth: int = 2
    ) -> Dict[str, List[Dict]]:
        """
        Resolve placeholder IDs to actual nodes in graph.

        Recursively resolves nested placeholders up to max_depth levels.

        Args:
            placeholder_ids: List of node IDs to resolve
            max_depth: Maximum recursion depth for nested placeholders

        Returns:
            Dict with "classes", "methods", and "functions" keys mapping to node info lists
        """
        if not placeholder_ids:
            return {"classes": [], "methods": [], "functions": []}

        apis = {"classes": [], "methods": [], "functions": []}
        visited: Set[str] = set()

        def resolve_recursive(ids: List[str], depth: int):
            if depth > max_depth or not ids:
                return

            # Filter out already visited IDs
            new_ids = [id_ for id_ in ids if id_ not in visited]
            if not new_ids:
                return

            visited.update(new_ids)

            # Query nodes by ID
            query = """
            UNWIND $ids AS nodeId
            MATCH (n)
            WHERE n.id = nodeId
            RETURN
                n.id as id,
                n.name as name,
                labels(n) as types,
                n.content as content
            """

            with self.driver.session(database=self.database) as session:
                result = session.run(query, ids=new_ids)
                nested_ids = []

                for record in result:
                    component = {
                        "id": record["id"],
                        "name": record["name"],
                        "types": record["types"],
                        "content": record["content"],
                    }

                    # Categorize by type (Issue #1 fix: separate methods from classes)
                    if "CLASS" in record["types"]:
                        apis["classes"].append(component)
                    elif "METHOD" in record["types"]:
                        apis["methods"].append(component)
                    elif "FUNCTION" in record["types"]:
                        apis["functions"].append(component)

                    # Extract nested placeholders for recursive resolution
                    if record["content"]:
                        nested_ids.extend(self._extract_placeholders(record["content"]))

                # Recurse into nested placeholders
                if nested_ids and depth < max_depth:
                    resolve_recursive(nested_ids, depth + 1)

        resolve_recursive(placeholder_ids, depth=0)
        return apis

    def _extract_imports_from_reference(self, reference_class: str) -> List[str]:
        """
        Extract imported class names from reference ActionDesignator.

        Parses the Python imports to find Motion/Object/Location designator classes.

        Args:
            reference_class: Class name of reference AD

        Returns:
            List of imported class names
        """
        import ast

        query = """
        MATCH (base:CLASS {name: 'ActionDesignatorDescription'})
        MATCH (ref:CLASS {name: $reference_class})-[:INHERITS_FROM]->(base)
        WHERE ref.file_path ENDS WITH 'action_designator.py'

        RETURN ref.content as code
        """

        with self.driver.session(database=self.database) as session:
            result = session.run(query, reference_class=reference_class)
            record = result.single()

            if not record or not record["code"]:
                return []

            code = record["code"]
            imported_classes = []

            try:
                # Extract only import statements (before class definition)
                # This avoids parsing placeholder references in method bodies
                import re

                lines = code.split("\n")
                import_section = []

                for line in lines:
                    stripped = line.strip()
                    # Stop at class definition or first non-import statement
                    if stripped.startswith("class ") or (
                        stripped
                        and not stripped.startswith(("import ", "from ", "#", "@"))
                    ):
                        break
                    if stripped.startswith(("import ", "from ")):
                        import_section.append(line)

                # Parse only the import section
                if import_section:
                    import_code = "\n".join(import_section)
                    tree = ast.parse(import_code)

                    for node in ast.walk(tree):
                        # Handle: from module import ClassName
                        if isinstance(node, ast.ImportFrom):
                            for alias in node.names:
                                imported_classes.append(alias.name)

                        # Handle: import module (less common for designators)
                        elif isinstance(node, ast.Import):
                            for alias in node.names:
                                imported_classes.append(alias.name)

            except SyntaxError as e:
                print(f"[WARNING] Could not parse imports from {reference_class}: {e}")

            return imported_classes

    def _retrieve_motion_designators(self) -> Dict[str, Dict]:
        """
        Get common motion designator classes from graph.

        These are frequently used motion types that should be available
        for generation even if not explicitly in reference placeholders.

        Returns:
            Dict mapping class name to node info
        """
        # Common motion designators in PyCRAM framework
        motion_classes = [
            "ClosingMotion",
            "OpeningMotion",
            "MoveTCPMotion",
            "PickUpMotion",
            "PlaceMotion",
            "LookingMotion",
            "MovingMotion",
            "DetectingMotion",
            "WorldStateDetectingMotion",
            "NavigatingMotion",
            "MovingAndOpeningMotion",
            "MovingAndClosingMotion",
            "MoveArmJointsMotion",
            "WorldStateDetectingMotion",
            "MoveGripperMotion",
            "TalkingMotion",
            "MoveJointsMotion",
        ]

        verified = self.verify_class_exists(motion_classes)
        return verified

    def _retrieve_object_designators(self) -> Dict[str, Dict]:
        """
        Get common object designator classes from graph.

        Returns:
            Dict mapping class name to node info
        """
        object_classes = [
            "ObjectDesignator",
            "ObjectPart",
            "BelieveObject",
            "RealObject",
        ]
        verified = self.verify_class_exists(object_classes)
        return verified

    def _expand_all_placeholders(
        self, content: str, max_depth: int = 2, _depth: int = 0
    ) -> str:
        """
        Recursively replace all placeholders in content with actual code.

        Converts placeholder references like {:METHOD:ClassName.method_id} to the actual
        method implementation code retrieved from the graph.

        Args:
            content: Code content potentially containing placeholders
            max_depth: Maximum recursion depth to prevent infinite loops
            _depth: Internal tracking of current recursion depth

        Returns:
            Content with all placeholders replaced by actual code
        """
        if _depth >= max_depth:
            return content

        # Extract placeholder IDs from current content
        placeholder_ids = self._extract_placeholders(content)
        if not placeholder_ids:
            return content  # No placeholders to expand

        # Resolve all placeholders to actual nodes
        resolved_nodes = self._resolve_placeholder_nodes(placeholder_ids, max_depth=1)

        # Replace each placeholder with actual code
        for node_type in ["methods", "classes", "functions"]:
            for node in resolved_nodes.get(node_type, []):
                node_id = node.get("id", "")
                node_content = node.get("content", "")

                if not node_id or not node_content:
                    continue

                # Construct placeholder patterns for this node
                # Try both with and without type prefix
                type_prefix = node_type.upper()[:-1]  # METHODS -> METHOD
                placeholder_pattern_with_type = f"{{:{type_prefix}:{node_id}}}"
                placeholder_pattern_no_type = f"{{{node_id}}}"

                # Replace placeholder with actual code
                if placeholder_pattern_with_type in content:
                    content = content.replace(
                        placeholder_pattern_with_type, node_content
                    )
                elif placeholder_pattern_no_type in content:
                    content = content.replace(placeholder_pattern_no_type, node_content)

        # Recursively expand any nested placeholders that were just inserted
        if self._extract_placeholders(content):
            return self._expand_all_placeholders(content, max_depth, _depth + 1)

        return content
