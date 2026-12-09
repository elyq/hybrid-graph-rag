"""Generic data preprocessor class for Pipeline"""

from dataclasses import dataclass
from src._global.base_classes.abstract.pipeline_component import (
    PipelineResult,
    PipelineComponent,
)
from src._global.base_classes.metadata import PreprocessorMetadata


@dataclass
class PreprocessResult(PipelineResult):
    """Class to hold preprocessing results"""


class Preprocessor(PipelineComponent):
    """Generic data preprocessor class for Pipeline"""

    # pylint: disable=signature-differs, redefined-builtin
    def run(self, input=None) -> PreprocessResult:
        """Apply preprocessing to the data"""
        raise NotImplementedError()

    def get_metadata(self) -> PreprocessorMetadata:
        """Return metadata about the preprocessing step.

        Subclasses should override this to provide specific metrics.
        """
        return PreprocessorMetadata(
            component_name=self.__class__.__name__,
            component_type="preprocessor",
            config=getattr(self, "config", {}),
        )
