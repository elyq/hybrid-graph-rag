from enum import Enum
from typing import Dict, List

from src._global.constants.pipeline_types import PipelineType

EXTRACTED_CONCEPTS_PATH = (
    PipelineType.HYBRID_GRAPH_RAG.outpath() / "extracted_concepts.json"
)


class GenerationExperiment(Enum):
    """
    GenerationExperiment strategies for ActionDesignator generation.

    These define how different graph contexts contribute to generation quality:
    - S0: Random single exemplar (baseline, current behavior)
    - S1: All other ActionDesignators as exemplars (multi-exemplar context)
    - S2: Designator context with hybrid retrieval (framework components)
    - S3: Graph Reasoning escalation (reference-based with API verification)
    - S4: Iterative Reasoning with explicit thought tracking (Questions → Plans → Cypher → Context)
    """

    S0_ONE_SHOT = "random_sibling"
    S1_N_SHOT = "all_siblings"
    S2_DESIGNATOR_CONTEXT = "designator_context"
    S3_GRAPH_REASONING = "graph_reasoning"
    # S4_ITERATIVE_REASONING = "iterative_reasoning"
    # DEPRECATED: Excluded from thesis - high token cost, not evaluated

    @staticmethod
    def _flag_map() -> Dict[str, "GenerationExperiment"]:
        return {
            "s0": GenerationExperiment.S0_ONE_SHOT,
            "s1": GenerationExperiment.S1_N_SHOT,
            "s2": GenerationExperiment.S2_DESIGNATOR_CONTEXT,
            "s3": GenerationExperiment.S3_GRAPH_REASONING,
            # "s4": DEPRECATED (iterative_reasoning)
        }

    @staticmethod
    def get_flags() -> list[str]:
        return [
            key
            for key, val in GenerationExperiment._flag_map().items()
            if val == GenerationExperiment
        ]

    @staticmethod
    def from_flag(flag: str) -> list["GenerationExperiment"]:
        """
        Convert a flag string to a _list_ of GenerationExperiment enums.

        If the flag matches a known experiment, return that single experiment in a list.
        Otherwise, return all experiments.
        """

        flag_map = GenerationExperiment._flag_map()
        if flag in flag_map:
            return [flag_map[flag]]
        return list(GenerationExperiment)


# ==============================================================================
# Generation Component Enum


class GenerationComponent(Enum):
    """Components of an ActionDesignator to generate.
    Check for presence of each in generated code for ablation analysis.
    """

    FULL_CLASS = "full_class"  # Complete ActionDesignator (outer + inner classes)
    SKELETON = "skeleton"
    ACTION_ATTRIBUTES = "action_attributes"  # Inner Action class dataclass fields
    INIT = "__init__"  # Outer class __init__
    GROUND = "ground"  # Outer class ground()
    ITER = "__iter__"  # Outer class __iter__
    PERFORM = "perform"  # Inner Action class perform()
    TO_SQL = "to_sql"
    INSERT = "insert"

    @classmethod
    def all_methods(cls) -> List["GenerationComponent"]:
        """Return all method components (excluding skeleton, attributes, full_class)."""
        return [
            c
            for c in cls
            if c not in (cls.SKELETON, cls.ACTION_ATTRIBUTES, cls.FULL_CLASS)
        ]

    @classmethod
    def inner_class_components(cls) -> List["GenerationComponent"]:
        """Components belonging to inner Action class."""
        return [cls.ACTION_ATTRIBUTES, cls.PERFORM, cls.TO_SQL, cls.INSERT]

    @classmethod
    def outer_class_components(cls) -> List["GenerationComponent"]:
        """Components belonging to outer ActionDesignator class."""
        return [cls.INIT, cls.GROUND, cls.ITER]


# ==============================================================================


class MethodPlacement(Enum):
    """Indicates where a method belongs in the AD class hierarchy, use for validation"""

    OUTER = "outer"  # Belongs to outer XxxAction class
    INNER = "inner"  # Belongs to inner Action class


METHOD_PLACEMENT: Dict[str, MethodPlacement] = {
    "__init__": MethodPlacement.OUTER,
    "ground": MethodPlacement.OUTER,
    "__iter__": MethodPlacement.OUTER,
    "perform": MethodPlacement.INNER,
    "to_sql": MethodPlacement.INNER,
    "insert": MethodPlacement.INNER,
}
