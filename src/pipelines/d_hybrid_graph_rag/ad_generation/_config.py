"""
Configuration for AD Generation Step.

Follows new architecture:
    BaseConfig → PipelineConfig → HybridGraphRAGConfig → GenerationConfig
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

from src._global.base_classes.config import StepConfig
from src._global.constants.action_designators import ActionDesignatorType
from src._global.constants.models import ADGenerationModel
from src.pipelines.d_hybrid_graph_rag.ad_generation._constants import (
    GenerationExperiment,
)
from src.pipelines.d_hybrid_graph_rag.ad_retrieval._constants import (
    DEFAULT_LLM_MODEL,
    DEFAULT_MAX_TOKENS,
    DEFAULT_TEMPERATURE,
)


@dataclass(kw_only=True)
class GenerationConfig(StepConfig):
    """
    Configuration for AD Generation step in HybridGraphRAG pipeline.

    Inherits from HybridGraphRAGConfig (via StepConfig):
        - run_id, output_base_dir, pipeline_type (BaseConfig)
        - neo4j_uri, neo4j_user, neo4j_password (HybridGraphRAGConfig)
        - embedding_service config (HybridGraphRAGConfig)

    Adds generation-specific settings.
    """

    # Step-specific configuration
    target_action: ActionDesignatorType
    strategy: GenerationExperiment
    llm_model: ADGenerationModel = DEFAULT_LLM_MODEL
    llm_models: Optional[List[ADGenerationModel]] = None  # For ablation studies
    temperature: float = DEFAULT_TEMPERATURE
    max_tokens: int = DEFAULT_MAX_TOKENS
    random_seed: Optional[int] = None

    def __post_init__(self):
        """Validate configuration after initialization."""
        # If multiple models specified, ensure llm_model is in the list
        if self.llm_models and self.llm_model not in self.llm_models:
            self.llm_models.insert(0, self.llm_model)

    @property
    def models_to_run(self) -> List[ADGenerationModel]:
        """Get list of models to run experiments with."""
        return self.llm_models if self.llm_models else [self.llm_model]

    @property
    def is_multi_model(self) -> bool:
        """Check if this is a multi-model ablation study."""
        return self.llm_models is not None and len(self.llm_models) > 1

    @property
    def step_output_dir(self) -> Path:
        """Output directory for this generation step."""
        return (
            self.pipeline_output_dir
            / "ad_generation"
            / self.strategy.value
            / self.target_action.value
        )

    def to_dict(self) -> Dict:
        base_dict = {
            "target_action": self.target_action.value,
            "strategy": self.strategy.value,
            "llm_model": self.llm_model.value,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "random_seed": self.random_seed,
        }
        if self.llm_models:
            base_dict["llm_models"] = [m.value for m in self.llm_models]
            base_dict["is_multi_model"] = self.is_multi_model
        return base_dict
