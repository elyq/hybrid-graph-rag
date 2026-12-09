"""
Pipeline 3: Naive RAG ActionDesignator Generation

Dual-modal RAG pipeline:
- Code chunks (Python) -> CodeBERT embeddings
- Text chunks (RST/Markdown) -> MPNet embeddings

Query modes select which embeddings to search:
- CODE_ANCHORED: code only
- TEXT_ONLY: text only
- HETEROGENEOUS: both combined
"""

from typing import Optional, List

from src._global.base_classes.abstract.pipeline import Pipeline
from src._global.constants.pipeline_steps import Progress
from src._global.constants.pipeline_types import PipelineType
from src.pipelines.c_naive_rag.a_preprocessor import (
    NaiveRAGPreprocessor,
)
from src.pipelines.c_naive_rag.b_embedder import (
    NaiveRAGEmbedder,
)
from src.pipelines.c_naive_rag.c_querier import (
    NaiveRAGQuerier,
)
from src.pipelines.c_naive_rag.d_evaluator import (
    NaiveRAGEvaluator,
    NaiveRAGEvalResult,
)
from src.pipelines.c_naive_rag.cache_manager import NaiveRAGCacheManager
from src.pipelines.c_naive_rag.query_mode import (
    QueryMode,
)
from src.pipelines.c_naive_rag._config import (
    NaiveRAGConfig,
    SourceType,
    VALID_SOURCE_QUERY_COMBINATIONS,
)
from src._global.constants.models import ADGenerationModel, EmbeddingModel
from src.tools.pretty_print import PipelineLogger


_log = PipelineLogger("Naive RAG")


class BaselineNaiveRAGPipeline(Pipeline):
    """
    Dual-modal naive RAG pipeline.

    Embeddings:
    - Python chunks → CodeBERT (code structure)
    - RST/Markdown chunks → MPNet (semantic text)

    Queries match the embedding model of their target:
    - CODE_ANCHORED: CodeBERT query → CodeBERT embeddings
    - TEXT_ONLY: MPNet query → MPNet embeddings
    - HETEROGENEOUS: Both queries → both embeddings → score fusion
    """

    def __init__(
        self,
        model: ADGenerationModel = ADGenerationModel.LLAMA_3,
        source_types: List[SourceType] = None,
        top_k: int = 10,
        similarity_threshold: Optional[float] = None,
        ad_dir: str = "inputs/action_designators",
        ad_limit: Optional[int] = None,
        use_cache: bool = True,
        resolve_placeholders: bool = True,
        query_mode: QueryMode = QueryMode.HETEROGENEOUS,
    ):
        """
        Initialize the naive RAG pipeline.

        Args:
            model: LLM model for generation
            source_types: Source types to include (default: all)
            top_k: Number of chunks to retrieve
            similarity_threshold: Minimum similarity (optional)
            ad_dir: Directory containing action designators
            ad_limit: Limit number of ADs to process
            use_cache: Enable caching
            resolve_placeholders: Resolve code placeholders
            query_mode: Which embeddings to search
        """
        self.pipeline_steps = {
            Progress.PREPROCESSING: True,
            Progress.EMBEDDING: True,
            Progress.GENERATION_EXPERIMENTS: True,
            Progress.EVALUATION: True,
        }

        top_k = top_k if top_k is not None else NaiveRAGConfig.DEFAULT_TOP_K

        if source_types is None:
            source_types = [SourceType.PYTHON, SourceType.RST, SourceType.MARKDOWN]

        self.ad_limit = ad_limit
        self.use_cache = use_cache
        self.query_mode = query_mode

        # Cache manager (keyed by source types only - embeddings are always dual-modal)
        cache_manager = None
        if use_cache:
            cache_manager = NaiveRAGCacheManager(
                source_types=source_types,
                embedding_model="dual_modal",
                embedding_dims=EmbeddingModel.CODEBERT_PY.get_dimensions(),
            )

        self.preprocessor = NaiveRAGPreprocessor(
            source_types=source_types,
            ad_dir=ad_dir,
            cache_manager=cache_manager,
        )

        # Embedder always uses dual-modal: CodeBERT for code, MPNet for text
        self.embedder = NaiveRAGEmbedder(
            code_embedding_model=EmbeddingModel.CODEBERT_PY,
            text_embedding_model=EmbeddingModel.SENTENCE_MPNET,
            cache_manager=cache_manager,
        )

        # Querier selects which embeddings to search based on query_mode
        self.querier = NaiveRAGQuerier(
            model=model,
            top_k=top_k,
            similarity_threshold=similarity_threshold,
            resolve_placeholders=resolve_placeholders,
            query_mode=query_mode,
        )

        self.evaluator = NaiveRAGEvaluator()

        self.config = NaiveRAGConfig(
            pipeline_type=PipelineType.NAIVE_RAG,
            model=model,
            embedding_model=EmbeddingModel.SENTENCE_MPNET,
            top_k=top_k,
            similarity_threshold=similarity_threshold,
            source_types=source_types,
            ad_directory=ad_dir,
            limit_n=ad_limit,
        )

        self._preprocess_result = None

    def run(self, data=None) -> NaiveRAGEvalResult:
        """Run the complete naive RAG pipeline."""
        if self.run_manager is None:
            raise RuntimeError("Pipeline not initialized. Call initialize_run() first.")

        # Preprocessing
        if self.pipeline_steps.get(Progress.PREPROCESSING):
            _log.section("Preprocessing")
            self._preprocess_result = self.preprocessor.run()

            if self.ad_limit is not None:
                original_count = len(self._preprocess_result.action_designators)
                self._preprocess_result.action_designators = (
                    self._preprocess_result.action_designators[: self.ad_limit]
                )
                _log.info(
                    f"Limited ADs: {original_count} -> {len(self._preprocess_result.action_designators)}"
                )

        # Embedding (dual-modal)
        embed_result = None
        if self.pipeline_steps.get(Progress.EMBEDDING):
            _log.section("Embedding (Dual-Modal)")
            embed_result = self.embedder.run(self._preprocess_result)
            embed_result.action_designators = self._preprocess_result.action_designators

        # Query/Generation
        query_result = None
        if self.pipeline_steps.get(Progress.GENERATION_EXPERIMENTS):
            _log.section(f"Generation ({self.query_mode.value})")
            query_result = self.querier.run(embed_result)
            query_result.save(str(self.run_manager.run_dir / "query_results.json"))

        # Evaluation
        eval_result = None
        if self.pipeline_steps.get(Progress.EVALUATION):
            _log.section("Evaluation")
            eval_result = self.evaluator.run(query_result)
            eval_result.save(str(self.run_manager.run_dir / "eval_results.json"))

            results_dir = self.run_manager.run_dir / "results"
            eval_result.save_code_files_per_target(query_result, results_dir)
            _log.result("saved per-target results", str(results_dir))

        return eval_result


def from_args(
    args,
    models: List[ADGenerationModel],
    run_name: Optional[str] = None,
    ad_limit: Optional[int] = None,
) -> dict[str, NaiveRAGEvalResult]:
    """Resolve naive RAG CLI args, print config, and run."""
    from src.pipelines.c_naive_rag.query_mode import QueryMode as QM

    top_k_arg = getattr(args, "k", None)
    threshold = getattr(args, "t", None)
    source_types = getattr(args, "src", None)
    query_modes_arg = getattr(args, "qm", ["t"])

    # Resolve query modes
    if "a" in query_modes_arg or "all" in query_modes_arg:
        query_modes = [QM.TEXT_ONLY, QM.CODE_ANCHORED, QM.HETEROGENEOUS]
    else:
        query_modes = [QM.from_flag(flag) for flag in query_modes_arg]

    # Resolve top_k: use config default ablation set if not specified
    top_k_values = top_k_arg or NaiveRAGConfig.DEFAULT_TOP_K_ABLATION

    _log.header()
    _log.config_dict(
        {
            "models": [m.value for m in models],
            "top_k": top_k_values,
            "query_modes": [qm.value for qm in query_modes],
            "source_types": source_types or "ablation (code_only, docs_only, all)",
            "similarity_threshold": threshold,
            "ad_limit": ad_limit,
        }
    )

    return run_naive_rag_pipeline(
        models=models,
        source_types=source_types,
        top_k=top_k_values,
        similarity_threshold=threshold,
        ad_limit=ad_limit,
        run_name=run_name,
        query_modes=query_modes,
    )


def run_naive_rag_pipeline(
    models: List[ADGenerationModel],
    source_types: List[str] = None,
    top_k: int | List[int] = NaiveRAGConfig.DEFAULT_TOP_K,
    similarity_threshold: Optional[float] = None,
    ad_limit: Optional[int] = None,
    run_name: Optional[str] = None,
    use_cache: bool = True,
    resolve_placeholders: bool = True,
    query_modes: Optional[List[str]] = None,
) -> dict[str, NaiveRAGEvalResult]:
    """Run naive RAG pipeline with ablation support."""
    from src._global.base_classes.runner import PipelineRunManager

    top_k_values = [top_k] if isinstance(top_k, int) else top_k

    # Resolve source types via config
    source_type_configs = NaiveRAGConfig.resolve_source_types(source_types)

    # Query mode configs
    if query_modes is None:
        query_mode_configs = [
            ("text_only", QueryMode.TEXT_ONLY),
            ("code_anchored", QueryMode.CODE_ANCHORED),
            ("heterogeneous", QueryMode.HETEROGENEOUS),
        ]
    else:
        query_mode_configs = []
        for flag in query_modes:
            mode = QueryMode.from_flag(flag) if isinstance(flag, str) else flag
            query_mode_configs.append((mode.value, mode))

    results: dict[str, NaiveRAGEvalResult] = {}

    # Find valid combinations
    valid_combinations = []
    for model in models:
        for k_val in top_k_values:
            for src_name, src_types in source_type_configs:
                for qm_name, qm_enum in query_mode_configs:
                    if (src_name, qm_name) not in VALID_SOURCE_QUERY_COMBINATIONS:
                        continue
                    valid_combinations.append(
                        (model, k_val, src_name, src_types, qm_name, qm_enum)
                    )

    total = len(valid_combinations)

    base_run_manager = PipelineRunManager(
        pipeline_name=PipelineType.NAIVE_RAG.value, run_name=run_name
    )
    base_run_manager.init_run_dir()
    base_run_manager.add_cli_arguments(
        {
            "models": [m.value for m in models],
            "source_types": source_types,
            "top_k": top_k,
            "similarity_threshold": similarity_threshold,
            "ad_limit": ad_limit,
            "use_cache": use_cache,
            "resolve_placeholders": resolve_placeholders,
            "query_modes": query_modes,
        }
    )

    for idx, (model, k_val, src_name, src_types, qm_name, qm_enum) in enumerate(
        valid_combinations, 1
    ):
        _log.ablation_header(
            idx,
            total,
            f"model={model.value}, k={k_val}, src={src_name}, query={qm_name}",
        )

        pipeline = BaselineNaiveRAGPipeline(
            model=model,
            source_types=src_types,
            top_k=k_val,
            similarity_threshold=similarity_threshold,
            ad_limit=ad_limit,
            use_cache=use_cache,
            resolve_placeholders=resolve_placeholders,
            query_mode=qm_enum,
        )

        model_suffix = model.value.replace("-", "_").replace(".", "_")
        config_label = f"{model_suffix}_k{k_val}_{src_name}_{qm_name}"

        child_manager = base_run_manager.create_child(config_label)
        child_manager.add_cli_arguments(
            {
                "model": model.value,
                "source_types": [st.value for st in src_types],
                "top_k": k_val,
                "query_mode": qm_name,
            }
        )

        pipeline.run_manager = child_manager

        result = pipeline.run()
        pipeline.store_run(result)

        result_key = f"{model.value}_k{k_val}_{src_name}_{qm_name}"
        results[result_key] = result

    base_run_manager.mark_completed()

    if total > 1:
        _log.ablation_summary(results)

    return results
