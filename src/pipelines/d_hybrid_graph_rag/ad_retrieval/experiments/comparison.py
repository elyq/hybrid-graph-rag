"""Strategy comparison result for aggregate metrics across all strategies."""

__author__ = ["Janne Elias Gorsolke"]

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any

from .strategy_result import StrategyResult
from ...ad_retrieval._constants import RetrievalExpType


@dataclass
class StrategyComparisonResult:
    """Results from comparing all strategies across all ActionDesignators."""

    strategy_results: Dict[RetrievalExpType, List[StrategyResult]] = field(
        default_factory=dict
    )
    strategy_accuracy: Dict[str, float] = field(default_factory=dict)
    strategy_recall: Dict[str, float] = field(default_factory=dict)
    strategy_avg_time_ms: Dict[str, float] = field(default_factory=dict)
    # Thesis-critical: Aggregate similarity metrics per strategy
    strategy_avg_ast_similarity: Dict[str, float] = field(default_factory=dict)
    strategy_avg_line_similarity: Dict[str, float] = field(default_factory=dict)
    strategy_avg_codebert_similarity: Dict[str, float] = field(default_factory=dict)
    total_actions: int = 0
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def compute_metrics(self) -> None:
        """Compute aggregate metrics for each strategy."""
        for strategy, results in self.strategy_results.items():
            if not results:
                continue

            correct_count = sum(1 for r in results if r.correct)
            success_count = sum(1 for r in results if r.success)
            total = len(results)

            self.strategy_accuracy[strategy.value] = (
                correct_count / total if total > 0 else 0.0
            )
            self.strategy_recall[strategy.value] = (
                success_count / total if total > 0 else 0.0
            )
            self.strategy_avg_time_ms[strategy.value] = (
                sum(r.execution_time_ms for r in results) / total if total > 0 else 0.0
            )

            # Compute average similarity metrics
            ast_scores = [
                r.similarity_metrics.ast_similarity
                for r in results
                if r.similarity_metrics
            ]
            line_scores = [
                r.similarity_metrics.line_match_ratio
                for r in results
                if r.similarity_metrics
            ]
            codebert_scores = [
                r.similarity_metrics.embedding_similarity
                for r in results
                if r.similarity_metrics
                and r.similarity_metrics.embedding_similarity is not None
            ]

            self.strategy_avg_ast_similarity[strategy.value] = (
                sum(ast_scores) / len(ast_scores) if ast_scores else 0.0
            )
            self.strategy_avg_line_similarity[strategy.value] = (
                sum(line_scores) / len(line_scores) if line_scores else 0.0
            )
            self.strategy_avg_codebert_similarity[strategy.value] = (
                sum(codebert_scores) / len(codebert_scores) if codebert_scores else 0.0
            )

    def to_dict(self) -> Dict[str, Any]:
        self.compute_metrics()
        return {
            "total_actions": self.total_actions,
            "created_at": self.created_at,
            "strategy_accuracy": self.strategy_accuracy,
            "strategy_recall": self.strategy_recall,
            "strategy_avg_time_ms": self.strategy_avg_time_ms,
            # Thesis-critical: Similarity metrics
            "strategy_avg_ast_similarity": self.strategy_avg_ast_similarity,
            "strategy_avg_line_similarity": self.strategy_avg_line_similarity,
            "strategy_avg_codebert_similarity": self.strategy_avg_codebert_similarity,
            "detailed_results": {
                strategy.value: [r.to_dict() for r in results]
                for strategy, results in self.strategy_results.items()
            },
        }

    def summary(self) -> str:
        """Generate human-readable summary."""
        self.compute_metrics()

        lines = [
            "=" * 100,
            "Strategy Comparison Results",
            "=" * 100,
            f"Total ActionDesignators tested: {self.total_actions}",
            "",
            f"{'Strategy':<25} {'Accuracy':<10} {'Recall':<10} {'AST Sim':<10} {'Line Sim':<10} {'CodeBERT':<10} {'Time(ms)':<10}",
            "-" * 100,
        ]

        for strategy in RetrievalExpType:
            acc = self.strategy_accuracy.get(strategy.value, 0.0)
            rec = self.strategy_recall.get(strategy.value, 0.0)
            ast_sim = self.strategy_avg_ast_similarity.get(strategy.value, 0.0)
            line_sim = self.strategy_avg_line_similarity.get(strategy.value, 0.0)
            codebert = self.strategy_avg_codebert_similarity.get(strategy.value, 0.0)
            time_ms = self.strategy_avg_time_ms.get(strategy.value, 0.0)
            lines.append(
                f"{strategy.value:<25} {acc:>8.1%}   {rec:>8.1%}   {ast_sim:>8.1%}   {line_sim:>8.1%}   {codebert:>8.1%}   {time_ms:>8.1f}"
            )

        lines.append("=" * 100)

        # Per-action breakdown
        lines.append("\nPer-Action Results:")
        lines.append("-" * 100)

        all_actions = set()
        for results in self.strategy_results.values():
            for r in results:
                all_actions.add(r.action_name)

        for action in sorted(all_actions):
            lines.append(f"\n{action}:")
            for strategy in RetrievalExpType:
                results = self.strategy_results.get(strategy, [])
                for r in results:
                    if r.action_name == action:
                        status = "" if r.correct else ("~" if r.success else "✗")
                        candidate = r.candidate_name or "None"
                        sim_info = ""
                        if r.similarity_metrics:
                            sim = r.similarity_metrics
                            sim_parts = [f"AST:{sim.ast_similarity:.0%}"]
                            if sim.embedding_similarity is not None:
                                sim_parts.append(f"CB:{sim.embedding_similarity:.0%}")
                            sim_info = f" [{', '.join(sim_parts)}]"
                        lines.append(
                            f"  {status} {strategy.value:<20} -> {candidate}{sim_info}"
                        )

        return "\n".join(lines)

    def save(self, filepath: Path) -> Path:
        """Save results to JSON."""
        filepath.parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)
        return filepath
