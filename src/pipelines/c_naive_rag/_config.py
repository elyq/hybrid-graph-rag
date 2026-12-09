"""
Configuration for Naive RAG Pipeline.

Modular config following the new architecture:
    BaseConfig → PipelineConfig → NaiveRAGConfig
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar, Dict, List, Optional, Set, Tuple
from enum import Enum

from src._global.base_classes.config import PipelineConfig
from src._global.constants.pipeline_types import PipelineType
from src._global.constants.models import ADGenerationModel, EmbeddingModel
from src.pipelines.c_naive_rag.query_mode import QueryMode


class SourceType(Enum):
    """Types of source documents for RAG."""

    PYTHON = "python"
    RST = "rst"
    MARKDOWN = "markdown"
    ACTION_DESIGNATORS = "action_designators"


# Semantically valid source-query combinations
VALID_SOURCE_QUERY_COMBINATIONS: Set[Tuple[str, str]] = {
    ("code_only", "code_anchored"),
    ("docs_only", "text_only"),
    ("all", "heterogeneous"),
}

# Named source-type presets: flag → (label, source types)
SOURCE_TYPE_PRESETS: Dict[str, Tuple[str, List[SourceType]]] = {
    "code_only": ("code_only", [SourceType.PYTHON]),
    "docs_only": ("docs_only", [SourceType.RST, SourceType.MARKDOWN]),
    "all": ("all", [SourceType.PYTHON, SourceType.RST, SourceType.MARKDOWN]),
}


@dataclass
class NaiveRAGConfig(PipelineConfig):
    """
    Configuration for Naive RAG pipeline.

    Inherits:
        - run_id: str (from BaseConfig)
        - output_base_dir: Path (from BaseConfig)
        - temperature: float (from BaseConfig)
        - max_tokens: int (from BaseConfig)
        - pipeline_type: PipelineType (from PipelineConfig)

    Adds naive RAG-specific settings.
    """

    # Default top-k values for ablation study
    DEFAULT_TOP_K: ClassVar[int] = 10
    DEFAULT_TOP_K_ABLATION: ClassVar[List[int]] = [1, 2, 5, 8, 12]

    # Override with default value
    pipeline_type: PipelineType = PipelineType.NAIVE_RAG

    # Generation settings
    model: ADGenerationModel = ADGenerationModel.LLAMA_3

    # Embedding settings
    embedding_model: EmbeddingModel = EmbeddingModel.SENTENCE_MPNET
    use_openai_embeddings: bool = True

    # Retrieval settings
    top_k: int = 10
    similarity_threshold: Optional[float] = None

    # Source settings
    source_types: List[SourceType] = field(
        default_factory=lambda: [SourceType.PYTHON, SourceType.RST, SourceType.MARKDOWN]
    )
    ad_directory: str = "inputs/action_designators"

    # Query settings
    query_mode: QueryMode = QueryMode.HETEROGENEOUS
    use_cache: bool = True
    resolve_placeholders: bool = True

    # Testing/debugging
    limit_n: Optional[int] = None

    @classmethod
    def resolve_source_types(
        cls, flags: Optional[List[str]]
    ) -> List[Tuple[str, List[SourceType]]]:
        """Resolve CLI source-type flags to (label, types) tuples.

        Returns all presets if flags is None (full ablation).
        """
        if flags is None:
            return [(label, types) for label, types in SOURCE_TYPE_PRESETS.values()]

        for flag in flags:
            if flag in SOURCE_TYPE_PRESETS:
                label, types = SOURCE_TYPE_PRESETS[flag]
                return [(label, types)]

        # Raw types like ["python", "rst"]
        src_enums = [SourceType(st) for st in flags]
        if set(flags) == {"python"}:
            config_name = "code_only"
        elif set(flags) == {"rst", "markdown"}:
            config_name = "docs_only"
        else:
            config_name = "all"
        return [(config_name, src_enums)]

    @property
    def preprocessing_output_dir(self) -> Path:
        """Output directory for preprocessing step."""
        return self.pipeline_output_dir / "preprocessing"

    @property
    def embedding_output_dir(self) -> Path:
        """Output directory for embedding step."""
        return self.pipeline_output_dir / "embeddings"

    @property
    def generation_output_dir(self) -> Path:
        """Output directory for generation step."""
        return self.pipeline_output_dir / "generation"

    @property
    def evaluation_output_dir(self) -> Path:
        """Output directory for evaluation step."""
        return self.pipeline_output_dir / "evaluation"
