from src.pipelines.c_naive_rag.c_querier import RetrievalResult


from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict

from src.pipelines.d_hybrid_graph_rag.retrieval_experiments._config import (
    RecallExperimentConfig,
)


@dataclass
class RecallExperimentResult:
    """
    Result from executing a single experiment.

    Combines configuration, retrieval results, and metadata.
    """

    config: RecallExperimentConfig
    """Original experiment configuration"""

    retrieval_result: RetrievalResult
    """Raw retrieval results from ActionDesigRetriever"""

    # metadata
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    success: bool = True
    error_message: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "config": self.config.to_dict(),
            "retrieval": (
                self.retrieval_result.to_dict() if self.retrieval_result else None
            ),
            "timestamp": self.timestamp,
            "success": self.success,
            "error_message": self.error_message,
        }
