"""
This is the main module of the project to invoke the PyCRAM-RAG Experiments.

The complete Experiment is comprised of 4 different pipelines:
- One-Shot Pipeline (1 exemplar, pairwise evaluation)
- N-Shot Pipeline (all siblings as exemplars)
- Naive RAG Pipeline (semantic retrieval)
- Hybrid Graph RAG Pipeline (knowledge graph + retrieval)

(see `PipelineType` enum for flags)

All pipeline implementations can be found in the `src/pipelines/{pipeline}` folders.
"""

__author__ = ["Janne Elias Gorsolke"]
__credits__ = [
    "Janne Elias Gorsolke",
    "Jan-Philipp Töberg",
    "Prof. Dr. Philipp Cimiano",
]

from multiprocessing.managers import Namespace
from src._global.constants.pipeline_types import PipelineType
from src._global.constants.models import ADGenerationModel
from src.utils.main_args import MainArgs
from src.tools.pretty_print import PipelineLogger

# Pipeline entry points — each owns its arg resolution and config printing
from src.pipelines.a_oneshot._pipeline import from_args as oneshot_from_args
from src.pipelines.b_nshot._pipeline import from_args as nshot_from_args
from src.pipelines.c_naive_rag._pipeline import from_args as naive_rag_from_args
from src.pipelines.d_hybrid_graph_rag._pipeline import HybridGraphRAGPipeline

# ==============================================================================

_log = PipelineLogger("Main")

# ==============================================================================


def main() -> int:
    """Main of PyCRAM-RAG experiment pipelines."""

    _log.info(f"Available pipelines: {', '.join(PipelineType.list())}")
    _log.info(f"Pipeline flags: {', '.join(PipelineType.get_flags())}")

    args: Namespace = MainArgs.parse()

    # --- Resolve common arguments ---------------------------------------------

    pipeline = getattr(args, "r", PipelineType.HYBRID_GRAPH_RAG.value)
    custom_run_name = getattr(args, "n", None)
    ad_limit = getattr(args, "lim", None)

    models, default_model = ADGenerationModel.resolve_models(
        single_flag=getattr(args, "m", None),
        multi_flags=getattr(args, "M", None),
    )

    # Log resolved common config
    _log.section("Common Config")
    _log.config_dict(
        {
            "pipeline": pipeline,
            "models": [m.value for m in models] if len(models) > 1 else models[0].value,
            "ad_limit": ad_limit,
            "run_name": custom_run_name,
        }
    )

    # --- Dispatch to pipeline -------------------------------------------------
    # Each pipeline's from_args() resolves its own CLI args, prints config, runs.

    results = None

    match pipeline:
        case PipelineType.ONE_SHOT.value | "os":
            results = oneshot_from_args(
                args, models=models, run_name=custom_run_name, ad_limit=ad_limit
            )

        case PipelineType.N_SHOT.value | "ns":
            results = nshot_from_args(
                args, models=models, run_name=custom_run_name, ad_limit=ad_limit
            )

        case PipelineType.NAIVE_RAG.value | "naive" | "nv":
            results = naive_rag_from_args(
                args, models=models, run_name=custom_run_name, ad_limit=ad_limit
            )

        case _:
            results = HybridGraphRAGPipeline.from_args(
                args, models=models, run_name=custom_run_name, ad_limit=ad_limit
            )

    if bool(results):
        _log.success("Pipeline complete.")
        return 0

    _log.warning("Some components failed. Check logs above.")
    return 1


if __name__ == "__main__":
    exit(main())
