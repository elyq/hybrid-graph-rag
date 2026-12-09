"""ActionDesignator blueprint with code reconstruction logic."""

__author__ = ["Janne Elias Gorsolke"]

import re
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.pipelines.d_hybrid_graph_rag.ad_retrieval._constants import OUTPUT_DIR
from src.metrics.code_similarity import CodeSimilarityMetrics, compute_code_similarity

from .candidate import CandidateResult
from .metrics import BlueprintQualityMetrics
from .node import ActionDesignatorNode
from .provenance import RetrievalPath


@dataclass
class ActionDesignatorBlueprint:
    """
    Complete blueprint for ActionDesignator generation.

    Contains structural skeleton, retrieved snippets, and provenance.
    """

    # Identification
    target_action: str
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    # Anchor concepts used for retrieval
    system_concept: Optional[ActionDesignatorNode] = None
    user_concept: Optional[ActionDesignatorNode] = None

    # Structure: root class and its nested components
    root_class: Optional[ActionDesignatorNode] = None
    inner_action_class: Optional[ActionDesignatorNode] = None
    methods: List[ActionDesignatorNode] = field(default_factory=list)

    # All nodes indexed by ID for quick lookup
    all_nodes: Dict[str, ActionDesignatorNode] = field(default_factory=dict)

    # Graph store reference for on-demand node fetching (like c_reconstruction.py)
    graph_store: Optional[Any] = field(default=None, repr=False)

    # Candidate validation results
    candidates_evaluated: List[CandidateResult] = field(default_factory=list)

    # Provenance tracking
    retrieval_paths: List[RetrievalPath] = field(default_factory=list)
    shortest_path_k: int = 1  # The k that found the candidate

    # Metrics
    total_nodes_retrieved: int = 0
    phases_executed: List[str] = field(default_factory=list)
    execution_time_ms: float = 0.0
    candidate_found: bool = False
    candidate_score: float = 0.0

    # Correctness: Did we retrieve the RIGHT class?
    # True only if retrieved root_class.name matches target_action pattern
    candidate_correct: bool = False

    # Detailed correctness breakdown (for analysis)
    name_matches: bool = False  # Name matches target pattern
    is_valid_structure: bool = False  # Has correct structural properties
    correctness_reason: str = ""  # Why it was marked correct/incorrect

    # Configuration metadata (for experiment traceability)
    strategy_config: Optional[Any] = None  # ADRetrievalConfig
    user_query: str = ""
    system_query: str = ""
    exclusions_applied: List[str] = field(default_factory=list)

    # Similarity validation (computed if ground truth provided)
    similarity_metrics: Optional[CodeSimilarityMetrics] = None
    ground_truth_code: Optional[str] = None

    # Structural quality metrics (computed against deterministic baseline)
    quality_metrics: Optional[BlueprintQualityMetrics] = None

    def is_correct_candidate(self, strict: bool = True) -> bool:
        """
        Check if the retrieved candidate is the CORRECT ActionDesignator class.

        A candidate is correct if:
        1. Name matches the target action pattern (e.g., "CloseAction" for "Close")
        2. (strict mode) It has valid structural properties:
           - Inherits from ActionDesignatorDescription (not ORM's Action)
           - Not an inner/nested class
           - Not an ORM class (no SQLAlchemy patterns)

        Args:
            strict: If True, requires structural validation. If False, only name matching.

        Returns:
            True if candidate is correct for the target action
        """
        if not self.root_class or not self.target_action:
            self.correctness_reason = "No root class or target action"
            return False

        # Step 1: Check name matching
        self.name_matches = self._check_name_matches()

        if not self.name_matches:
            self.correctness_reason = (
                f"Name mismatch: '{self.root_class.name}' vs '{self.target_action}'"
            )
            return False

        # Step 2: Check structural validity (if strict mode)
        if strict:
            self.is_valid_structure = self._check_structural_validity()

            if not self.is_valid_structure:
                return False
        else:
            self.is_valid_structure = True  # Not checked in non-strict mode
            self.correctness_reason = "Name matches (non-strict mode)"

        self.correctness_reason = "Correct: name and structure valid"
        return True

    def _check_name_matches(self) -> bool:
        """Check if the retrieved class name matches the target action."""
        retrieved_name = self.root_class.name.lower()
        target_name = self.target_action.lower()

        # Handle both "PickUpAction" and "PickUp" formats
        target_base = target_name.replace("action", "")
        retrieved_base = retrieved_name.replace("action", "")

        # Exact match
        if retrieved_name == target_name:
            return True
        # Base name match (PickUp matches PickUpAction)
        if retrieved_base == target_base and target_base:
            return True
        # Handle qualified names like "PickUpAction.Action"
        if "." in retrieved_name:
            # This is an inner class - name matches but it's wrong structurally
            outer_name = retrieved_name.split(".")[0]
            if (
                outer_name == target_name
                or outer_name.replace("action", "") == target_base
            ):
                return True  # Name matches, but will fail structural check

        return False

    def _check_structural_validity(self) -> bool:
        """
        Check if the candidate has valid structural properties.

        Returns False (with reason) if:
        - It's an ORM class (contains SQLAlchemy patterns)
        - It's an inner/nested class (defined by another class)
        - It doesn't inherit from ActionDesignatorDescription
        """
        root = self.root_class

        # Check 1: Reject ORM classes
        if root.is_orm_class:
            self.correctness_reason = (
                f"ORM class detected: '{root.name}' contains SQLAlchemy patterns"
            )
            return False

        # Check 2: Reject inner/nested classes
        if root.is_inner_class:
            self.correctness_reason = (
                f"Inner class detected: '{root.name}' is nested within another class"
            )
            return False

        # Check 3: Check for nested class name pattern (e.g., "CloseAction.Action")
        if "." in root.name:
            self.correctness_reason = f"Nested class name pattern: '{root.name}'"
            return False

        # Check 4: Verify inheritance (if we have this info)
        if root.has_valid_inheritance is False and root.parent_class_name:
            # We have parent info but it's not ActionDesignatorDescription
            if "ActionDesignatorDescription" not in (root.parent_class_name or ""):
                self.correctness_reason = (
                    f"Wrong inheritance: '{root.name}' inherits from '{root.parent_class_name}', "
                    "not ActionDesignatorDescription"
                )
                return False

        # All checks passed
        return True

    def add_node(self, node: ActionDesignatorNode) -> None:
        """Add a node to the blueprint, updating indexes."""
        self.all_nodes[node.node_id] = node
        if node.provenance:
            self.retrieval_paths.append(node.provenance)

    def get_skeleton_code(self) -> str:
        """Generate skeleton code from blueprint structure."""
        lines = []

        if self.root_class:
            lines.append(f"# Root: {self.root_class.name}")
            if self.root_class.content:
                lines.append(self.root_class.content)

        if self.inner_action_class:
            lines.append(f"\n# Inner Action class: {self.inner_action_class.name}")
            if self.inner_action_class.content:
                lines.append(self.inner_action_class.content)

        for method in self.methods:
            lines.append(f"\n# Method: {method.name}")
            if method.content:
                lines.append(method.content)

        return "\n".join(lines)

    def get_expanded_code(self) -> str:
        """Get fully expanded code with all placeholders resolved."""
        if not self.root_class or not self.root_class.content:
            return ""

        content = self.root_class.content

        result = self._resolve_placeholders(content)
        return result

    def _resolve_placeholders(self, content: str, base_indent: int = 0) -> str:
        """
        Resolve all placeholders in content using all_nodes OR fetching from graph on-demand.

        Uses line-by-line processing to preserve indentation structure,
        similar to c_reconstruction.py approach.
        """
        if "{:" not in content:
            return content

        lines = content.split("\n")
        result_lines = []

        for line in lines:
            placeholders = re.findall(r"\{:[A-Z]+:[^}]+\}", line)

            if not placeholders:
                result_lines.append(line)
                continue

            # Get the indentation of the line containing the placeholder
            placeholder_indent = len(line) - len(line.lstrip())
            target_indent = base_indent + placeholder_indent

            # Process each placeholder in the line
            for placeholder in placeholders:
                match = re.search(r"\{:[A-Z]+:(.+?)_([a-f0-9]+)\}", placeholder)
                if match:
                    node_id = match.group(2)
                    full_id = f"{match.group(1)}_{node_id}"

                    # Try to find in all_nodes first (pre-fetched)
                    node = self.all_nodes.get(node_id) or self.all_nodes.get(full_id)

                    # If not found and we have graph_store, fetch on-demand (like c_reconstruction.py)
                    if not node and self.graph_store:
                        node_data = self._fetch_node_from_graph(
                            node_id
                        ) or self._fetch_node_from_graph(full_id)
                        if node_data:
                            # Create a simple node wrapper for the content
                            class SimpleNode:
                                def __init__(self, content):
                                    self.content = content

                            node = SimpleNode(node_data.get("content", ""))

                    if node and node.content:
                        # Recursively resolve nested placeholders
                        resolved = self._resolve_placeholders(
                            node.content, target_indent
                        )
                        # Adjust indentation of resolved content
                        adjusted_resolved = self._adjust_indentation(
                            resolved, target_indent
                        )

                        # If the line only contains the placeholder, replace entire line
                        if line.strip() == placeholder:
                            resolved_lines = adjusted_resolved.split("\n")
                            result_lines.extend(resolved_lines)
                            break  # Don't append original line
                        else:
                            # Inline replacement
                            line = line.replace(placeholder, adjusted_resolved)
                    else:
                        line = line.replace(placeholder, f"# UNRESOLVED: {placeholder}")
            else:
                # If we didn't break, append the modified line
                result_lines.append(line)

        return "\n".join(result_lines)

    def _fetch_node_from_graph(self, node_id: str) -> Optional[Dict[str, Any]]:
        """Fetch a node by ID from the graph store on-demand (like c_reconstruction.py)."""
        if not self.graph_store:
            return None

        query = """
        MATCH (n {id: $node_id})
        RETURN n.id AS id, n.name AS name, n.type AS type,
               n.content AS content, n.description AS description
        """
        try:
            results = self.graph_store.query(query, {"node_id": node_id})
            return results[0] if results else None
        except Exception as e:
            print(f"    Warning: Failed to fetch node {node_id}: {e}")
            return None

    @staticmethod
    def _adjust_indentation(code: str, target_indent: int) -> str:
        """
        Adjust the indentation of a code block to match target indentation.

        This preserves relative indentation within the block.

        Args:
            code: Code block to adjust
            target_indent: Number of spaces for base indentation

        Returns:
            Code with adjusted indentation
        """
        if not code or not code.strip():
            return code

        lines = code.split("\n")

        # Find the minimum indentation in the code (ignoring empty lines)
        non_empty_lines = [line for line in lines if line.strip()]
        if not non_empty_lines:
            return code

        min_indent = min(len(line) - len(line.lstrip()) for line in non_empty_lines)

        # Adjust each line
        adjusted_lines = []
        for line in lines:
            if line.strip():  # Non-empty line
                # Remove old base indentation and add new
                current_indent = len(line) - len(line.lstrip())
                relative_indent = current_indent - min_indent
                new_line = " " * (target_indent + relative_indent) + line.lstrip()
                adjusted_lines.append(new_line)
            else:
                # Keep empty lines as-is
                adjusted_lines.append(line)

        return "\n".join(adjusted_lines)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "target_action": self.target_action,
            "created_at": self.created_at,
            "system_concept": (
                self.system_concept.to_dict() if self.system_concept else None
            ),
            "user_concept": self.user_concept.to_dict() if self.user_concept else None,
            "root_class": self.root_class.to_dict() if self.root_class else None,
            "inner_action_class": (
                self.inner_action_class.to_dict() if self.inner_action_class else None
            ),
            "methods": [m.to_dict() for m in self.methods],
            "candidates_evaluated": [c.to_dict() for c in self.candidates_evaluated],
            "shortest_path_k": self.shortest_path_k,
            "candidate_found": self.candidate_found,
            "candidate_correct": self.candidate_correct,
            "name_matches": self.name_matches,
            "is_valid_structure": self.is_valid_structure,
            "correctness_reason": self.correctness_reason,
            "candidate_score": self.candidate_score,
            "total_nodes_retrieved": len(self.all_nodes),
            "phases_executed": self.phases_executed,
            "execution_time_ms": self.execution_time_ms,
            "retrieval_paths": [p.to_dict() for p in self.retrieval_paths],
            "similarity_metrics": (
                self.similarity_metrics.to_dict() if self.similarity_metrics else None
            ),
            "quality_metrics": (
                self.quality_metrics.to_dict() if self.quality_metrics else None
            ),
            "ground_truth_code_preview": (
                self.ground_truth_code[:200] if self.ground_truth_code else None
            ),
        }

    def compute_similarity(
        self,
        ground_truth_code: str,
        embedding_fn: Optional[callable] = None,
    ) -> CodeSimilarityMetrics:
        """
        Compute similarity metrics between retrieved blueprint code and ground truth.

        Args:
            ground_truth_code: Original ActionDesignator source code
            embedding_fn: Optional function to compute code embeddings

        Returns:
            CodeSimilarityMetrics with AST, char, line, and embedding similarities
        """
        self.ground_truth_code = ground_truth_code

        # Get expanded code from blueprint
        reconstructed_code = self.get_expanded_code()

        # Compute similarity metrics (AST, char, line-level)
        self.similarity_metrics = compute_code_similarity(
            original=ground_truth_code,
            reconstructed=reconstructed_code,
            compute_embedding=embedding_fn is not None,
            embedding_fn=embedding_fn,
        )

        return self.similarity_metrics

    def compute_quality_metrics(self) -> BlueprintQualityMetrics:
        """
        Compute structural quality metrics against the deterministic baseline.

        Evaluates whether the retrieved blueprint has the expected components
        defined in query_templates.py (ActionDesignator skeleton).

        Returns:
            BlueprintQualityMetrics with component presence and completeness scores
        """
        metrics = BlueprintQualityMetrics()

        # Check root class
        if self.root_class:
            metrics.has_root_class = True
            # Verify name follows pattern {ActionName}Action
            if self.target_action and self.root_class.name:
                expected_name = f"{self.target_action}Action"
                # Handle case where target_action already contains "Action"
                if self.target_action.endswith("Action"):
                    expected_name = self.target_action
                metrics.root_class_name_correct = (
                    self.root_class.name == expected_name
                    or self.root_class.name.endswith("Action")
                )

        # Check inner Action class
        if self.inner_action_class:
            metrics.has_inner_action_class = True
            metrics.inner_class_name_correct = self.inner_action_class.name == "Action"

        # Check methods by name - handle qualified names like "ClassName.method"
        method_names = {m.name.lower() for m in self.methods}

        # Check for method presence (can be qualified like "SomeClass.__init__")
        metrics.has_init_method = any("__init__" in name for name in method_names)
        metrics.has_ground_method = any(
            name.endswith(".ground") or name == "ground" for name in method_names
        )
        metrics.has_perform_method = any(
            name.endswith(".perform") or name == "perform" for name in method_names
        )
        metrics.has_to_sql_method = any(
            name.endswith(".to_sql") or name == "to_sql" for name in method_names
        )
        metrics.has_insert_method = any(
            name.endswith(".insert") or name == "insert" for name in method_names
        )

        # Count required components
        required_checks = [
            metrics.has_root_class,
            metrics.has_inner_action_class,
            metrics.has_init_method,
            metrics.has_ground_method,
            metrics.has_perform_method,
        ]
        metrics.required_components_found = sum(required_checks)

        # Count optional components
        optional_checks = [
            metrics.has_to_sql_method,
            metrics.has_insert_method,
        ]
        metrics.optional_components_found = sum(optional_checks)

        # Compute scores
        if metrics.required_components_total > 0:
            metrics.completeness_score = (
                metrics.required_components_found / metrics.required_components_total
            )

        total_components = (
            metrics.required_components_total + metrics.optional_components_total
        )
        if total_components > 0:
            metrics.full_score = (
                metrics.required_components_found + metrics.optional_components_found
            ) / total_components

        self.quality_metrics = metrics
        return metrics

    def save(self, output_dir: Optional[Path] = None) -> Path:
        """Save blueprint to JSON."""
        import json

        save_dir = output_dir or OUTPUT_DIR
        save_dir.mkdir(parents=True, exist_ok=True)

        filename = f"blueprint_{self.target_action}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        filepath = save_dir / filename

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)

        print(f"Saved blueprint to {filepath}")
        return filepath
