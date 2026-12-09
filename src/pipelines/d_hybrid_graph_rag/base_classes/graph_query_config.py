"""
Query Configuration
"""

from dataclasses import dataclass
from typing import List, Optional, Dict, Callable, Any

from src.pipelines.d_hybrid_graph_rag.constants.nodes_rel_types import (
    NodeType,
    RelationType,
)
from src.pipelines.d_hybrid_graph_rag.constants.query_strategy import QueryStrategy
from src.pipelines.d_hybrid_graph_rag.constants.index_weights import ModalityWeights
from src._global.constants.models import ADGenerationModel


@dataclass
class GraphQueryConfig:
    """
    Unified configuration for all query operations.

    This replaces the previous scattered parameters across multiple query methods.
    All filtering, weighting, and strategy options are consolidated here.
    """

    strategy: QueryStrategy = QueryStrategy.HYBRID_HETEROGENEOUS

    node_types: Optional[List[NodeType]] = None
    """Filter by node types (e.g., [NodeType.CLASS, NodeType.METHOD])."""

    relation_types: Optional[List[RelationType]] = None
    """Filter by relationship types when using graph traversal."""

    categories: Optional[List[str]] = None
    """Filter by PyCRAM taxonomy categories."""

    name_pattern: Optional[str] = None
    """Regex pattern to match node names."""

    custom_filter: Optional[Callable[[Dict[str, Any]], bool]] = None
    """Custom filter function for advanced filtering."""

    use_graph: bool = False
    """Enable graph expansion (k-hop neighbors) even with other strategies."""

    k_hop: int = 1
    """Number of hops for graph traversal (1, 2, or 3)."""

    from_node_id: Optional[str] = None
    """Starting node ID for graph traversal."""

    weights: Optional[Dict[ModalityWeights, float]] = None
    """
    Scoring weights for hybrid queries using WeightKey enum.
    Use WeightKey.CODE, WeightKey.TEXT, WeightKey.FULLTEXT, etc.
    """

    llm_model: ADGenerationModel = ADGenerationModel.LLAMA_3
    """Language model to use for generation tasks."""

    top_k: int = 10
    """Maximum number of results to return."""

    min_score: float = 0.0
    """Minimum score threshold for results."""

    def __post_init__(self):
        """Validate configuration parameters."""

        if self.k_hop < 1 or self.k_hop > 5:
            raise ValueError(f"k_hop must be between 1 and 5, got {self.k_hop}")

        if self.top_k < 1:
            raise ValueError(f"top_k must be at least 1, got {self.top_k}")

        if not self.weights:
            self.weights = ModalityWeights.def_from(self.strategy)

        if self.strategy.is_hybrid() or self.strategy.is_heterogeneous():
            self._normalize_weights()

    def _normalize_weights(self) -> None:
        """Normalize weights to sum to 1.0 for hybrid strategies."""

        total = (
            self.weights.get(ModalityWeights.CODE, 0.0)
            + self.weights.get(ModalityWeights.TEXT, 0.0)
            + self.weights.get(ModalityWeights.FULLTEXT, 0.0)
        )

        if total != 1.0:
            raise ValueError(
                f"For composite strategies, *weights must sum to 1.0*"
                f"Current total weight: {total}"
            )

        self.weights[ModalityWeights.CODE] = (
            self.weights.get(ModalityWeights.CODE, 0.0) / total
        )
        self.weights[ModalityWeights.TEXT] = (
            self.weights.get(ModalityWeights.TEXT, 0.0) / total
        )
        self.weights[ModalityWeights.FULLTEXT] = (
            self.weights.get(ModalityWeights.FULLTEXT, 0.0) / total
        )
