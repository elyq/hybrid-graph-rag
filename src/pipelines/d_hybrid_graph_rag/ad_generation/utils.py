import ast
import json
import re
from typing import Any, Dict, List, Optional, Tuple

from src.pipelines.d_hybrid_graph_rag.ad_generation._constants import (
    EXTRACTED_CONCEPTS_PATH,
)
from src.pipelines.d_hybrid_graph_rag.ad_generation.metrics import (
    StructuralCompletenessMetrics,
)
from src.pipelines.d_hybrid_graph_rag.ad_generation.metrics import (
    FrameworkUtilizationMetrics,
)


def validate_py_syntax(code: str) -> Tuple[bool, List[str]]:
    """Validate Python code syntax."""
    try:
        ast.parse(code)
        return True, []
    except SyntaxError as e:
        return False, [f"Line {e.lineno}: {e.msg}"]


class ConceptKeywordMatcher:
    """
    Matches code against LLM-extracted PyCRAM concepts.

    Singleton pattern for lazy loading.
    """

    _instance: Optional["ConceptKeywordMatcher"] = None
    _concepts: Dict[str, Dict[str, Any]] = {}
    _all_concept_names: set = set()

    @classmethod
    def get_instance(cls) -> "ConceptKeywordMatcher":
        if cls._instance is None:
            cls._instance = cls()
            cls._instance._load_concepts()
        return cls._instance

    def _load_concepts(self) -> None:
        """Load extracted concepts from JSON file."""
        if EXTRACTED_CONCEPTS_PATH.exists():
            try:
                with open(EXTRACTED_CONCEPTS_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self._concepts = data.get("concepts", {})
                    self._all_concept_names = set(self._concepts.keys())
                    for concept_data in self._concepts.values():
                        related = concept_data.get("related_concepts", [])
                        self._all_concept_names.update(related)
            except Exception as e:
                print(f"Warning: Failed to load concepts: {e}")

    def extract_concepts_from_code(self, code: str) -> set:
        """Extract concept keywords found in code."""

        found = set()
        code_lower = code.lower()

        for concept_name in self._all_concept_names:
            if concept_name.lower() in code_lower:
                found.add(concept_name)
            # Snake case variant
            snake = re.sub(r"(?<!^)(?=[A-Z])", "_", concept_name).lower()
            if snake in code_lower:
                found.add(concept_name)

        return found

    def compute_concept_overlap(
        self,
        generated_code: str,
        ground_truth_code: str,
    ) -> Dict[str, Any]:
        """
        Compute concept overlap metrics for the two sets of concepts
        retrieved from the generated and ground truth code.
        """

        gen_concepts = self.extract_concepts_from_code(generated_code)
        gt_concepts = self.extract_concepts_from_code(ground_truth_code)

        if not gt_concepts:
            return {
                "precision": 1.0 if not gen_concepts else 0.0,
                "recall": 1.0,
                "f1": 1.0 if not gen_concepts else 0.0,
            }

        overlap = gen_concepts & gt_concepts
        precision = len(overlap) / len(gen_concepts) if gen_concepts else 0.0
        recall = len(overlap) / len(gt_concepts)
        f1 = (
            2 * precision * recall / (precision + recall)
            if (precision + recall) > 0
            else 0.0
        )

        return {
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "overlap": list(overlap),
            "missing": list(gt_concepts - gen_concepts),
            "extra": list(gen_concepts - gt_concepts),
        }


def analyze_framework_utilization(
    code: str,
    ground_truth_code: Optional[str] = None,
) -> FrameworkUtilizationMetrics:
    """Analyze code for PyCRAM framework utilization."""

    metrics = FrameworkUtilizationMetrics()

    # Objective structure detection
    metrics.uses_with_tree_decorator = "@with_tree" in code
    metrics.has_perform_method = "def perform(" in code
    metrics.has_ground_method = "def ground(" in code
    metrics.has_to_sql_method = "def to_sql(" in code
    metrics.has_insert_method = "def insert(" in code
    metrics.inherits_action_designator_description = (
        "ActionDesignatorDescription" in code
    )
    metrics.has_inner_action_class = "class Action(" in code
    metrics.has_dataclass_decorator = (
        "@dataclass" in code or "@dataclasses.dataclass" in code
    )

    # Concept-based analysis
    if ground_truth_code:
        try:
            matcher = ConceptKeywordMatcher.get_instance()
            overlap = matcher.compute_concept_overlap(code, ground_truth_code)
            metrics.concept_precision = overlap["precision"]
            metrics.concept_recall = overlap["recall"]
            metrics.concept_f1 = overlap["f1"]
        except Exception:
            pass

    metrics.compute_scores()
    return metrics


def analyze_structural_completeness(
    code: str,
    action_name: str,
) -> StructuralCompletenessMetrics:
    """Analyze structural completeness."""
    metrics = StructuralCompletenessMetrics()

    # Class detection
    class_pattern = rf"class\s+{action_name}Action\s*\("
    metrics.has_outer_class = bool(re.search(class_pattern, code))
    metrics.has_inner_action_class = "class Action(" in code

    # Method detection
    metrics.has_init_method = "def __init__(" in code
    metrics.has_ground_method = "def ground(" in code
    metrics.has_perform_method = "def perform(" in code
    metrics.has_to_sql_method = "def to_sql(" in code
    metrics.has_insert_method = "def insert(" in code

    # Quality
    metrics.has_type_annotations = "->" in code or ": " in code
    metrics.total_methods = len(re.findall(r"def \w+\(", code))

    metrics.compute_completeness_scores()
    return metrics
