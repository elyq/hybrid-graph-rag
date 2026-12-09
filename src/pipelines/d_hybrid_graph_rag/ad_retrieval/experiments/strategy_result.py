"""Strategy result dataclass for single strategy execution."""

__author__ = ["Janne Elias Gorsolke"]

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Dict, List, Any, Optional

from ...ad_retrieval._config import ADRetrievalConfig
from ...ad_retrieval._constants import RetrievalExpType
from src.metrics.code_similarity import CodeSimilarityMetrics

if TYPE_CHECKING:
    from src.pipelines.d_hybrid_graph_rag.ad_retrieval.models.blueprint import (
        CandidateResult,
    )


@dataclass
class StrategyResult:
    """Result from running a single strategy on one ActionDesignator."""

    action_name: str
    strategy: RetrievalExpType
    success: bool
    correct: bool
    candidate_name: Optional[str]
    candidate_score: float
    execution_time_ms: float
    structural_features: Dict[str, bool] = field(default_factory=dict)
    correctness_reason: str = ""
    name_matches: bool = False
    is_valid_structure: bool = False
    # Retrieved code content for human-readable output
    retrieved_code: str = ""

    # Configuration metadata
    config: Optional[ADRetrievalConfig] = None
    user_query: str = ""
    system_query: str = ""  # system query used for anchor concept
    exclusions_applied: List[str] = field(default_factory=list)

    # Retrieval path metadata
    retrieval_phase: str = ""
    candidates_evaluated_count: int = 0
    path_k: Optional[int] = None  # Shortest path k if applicable

    # Detailed candidate/concept info
    candidates_evaluated: List["CandidateResult"] = field(default_factory=list)
    system_concept: Optional[Dict[str, Any]] = (
        None  # Anchor concept (Action/ActionDesignator)
    )
    user_concept: Optional[Dict[str, Any]] = None  # User's action concept

    # Code similarity metrics (thesis-critical: AST, line, and CodeBERT similarity)
    similarity_metrics: Optional[CodeSimilarityMetrics] = None

    def to_dict(self) -> Dict[str, Any]:
        result = {
            "action_name": self.action_name,
            "strategy": self.strategy.value,
            "success": self.success,
            "correct": self.correct,
            "candidate_name": self.candidate_name,
            "candidate_score": self.candidate_score,
            "execution_time_ms": self.execution_time_ms,
            "structural_features": self.structural_features,
            "correctness_reason": self.correctness_reason,
            "name_matches": self.name_matches,
            "is_valid_structure": self.is_valid_structure,
            # Code similarity metrics (thesis-critical)
            "similarity_metrics": (
                self.similarity_metrics.to_dict() if self.similarity_metrics else None
            ),
            # Configuration metadata
            "config": self.config.to_dict() if self.config else None,
            "input": {
                "user_query": self.user_query,
                "system_query": self.system_query,
                "exclusions_applied": self.exclusions_applied,
            },
            # Retrieval metadata
            "retrieval_metadata": {
                "retrieval_phase": self.retrieval_phase,
                "candidates_evaluated_count": self.candidates_evaluated_count,
                "path_k": self.path_k,
            },
            # Detailed results
            "candidates_evaluated": [c.to_dict() for c in self.candidates_evaluated],
            "anchor_concepts": {
                "system_concept": self.system_concept,
                "user_concept": self.user_concept,
            },
        }
        return result
