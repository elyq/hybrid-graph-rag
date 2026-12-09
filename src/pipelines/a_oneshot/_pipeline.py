"""
Pipeline 1: One-Shot ActionDesignator Generation

Establishes a baseline for LLM-based ActionDesignator generation using one-shot prompting.
For n action designators, generates n * (n-1) pairs to evaluate generation performance.
"""

from typing import List, Optional

from src._global.mixins.pathing import WithPath
from src._global.constants.pipeline_steps import Progress
from src._global.base_classes.abstract.pipeline import Pipeline
from src.pipelines.a_oneshot.a_preprocessor import (
    OneShotPreprocessor,
)
from src.pipelines.a_oneshot.b_querier import (
    OneShotQuerier,
)
from src.pipelines.a_oneshot.c_evaluator import (
    OneShotEvaluator,
    OneShotEvalResult,
)
from src._global.constants.models import ADGenerationModel
from src._global.constants.pipeline_types import PipelineType
from src.pipelines.a_oneshot._config import OneShotConfig
from src.tools.pretty_print import PipelineLogger


_log = PipelineLogger("One-Shot")


class OneShotPipeline(Pipeline, WithPath):
    """
    Pipeline for pairwise one-shot ActionDesignator generation.

    For each pair (source, target) where source != target:
    1. Use source as a single example
    2. Ask LLM to generate target
    3. Evaluate against ground truth
    4. Aggregate metrics across all pairs
    """

    def __init__(
        self,
        model: ADGenerationModel = ADGenerationModel.LLAMA_3,
        ad_dir: str = "inputs/action_designators",
        limit_n: int = None,
    ):
        self.pipeline_steps = {
            Progress.PREPROCESSING: True,
            Progress.EMBEDDING: False,
            Progress.GENERATION_EXPERIMENTS: True,
            Progress.EVALUATION: True,
        }

        self.config = OneShotConfig(
            model=model,
            ad_directory=ad_dir,
            limit_n=limit_n,
        )

        self.preprocessor = OneShotPreprocessor(ad_dir=ad_dir)
        self.querier = OneShotQuerier(config=self.config)
        self.evaluator = OneShotEvaluator()

    def run(self, data=None) -> OneShotEvalResult:
        return super().run(data)

    def path(self) -> str:
        return self.run_manager.pipeline_dir + "/oneshot"


def from_args(
    args,
    models: List[ADGenerationModel],
    run_name: Optional[str] = None,
    ad_limit: Optional[int] = None,
) -> dict[str, OneShotEvalResult]:
    """Resolve one-shot CLI args, print config, and run."""
    _log.header()
    _log.config_dict(
        {
            "models": [m.value for m in models],
            "pair_limit": ad_limit,
            "pairs": f"{ad_limit}^2" if ad_limit else "all",
        }
    )
    return run_oneshot_pipeline(models=models, pair_limit=ad_limit, run_name=run_name)


def run_oneshot_pipeline(
    models: List[ADGenerationModel],
    pair_limit: int = None,
    run_name: Optional[str] = None,
) -> dict[str, OneShotEvalResult]:
    """Run one-shot pipeline with multi-model ablation support."""
    from src._global.base_classes.runner import PipelineRunManager

    results: dict[str, OneShotEvalResult] = {}

    base_run_manager = PipelineRunManager(
        pipeline_name=PipelineType.ONE_SHOT.value, run_name=run_name
    )
    base_run_manager.init_run_dir()
    base_run_manager.add_cli_arguments(
        {"models": [m.value for m in models], "limit_n": pair_limit}
    )

    for model_idx, model in enumerate(models, 1):
        if len(models) > 1:
            _log.ablation_header(model_idx, len(models), model.value)

        pipeline = OneShotPipeline(model=model, limit_n=pair_limit)

        model_suffix = model.value.replace("-", "_").replace(".", "_")
        child_manager = base_run_manager.create_child(model_suffix)
        child_manager.add_cli_arguments({"model": model.value, "limit_n": pair_limit})

        pipeline.run_manager = child_manager

        result = pipeline.run()
        pipeline.store_run(result)
        results[model.value] = result

    base_run_manager.mark_completed()

    if len(models) > 1:
        _log.ablation_summary(results)

    return results
