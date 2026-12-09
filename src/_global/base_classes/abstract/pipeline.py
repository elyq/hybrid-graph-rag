from abc import ABC
import time
from typing import Any, Optional

from src._global.constants.pipeline_steps import Progress
from src._global.base_classes.query import Query
from src._global.base_classes.embedder import Embedder, EmbeddingResult
from src._global.base_classes.evaluator import EvaluationResult, Evaluator
from src._global.base_classes.preprocessor import PreprocessResult, Preprocessor
from src._global.base_classes.runner import PipelineRunManager
from src._global.base_classes.abstract.pipeline_component import PipelineResult


class Pipeline(ABC):
    """
    Abstract base class for different types of pipelines.
    Subclasses need to implement the `run` method to define specific pipeline behavior.

    Pipeline steps can be configured via `pipeline_steps` dict to control execution flow.
    """

    config: dict
    pipeline_steps: dict[Progress, bool] = {
        Progress.PREPROCESSING: True,
        Progress.EMBEDDING: True,
        Progress.GENERATION_EXPERIMENTS: True,
        Progress.EVALUATION: True,
    }  # most common steps - all enabled by default

    preprocessor: Optional[Preprocessor] = None
    embedder: Optional[Embedder] = None
    querier: Optional[Query] = None
    evaluator: Optional[Evaluator] = None

    run_manager: Optional[PipelineRunManager] = None

    def initialize_run(
        self, pipeline: str, run_name: Optional[str] = None, cli_args: dict = None
    ) -> None:
        """Initialize a new experimental run with metadata tracking."""

        self.run_manager = PipelineRunManager(pipeline_name=pipeline, run_name=run_name)
        self.run_manager.init_run_dir()

        if cli_args:
            self.run_manager.add_cli_arguments(cli_args)

        # Save pipeline config
        if hasattr(self, "config"):
            self.run_manager.save_pipeline_config(self.config)

        print(f"--Starting pipeline: {pipeline}")
        print(f" Run ID: {self.run_manager.run_id}")

    def run(self, data: Any = None) -> EvaluationResult:
        """
        Run the pipeline with configured steps.

        The pipeline execution flow is controlled by `pipeline_steps` dict.
        Data flows through enabled components in sequence.
        """
        if self.run_manager is None:
            raise RuntimeError("Pipeline not initialized. Call initialize_run() first.")

        try:
            current_data = data
            step_count = sum(1 for enabled in self.pipeline_steps.values() if enabled)
            current_step = 0

            # Preprocessing
            if self.pipeline_steps.get(Progress.PREPROCESSING, False):
                current_step += 1
                print(f"\n -- Step {current_step}/{step_count}: Preprocessing...")
                start_time = time.time()
                preproc_result: PreprocessResult = self.preprocessor.run(current_data)
                preproc_time = time.time() - start_time

                if hasattr(self.preprocessor, "get_metadata"):
                    metadata = self.preprocessor.get_metadata()
                    metadata.execution_time_seconds = preproc_time
                    self.run_manager.save_component_metadata(metadata)

                current_data = preproc_result

            # Embedding
            if self.pipeline_steps.get(Progress.EMBEDDING, False):
                current_step += 1
                print(f"\n -- Step {current_step}/{step_count}: Embedding...")
                start_time = time.time()
                embed_result: EmbeddingResult = self.embedder.run(current_data)
                embed_time = time.time() - start_time

                if hasattr(self.embedder, "get_metadata"):
                    metadata = self.embedder.get_metadata()
                    metadata.execution_time_seconds = embed_time
                    self.run_manager.save_component_metadata(metadata)

                current_data = embed_result

            # Querying/Generation
            if self.pipeline_steps.get(Progress.GENERATION_EXPERIMENTS, False):
                current_step += 1
                print(f"\n -- Step {current_step}/{step_count}: Querying/Generation...")
                start_time = time.time()
                query_result: PipelineResult = self.querier.run(current_data)
                query_time = time.time() - start_time

                if hasattr(self.querier, "get_metadata"):
                    metadata = self.querier.get_metadata()
                    metadata.execution_time_seconds = query_time
                    self.run_manager.save_component_metadata(metadata)

                current_data = query_result

            # Evaluation
            if self.pipeline_steps.get(Progress.EVALUATION, False):
                current_step += 1
                print(f"\n -- Step {current_step}/{step_count}: Evaluation...")
                start_time = time.time()
                eval_result: EvaluationResult = self.evaluator.run(current_data)
                eval_time = time.time() - start_time

                if hasattr(self.evaluator, "get_metadata"):
                    metadata = self.evaluator.get_metadata()
                    metadata.execution_time_seconds = eval_time
                    self.run_manager.save_component_metadata(metadata)

                current_data = eval_result

            # Mark run as completed
            self.run_manager.mark_completed()
            return current_data

        except Exception as e:
            if self.run_manager:
                self.run_manager.mark_failed(str(e))
            raise

    def store_run(self, eval_result: Optional[EvaluationResult] = None) -> None:
        """
        Store the results of the whole pipeline in the specified path.

        Args:
            eval_result: Optional evaluation result to store. If provided, will save
                        comprehensive metrics and results to the run directory.
        """
        if not self.run_manager:
            print("(!)  No run manager initialized. Results not stored.")
            return

        # Store evaluation results if provided
        if eval_result:
            result_path = self.run_manager.run_dir / "results.json"
            eval_result.save(str(result_path))

            # If the result has a metrics collector, save comprehensive metrics
            if (
                hasattr(eval_result, "metrics_collector")
                and eval_result.metrics_collector
            ):
                from src.metrics.aggregate_metric import PipelineMetricsCollector

                metrics_collector: PipelineMetricsCollector = (
                    eval_result.metrics_collector
                )
                # Save metrics in results/ subdirectory
                metrics_dir = self.run_manager.run_dir / "results" / "metrics"
                metrics_collector.save_all(metrics_dir)

                # Also save as CSV in results/ subdirectory
                csv_path = self.run_manager.run_dir / "results" / "results.csv"
                metrics_collector.save_csv(csv_path)

        print(f"\n Results stored in: {self.run_manager.run_dir / 'results'}")
