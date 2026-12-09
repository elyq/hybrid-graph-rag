from dataclasses import dataclass
from src._global.base_classes.abstract.pipeline_component import (
    PipelineResult,
    PipelineComponent,
)
from src._global.base_classes.metadata import EvaluatorMetadata


@dataclass
class EvaluationResult(PipelineResult):
    """Class to hold evaluation results"""


class Evaluator(PipelineComponent):
    """Generic data evaluator class for Pipeline"""

    def __init__(self, config):
        self.config = config

    # pylint: disable=redefined-builtin
    def run(self, input: None) -> EvaluationResult:
        """Apply evaluation to the queried data"""
        raise NotImplementedError()

    def get_metadata(self) -> EvaluatorMetadata:
        """Return metadata about the evaluation step.

        Subclasses should override this to provide specific metrics.
        """
        return EvaluatorMetadata(
            component_name=self.__class__.__name__,
            component_type="evaluator",
            config=getattr(self, "config", {}),
        )
