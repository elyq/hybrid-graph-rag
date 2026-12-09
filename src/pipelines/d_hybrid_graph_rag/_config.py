"""
Configuration for Hybrid Graph RAG Pipeline.

Uses modular config hierarchy:
    BaseConfig → PipelineConfig → HybridGraphRAGConfig
"""

from dataclasses import dataclass, field
from typing import List, Optional
from src._global.base_classes.config import PipelineConfig
from src._global.constants.pipeline_types import PipelineType
from src._global.constants.models import ADGenerationModel
from src._global.constants.pipeline_steps import Progress


@dataclass
class HybridGraphRAGConfig(PipelineConfig):
    """
    Configuration for Hybrid Graph RAG pipeline.

    Inherits:
        - run_id: str (from BaseConfig)
        - output_base_dir: Path (from BaseConfig)
        - temperature: float (from BaseConfig)
        - max_tokens: int (from BaseConfig)
        - pipeline_type: PipelineType (from PipelineConfig)
        - pipeline_output_dir property (from PipelineConfig)

    Adds hybrid graph RAG-specific settings.
    """

    # Override with default value
    pipeline_type: PipelineType = PipelineType.HYBRID_GRAPH_RAG

    # Step control
    only: Optional[str] = None
    skip: Optional[str] = None
    progress: Optional[str] = None

    # Generation experiment settings
    experiment_type: str = "full"
    exemplar_strategy: str = "all"
    ad_limit: Optional[int] = None

    # Model settings
    llm_models: List[ADGenerationModel] = field(default_factory=list)

    # Neo4j connection (could move to separate config if needed)
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = ""  # Load from environment
