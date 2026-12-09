"""
Evaluator for Long Context Pipeline

Evaluates generated ActionDesignators against ground truth using code similarity metrics.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any
import json
from pathlib import Path

from src._global.base_classes.evaluator import Evaluator, EvaluationResult
from src._global.base_classes.metadata import ComponentMetadata
from src.pipelines.b_nshot.b_querier import (
    NShotQueryResult,
    NShotGenerationResult,
)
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
class TaskEvaluation:
    """Evaluation of a single target generation."""

    target_name: str
    similarity_metrics: CodeSimilarityMetrics
    generation_time_ms: float
    context_size: int
    concept_precision: float = 0.0
    concept_recall: float = 0.0
    concept_f1: float = 0.0
    framework_metrics: FrameworkUtilizationMetrics = None
    # Code and configuration
    generated_code: str = ""
    ground_truth_code: str = ""
    model_used: str = ""
    context_example_names: List[str] = field(default_factory=list)
    prompt: str = ""


@dataclass
class NShotEvalResult(EvaluationResult):
    """Result of evaluating all long context generations."""

    task_evaluations: List[TaskEvaluation] = field(default_factory=list)
    total_tasks: int = 0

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

    # Per-target metrics
    per_target_metrics: Dict[str, Dict[str, float]] = field(default_factory=dict)

    # Comprehensive metrics collector
    metrics_collector: PipelineMetricsCollector = None

    @property
    def body(self) -> Dict[str, Any]:
        return {
            "total_tasks": self.total_tasks,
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
            "per_target_metrics": {
                target: {k: round(v, 4) for k, v in metrics.items()}
                for target, metrics in self.per_target_metrics.items()
            },
        }

    def save(self, path: str) -> None:
        """Save evaluation results to files in the results/ subdirectory."""
        path_obj = Path(path)
        # Save everything in results/ subdirectory
        results_dir = path_obj.parent / "results"
        results_dir.mkdir(parents=True, exist_ok=True)

        # Save summary
        summary_path = results_dir / "evaluation_summary.json"
        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump(self.body, f, indent=2)

        # Save detailed evaluations
        detailed_path = results_dir / "detailed_evaluations.json"
        detailed_data = []

        for eval_result in self.task_evaluations:
            detailed_data.append(
                {
                    "target": eval_result.target_name,
                    "configuration": {
                        "model_used": eval_result.model_used,
                        "context_size": eval_result.context_size,
                        "context_example_names": eval_result.context_example_names,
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

        # Create individual folders for each action designator
        for eval_result in self.task_evaluations:
            target_dir = results_dir / eval_result.target_name
            target_dir.mkdir(parents=True, exist_ok=True)

            # Save generated code
            generated_path = target_dir / "generated.py"
            with open(generated_path, "w", encoding="utf-8") as f:
                f.write(eval_result.generated_code)

            # Save ground truth code
            ground_truth_path = target_dir / "ground_truth.py"
            with open(ground_truth_path, "w", encoding="utf-8") as f:
                f.write(eval_result.ground_truth_code)

            # Save metrics
            metrics_data = {
                "target_name": eval_result.target_name,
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
                "configuration": {
                    "model_used": eval_result.model_used,
                    "context_size": eval_result.context_size,
                    "context_example_names": eval_result.context_example_names,
                    "generation_time_ms": eval_result.generation_time_ms,
                },
            }
            metrics_path = target_dir / "metrics.json"
            with open(metrics_path, "w", encoding="utf-8") as f:
                json.dump(metrics_data, f, indent=2)

            # Save prompt
            prompt_path = target_dir / "prompt.txt"
            with open(prompt_path, "w", encoding="utf-8") as f:
                f.write(eval_result.prompt)

        print(f"Saved evaluation results to {results_dir}")
        print(
            f"Created individual folders for {len(self.task_evaluations)} action designators"
        )

        # Print summary
        print("\n=== EVALUATION SUMMARY ===")
        print(f"Total tasks evaluated: {self.total_tasks}")
        print(f"Avg AST similarity: {self.avg_ast_similarity:.4f}")
        print(f"Avg character similarity: {self.avg_char_similarity:.4f}")
        print(f"Syntactically correct rate: {self.syntactically_correct_rate:.4f}")


class NShotEvaluator(Evaluator):
    """
    Evaluator for long context generation results.

    Computes code similarity metrics for each generated ActionDesignator.
    """

    def __init__(self):
        self.config = {}
        # Initialize concept matcher
        self.concept_matcher = ConceptKeywordMatcher.get_instance()

    def run(self, input: NShotQueryResult) -> NShotEvalResult:
        """
        Evaluate all generated ActionDesignators against ground truth.

        Args:
            input: Query results with generated code

        Returns:
            NShotEvalResult with comprehensive evaluation metrics
        """
        print(f"Evaluating {input.total_generations} generated ActionDesignators...")

        # Initialize metrics collector
        metrics_collector = PipelineMetricsCollector(
            pipeline_name="n_shot",
            run_id=None,  # Will be set by run manager
        )

        task_evaluations = []
        syntactically_correct = 0

        codebert_similarities = []
        concept_precisions = []
        concept_recalls = []
        concept_f1s = []
        framework_scores = []

        # Evaluate each task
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

            task_evaluations.append(
                TaskEvaluation(
                    target_name=gen_result.target_name,
                    similarity_metrics=similarity,
                    generation_time_ms=gen_result.generation_time_ms,
                    context_size=gen_result.context_size,
                    concept_precision=concept_overlap["precision"],
                    concept_recall=concept_overlap["recall"],
                    concept_f1=concept_overlap["f1"],
                    framework_metrics=fw_metrics,
                    generated_code=gen_result.generated_code,
                    ground_truth_code=gen_result.ground_truth_code,
                    model_used=gen_result.model_used,
                    context_example_names=gen_result.context_example_names,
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
                source_name=None,  # No specific source in long context
                strategy="long_context",
                generation_time_ms=gen_result.generation_time_ms,
                retrieval_time_ms=0.0,  # No retrieval in long context
                context_tokens=gen_result.context_size,
                num_examples=gen_result.context_size,
                retrieved_nodes_count=0,
                compute_similarity=False,  # Already computed
                similarity_metrics=similarity,  # Pass pre-computed metrics
            )

            if similarity.ast_parseable_reconstructed:
                syntactically_correct += 1

        # Compute aggregate metrics
        total_tasks = len(task_evaluations)
        avg_ast = (
            sum(e.similarity_metrics.ast_similarity for e in task_evaluations)
            / total_tasks
        )
        avg_char = (
            sum(e.similarity_metrics.char_similarity for e in task_evaluations)
            / total_tasks
        )
        avg_line = (
            sum(e.similarity_metrics.line_match_ratio for e in task_evaluations)
            / total_tasks
        )

        # Create per-target metrics
        per_target = {
            eval_result.target_name: {
                "ast_similarity": eval_result.similarity_metrics.ast_similarity,
                "char_similarity": eval_result.similarity_metrics.char_similarity,
                "line_match_ratio": eval_result.similarity_metrics.line_match_ratio,
                "codebert_similarity": eval_result.similarity_metrics.codebert_similarity,
                "syntactically_correct": eval_result.similarity_metrics.ast_parseable_reconstructed,
                "generation_time_ms": eval_result.generation_time_ms,
                "concept_precision": eval_result.concept_precision,
                "concept_recall": eval_result.concept_recall,
                "concept_f1": eval_result.concept_f1,
            }
            for eval_result in task_evaluations
        }

        result = NShotEvalResult(
            task_evaluations=task_evaluations,
            total_tasks=total_tasks,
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
                syntactically_correct / total_tasks if total_tasks > 0 else 0.0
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
            metrics_collector=metrics_collector,
        )

        print(f"Evaluation complete: Avg AST similarity = {avg_ast:.4f}")
        return result

    def get_metadata(self) -> ComponentMetadata:
        """Return metadata about evaluation."""
        metadata = ComponentMetadata(
            component_name="NShotEvaluator",
            component_type="evaluator",
            config=self.config,
        )
        return metadata
