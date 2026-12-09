"""
Configuration for N-Shot Pipeline.

Modular config following the new architecture:
    BaseConfig → PipelineConfig → NShotConfig
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Optional, List

from src._global.base_classes.config import PipelineConfig
from src._global.constants.pipeline_types import PipelineType
from src._global.constants.models import ADGenerationModel


@dataclass
class NShotConfig(PipelineConfig):
    """
    Configuration for N-Shot pipeline.

    Inherits:
        - run_id: str (from BaseConfig)
        - output_base_dir: Path (from BaseConfig)
        - temperature: float (from BaseConfig)
        - max_tokens: int (from BaseConfig)
        - pipeline_type: PipelineType (from PipelineConfig)

    Adds n-shot specific settings.
    """

    # Override with default value
    pipeline_type: PipelineType = PipelineType.N_SHOT

    # Generation settings
    model: ADGenerationModel = ADGenerationModel.LLAMA_3

    # Source settings
    ad_directory: str = "inputs/action_designators"

    # Few-shot settings
    top_k_siblings: Optional[int] = None  # None = use all siblings
    take_k: Optional[int] = None  # Take only k siblings (subset selection)
    limit_tasks: Optional[int] = None  # Limit number of tasks to generate

    def _validate(self) -> None:
        """Validate sibling-specific settings."""
        super()._validate()

        if self.top_k_siblings is not None and self.top_k_siblings <= 0:
            raise ValueError(
                f"top_k_siblings must be positive, got {self.top_k_siblings}"
            )

        if self.take_k is not None and self.take_k <= 0:
            raise ValueError(f"take_k must be positive, got {self.take_k}")

        if (
            self.top_k_siblings is not None
            and self.take_k is not None
            and self.take_k < self.top_k_siblings
        ):
            raise ValueError(
                f"take_k ({self.take_k}) should be >= top_k_siblings ({self.top_k_siblings}). "
                "take_k selects total siblings, top_k_siblings ranks them."
            )

    @property
    def preprocessing_output_dir(self) -> Path:
        """Output directory for preprocessing step."""
        return self.pipeline_output_dir / "preprocessing"

    @property
    def generation_output_dir(self) -> Path:
        """Output directory for generation step."""
        return self.pipeline_output_dir / "generation"

    @property
    def evaluation_output_dir(self) -> Path:
        """Output directory for evaluation step."""
        return self.pipeline_output_dir / "evaluation"
