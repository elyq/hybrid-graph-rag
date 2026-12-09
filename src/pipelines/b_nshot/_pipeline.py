"""
Pipeline 2: N-Shot ActionDesignator Generation

Generates ActionDesignators using all other ADs as context (n-shot prompting).
"""

from typing import List, Optional

from src._global.base_classes.abstract.pipeline import Pipeline
from src._global.constants.pipeline_steps import Progress
from src._global.constants.pipeline_types import PipelineType
from src.pipelines.b_nshot.a_preprocessor import (
    NShotPreprocessor,
)
from src.pipelines.b_nshot.b_querier import (
    NShotQuerier,
)
from src.pipelines.b_nshot.c_evaluator import (
    NShotEvaluator,
    NShotEvalResult,
)
from src._global.constants.models import ADGenerationModel
from src.pipelines.b_nshot._config import NShotConfig
from src.tools.pretty_print import PipelineLogger


_log = PipelineLogger("N-Shot")


class NShotPipeline(Pipeline):
    """
    Pipeline for long context ActionDesignator generation.

    For each target AD:
    1. Provide all other ADs as context
    2. Ask LLM to generate target
    3. Evaluate against ground truth
    4. Aggregate metrics across all targets
    """

    def __init__(
        self,
        model: ADGenerationModel = ADGenerationModel.LLAMA_3,
        ad_dir: str = "inputs/action_designators",
        limit_tasks: int = None,
        top_k_siblings: int = None,
        take_k: int = None,
    ):
        self.preprocessor = NShotPreprocessor(ad_dir=ad_dir, take_k=take_k)
        self.querier = NShotQuerier(
            model=model, limit_tasks=limit_tasks, top_k_siblings=top_k_siblings
        )
        self.evaluator = NShotEvaluator()

        self.pipeline_steps = {
            Progress.PREPROCESSING: True,
            Progress.EMBEDDING: False,
            Progress.GENERATION_EXPERIMENTS: True,
            Progress.EVALUATION: True,
        }

        self.config = NShotConfig(
            model=model,
            ad_directory=ad_dir,
            limit_tasks=limit_tasks,
            top_k_siblings=top_k_siblings,
            take_k=take_k,
        )

    def run(self, data=None) -> NShotEvalResult:
        return super().run(data)


def from_args(
    args,
    models: List[ADGenerationModel],
    run_name: Optional[str] = None,
    ad_limit: Optional[int] = None,
) -> dict[str, NShotEvalResult]:
    """Resolve n-shot CLI args, print config, and run."""
    top_k_arg = getattr(args, "k", None)
    take_k = getattr(args, "take_k", None)

    # For siblings, expect a single value; take first if list provided
    top_k_siblings = (
        (top_k_arg[0] if isinstance(top_k_arg, list) else top_k_arg)
        if top_k_arg
        else None
    )

    _log.header()
    _log.config_dict(
        {
            "models": [m.value for m in models],
            "ad_limit": ad_limit,
            "top_k_siblings": top_k_siblings or "all",
            "take_k": take_k,
        }
    )

    return run_nshot_pipeline(
        models=models,
        ad_limit=ad_limit,
        run_name=run_name,
        top_k_siblings=top_k_siblings,
        take_k=take_k,
    )


def run_nshot_pipeline(
    models: List[ADGenerationModel],
    ad_limit: int = None,
    run_name: Optional[str] = None,
    top_k_siblings: int = None,
    take_k: int = None,
) -> dict[str, NShotEvalResult]:
    """Run n-shot pipeline with multi-model ablation support."""
    from src._global.base_classes.runner import PipelineRunManager

    results: dict[str, NShotEvalResult] = {}

    base_run_manager = PipelineRunManager(
        pipeline_name=PipelineType.N_SHOT.value, run_name=run_name
    )
    base_run_manager.init_run_dir()
    base_run_manager.add_cli_arguments(
        {
            "models": [m.value for m in models],
            "limit_tasks": ad_limit,
            "top_k_siblings": top_k_siblings,
            "take_k": take_k,
        }
    )

    for model_idx, model in enumerate(models, 1):
        if len(models) > 1:
            _log.ablation_header(model_idx, len(models), model.value)

        pipeline = NShotPipeline(
            model=model,
            limit_tasks=ad_limit,
            top_k_siblings=top_k_siblings,
            take_k=take_k,
        )

        model_suffix = model.value.replace("-", "_").replace(".", "_")
        child_manager = base_run_manager.create_child(model_suffix)
        child_manager.add_cli_arguments(
            {
                "model": model.value,
                "limit_tasks": ad_limit,
                "top_k_siblings": top_k_siblings,
                "take_k": take_k,
            }
        )

        pipeline.run_manager = child_manager

        result = pipeline.run()
        pipeline.store_run(result)
        results[model.value] = result

    base_run_manager.mark_completed()

    if len(models) > 1:
        _log.ablation_summary(results)

    return results
