"""
Configuration for AD Retrieval Step.

Follows new architecture:
    BaseConfig → PipelineConfig → HybridGraphRAGConfig → ADRetrievalConfig
"""

from src._global.base_classes.config import StepConfig
from src.pipelines.d_hybrid_graph_rag.ad_retrieval._constants import (
    STRATEGY_TABLE,
    RetrievalExpType,
    STRATEGY_KEYWORDS,
)
from src._global.constants.pipeline_types import PipelineType

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List


@dataclass(kw_only=True)
class ADRetrievalConfig(StepConfig):
    """
    Configuration for AD Retrieval step in HybridGraphRAG pipeline.

    Inherits from HybridGraphRAGConfig (via StepConfig):
        - run_id, output_base_dir, pipeline_type (BaseConfig)
        - neo4j_uri, neo4j_user, neo4j_password (HybridGraphRAGConfig)
        - embedding_service config (HybridGraphRAGConfig)

    Adds retrieval-specific settings.
    """

    # Step-specific configuration
    strategy: RetrievalExpType
    use_semantic_search: bool = True
    semantic_top_k: int = 20
    use_keywords: bool = False
    target_keywords: List[str] = field(default_factory=list)
    require_module_defines: bool = False
    require_inheritance: bool = False
    exclude_other_actions: bool = True
    exclude_orm_classes: bool = True
    exclude_inner_classes: bool = True
    semantic_weight: float = 0.5
    keyword_weight: float = 0.2
    structure_weight: float = 0.3

    @property
    def step_output_dir(self) -> Path:
        """Output directory for this retrieval step."""
        return self.pipeline_output_dir / "ad_retrieval" / self.strategy.value

    def describe(self) -> str:
        """Human-readable description."""
        parts = [f"[{self.strategy.value}]"]
        if self.use_keywords:
            parts.append(f"keywords={self.target_keywords}")
        if self.require_module_defines:
            parts.append("MODULE-DEFINES")
        if self.require_inheritance:
            parts.append("INHERITS_FROM")
        return " | ".join(parts)

    def to_dict(self) -> Dict[str, Any]:
        """Custom serialization with nested scoring_weights."""
        return {
            "strategy": self.strategy.value,
            "description": self.strategy.description(),
            "use_semantic_search": self.use_semantic_search,
            "semantic_top_k": self.semantic_top_k,
            "use_keywords": self.use_keywords,
            "target_keywords": self.target_keywords,
            "require_module_defines": self.require_module_defines,
            "require_inheritance": self.require_inheritance,
            "exclude_other_actions": self.exclude_other_actions,
            "exclude_orm_classes": self.exclude_orm_classes,
            "exclude_inner_classes": self.exclude_inner_classes,
            "scoring_weights": {
                "semantic_weight": self.semantic_weight,
                "keyword_weight": self.keyword_weight,
                "structure_weight": self.structure_weight,
            },
        }


def build_configs(
    run_id: str,
    output_base_dir: Path,
    target_action_name: str,
    all_action_names: List[str],
) -> Dict[RetrievalExpType, ADRetrievalConfig]:
    """
    Build configurations for all retrieval strategies using table-driven approach.

    Args:
        run_id: Run ID for the experiment
        output_base_dir: Base output directory
        target_action_name: The action we want to retrieve (e.g., "PickUp")
        all_action_names: All action names (for exclusion of others)

    Returns:
        Dictionary mapping strategy to its configuration
    """
    configs = {}

    for strategy in RetrievalExpType:
        # Start with defaults
        overrides = STRATEGY_TABLE.get(strategy, {}).copy()

        # Add dynamic keywords if strategy uses them
        if strategy in STRATEGY_KEYWORDS:
            base_keywords = STRATEGY_KEYWORDS[strategy]
            overrides["target_keywords"] = [target_action_name] + base_keywords

        configs[strategy] = ADRetrievalConfig(
            run_id=run_id,
            output_base_dir=output_base_dir,
            pipeline_type=PipelineType.HYBRID_GRAPH_RAG,
            step_name="ad_retrieval",
            strategy=strategy,
            **overrides,
        )

    return configs
