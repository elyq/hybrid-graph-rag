"""Generic data embedder class for Pipeline"""

from dataclasses import dataclass
from src._global.base_classes.preprocessor import PreprocessResult
from src._global.base_classes.abstract.pipeline_component import (
    PipelineResult,
    PipelineComponent,
)
from src._global.base_classes.metadata import EmbedderMetadata


@dataclass
class EmbeddingResult(PipelineResult):
    """Class to hold embedding results"""


class Embedder(PipelineComponent):
    """Generic data embedder class for Pipeline"""

    # pylint: disable=redefined-builtin
    def run(self, input: PreprocessResult) -> EmbeddingResult:
        """Apply embedding to the preprocessed data"""
        raise NotImplementedError()

    def get_metadata(self) -> EmbedderMetadata:
        """Return metadata about the embedding step.

        Subclasses should override this to provide specific metrics.
        """
        return EmbedderMetadata(
            component_name=self.__class__.__name__,
            component_type="embedder",
            config=getattr(self, "config", {}),
        )
