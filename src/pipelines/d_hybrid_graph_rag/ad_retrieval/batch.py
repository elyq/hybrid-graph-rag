"""Batch result aggregation for ActionDesignator retrieval."""

__author__ = ["Janne Elias Gorsolke"]

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from .models import ActionDesignatorBlueprint


@dataclass
class ADBatchResult:
    """Results from running retrieval on all ActionDesignators."""

    blueprints: List[ActionDesignatorBlueprint] = field(default_factory=list)
    total_count: int = 0
    success_count: int = 0  # Candidate found (may be wrong class)
    correct_count: int = 0  # Candidate found AND is correct class
    failed_count: int = 0
    average_similarity: float = 0.0
    average_ast_similarity: float = 0.0
    average_candidate_score: float = 0.0
    # Quality metrics aggregates
    average_completeness_score: float = 0.0
    average_full_quality_score: float = 0.0
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_count": self.total_count,
            "success_count": self.success_count,
            "correct_count": self.correct_count,
            "failed_count": self.failed_count,
            "accuracy": (
                self.correct_count / self.total_count if self.total_count > 0 else 0.0
            ),
            "average_similarity": self.average_similarity,
            "average_ast_similarity": self.average_ast_similarity,
            "average_candidate_score": self.average_candidate_score,
            "average_completeness_score": self.average_completeness_score,
            "average_full_quality_score": self.average_full_quality_score,
            "blueprints": [bp.to_dict() for bp in self.blueprints],
            "created_at": self.created_at,
        }

    def save(self, filepath: Path) -> Path:
        """Save batch results to JSON."""
        import json

        filepath.parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)
        return filepath

    def summary(self) -> str:
        """Human-readable summary."""
        accuracy = (
            self.correct_count / self.total_count if self.total_count > 0 else 0.0
        )
        lines = [
            f"{'='*80}",
            "Blueprint Retrieval Results",
            f"{'='*80}",
            f"Total: {self.total_count}",
            f"Correct (right class found): {self.correct_count} ({accuracy:.1%})",
            f"Found but wrong class: {self.success_count - self.correct_count}",
            f"Failed (no candidate): {self.failed_count}",
            f"Avg Candidate Score: {self.average_candidate_score:.2%}",
            f"Avg Char Similarity: {self.average_similarity:.2%}",
            f"Avg AST Similarity: {self.average_ast_similarity:.2%}",
            f"Avg Completeness (required): {self.average_completeness_score:.2%}",
            f"Avg Full Quality Score: {self.average_full_quality_score:.2%}",
            f"{'='*80}",
            "",
        ]

        for bp in self.blueprints:
            # Status:  correct, ~ found but wrong, ✗ failed
            if bp.candidate_found and bp.candidate_correct:
                status = ""
            elif bp.candidate_found:
                status = "~"  # Found but wrong class
            else:
                status = "✗"
            lines.append(f"{status} {bp.target_action}")
            if bp.candidate_found:
                correct_tag = " [CORRECT]" if bp.candidate_correct else " [WRONG]"
                lines.append(
                    f"   Candidate: {bp.root_class.name if bp.root_class else 'N/A'}{correct_tag}"
                )
                lines.append(
                    f"   Score: {bp.candidate_score:.3f}, k={bp.shortest_path_k}"
                )
            if bp.similarity_metrics:
                lines.append(f"   Char: {bp.similarity_metrics.char_similarity:.2%}")
                lines.append(f"   AST: {bp.similarity_metrics.ast_similarity:.2%}")
                if bp.similarity_metrics.embedding_similarity:
                    lines.append(
                        f"   Emb: {bp.similarity_metrics.embedding_similarity:.2%}"
                    )
            if bp.quality_metrics:
                lines.append(
                    f"   Quality: {bp.quality_metrics.completeness_score:.0%} "
                    f"({bp.quality_metrics.required_components_found}/{bp.quality_metrics.required_components_total})"
                )
            lines.append("")

        return "\n".join(lines)
