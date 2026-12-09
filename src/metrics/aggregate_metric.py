"""
Reusable Pipeline Metrics Module

Comprehensive metrics collection, analysis, and visualization for all pipeline types.
Provides unified interfaces for tracking, storing, and comparing results across pipelines.

Usage:
    # Initialize metrics collector
    collector = PipelineMetricsCollector(pipeline_name="baseline_pairwise")

    # Track individual results
    for result in generation_results:
        collector.add_generation_result(result)

    # Compute aggregate metrics
    summary = collector.compute_summary()

    # Save all results
    collector.save_all(output_dir)

    # Generate visualizations
    collector.create_visualizations(output_dir)
"""

__author__ = ["Janne Elias Gorsolke"]

import json
import numpy as np
import pandas as pd
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field, asdict
from collections import defaultdict
from datetime import datetime

from src.metrics.code_similarity import CodeSimilarityMetrics, compute_code_similarity

# Use standard logging
import logging

log = logging.getLogger(__name__)


# ==============================================================================
# Core Metric Containers


@dataclass
class GenerationResultMetrics:
    """Metrics for a single generation result."""

    # Identifiers
    source_name: Optional[str] = None
    target_name: str = ""
    strategy: str = ""

    # Timing
    generation_time_ms: float = 0.0
    retrieval_time_ms: float = 0.0

    # Code similarity
    similarity_metrics: Optional[CodeSimilarityMetrics] = None

    # Generation quality
    syntactically_correct: bool = False
    execution_successful: bool = False

    # Context metrics
    context_tokens: int = 0
    num_examples: int = 0
    retrieved_nodes_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        result = asdict(self)
        if self.similarity_metrics:
            result["similarity_metrics"] = self.similarity_metrics.to_dict()
        return result


@dataclass
class AggregateMetrics:
    """Aggregate metrics across multiple generations."""

    # Basic statistics
    total_generations: int = 0
    successful_generations: int = 0
    failed_generations: int = 0

    # Code similarity aggregates
    avg_ast_similarity: float = 0.0
    std_ast_similarity: float = 0.0
    median_ast_similarity: float = 0.0
    min_ast_similarity: float = 0.0
    max_ast_similarity: float = 0.0

    avg_char_similarity: float = 0.0
    std_char_similarity: float = 0.0

    avg_line_match_ratio: float = 0.0
    std_line_match_ratio: float = 0.0

    # Syntax correctness
    syntactic_success_rate: float = 0.0
    syntactic_success_count: int = 0

    # Performance metrics
    avg_generation_time_ms: float = 0.0
    total_generation_time_ms: float = 0.0
    avg_retrieval_time_ms: float = 0.0

    # Context statistics
    avg_context_tokens: float = 0.0
    avg_num_examples: float = 0.0
    avg_retrieved_nodes: float = 0.0

    # Cost tracking
    total_cost_usd: float = 0.0
    avg_cost_per_generation_usd: float = 0.0

    # Distribution quartiles
    ast_similarity_quartiles: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class PerEntityMetrics:
    """Metrics grouped by entity (target, source, strategy)."""

    entity_name: str = ""
    entity_type: str = ""  # "target", "source", "strategy"

    count: int = 0

    avg_ast_similarity: float = 0.0
    std_ast_similarity: float = 0.0
    avg_char_similarity: float = 0.0
    avg_line_match_ratio: float = 0.0

    syntactic_success_rate: float = 0.0
    avg_generation_time_ms: float = 0.0

    # Best and worst results
    best_ast_similarity: float = 0.0
    worst_ast_similarity: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ComparisonMetrics:
    """Metrics for comparing different approaches/strategies."""

    comparison_type: str = ""  # "strategy", "model", "context_size"
    groups: Dict[str, AggregateMetrics] = field(default_factory=dict)

    # Statistical tests
    significant_differences: List[Dict[str, Any]] = field(default_factory=list)

    # Rankings
    rankings_by_ast: List[Tuple[str, float]] = field(default_factory=list)
    rankings_by_time: List[Tuple[str, float]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        result = asdict(self)
        result["groups"] = {k: v.to_dict() for k, v in self.groups.items()}
        return result


# ==============================================================================
# Metrics Collector


class PipelineMetricsCollector:
    """
    Unified metrics collector for all pipeline types.

    Tracks individual results, computes aggregates, and provides
    comprehensive analysis and visualization capabilities.
    """

    def __init__(
        self,
        pipeline_name: str,
        run_id: Optional[str] = None,
    ):
        self.pipeline_name = pipeline_name
        self.run_id = run_id or datetime.now().strftime("%Y%m%d_%H%M%S")

        # Storage for individual results
        self.generation_results: List[GenerationResultMetrics] = []

        # Computed aggregates (cached)
        self._aggregate_metrics: Optional[AggregateMetrics] = None
        self._per_target_metrics: Dict[str, PerEntityMetrics] = {}
        self._per_source_metrics: Dict[str, PerEntityMetrics] = {}
        self._per_strategy_metrics: Dict[str, PerEntityMetrics] = {}

        # Configuration
        self.config: Dict[str, Any] = {}

    # ==========================================================================
    # Data Collection

    def add_generation_result(
        self,
        target_name: str,
        generated_code: str,
        ground_truth_code: str,
        source_name: Optional[str] = None,
        strategy: str = "default",
        generation_time_ms: float = 0.0,
        retrieval_time_ms: float = 0.0,
        context_tokens: int = 0,
        num_examples: int = 0,
        retrieved_nodes_count: int = 0,
        compute_similarity: bool = True,
        strip_imports: bool = True,
        strip_docstrings: bool = True,
        similarity_metrics: Optional[CodeSimilarityMetrics] = None,
    ) -> GenerationResultMetrics:
        """
        Add a single generation result with automatic similarity computation.

        Args:
            target_name: Name of the target ActionDesignator
            generated_code: Generated code
            ground_truth_code: Ground truth code
            source_name: Optional source AD name (for pairwise)
            strategy: Strategy used (e.g., "one_shot", "long_context", "rag_k5")
            generation_time_ms: Generation time in milliseconds
            retrieval_time_ms: Retrieval time in milliseconds
            context_tokens: Number of tokens in context
            num_examples: Number of examples provided
            retrieved_nodes_count: Number of nodes retrieved (for RAG)
            compute_similarity: Whether to compute similarity metrics
            strip_imports: Strip imports for similarity computation
            strip_docstrings: Strip docstrings for similarity computation
            similarity_metrics: Pre-computed similarity metrics (if provided, skips computation)

        Returns:
            GenerationResultMetrics with computed metrics
        """
        # Use pre-computed similarity metrics if provided, otherwise compute
        if similarity_metrics is None and compute_similarity:
            similarity_metrics = compute_code_similarity(
                original=ground_truth_code,
                reconstructed=generated_code,
                compute_embedding=False,
                strip_imports_flag=strip_imports,
                strip_docstrings_flag=strip_docstrings,
                strip_comments_flag=True,
            )

        # Create result object
        result = GenerationResultMetrics(
            source_name=source_name,
            target_name=target_name,
            strategy=strategy,
            generation_time_ms=generation_time_ms,
            retrieval_time_ms=retrieval_time_ms,
            similarity_metrics=similarity_metrics,
            syntactically_correct=(
                similarity_metrics.ast_parseable_reconstructed
                if similarity_metrics
                else False
            ),
            context_tokens=context_tokens,
            num_examples=num_examples,
            retrieved_nodes_count=retrieved_nodes_count,
        )

        self.generation_results.append(result)

        # Invalidate cached aggregates
        self._aggregate_metrics = None
        self._per_target_metrics = {}
        self._per_source_metrics = {}
        self._per_strategy_metrics = {}

        return result

    def add_result_from_existing(self, result: GenerationResultMetrics) -> None:
        """Add a pre-computed result object."""
        self.generation_results.append(result)

        # Invalidate caches
        self._aggregate_metrics = None
        self._per_target_metrics = {}
        self._per_source_metrics = {}
        self._per_strategy_metrics = {}

    # ==========================================================================
    # Aggregate Computation

    def compute_aggregate_metrics(self) -> AggregateMetrics:
        """Compute aggregate metrics across all results."""
        if self._aggregate_metrics is not None:
            return self._aggregate_metrics

        if not self.generation_results:
            return AggregateMetrics()

        # Extract all similarity scores
        ast_similarities = []
        char_similarities = []
        line_match_ratios = []
        syntactic_successes = []
        generation_times = []
        retrieval_times = []
        context_tokens_list = []
        num_examples_list = []
        retrieved_nodes_list = []

        for result in self.generation_results:
            if result.similarity_metrics:
                ast_similarities.append(result.similarity_metrics.ast_similarity)
                char_similarities.append(result.similarity_metrics.char_similarity)
                line_match_ratios.append(result.similarity_metrics.line_match_ratio)
                syntactic_successes.append(
                    1 if result.similarity_metrics.ast_parseable_reconstructed else 0
                )

            generation_times.append(result.generation_time_ms)
            retrieval_times.append(result.retrieval_time_ms)
            context_tokens_list.append(result.context_tokens)
            num_examples_list.append(result.num_examples)
            retrieved_nodes_list.append(result.retrieved_nodes_count)

        # Compute statistics
        total = len(self.generation_results)

        aggregate = AggregateMetrics(
            total_generations=total,
            successful_generations=len(ast_similarities),
            failed_generations=total - len(ast_similarities),
            # AST similarity
            avg_ast_similarity=np.mean(ast_similarities) if ast_similarities else 0.0,
            std_ast_similarity=np.std(ast_similarities) if ast_similarities else 0.0,
            median_ast_similarity=(
                np.median(ast_similarities) if ast_similarities else 0.0
            ),
            min_ast_similarity=np.min(ast_similarities) if ast_similarities else 0.0,
            max_ast_similarity=np.max(ast_similarities) if ast_similarities else 0.0,
            # Character similarity
            avg_char_similarity=(
                np.mean(char_similarities) if char_similarities else 0.0
            ),
            std_char_similarity=np.std(char_similarities) if char_similarities else 0.0,
            # Line match ratio
            avg_line_match_ratio=(
                np.mean(line_match_ratios) if line_match_ratios else 0.0
            ),
            std_line_match_ratio=(
                np.std(line_match_ratios) if line_match_ratios else 0.0
            ),
            # Syntactic correctness
            syntactic_success_rate=(
                sum(syntactic_successes) / len(syntactic_successes)
                if syntactic_successes
                else 0.0
            ),
            syntactic_success_count=sum(syntactic_successes),
            # Performance
            avg_generation_time_ms=(
                np.mean(generation_times) if generation_times else 0.0
            ),
            total_generation_time_ms=sum(generation_times),
            avg_retrieval_time_ms=np.mean(retrieval_times) if retrieval_times else 0.0,
            # Context
            avg_context_tokens=(
                np.mean(context_tokens_list) if context_tokens_list else 0.0
            ),
            avg_num_examples=np.mean(num_examples_list) if num_examples_list else 0.0,
            avg_retrieved_nodes=(
                np.mean(retrieved_nodes_list) if retrieved_nodes_list else 0.0
            ),
        )

        # Compute quartiles
        if ast_similarities:
            quartiles = np.percentile(ast_similarities, [25, 50, 75])
            aggregate.ast_similarity_quartiles = {
                "q1": float(quartiles[0]),
                "q2_median": float(quartiles[1]),
                "q3": float(quartiles[2]),
            }

        self._aggregate_metrics = aggregate
        return aggregate

    def compute_per_target_metrics(self) -> Dict[str, PerEntityMetrics]:
        """Compute metrics grouped by target ActionDesignator."""
        if self._per_target_metrics:
            return self._per_target_metrics

        return self._compute_per_entity_metrics("target")

    def compute_per_source_metrics(self) -> Dict[str, PerEntityMetrics]:
        """Compute metrics grouped by source ActionDesignator (for pairwise)."""
        if self._per_source_metrics:
            return self._per_source_metrics

        return self._compute_per_entity_metrics("source")

    def compute_per_strategy_metrics(self) -> Dict[str, PerEntityMetrics]:
        """Compute metrics grouped by strategy."""
        if self._per_strategy_metrics:
            return self._per_strategy_metrics

        return self._compute_per_entity_metrics("strategy")

    def _compute_per_entity_metrics(
        self, entity_type: str
    ) -> Dict[str, PerEntityMetrics]:
        """Generic per-entity metrics computation."""
        # Group results by entity
        entity_groups = defaultdict(list)

        for result in self.generation_results:
            if entity_type == "target":
                key = result.target_name
            elif entity_type == "source":
                key = result.source_name or "N/A"
            elif entity_type == "strategy":
                key = result.strategy
            else:
                continue

            entity_groups[key].append(result)

        # Compute metrics for each entity
        entity_metrics = {}

        for entity_name, results in entity_groups.items():
            ast_sims = []
            char_sims = []
            line_ratios = []
            syntactic = []
            gen_times = []

            for res in results:
                if res.similarity_metrics:
                    ast_sims.append(res.similarity_metrics.ast_similarity)
                    char_sims.append(res.similarity_metrics.char_similarity)
                    line_ratios.append(res.similarity_metrics.line_match_ratio)
                    syntactic.append(
                        1 if res.similarity_metrics.ast_parseable_reconstructed else 0
                    )
                gen_times.append(res.generation_time_ms)

            metrics = PerEntityMetrics(
                entity_name=entity_name,
                entity_type=entity_type,
                count=len(results),
                avg_ast_similarity=np.mean(ast_sims) if ast_sims else 0.0,
                std_ast_similarity=np.std(ast_sims) if ast_sims else 0.0,
                avg_char_similarity=np.mean(char_sims) if char_sims else 0.0,
                avg_line_match_ratio=np.mean(line_ratios) if line_ratios else 0.0,
                syntactic_success_rate=(
                    sum(syntactic) / len(syntactic) if syntactic else 0.0
                ),
                avg_generation_time_ms=np.mean(gen_times) if gen_times else 0.0,
                best_ast_similarity=max(ast_sims) if ast_sims else 0.0,
                worst_ast_similarity=min(ast_sims) if ast_sims else 0.0,
            )

            entity_metrics[entity_name] = metrics

        # Cache results
        if entity_type == "target":
            self._per_target_metrics = entity_metrics
        elif entity_type == "source":
            self._per_source_metrics = entity_metrics
        elif entity_type == "strategy":
            self._per_strategy_metrics = entity_metrics

        return entity_metrics

    # ==========================================================================
    # Analysis and Insights

    def identify_outliers(
        self, metric: str = "ast_similarity", threshold_std: float = 2.0
    ) -> List[GenerationResultMetrics]:
        """
        Identify outlier results based on standard deviations.

        Args:
            metric: Metric to analyze ('ast_similarity', 'char_similarity', etc.)
            threshold_std: Number of standard deviations for outlier detection

        Returns:
            List of outlier results
        """
        values = []
        for result in self.generation_results:
            if result.similarity_metrics:
                if metric == "ast_similarity":
                    values.append(result.similarity_metrics.ast_similarity)
                elif metric == "char_similarity":
                    values.append(result.similarity_metrics.char_similarity)
                elif metric == "line_match_ratio":
                    values.append(result.similarity_metrics.line_match_ratio)

        if not values:
            return []

        mean_val = np.mean(values)
        std_val = np.std(values)

        outliers = []
        for result in self.generation_results:
            if result.similarity_metrics:
                if metric == "ast_similarity":
                    val = result.similarity_metrics.ast_similarity
                elif metric == "char_similarity":
                    val = result.similarity_metrics.char_similarity
                elif metric == "line_match_ratio":
                    val = result.similarity_metrics.line_match_ratio
                else:
                    continue

                if abs(val - mean_val) > threshold_std * std_val:
                    outliers.append(result)

        return outliers

    def get_top_performers(
        self, n: int = 10, by_metric: str = "ast_similarity"
    ) -> List[GenerationResultMetrics]:
        """Get top N performing results by metric."""

        def get_metric_value(result: GenerationResultMetrics) -> float:
            if not result.similarity_metrics:
                return 0.0
            if by_metric == "ast_similarity":
                return result.similarity_metrics.ast_similarity
            elif by_metric == "char_similarity":
                return result.similarity_metrics.char_similarity
            elif by_metric == "line_match_ratio":
                return result.similarity_metrics.line_match_ratio
            return 0.0

        sorted_results = sorted(
            self.generation_results, key=get_metric_value, reverse=True
        )

        return sorted_results[:n]

    def get_worst_performers(
        self, n: int = 10, by_metric: str = "ast_similarity"
    ) -> List[GenerationResultMetrics]:
        """Get bottom N performing results by metric."""

        def get_metric_value(result: GenerationResultMetrics) -> float:
            if not result.similarity_metrics:
                return 0.0
            if by_metric == "ast_similarity":
                return result.similarity_metrics.ast_similarity
            elif by_metric == "char_similarity":
                return result.similarity_metrics.char_similarity
            elif by_metric == "line_match_ratio":
                return result.similarity_metrics.line_match_ratio
            return 0.0

        sorted_results = sorted(
            self.generation_results, key=get_metric_value, reverse=False
        )

        return sorted_results[:n]

    def generate_insights(self) -> Dict[str, Any]:
        """Generate automated insights from src.metrics."""
        aggregate = self.compute_aggregate_metrics()
        per_target = self.compute_per_target_metrics()
        per_strategy = self.compute_per_strategy_metrics()

        insights = {
            "overall_quality": self._assess_overall_quality(aggregate),
            "best_targets": self._find_best_entities(per_target),
            "worst_targets": self._find_worst_entities(per_target),
            "best_strategies": self._find_best_entities(per_strategy),
            "performance_bottlenecks": self._identify_bottlenecks(aggregate),
            "recommendations": self._generate_recommendations(aggregate),
        }

        return insights

    def _assess_overall_quality(self, aggregate: AggregateMetrics) -> str:
        """Assess overall generation quality."""
        avg_ast = aggregate.avg_ast_similarity

        if avg_ast >= 0.9:
            return "Excellent - Very high similarity to ground truth"
        elif avg_ast >= 0.75:
            return "Good - High similarity with minor differences"
        elif avg_ast >= 0.6:
            return "Moderate - Noticeable differences but structurally similar"
        elif avg_ast >= 0.4:
            return "Poor - Significant structural differences"
        else:
            return "Very Poor - Low structural similarity"

    def _find_best_entities(
        self, entity_metrics: Dict[str, PerEntityMetrics], top_n: int = 5
    ) -> List[Dict[str, Any]]:
        """Find best performing entities."""
        sorted_entities = sorted(
            entity_metrics.items(), key=lambda x: x[1].avg_ast_similarity, reverse=True
        )

        return [
            {
                "name": name,
                "avg_ast_similarity": metrics.avg_ast_similarity,
                "count": metrics.count,
            }
            for name, metrics in sorted_entities[:top_n]
        ]

    def _find_worst_entities(
        self, entity_metrics: Dict[str, PerEntityMetrics], bottom_n: int = 5
    ) -> List[Dict[str, Any]]:
        """Find worst performing entities."""
        sorted_entities = sorted(
            entity_metrics.items(), key=lambda x: x[1].avg_ast_similarity, reverse=False
        )

        return [
            {
                "name": name,
                "avg_ast_similarity": metrics.avg_ast_similarity,
                "count": metrics.count,
            }
            for name, metrics in sorted_entities[:bottom_n]
        ]

    def _identify_bottlenecks(self, aggregate: AggregateMetrics) -> List[str]:
        """Identify performance bottlenecks."""
        bottlenecks = []

        if aggregate.avg_generation_time_ms > 10000:  # > 10s
            bottlenecks.append(
                "High generation time - consider faster model or caching"
            )

        if aggregate.avg_retrieval_time_ms > 2000:  # > 2s
            bottlenecks.append(
                "High retrieval time - optimize indexing or reduce search space"
            )

        if aggregate.syntactic_success_rate < 0.8:
            bottlenecks.append(
                "Low syntactic success rate - improve prompt engineering or examples"
            )

        if aggregate.total_cost_usd > 10.0:
            bottlenecks.append("High costs - consider more efficient model or caching")

        return bottlenecks

    def _generate_recommendations(self, aggregate: AggregateMetrics) -> List[str]:
        """Generate improvement recommendations."""
        recommendations = []

        if aggregate.avg_ast_similarity < 0.7:
            recommendations.append(
                "Consider increasing number of examples or improving retrieval"
            )

        if aggregate.std_ast_similarity > 0.2:
            recommendations.append(
                "High variance detected - investigate inconsistent generations"
            )

        if aggregate.syntactic_success_rate < 0.9:
            recommendations.append(
                "Improve syntactic correctness with better prompt templates"
            )

        return recommendations

    # ==========================================================================
    # Persistence

    def save_all(self, output_dir: Path) -> None:
        """Save all metrics to JSON files."""
        output_dir.mkdir(parents=True, exist_ok=True)

        print(f" Saving metrics to {output_dir}")

        # Save aggregate metrics
        aggregate = self.compute_aggregate_metrics()
        with open(output_dir / "aggregate_metrics.json", "w") as f:
            json.dump(aggregate.to_dict(), f, indent=2)

        # Save per-target metrics
        per_target = self.compute_per_target_metrics()
        with open(output_dir / "per_target_metrics.json", "w") as f:
            json.dump({k: v.to_dict() for k, v in per_target.items()}, f, indent=2)

        # Save per-source metrics (if applicable)
        if any(r.source_name for r in self.generation_results):
            per_source = self.compute_per_source_metrics()
            with open(output_dir / "per_source_metrics.json", "w") as f:
                json.dump({k: v.to_dict() for k, v in per_source.items()}, f, indent=2)

        # Save per-strategy metrics
        per_strategy = self.compute_per_strategy_metrics()
        with open(output_dir / "per_strategy_metrics.json", "w") as f:
            json.dump({k: v.to_dict() for k, v in per_strategy.items()}, f, indent=2)

        # Save detailed individual results
        with open(output_dir / "detailed_results.json", "w") as f:
            json.dump([r.to_dict() for r in self.generation_results], f, indent=2)

        # Save insights
        insights = self.generate_insights()
        with open(output_dir / "insights.json", "w") as f:
            json.dump(insights, f, indent=2)

        # Save outliers
        outliers = self.identify_outliers()
        with open(output_dir / "outliers.json", "w") as f:
            json.dump([r.to_dict() for r in outliers], f, indent=2)

        # Create summary report
        self._save_summary_report(output_dir, aggregate, insights)

        print(f" Metrics saved to {output_dir}")

    def _save_summary_report(
        self, output_dir: Path, aggregate: AggregateMetrics, insights: Dict[str, Any]
    ) -> None:
        """Generate a human-readable summary report."""
        report = f"""
# Pipeline Metrics Summary
**Pipeline**: {self.pipeline_name}
**Run ID**: {self.run_id}
**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Overview
- Total Generations: {aggregate.total_generations}
- Successful: {aggregate.successful_generations}
- Failed: {aggregate.failed_generations}

## Quality Metrics
- **Average AST Similarity**: {aggregate.avg_ast_similarity:.4f} (± {aggregate.std_ast_similarity:.4f})
- **Median AST Similarity**: {aggregate.median_ast_similarity:.4f}
- **Range**: [{aggregate.min_ast_similarity:.4f}, {aggregate.max_ast_similarity:.4f}]
- **Syntactic Success Rate**: {aggregate.syntactic_success_rate:.2%}

## Character & Line Metrics
- **Average Character Similarity**: {aggregate.avg_char_similarity:.4f}
- **Average Line Match Ratio**: {aggregate.avg_line_match_ratio:.4f}

## Performance
- **Average Generation Time**: {aggregate.avg_generation_time_ms:.2f} ms
- **Total Generation Time**: {aggregate.total_generation_time_ms:.2f} ms
- **Average Retrieval Time**: {aggregate.avg_retrieval_time_ms:.2f} ms

## Context & Cost
- **Average Context Tokens**: {aggregate.avg_context_tokens:.0f}
- **Average Examples Used**: {aggregate.avg_num_examples:.1f}
- **Total Cost**: ${aggregate.total_cost_usd:.4f}
- **Average Cost per Generation**: ${aggregate.avg_cost_per_generation_usd:.6f}

## Assessment
{insights['overall_quality']}

## Recommendations
"""
        for rec in insights.get("recommendations", []):
            report += f"- {rec}\n"

        report += "\n## Performance Issues\n"
        for issue in insights.get("performance_bottlenecks", []):
            report += f"- {issue}\n"

        with open(output_dir / "summary_report.md", "w") as f:
            f.write(report)

    def to_dataframe(self) -> pd.DataFrame:
        """Convert results to pandas DataFrame for analysis."""
        data = []
        for result in self.generation_results:
            row = {
                "target_name": result.target_name,
                "source_name": result.source_name,
                "strategy": result.strategy,
                "generation_time_ms": result.generation_time_ms,
                "retrieval_time_ms": result.retrieval_time_ms,
                "context_tokens": result.context_tokens,
                "num_examples": result.num_examples,
                "retrieved_nodes_count": result.retrieved_nodes_count,
            }

            if result.similarity_metrics:
                row.update(
                    {
                        "ast_similarity": result.similarity_metrics.ast_similarity,
                        "char_similarity": result.similarity_metrics.char_similarity,
                        "line_match_ratio": result.similarity_metrics.line_match_ratio,
                        "syntactically_correct": result.similarity_metrics.ast_parseable_reconstructed,
                    }
                )

            data.append(row)

        return pd.DataFrame(data)

    def save_csv(self, output_path: Path) -> None:
        """Save results as CSV file."""
        df = self.to_dataframe()
        df.to_csv(output_path, index=False)
        print(f" CSV saved to {output_path}")
