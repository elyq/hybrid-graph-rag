"""Candidate validation and scoring models."""

__author__ = ["Janne Elias Gorsolke"]

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from src._global.mixins.serialization import Serializable


@dataclass
class CandidateResult(Serializable):
    """Result of candidate validation with detailed scoring breakdown."""

    node_id: str
    name: str
    node_type: str
    score: float  # Final combined score
    keyword_matches: List[str]
    description_score: float  # Raw semantic similarity score
    is_valid: bool
    rejection_reason: Optional[str] = None

    # Score breakdown (for transparency)
    semantic_score: float = 0.0  # Weighted semantic contribution
    keyword_score: float = 0.0  # Weighted keyword contribution
    structure_score: float = 0.0  # Weighted structure contribution
    score_formula: str = ""  # Human-readable formula used

    def to_dict(self) -> Dict[str, Any]:
        return {
            "node_id": self.node_id,
            "name": self.name,
            "node_type": self.node_type,
            "score": self.score,
            "score_breakdown": {
                "semantic_score": self.semantic_score,
                "keyword_score": self.keyword_score,
                "structure_score": self.structure_score,
                "description_score_raw": self.description_score,
                "formula": self.score_formula,
            },
            "keyword_matches": self.keyword_matches,
            "is_valid": self.is_valid,
            "rejection_reason": self.rejection_reason,
        }
