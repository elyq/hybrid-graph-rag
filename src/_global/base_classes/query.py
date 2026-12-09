"""
Generic Query Base Class for All Pipelines

This module contains the truly generic query/querier base class that all
pipelines can inherit from.
"""

from src._global.base_classes.abstract.pipeline_component import (
    PipelineComponent,
    PipelineResult,
)
from src._global.base_classes.metadata import QuerierMetadata


class Query(PipelineComponent):
    """
    Generic querier/query base class for any pipeline.

    Subclasses implement specific query logic (LLM calls, retrieval, etc.)
    """

    def run(self, input_data: PipelineResult) -> PipelineResult:
        """
        Execute query/generation logic.

        Args:
            input_data: Previous pipeline step result

        Returns:
            Query result (pipeline-specific format)
        """
        raise NotImplementedError("Subclasses must implement run()")

    def get_metadata(self) -> QuerierMetadata:
        """
        Return metadata about the querying step.

        Subclasses should override to provide specific metrics.
        """
        return QuerierMetadata(
            component_name=self.__class__.__name__,
            component_type="querier",
            config=getattr(self, "config", {}),
        )
