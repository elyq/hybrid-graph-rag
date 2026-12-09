"""
Configuration for One-Shot Pipeline.

Modular config following the new architecture:
    BaseConfig → PipelineConfig → OneShotConfig
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from src._global.base_classes.config import PipelineConfig
from src._global.constants.pipeline_types import PipelineType
from src._global.constants.models import ADGenerationModel


@dataclass
class OneShotConfig(PipelineConfig):
    """
    Configuration for One-Shot pipeline.

    Inherits:
        - run_id: str (from BaseConfig)
        - output_base_dir: Path (from BaseConfig)
        - temperature: float (from BaseConfig)
        - max_tokens: int (from BaseConfig)
        - pipeline_type: PipelineType (from PipelineConfig)

    Adds one-shot-specific settings.
    """

    # BaseConfig fields with defaults for standalone usage
    run_id: str = "default"
    output_base_dir: Path = Path("_output")

    # Override with default value
    pipeline_type: PipelineType = PipelineType.ONE_SHOT

    # One-shot-specific settings
    model: ADGenerationModel = ADGenerationModel.LLAMA_3
    ad_directory: str = "inputs/action_designators"
    limit_n: Optional[int] = None  # Limit on number of ADs (for testing)
    random_seed: int = 42  # For reproducibility in pair sampling

    @property
    def limit_pairs(self) -> Optional[int]:
        """Computed: total pairs to generate (n^2)."""
        return self.limit_n * self.limit_n if self.limit_n else None
