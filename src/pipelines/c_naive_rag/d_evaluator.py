"""
Evaluator for Naive RAG Pipeline

Evaluates generated ActionDesignators using code similarity metrics
and RAG-specific retrieval metrics.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any
from pathlib import Path
import json

from src._global.base_classes.abstract.pipeline_component import PipelineResult
from src._global.base_classes.metadata import ComponentMetadata
from src.pipelines.c_naive_rag.c_querier import NaiveRAGQueryResult
from src.metrics.code_similarity import compute_code_similarity
from src.pipelines.d_hybrid_graph_rag.ad_generation.utils import (
    ConceptKeywordMatcher,
    analyze_framework_utilization,
)


@dataclass
class RetrievalMetrics:
    """Metrics for retrieval quality."""

    avg_retrieval_time_ms: float
    avg_similarity_score: float
    avg_chunks_retrieved: float
    retrieval_by_source_type: Dict[str, int]


@dataclass
class NaiveRAGEvalResult(PipelineResult):
    """Result of evaluating naive RAG generations."""

    # Code similarity metrics
    avg_ast_similarity: float = 0.0
    avg_char_similarity: float = 0.0
    avg_line_match_ratio: float = 0.0
    avg_codebert_similarity: float = 0.0
    syntactic_correctness_rate: float = 0.0

    # Concept overlap metrics
    avg_concept_precision: float = 0.0
    avg_concept_recall: float = 0.0
    avg_concept_f1: float = 0.0

    # Framework scoring
    avg_framework_score: float = 0.0

    # Retrieval metrics
    retrieval_metrics: RetrievalMetrics = None

    # Per-target analysis
    per_target_metrics: Dict[str, Dict[str, float]] = field(default_factory=dict)

    # Per-source-type ablation analysis
    per_source_type_metrics: Dict[str, Dict[str, float]] = field(default_factory=dict)

    # Detailed results
    detailed_evaluations: List[Dict[str, Any]] = field(default_factory=list)

    @property
    def body(self) -> Dict[str, Any]:
        return {
            "code_similarity": {
                "ast_similarity": round(self.avg_ast_similarity, 4),
                "char_similarity": round(self.avg_char_similarity, 4),
                "line_match_ratio": round(self.avg_line_match_ratio, 4),
                "codebert_similarity": round(self.avg_codebert_similarity, 4),
                "syntactic_correctness_rate": round(self.syntactic_correctness_rate, 4),
                "framework_score": round(self.avg_framework_score, 4),
            },
            "concept_overlap": {
                "precision": round(self.avg_concept_precision, 4),
                "recall": round(self.avg_concept_recall, 4),
                "f1": round(self.avg_concept_f1, 4),
            },
            "retrieval": {
                "avg_retrieval_time_ms": round(
                    self.retrieval_metrics.avg_retrieval_time_ms, 2
                ),
                "avg_similarity_score": round(
                    self.retrieval_metrics.avg_similarity_score, 4
                ),
                "avg_chunks_retrieved": round(
                    self.retrieval_metrics.avg_chunks_retrieved, 2
                ),
                "retrieval_by_source_type": self.retrieval_metrics.retrieval_by_source_type,
            },
            "ablation_by_source_type": self.per_source_type_metrics,
            "num_evaluations": len(self.detailed_evaluations),
        }

    def save(self, path: str) -> None:
        """Save evaluation results."""
        path_obj = Path(path)
        results_dir = path_obj.parent / "results"
        results_dir.mkdir(parents=True, exist_ok=True)

        # Save evaluation summary
        summary_path = results_dir / "evaluation_summary.json"
        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump(self.body, f, indent=2)

        # Save detailed evaluations
        detailed_path = results_dir / "detailed_evaluations.json"
        with open(detailed_path, "w", encoding="utf-8") as f:
            json.dump(self.detailed_evaluations, f, indent=2)

        # Save per-target analysis
        per_target_path = results_dir / "per_target_analysis.json"
        with open(per_target_path, "w", encoding="utf-8") as f:
            json.dump(self.per_target_metrics, f, indent=2)

        # Save per-source-type ablation analysis
        per_source_type_path = results_dir / "per_source_type_ablation.json"
        with open(per_source_type_path, "w", encoding="utf-8") as f:
            json.dump(self.per_source_type_metrics, f, indent=2)

        print(f"Saved evaluation results to {results_dir}")

    def save_code_files_per_target(self, query_result, results_dir: Path) -> None:
        """
        Save generated code, ground truth, and metrics per target in separate folders.

        Structure: results_dir/target_name/generated.py
                                       /ground_truth.py
                                       /metrics.json

        Args:
            query_result: NaiveRAGQueryResult containing generation results
            results_dir: Results directory path
        """
        results_dir.mkdir(parents=True, exist_ok=True)

        for result in query_result.generation_results:
            target_name = result.target_name.lower()
            target_dir = results_dir / target_name
            target_dir.mkdir(parents=True, exist_ok=True)

            # Save generated code
            gen_file = target_dir / "generated.py"
            with open(gen_file, "w", encoding="utf-8") as f:
                f.write(result.generated_code)

            # Save ground truth code
            gt_file = target_dir / "ground_truth.py"
            with open(gt_file, "w", encoding="utf-8") as f:
                f.write(result.ground_truth_code)

            # Find metrics for this target from detailed_evaluations
            target_metrics = None
            for eval_detail in self.detailed_evaluations:
                if eval_detail.get("target_name") == result.target_name:
                    target_metrics = eval_detail
                    break

            if target_metrics:
                # Save metrics
                metrics_file = target_dir / "metrics.json"
                with open(metrics_file, "w", encoding="utf-8") as f:
                    json.dump(target_metrics, f, indent=2)

    def save_code_files(self, query_result, results_dir: Path) -> None:
        """
        Save generated and ground truth code as separate .py files for human readability.
        Legacy method - kept for backwards compatibility.

        Args:
            query_result: NaiveRAGQueryResult containing generation results
            results_dir: Results directory path
        """
        # Create directories for code files
        generated_dir = results_dir / "generated_code"
        ground_truth_dir = results_dir / "ground_truth_code"

        generated_dir.mkdir(parents=True, exist_ok=True)
        ground_truth_dir.mkdir(parents=True, exist_ok=True)

        for result in query_result.generation_results:
            target_name = result.target_name.lower()

            # Save generated code
            gen_file = generated_dir / f"{target_name}.py"
            with open(gen_file, "w", encoding="utf-8") as f:
                f.write(result.generated_code)

            # Save ground truth code
            gt_file = ground_truth_dir / f"{target_name}.py"
            with open(gt_file, "w", encoding="utf-8") as f:
                f.write(result.ground_truth_code)


class NaiveRAGEvaluator:
    """
    Evaluator that computes code similarity and retrieval metrics.

    Metrics:
    - Code similarity: AST, character, line match
    - Syntactic correctness
    - Retrieval quality: time, relevance, coverage
    """

    def __init__(self):
        self.config = {}
        # Initialize concept matcher
        self.concept_matcher = ConceptKeywordMatcher.get_instance()

    def run(self, input: NaiveRAGQueryResult) -> NaiveRAGEvalResult:
        """
        Evaluate all generated ActionDesignators.

        Args:
            input: Query results with generations

        Returns:
            NaiveRAGEvalResult with comprehensive metrics
        """
        print("\nEvaluating generations...")

        # Compute code similarity metrics
        detailed_evaluations = []
        per_target_metrics = {}

        ast_similarities = []
        char_similarities = []
        line_matches = []
        codebert_similarities = []
        syntactic_correct = []

        concept_precisions = []
        concept_recalls = []
        concept_f1s = []
        framework_scores = []

        for gen_result in input.generation_results:
            # Compute comprehensive similarity metrics with CodeBERT
            similarity = compute_code_similarity(
                original=gen_result.ground_truth_code,
                reconstructed=gen_result.generated_code,
                compute_embedding=False,
                compute_codebert=True,  # Enable CodeBERT semantic similarity
            )

            # Extract individual metrics
            ast_sim = similarity.ast_similarity
            char_sim = similarity.char_similarity
            line_match = similarity.line_match_ratio
            codebert_sim = similarity.codebert_similarity or 0.0
            is_syntactic = similarity.ast_parseable_reconstructed

            # Compute concept overlap
            concept_overlap = self.concept_matcher.compute_concept_overlap(
                gen_result.generated_code,
                gen_result.ground_truth_code,
            )
            concept_precision = concept_overlap["precision"]
            concept_recall = concept_overlap["recall"]
            concept_f1 = concept_overlap["f1"]

            # Compute framework utilization score
            fw_metrics = analyze_framework_utilization(
                gen_result.generated_code,
                gen_result.ground_truth_code,
            )
            framework_scores.append(fw_metrics.framework_score)

            # Store metrics
            ast_similarities.append(ast_sim)
            char_similarities.append(char_sim)
            line_matches.append(line_match)
            codebert_similarities.append(codebert_sim)
            syntactic_correct.append(1 if is_syntactic else 0)

            concept_precisions.append(concept_precision)
            concept_recalls.append(concept_recall)
            concept_f1s.append(concept_f1)

            # Count retrieval by source type for this target
            source_type_counts = {}
            for chunk_data in gen_result.retrieval_result.retrieved_chunks:
                source_type = chunk_data.get("source_type", "unknown")
                source_type_counts[source_type] = (
                    source_type_counts.get(source_type, 0) + 1
                )

            # Per-target metrics
            per_target_metrics[gen_result.target_name] = {
                "ast_similarity": ast_sim,
                "char_similarity": char_sim,
                "line_match_ratio": line_match,
                "codebert_similarity": codebert_sim,
                "syntactically_correct": is_syntactic,
                "concept_precision": concept_precision,
                "concept_recall": concept_recall,
                "concept_f1": concept_f1,
                "num_retrieved_chunks": len(
                    gen_result.retrieval_result.retrieved_chunks
                ),
                "avg_similarity_score": (
                    sum(gen_result.retrieval_result.similarity_scores)
                    / len(gen_result.retrieval_result.similarity_scores)
                    if gen_result.retrieval_result.similarity_scores
                    else 0
                ),
                "retrieval_by_source_type": source_type_counts,
            }

            # Count retrieval by source type for this target
            source_type_counts = {}
            for chunk_data in gen_result.retrieval_result.retrieved_chunks:
                source_type = chunk_data.get("source_type", "unknown")
                source_type_counts[source_type] = (
                    source_type_counts.get(source_type, 0) + 1
                )

            # Detailed evaluation - structured format matching other pipelines
            detailed_evaluations.append(
                {
                    "target_name": gen_result.target_name,
                    "metrics": {
                        "ast_similarity": ast_sim,
                        "char_similarity": char_sim,
                        "line_match_ratio": line_match,
                        "exact_match": similarity.exact_match,
                        "ast_parseable_original": similarity.ast_parseable_original,
                        "ast_parseable_reconstructed": is_syntactic,
                        "codebert_similarity": codebert_sim,
                        "added_lines": similarity.added_lines,
                        "removed_lines": similarity.removed_lines,
                    },
                    "concept_overlap": {
                        "precision": concept_precision,
                        "recall": concept_recall,
                        "f1": concept_f1,
                    },
                    "configuration": {
                        "model_used": gen_result.model_used,
                        "retrieval_strategy": gen_result.strategy,
                        "num_chunks_retrieved": len(
                            gen_result.retrieval_result.retrieved_chunks
                        ),
                        "generation_time_ms": gen_result.generation_time_ms,
                        "retrieval_time_ms": gen_result.retrieval_result.retrieval_time_ms,
                        "retrieval_by_source_type": source_type_counts,
                    },
                }
            )

        # Compute retrieval metrics
        retrieval_metrics = self._compute_retrieval_metrics(input)

        # Compute per-source-type ablation metrics
        per_source_type_metrics = self._compute_per_source_type_metrics(
            input.generation_results
        )

        # Aggregate metrics
        result = NaiveRAGEvalResult(
            avg_ast_similarity=(
                sum(ast_similarities) / len(ast_similarities) if ast_similarities else 0
            ),
            avg_char_similarity=(
                sum(char_similarities) / len(char_similarities)
                if char_similarities
                else 0
            ),
            avg_line_match_ratio=(
                sum(line_matches) / len(line_matches) if line_matches else 0
            ),
            avg_codebert_similarity=(
                sum(codebert_similarities) / len(codebert_similarities)
                if codebert_similarities
                else 0
            ),
            syntactic_correctness_rate=(
                sum(syntactic_correct) / len(syntactic_correct)
                if syntactic_correct
                else 0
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
            retrieval_metrics=retrieval_metrics,
            per_target_metrics=per_target_metrics,
            per_source_type_metrics=per_source_type_metrics,
            detailed_evaluations=detailed_evaluations,
        )

        print(f"Evaluation complete:")
        print(f"  AST Similarity: {result.avg_ast_similarity:.4f}")
        print(f"  Character Similarity: {result.avg_char_similarity:.4f}")
        print(f"  Line Match Ratio: {result.avg_line_match_ratio:.4f}")
        print(f"  CodeBERT Similarity: {result.avg_codebert_similarity:.4f}")
        print(f"  Concept F1: {result.avg_concept_f1:.4f}")
        print(f"  Syntactic Correctness: {result.syntactic_correctness_rate:.2%}")
        print(
            f"  Avg Retrieval Time: {result.retrieval_metrics.avg_retrieval_time_ms:.2f}ms"
        )
        print(
            f"  Avg Chunks Retrieved: {result.retrieval_metrics.avg_chunks_retrieved:.1f}"
        )

        return result

    def _compute_retrieval_metrics(
        self, query_result: NaiveRAGQueryResult
    ) -> RetrievalMetrics:
        """Compute retrieval quality metrics."""
        retrieval_times = []
        similarity_scores = []
        chunks_retrieved = []
        source_type_counts = {}

        for gen_result in query_result.generation_results:
            ret_result = gen_result.retrieval_result

            retrieval_times.append(ret_result.retrieval_time_ms)
            chunks_retrieved.append(len(ret_result.retrieved_chunks))

            if ret_result.similarity_scores:
                similarity_scores.extend(ret_result.similarity_scores)

            # Count source types
            for chunk_data in ret_result.retrieved_chunks:
                source_type = chunk_data["source_type"]
                source_type_counts[source_type] = (
                    source_type_counts.get(source_type, 0) + 1
                )

        return RetrievalMetrics(
            avg_retrieval_time_ms=(
                sum(retrieval_times) / len(retrieval_times) if retrieval_times else 0
            ),
            avg_similarity_score=(
                sum(similarity_scores) / len(similarity_scores)
                if similarity_scores
                else 0
            ),
            avg_chunks_retrieved=(
                sum(chunks_retrieved) / len(chunks_retrieved) if chunks_retrieved else 0
            ),
            retrieval_by_source_type=source_type_counts,
        )

    def _compute_per_source_type_metrics(
        self, generation_results: List
    ) -> Dict[str, Dict[str, float]]:
        """
        Compute ablation metrics grouped by source type.

        This helps analyze which document sources (code examples, documentation, etc.)
        contribute most to generation quality.
        """
        from collections import defaultdict

        # Group generations by dominant source type
        source_type_groups = defaultdict(list)

        for gen_result in generation_results:
            # Count chunks by source type
            source_counts = {}
            for chunk in gen_result.retrieval_result.retrieved_chunks:
                source_type = chunk.get("source_type", "unknown")
                source_counts[source_type] = source_counts.get(source_type, 0) + 1

            # Determine dominant source type
            if source_counts:
                dominant_source = max(source_counts.items(), key=lambda x: x[1])[0]
                source_type_groups[dominant_source].append(gen_result)

        # Compute metrics per source type
        per_source_metrics = {}

        for source_type, gen_results in source_type_groups.items():
            ast_sims = []
            char_sims = []
            line_matches = []
            codebert_sims = []
            concept_f1s = []
            syntactic_correct = []

            for gen_result in gen_results:
                similarity = compute_code_similarity(
                    original=gen_result.ground_truth_code,
                    reconstructed=gen_result.generated_code,
                    compute_embedding=False,
                    compute_codebert=True,
                )

                concept_overlap = self.concept_matcher.compute_concept_overlap(
                    gen_result.generated_code,
                    gen_result.ground_truth_code,
                )

                ast_sims.append(similarity.ast_similarity)
                char_sims.append(similarity.char_similarity)
                line_matches.append(similarity.line_match_ratio)
                codebert_sims.append(similarity.codebert_similarity or 0.0)
                concept_f1s.append(concept_overlap["f1"])
                syntactic_correct.append(
                    1 if similarity.ast_parseable_reconstructed else 0
                )

            per_source_metrics[source_type] = {
                "count": len(gen_results),
                "avg_ast_similarity": (
                    sum(ast_sims) / len(ast_sims) if ast_sims else 0
                ),
                "avg_char_similarity": (
                    sum(char_sims) / len(char_sims) if char_sims else 0
                ),
                "avg_line_match_ratio": (
                    sum(line_matches) / len(line_matches) if line_matches else 0
                ),
                "avg_codebert_similarity": (
                    sum(codebert_sims) / len(codebert_sims) if codebert_sims else 0
                ),
                "avg_concept_f1": (
                    sum(concept_f1s) / len(concept_f1s) if concept_f1s else 0
                ),
                "syntactic_correctness_rate": (
                    sum(syntactic_correct) / len(syntactic_correct)
                    if syntactic_correct
                    else 0
                ),
            }

        return per_source_metrics

    def get_metadata(self) -> ComponentMetadata:
        """Return metadata about evaluation."""
        return ComponentMetadata(
            component_name="NaiveRAGEvaluator",
            component_type="evaluator",
            config=self.config,
        )
