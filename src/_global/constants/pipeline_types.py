from pathlib import Path
from enum import Enum
from typing import Dict, Optional

from .paths import Paths


class PipelineType(Enum):
    """
    Enum for different types of pipelines available in the experiment.
    These types can be used to select and configure the desired pipeline.

    This should match any foldername in our repository referencing the corresponding pipeline.
    """

    ONE_SHOT = "one_shot"
    N_SHOT = "n_shot"
    NAIVE_RAG = "naive_rag"
    HYBRID_GRAPH_RAG = "hybrid_graph_rag"

    @classmethod
    def flag_map(cls) -> Dict[str, "PipelineType"]:
        """Mapping of CLI shorthand flags to pipeline types."""
        return {
            "os": cls.ONE_SHOT,
            "ns": cls.N_SHOT,
            "nv": cls.NAIVE_RAG,
            "naive": cls.NAIVE_RAG,
            "hg": cls.HYBRID_GRAPH_RAG,
        }

    @classmethod
    def from_flag(cls, flag: str) -> Optional["PipelineType"]:
        """Resolve a CLI flag or enum value to a PipelineType."""
        # Check flag map first
        fmap = cls.flag_map()
        if flag in fmap:
            return fmap[flag]
        # Check raw enum values
        for member in cls:
            if member.value == flag:
                return member
        return None

    @classmethod
    def get_flags(cls) -> list[str]:
        """Return list of pipeline type flags for use as argument flags."""
        return list(cls.flag_map().keys())

    @classmethod
    def list(cls) -> list[str]:
        return [ptype.value for ptype in cls]

    def outpath(self) -> Path:
        """Return the output path for this pipeline type."""

        return Paths.OUTPUT.into() / self.value

    def vectpath(self) -> Path:
        """Return the vectorstore path for this pipeline type."""

        return Paths.VECTORS.into() / self.value
