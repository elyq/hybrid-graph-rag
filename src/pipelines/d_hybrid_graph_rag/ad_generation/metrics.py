from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple

from src.pipelines.d_hybrid_graph_rag.base_classes.query_result import QueryMatch


@dataclass
class FrameworkUtilizationMetrics:
    """
    Metrics for PyCRAM framework utilization.

    Uses concept-based comparison when ground truth is available,
    with basic pattern detection as baseline.
    """

    # Method presence (objective, measurable)
    has_perform_method: bool = False
    has_ground_method: bool = False
    has_to_sql_method: bool = False
    has_insert_method: bool = False

    # Class structure (objective)
    inherits_action_designator_description: bool = False
    has_inner_action_class: bool = False
    has_dataclass_decorator: bool = False
    uses_with_tree_decorator: bool = False

    # Import counts
    pycram_imports_count: int = 0
    standard_lib_imports_count: int = 0

    # Concept-based metrics (primary evaluation)
    concept_precision: float = 0.0
    concept_recall: float = 0.0
    concept_f1: float = 0.0

    # Computed scores
    structure_score: float = 0.0  # Based on objective structure checks
    framework_score: float = 0.0  # Combined score

    def compute_scores(self) -> float:
        """Compute framework utilization scores."""
        # Objective structural checks
        structure_checks = [
            self.has_perform_method,
            self.has_ground_method,
            self.inherits_action_designator_description,
            self.has_inner_action_class,
            self.has_dataclass_decorator,
            self.uses_with_tree_decorator,
        ]
        self.structure_score = sum(structure_checks) / len(structure_checks)

        # Combined: prefer concept F1 if available, else use structure
        if self.concept_f1 > 0:
            self.framework_score = 0.4 * self.structure_score + 0.6 * self.concept_f1
        else:
            self.framework_score = self.structure_score

        return self.framework_score

    def to_dict(self) -> Dict[str, Any]:
        return {
            "has_perform_method": self.has_perform_method,
            "has_ground_method": self.has_ground_method,
            "has_to_sql_method": self.has_to_sql_method,
            "has_insert_method": self.has_insert_method,
            "inherits_action_designator_description": self.inherits_action_designator_description,
            "has_inner_action_class": self.has_inner_action_class,
            "has_dataclass_decorator": self.has_dataclass_decorator,
            "uses_with_tree_decorator": self.uses_with_tree_decorator,
            "pycram_imports_count": self.pycram_imports_count,
            "standard_lib_imports_count": self.standard_lib_imports_count,
            "concept_precision": self.concept_precision,
            "concept_recall": self.concept_recall,
            "concept_f1": self.concept_f1,
            "structure_score": self.structure_score,
            "framework_score": self.framework_score,
        }


@dataclass
class StructuralCompletenessMetrics:
    """Metrics for structural completeness of generated ActionDesignator."""

    # Required components
    has_outer_class: bool = False
    has_inner_action_class: bool = False
    has_init_method: bool = False
    has_ground_method: bool = False
    has_perform_method: bool = False

    # Optional components
    has_to_sql_method: bool = False
    has_insert_method: bool = False
    has_type_annotations: bool = False

    # Counts
    total_methods: int = 0

    # Computed scores
    required_completeness: float = 0.0
    overall_completeness: float = 0.0

    def compute_completeness_scores(self) -> Tuple[float, float]:
        """Compute completeness scores."""
        required = [
            self.has_outer_class,
            self.has_inner_action_class,
            self.has_init_method,
            self.has_ground_method,
            self.has_perform_method,
        ]
        self.required_completeness = sum(required) / len(required)

        all_checks = required + [
            self.has_to_sql_method,
            self.has_insert_method,
            self.has_type_annotations,
        ]
        self.overall_completeness = sum(all_checks) / len(all_checks)

        return self.required_completeness, self.overall_completeness

    def to_dict(self) -> Dict[str, Any]:
        return {
            "has_outer_class": self.has_outer_class,
            "has_inner_action_class": self.has_inner_action_class,
            "has_init_method": self.has_init_method,
            "has_ground_method": self.has_ground_method,
            "has_perform_method": self.has_perform_method,
            "has_to_sql_method": self.has_to_sql_method,
            "has_insert_method": self.has_insert_method,
            "has_type_annotations": self.has_type_annotations,
            "total_methods": self.total_methods,
            "required_completeness": self.required_completeness,
            "overall_completeness": self.overall_completeness,
        }


@dataclass
class ComponentRetrievalMetrics:
    """Metrics for retrieval quality per component."""

    node_types_retrieved: Dict[str, int] = field(default_factory=dict)
    modalities_retrieved: Dict[str, int] = field(default_factory=dict)

    # Traversal stats
    avg_traversal_depth: float = 0.0
    max_traversal_depth: int = 0
    relationship_types_used: List[str] = field(default_factory=list)

    # Score distribution
    avg_similarity_score: float = 0.0
    min_similarity_score: float = 0.0
    max_similarity_score: float = 0.0

    # Coverage counts
    concepts_retrieved: int = 0
    documentation_retrieved: int = 0
    examples_retrieved: int = 0
    code_snippets_retrieved: int = 0

    def compute_from_matches(
        self,
        concepts: List[QueryMatch],
        documentation: List[QueryMatch],
        examples: List[QueryMatch],
        code_snippets: List[QueryMatch],
    ) -> None:
        """Compute metrics from retrieved matches."""
        all_matches = concepts + documentation + examples + code_snippets

        if not all_matches:
            return

        # Node type participation
        for match in all_matches:
            node_type = match.node_type or "UNKNOWN"
            self.node_types_retrieved[node_type] = (
                self.node_types_retrieved.get(node_type, 0) + 1
            )
            modality = match.modality or "UNKNOWN"
            self.modalities_retrieved[modality] = (
                self.modalities_retrieved.get(modality, 0) + 1
            )

        # Similarity scores
        scores = [m.score for m in all_matches if m.score > 0]
        if scores:
            self.avg_similarity_score = sum(scores) / len(scores)
            self.min_similarity_score = min(scores)
            self.max_similarity_score = max(scores)

        # Coverage
        self.concepts_retrieved = len(concepts)
        self.documentation_retrieved = len(documentation)
        self.examples_retrieved = len(examples)
        self.code_snippets_retrieved = len(code_snippets)

        # Traversal depth from retrieval_metadata
        depths = []
        rel_types = set()
        for match in all_matches:
            if match.retrieval_metadata:
                depth = match.retrieval_metadata.get("traversal_depth", 0)
                if depth > 0:
                    depths.append(depth)
                rel_types.update(match.retrieval_metadata.get("relationship_types", []))

        if depths:
            self.avg_traversal_depth = sum(depths) / len(depths)
            self.max_traversal_depth = max(depths)
        self.relationship_types_used = list(rel_types)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "node_types_retrieved": self.node_types_retrieved,
            "modalities_retrieved": self.modalities_retrieved,
            "avg_traversal_depth": self.avg_traversal_depth,
            "max_traversal_depth": self.max_traversal_depth,
            "relationship_types_used": self.relationship_types_used,
            "avg_similarity_score": self.avg_similarity_score,
            "min_similarity_score": self.min_similarity_score,
            "max_similarity_score": self.max_similarity_score,
            "concepts_retrieved": self.concepts_retrieved,
            "documentation_retrieved": self.documentation_retrieved,
            "examples_retrieved": self.examples_retrieved,
            "code_snippets_retrieved": self.code_snippets_retrieved,
        }
