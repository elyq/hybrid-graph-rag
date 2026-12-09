"""
Configuration for Retrieval Experiments.

Follows new architecture:
    BaseConfig → PipelineConfig → HybridGraphRAGConfig → RecallExperimentConfig
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from src._global.base_classes.config import StepConfig
from src._global.constants.action_designators import ActionDesignatorType
from src.pipelines.d_hybrid_graph_rag.constants.index_type import IndexType
from src.pipelines.d_hybrid_graph_rag.constants.nodes_rel_types import NodeType
from src.pipelines.d_hybrid_graph_rag.constants.query_strategy import QueryStrategy


@dataclass(kw_only=True)
class RecallExperimentConfig(StepConfig):
    """
    Configuration for Graph Recall experiment step.

    Inherits from HybridGraphRAGConfig (via StepConfig):
        - run_id, output_base_dir, pipeline_type (BaseConfig)
        - neo4j_uri, neo4j_user, neo4j_password (HybridGraphRAGConfig)
        - embedding_service config (HybridGraphRAGConfig)

    Adds recall experiment-specific settings.
    Fully declarative - all experiment variations expressed through config.
    """

    # Identifiers --------------------------------------------------------------

    experiment_id: str
    """Unique identifier: e.g., 'PickUp_CODE_HYBRID_top10'"""

    name: str
    """Human-readable name for logging"""

    # Core parameters ----------------------------------------------------------

    action_designator: ActionDesignatorType
    """Target ActionDesignator to find"""

    index_type: IndexType
    """Which embedding modality to use (CODE, TEXT, DESCRIPTION, COMPOSITE)"""

    strategy: QueryStrategy
    """Query strategy (HYBRID, CODE_SIMILARITY, TEXT_SIMILARITY, etc.)"""

    # Retrieval parameters -----------------------------------------------------

    top_k: int = 10

    """Number of results to retrieve"""

    node_types: Optional[List[NodeType]] = None
    """Filter by node types (None = all types)"""

    query_text: str = ""
    """Query text (auto-generated from ActionDesignator if empty)"""

    excluded_keywords: Optional[List[str]] = None
    """Keywords to exclude from retrieval (None = no exclusions)"""

    included_keywords: Optional[List[str]] = None
    """Keywords that must be present in retrieval (None = no requirements)"""

    # Metadata -----------------------------------------------------------------

    experiment_group: str = ""
    """Group label for organizing experiments (e.g., 'modality_ablation')"""

    notes: str = ""
    """Additional notes about this experiment"""

    # Methods ------------------------------------------------------------------

    @property
    def step_output_dir(self) -> Path:
        """Output directory for this retrieval experiment."""
        return (
            self.pipeline_output_dir
            / "retrieval_experiments"
            / self.experiment_group
            / self.experiment_id
        )

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        # Convert excluded_keywords (which contains ActionDesignatorType enums)
        excluded_kw = None
        if self.excluded_keywords:
            excluded_kw = [
                kw.class_name() if isinstance(kw, ActionDesignatorType) else str(kw)
                for kw in self.excluded_keywords
            ]

        # Convert included_keywords similarly
        included_kw = None
        if self.included_keywords:
            included_kw = [
                kw.class_name() if isinstance(kw, ActionDesignatorType) else str(kw)
                for kw in self.included_keywords
            ]

        ret = {
            "experiment_id": self.experiment_id,
            "name": self.name,
            "action_designator": self.action_designator.class_name(),
            "index_type": self.index_type.value,
            "strategy": self.strategy.value,
            "top_k": self.top_k,
            "node_types": (
                [nt.value for nt in self.node_types] if self.node_types else None
            ),
            "query_text": self.query_text,
            "excluded_keywords": excluded_kw,
            "included_keywords": included_kw,
            "experiment_group": self.experiment_group,
        }

        if self.notes:
            ret["notes"] = self.notes

        return ret
