"""
Modular configuration hierarchy for all pipelines.

Architecture:
    BaseConfig (global settings)
      ↓
    PipelineConfig (pipeline-specific settings)
      ↓
    StepConfig (step-specific settings)

Each level only defines what's specific to its scope.
This eliminates duplication and creates clear boundaries.
"""

from abc import ABC
from pathlib import Path
from dataclasses import dataclass

from src._global.mixins.serialization import Serializable
from src._global.mixins.casting import WithKey
from src._global.constants.pipeline_types import PipelineType


@dataclass
class BaseConfig(Serializable, WithKey, ABC):
    """
    Base configuration for all scopes.

    Global scope: Framework-wide settings.
    Inheritance chain: BaseConfig → PipelineConfig → StepConfig
 
    Principle: Each config level only defines what's specific to its scope.
    """

    run_id: str = ""
    output_base_dir: Path = None

    # LLM generation parameters (global defaults)
    temperature: float = 0.0  # Deterministic generation for reproducibility
    max_tokens: int = 16384  # Increased for long context scenarios

    def dictkey(self) -> str:
        return self.__class__.__name__

    def plural_key(self) -> str:
        return f"{self.dictkey()}s"

    def _validate(self) -> None:
        """Override to validate config values."""
        if not 0.0 <= self.temperature <= 2.0:
            raise ValueError(
                f"Temperature must be in [0.0, 2.0], got {self.temperature}"
            )
        if self.max_tokens <= 0:
            raise ValueError(f"max_tokens must be positive, got {self.max_tokens}")
        if self.output_base_dir is None:
            self.output_base_dir = Path(".")

    def __post_init__(self):
        self._validate()


@dataclass
class PipelineConfig(BaseConfig):
    """
    Base for pipeline-level configurations.

    Inherits global settings, adds pipeline-specific ones.
    Each pipeline creates a subclass of this.
    """

    pipeline_type: PipelineType = None  # Must be overridden by subclasses

    @property
    def pipeline_output_dir(self) -> Path:
        """Computed: where this pipeline stores outputs."""
        return self.output_base_dir / self.pipeline_type.value / self.run_id


@dataclass
class StepConfig(PipelineConfig):
    """
    Base for pipeline step configurations.

    Inherits pipeline + global settings, adds step-specific ones.
    Each step creates a subclass of this.
    """

    step_name: str = None  # Must be overridden by subclasses
    enabled: bool = True

    @property
    def step_output_dir(self) -> Path:
        """Computed: where this step stores outputs."""
        return self.pipeline_output_dir / self.step_name
