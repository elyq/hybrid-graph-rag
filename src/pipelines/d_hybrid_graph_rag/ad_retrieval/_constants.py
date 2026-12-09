from typing import Any, Dict, List

from enum import Enum

from src._global.constants.models import ADGenerationModel
from src._global.constants.paths import Paths
from src._global.constants.pipeline_types import PipelineType

# ==============================================================================

RETRIEVAL_STRATEGIES_OUT = "retrieval_strategy_comparison.json"
RETRIEVAL_RESULT_VIZ = "retrieval_result_visualization.csv"
FIND_AD_PL_STEP_DIR = "retrieval_analysis"
BLUEPRINT_RESULTS_JSON = "blueprint_results.json"

AD_INPUT_DIR = Paths.INPUT_QUERY.into() / "action_designators"
OUTPUT_DIR = PipelineType.HYBRID_GRAPH_RAG.outpath() / "generation"
OUTPUT_DIR = PipelineType.HYBRID_GRAPH_RAG.outpath() / "blueprints"

TOP_K = 10

# Require minimum of k out of all given keywords to match
MIN_REQUIRED_KEYWORD_MATCHES = 2
# Timeout for expensive graph queries (e.g., SHORTEST path on large graphs)
QUERY_TIMEOUT_SECONDS = 40.0
# Scoring thresholds (tunable)
MIN_CANDIDATE_SCORE = 0.6
# Increased: Bonus per matching keyword (was 0.2)
KEYWORD_BONUS = 0.3
# Shortest path search limits
MAX_SHORTEST_K = 20  # Maximum k for shortest path search


DEFAULT_LLM_MODEL = ADGenerationModel.LLAMA_3
DEFAULT_TEMPERATURE = 0.0  # Deterministic generation - matches BaseConfig
DEFAULT_MAX_TOKENS = 16384  # Matches BaseConfig for consistency

AD_KEYWORDS = ["Action", "ActionDesignator", "ActionDesignatorDescription"]


# 'System' prompt concepts for ActionDesignator retrieval
SYSTEM_QUERIES = [
    "How do we describe an executable Action in the PyCRAM framework?",
    "An ActionDesignator for robot action execution",
    "Class for an Action plan designator to perform tasks",
]

# ==============================================================================
# Retrieval Experiment Types


class RetrievalExpType(Enum):
    """Retrieval strategies to compare in the experiment."""

    SEMANTIC_ONLY = "semantic_only"
    KEYWORD_ASSISTED = "keyword_assisted"
    KEYWORD_EXCLUDE_ORM = "keyword_exclude_orm"
    STRUCTURE_MODULE = "structure_module"
    STRUCTURE_INHERITANCE = "structure_inheritance"
    FULL_GRAPH = "full_graph"
    DETERMINISTIC = "deterministic"
    RERANK_ALL_DESCRIPTIONS = "rerank_all_descriptions"
    EXEMPLAR_SIMILARITY = "exemplar_similarity"
    CONCEPT_PATH_RERANK = "concept_path_rerank"

    def description(self) -> str:
        """Human-readable description of what this strategy tests."""
        return STRATEGY_DESCRIPTIONS.get(self, "Unknown strategy")


# =============================================================================
# Descriptions per strategy

STRATEGY_DESCRIPTIONS = {
    RetrievalExpType.SEMANTIC_ONLY: (
        "Baseline: Pure semantic similarity on descriptions/embeddings, "
        "no graph structure or keyword constraints"
    ),
    RetrievalExpType.KEYWORD_ASSISTED: (
        "Semantic search + keyword matching (Action, target name), "
        "filters by name patterns"
    ),
    RetrievalExpType.KEYWORD_EXCLUDE_ORM: (
        "Keyword search + SQLAlchemy exclusion, "
        "filters out ORM classes by content patterns"
    ),
    RetrievalExpType.STRUCTURE_MODULE: (
        "Semantic search + MODULE-DEFINES relationship requirement, "
        "ensures we get outer class defined directly by module"
    ),
    RetrievalExpType.STRUCTURE_INHERITANCE: (
        "Semantic search + INHERITS_FROM ActionDesignatorDescription, "
        "uses inheritance hierarchy to identify correct class"
    ),
    RetrievalExpType.FULL_GRAPH: (
        "All constraints: semantic + keywords + MODULE-DEFINES + INHERITS_FROM, "
        "maximum precision at potential cost of recall"
    ),
    RetrievalExpType.DETERMINISTIC: (
        "Ground truth: Direct graph query with exact INHERITS_FROM pattern, "
        "demonstrates structural understanding can guarantee correct retrieval"
    ),
    RetrievalExpType.RERANK_ALL_DESCRIPTIONS: (
        "Retrieve ALL ActionDesignators, rerank by semantic similarity of "
        "descriptions to input query - tests if correct class ranks highest"
    ),
    RetrievalExpType.EXEMPLAR_SIMILARITY: (
        "Use random OTHER ActionDesignator as exemplar, find target by name "
        "constraint (WHERE n.name CONTAINS 'TargetName') + code structure similarity"
    ),
    RetrievalExpType.CONCEPT_PATH_RERANK: (
        "Shortest path between ActionDesignator concept and target action concept, "
        "filter for CLASS nodes along paths, rerank by code similarity to random exemplar. "
        "Leverages conceptual intersection + structural specificity from similar code."
    ),
}

# =============================================================================
# Keywords per strategy (strategies that use keywords)

STRATEGY_KEYWORDS: Dict[RetrievalExpType, List[str]] = {
    RetrievalExpType.KEYWORD_ASSISTED: ["Action", "ActionDesignator"],  # + target
    RetrievalExpType.KEYWORD_EXCLUDE_ORM: ["Action"],  # + target
    RetrievalExpType.FULL_GRAPH: ["Action"],  # + target
    RetrievalExpType.RERANK_ALL_DESCRIPTIONS: [
        "Action",
        "ActionDesignator",
    ],  # for validation
    RetrievalExpType.EXEMPLAR_SIMILARITY: ["Action"],  # + target name for constraint
    RetrievalExpType.CONCEPT_PATH_RERANK: ["Action"],  # + target name for constraint
}

# =============================================================================
# Table-Driven Strategy Configuration

STRATEGY_TABLE: Dict[RetrievalExpType, Dict[str, Any]] = {
    RetrievalExpType.SEMANTIC_ONLY: {
        "use_keywords": False,
        "exclude_other_actions": False,
        "exclude_orm_classes": False,
        "exclude_inner_classes": False,
        "semantic_weight": 1.0,
        "keyword_weight": 0.0,
        "structure_weight": 0.0,
    },
    RetrievalExpType.KEYWORD_ASSISTED: {
        "semantic_top_k": 50,
        "use_keywords": True,
        # target_keywords set dynamically
        "exclude_orm_classes": False,
        "exclude_inner_classes": False,
        "semantic_weight": 0.6,
        "keyword_weight": 0.4,
        "structure_weight": 0.0,
    },
    RetrievalExpType.KEYWORD_EXCLUDE_ORM: {
        "semantic_top_k": 50,
        "use_keywords": True,
        # target_keywords set dynamically
        "exclude_inner_classes": False,
        "semantic_weight": 0.5,
        "keyword_weight": 0.3,
        "structure_weight": 0.2,
    },
    RetrievalExpType.STRUCTURE_MODULE: {
        "require_module_defines": True,
        "semantic_weight": 0.5,
        "keyword_weight": 0.0,
        "structure_weight": 0.5,
    },
    RetrievalExpType.STRUCTURE_INHERITANCE: {
        "require_inheritance": True,
        "semantic_weight": 0.5,
        "keyword_weight": 0.0,
        "structure_weight": 0.5,
    },
    RetrievalExpType.FULL_GRAPH: {
        "use_keywords": True,
        # target_keywords set dynamically
        "require_module_defines": True,
        "require_inheritance": True,
        "semantic_weight": 0.4,
        "keyword_weight": 0.2,
        "structure_weight": 0.4,
    },
    RetrievalExpType.DETERMINISTIC: {
        "use_semantic_search": False,
        "require_inheritance": True,
        "semantic_weight": 0.0,
        "keyword_weight": 0.0,
        "structure_weight": 1.0,
    },
    RetrievalExpType.RERANK_ALL_DESCRIPTIONS: {
        "use_keywords": True,
        # target_keywords set dynamically
        "semantic_weight": 0.7,
        "keyword_weight": 0.3,
        "structure_weight": 0.0,
    },
    RetrievalExpType.EXEMPLAR_SIMILARITY: {
        "use_keywords": True,
        # target_keywords set dynamically
        "semantic_weight": 0.6,
        "keyword_weight": 0.4,
        "structure_weight": 0.0,
    },
    RetrievalExpType.CONCEPT_PATH_RERANK: {
        "use_keywords": True,
        # target_keywords set dynamically
        "semantic_weight": 0.6,
        "keyword_weight": 0.4,
        "structure_weight": 0.0,
    },
}
