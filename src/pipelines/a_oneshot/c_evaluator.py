"""
Evaluator for OneShot One-Shot Pipeline

Evaluates generated ActionDesignators against ground truth using code similarity metrics.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any
import json
from pathlib import Path

from src._global.base_classes.evaluator import Evaluator, EvaluationResult
from src._global.base_classes.metadata import ComponentMetadata
from src.pipelines.a_oneshot.b_querier import OneShotQueryResult
from src.metrics.code_similarity import compute_code_similarity, CodeSimilarityMetrics
from src.metrics.aggregate_metric import PipelineMetricsCollector
from src.pipelines.d_hybrid_graph_rag.ad_generation.utils import (
    ConceptKeywordMatcher,
    analyze_framework_utilization,
)
from src.pipelines.d_hybrid_graph_rag.ad_generation.metrics import (
    FrameworkUtilizationMetrics,
)


@dataclass
class PairEvaluation:
    """Evaluation of a single source->target generation."""

    source_name: str
    target_name: str
    similarity_metrics: CodeSimilarityMetrics
    generation_time_ms: float
    concept_precision: float = 0.0
    concept_recall: float = 0.0
    concept_f1: float = 0.0
    framework_metrics: FrameworkUtilizationMetrics = None
    # Code and configuration
    generated_code: str = ""
    ground_truth_code: str = ""
    model_used: str = ""
    prompt: str = ""


@dataclass
class OneShotEvalResult(EvaluationResult):
    """Result of evaluating all pairwise generations."""

    pair_evaluations: List[PairEvaluation] = field(default_factory=list)
    total_pairs: int = 0

    # Aggregate metrics
    avg_ast_similarity: float = 0.0
    avg_char_similarity: float = 0.0
    avg_line_match_ratio: float = 0.0
    avg_codebert_similarity: float = 0.0
    syntactically_correct_count: int = 0
    syntactically_correct_rate: float = 0.0

    # Concept overlap metrics
    avg_concept_precision: float = 0.0
    avg_concept_recall: float = 0.0
    avg_concept_f1: float = 0.0

    # Framework scoring
    avg_framework_score: float = 0.0

    # Per-target analysis (how well each AD was generated across all sources)
    per_target_metrics: Dict[str, Dict[str, float]] = field(default_factory=dict)

    # Per-source analysis (how well each AD serves as an example)
    per_source_metrics: Dict[str, Dict[str, float]] = field(default_factory=dict)

    # Comprehensive metrics collector
    metrics_collector: PipelineMetricsCollector = None

    @property
    def body(self) -> Dict[str, Any]:
        return {
            "total_pairs": self.total_pairs,
            "aggregate_metrics": {
                "avg_ast_similarity": round(self.avg_ast_similarity, 4),
                "avg_char_similarity": round(self.avg_char_similarity, 4),
                "avg_line_match_ratio": round(self.avg_line_match_ratio, 4),
                "avg_codebert_similarity": round(self.avg_codebert_similarity, 4),
                "syntactically_correct_rate": round(self.syntactically_correct_rate, 4),
                "avg_concept_precision": round(self.avg_concept_precision, 4),
                "avg_concept_recall": round(self.avg_concept_recall, 4),
                "avg_concept_f1": round(self.avg_concept_f1, 4),
                "avg_framework_score": round(self.avg_framework_score, 4),
            },
            "per_target_summary": {
                target: {
                    "avg_ast_similarity": round(metrics["avg_ast_similarity"], 4),
                    "avg_char_similarity": round(metrics["avg_char_similarity"], 4),
                }
                for target, metrics in self.per_target_metrics.items()
            },
            "per_source_summary": {
                source: {
                    "avg_ast_similarity": round(metrics["avg_ast_similarity"], 4),
                    "avg_char_similarity": round(metrics["avg_char_similarity"], 4),
                }
                for source, metrics in self.per_source_metrics.items()
            },
        }

    def save(self, path: str) -> None:
        """Save evaluation results to files in the results/ subdirectory."""
        path_obj = Path(path)
        # Save everything in results/ subdirectory
        results_dir = path_obj.parent / "results"
        results_dir.mkdir(parents=True, exist_ok=True)

        # Save aggregate summary
        summary_path = results_dir / "evaluation_summary.json"
        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump(self.body, f, indent=2)

        # Save detailed pair evaluations
        detailed_path = results_dir / "detailed_evaluations.json"
        detailed_data = []

        for eval_result in self.pair_evaluations:
            detailed_data.append(
                {
                    "source": eval_result.source_name,
                    "target": eval_result.target_name,
                    "configuration": {
                        "model_used": eval_result.model_used,
                        "generation_time_ms": eval_result.generation_time_ms,
                    },
                    "metrics": {
                        "ast_similarity": eval_result.similarity_metrics.ast_similarity,
                        "char_similarity": eval_result.similarity_metrics.char_similarity,
                        "line_match_ratio": eval_result.similarity_metrics.line_match_ratio,
                        "exact_match": eval_result.similarity_metrics.exact_match,
                        "ast_parseable_original": eval_result.similarity_metrics.ast_parseable_original,
                        "ast_parseable_reconstructed": eval_result.similarity_metrics.ast_parseable_reconstructed,
                        "codebert_similarity": eval_result.similarity_metrics.codebert_similarity,
                        "added_lines": eval_result.similarity_metrics.added_lines,
                        "removed_lines": eval_result.similarity_metrics.removed_lines,
                    },
                    "concept_overlap": {
                        "precision": eval_result.concept_precision,
                        "recall": eval_result.concept_recall,
                        "f1": eval_result.concept_f1,
                    },
                    "generated_code": eval_result.generated_code,
                    "ground_truth_code": eval_result.ground_truth_code,
                    "prompt": eval_result.prompt,
                }
            )

        with open(detailed_path, "w", encoding="utf-8") as f:
            json.dump(detailed_data, f, indent=2)

        # Save per-target analysis
        per_target_path = results_dir / "per_target_analysis.json"
        with open(per_target_path, "w", encoding="utf-8") as f:
            json.dump(self.per_target_metrics, f, indent=2)

        # Save per-source analysis
        per_source_path = results_dir / "per_source_analysis.json"
        with open(per_source_path, "w", encoding="utf-8") as f:
            json.dump(self.per_source_metrics, f, indent=2)

        print(f"Saved evaluation results to {results_dir}")

        # Print summary
        print("\n=== EVALUATION SUMMARY ===")
        print(f"Total pairs evaluated: {self.total_pairs}")
        print(f"Avg AST similarity: {self.avg_ast_similarity:.4f}")
        print(f"Avg character similarity: {self.avg_char_similarity:.4f}")
        print(f"Syntactically correct rate: {self.syntactically_correct_rate:.4f}")


class OneShotEvaluator(Evaluator):
    """
    Evaluator for pairwise one-shot generation results.

    Computes code similarity metrics for each generated ActionDesignator
    and aggregates results across all pairs.
    """

    def __init__(self):
        self.config = {}
        # Initialize concept matcher
        self.concept_matcher = ConceptKeywordMatcher.get_instance()

    def run(self, input: OneShotQueryResult) -> OneShotEvalResult:
        """
        Evaluate all generated ActionDesignators against ground truth.

        Args:
            input: Query results with generated code

        Returns:
            OneShotEvalResult with comprehensive evaluation metrics
        """
        print(f"Evaluating {input.total_generations} generated ActionDesignators...")

        # Initialize metrics collector
        metrics_collector = PipelineMetricsCollector(
            pipeline_name="pairwise",
            run_id=None,  # Will be set by run manager
        )

        pair_evaluations = []
        syntactically_correct = 0

        codebert_similarities = []
        concept_precisions = []
        concept_recalls = []
        concept_f1s = []
        framework_scores = []

        # Evaluate each pair
        for gen_result in input.generation_results:
            similarity = compute_code_similarity(
                original=gen_result.ground_truth_code,
                reconstructed=gen_result.generated_code,
                compute_embedding=False,
                compute_codebert=True,  # Enable CodeBERT semantic similarity
                strip_imports_flag=True,
                strip_docstrings_flag=True,
                strip_comments_flag=True,
            )

            # Compute concept overlap
            concept_overlap = self.concept_matcher.compute_concept_overlap(
                gen_result.generated_code,
                gen_result.ground_truth_code,
            )

            # Compute framework utilization score
            fw_metrics = analyze_framework_utilization(
                gen_result.generated_code,
                gen_result.ground_truth_code,
            )
            framework_scores.append(fw_metrics.framework_score)

            pair_evaluations.append(
                PairEvaluation(
                    source_name=gen_result.source_name,
                    target_name=gen_result.target_name,
                    similarity_metrics=similarity,
                    generation_time_ms=gen_result.generation_time_ms,
                    concept_precision=concept_overlap["precision"],
                    concept_recall=concept_overlap["recall"],
                    concept_f1=concept_overlap["f1"],
                    framework_metrics=fw_metrics,
                    generated_code=gen_result.generated_code,
                    ground_truth_code=gen_result.ground_truth_code,
                    model_used=gen_result.model_used,
                    prompt=gen_result.prompt,
                )
            )

            # Track concept metrics
            codebert_similarities.append(similarity.codebert_similarity or 0.0)
            concept_precisions.append(concept_overlap["precision"])
            concept_recalls.append(concept_overlap["recall"])
            concept_f1s.append(concept_overlap["f1"])

            # Add to metrics collector
            metrics_collector.add_generation_result(
                target_name=gen_result.target_name,
                generated_code=gen_result.generated_code,
                ground_truth_code=gen_result.ground_truth_code,
                source_name=gen_result.source_name,
                strategy="oneshot",
                generation_time_ms=gen_result.generation_time_ms,
                retrieval_time_ms=0.0,  # No retrieval in pairwise
                context_tokens=0,  # Would need to track from querier
                num_examples=1,  # One source example per generation
                retrieved_nodes_count=0,
                compute_similarity=False,  # Already computed
                similarity_metrics=similarity,  # Pass pre-computed metrics
            )

            if similarity.ast_parseable_reconstructed:
                syntactically_correct += 1

        # Compute aggregate metrics
        total_pairs = len(pair_evaluations)
        avg_ast = (
            sum(e.similarity_metrics.ast_similarity for e in pair_evaluations)
            / total_pairs
        )
        avg_char = (
            sum(e.similarity_metrics.char_similarity for e in pair_evaluations)
            / total_pairs
        )
        avg_line = (
            sum(e.similarity_metrics.line_match_ratio for e in pair_evaluations)
            / total_pairs
        )

        # Compute per-target metrics (how well each AD was generated)
        per_target = self._compute_per_target_metrics(pair_evaluations)

        # Compute per-source metrics (how well each AD serves as example)
        per_source = self._compute_per_source_metrics(pair_evaluations)

        result = OneShotEvalResult(
            pair_evaluations=pair_evaluations,
            total_pairs=total_pairs,
            avg_ast_similarity=avg_ast,
            avg_char_similarity=avg_char,
            avg_line_match_ratio=avg_line,
            avg_codebert_similarity=(
                sum(codebert_similarities) / len(codebert_similarities)
                if codebert_similarities
                else 0
            ),
            syntactically_correct_count=syntactically_correct,
            syntactically_correct_rate=(
                syntactically_correct / total_pairs if total_pairs > 0 else 0.0
            ),
            avg_concept_precision=(
                sum(concept_precisions) / len(concept_precisions)
                if concept_precisions
                else 0
            ),
            avg_concept_recall=(
                sum(concept_recalls) / len(concept_recalls) if concept_recalls else 0
            ),
            avg_concept_f1=(sum(concept_f1s) / len(concept_f1s) if concept_f1s else 0),
            avg_framework_score=(
                sum(framework_scores) / len(framework_scores) if framework_scores else 0
            ),
            per_target_metrics=per_target,
            per_source_metrics=per_source,
            metrics_collector=metrics_collector,
        )

        print(f"Evaluation complete: Avg AST similarity = {avg_ast:.4f}")
        return result

    def _compute_per_target_metrics(
        self, evaluations: List[PairEvaluation]
    ) -> Dict[str, Dict[str, float]]:
        """Compute average metrics for each target AD across all sources."""
        targets = {}

        for eval_result in evaluations:
            target = eval_result.target_name
            if target not in targets:
                targets[target] = {
                    "ast_similarities": [],
                    "char_similarities": [],
                    "line_match_ratios": [],
                    "syntactic_success": [],
                    "concept_precisions": [],
                    "concept_recalls": [],
                    "concept_f1s": [],
                }

            targets[target]["ast_similarities"].append(
                eval_result.similarity_metrics.ast_similarity
            )
            targets[target]["char_similarities"].append(
                eval_result.similarity_metrics.char_similarity
            )
            targets[target]["line_match_ratios"].append(
                eval_result.similarity_metrics.line_match_ratio
            )
            targets[target]["syntactic_success"].append(
                1 if eval_result.similarity_metrics.ast_parseable_reconstructed else 0
            )
            targets[target]["concept_precisions"].append(eval_result.concept_precision)
            targets[target]["concept_recalls"].append(eval_result.concept_recall)
            targets[target]["concept_f1s"].append(eval_result.concept_f1)

        # Compute averages
        per_target_metrics = {}
        for target, data in targets.items():
            count = len(data["ast_similarities"])
            per_target_metrics[target] = {
                "avg_ast_similarity": sum(data["ast_similarities"]) / count,
                "avg_char_similarity": sum(data["char_similarities"]) / count,
                "avg_line_match_ratio": sum(data["line_match_ratios"]) / count,
                "syntactic_success_rate": sum(data["syntactic_success"]) / count,
                "avg_concept_precision": sum(data["concept_precisions"]) / count,
                "avg_concept_recall": sum(data["concept_recalls"]) / count,
                "avg_concept_f1": sum(data["concept_f1s"]) / count,
                "num_sources": count,
            }

        return per_target_metrics

    def _compute_per_source_metrics(
        self, evaluations: List[PairEvaluation]
    ) -> Dict[str, Dict[str, float]]:
        """Compute average metrics for each source AD (as an example)."""
        sources = {}

        for eval_result in evaluations:
            source = eval_result.source_name
            if source not in sources:
                sources[source] = {
                    "ast_similarities": [],
                    "char_similarities": [],
                    "line_match_ratios": [],
                    "syntactic_success": [],
                    "concept_precisions": [],
                    "concept_recalls": [],
                    "concept_f1s": [],
                }

            sources[source]["ast_similarities"].append(
                eval_result.similarity_metrics.ast_similarity
            )
            sources[source]["char_similarities"].append(
                eval_result.similarity_metrics.char_similarity
            )
            sources[source]["line_match_ratios"].append(
                eval_result.similarity_metrics.line_match_ratio
            )
            sources[source]["syntactic_success"].append(
                1 if eval_result.similarity_metrics.ast_parseable_reconstructed else 0
            )
            sources[source]["concept_precisions"].append(eval_result.concept_precision)
            sources[source]["concept_recalls"].append(eval_result.concept_recall)
            sources[source]["concept_f1s"].append(eval_result.concept_f1)

        # Compute averages
        per_source_metrics = {}
        for source, data in sources.items():
            count = len(data["ast_similarities"])
            per_source_metrics[source] = {
                "avg_ast_similarity": sum(data["ast_similarities"]) / count,
                "avg_char_similarity": sum(data["char_similarities"]) / count,
                "avg_line_match_ratio": sum(data["line_match_ratios"]) / count,
                "syntactic_success_rate": sum(data["syntactic_success"]) / count,
                "avg_concept_precision": sum(data["concept_precisions"]) / count,
                "avg_concept_recall": sum(data["concept_recalls"]) / count,
                "avg_concept_f1": sum(data["concept_f1s"]) / count,
                "num_targets": count,
            }

        return per_source_metrics

    def get_metadata(self) -> ComponentMetadata:
        """Return metadata about evaluation."""
        metadata = ComponentMetadata(
            component_name="OneShotEvaluator",
            component_type="evaluator",
            config=self.config,
        )
        return metadata
