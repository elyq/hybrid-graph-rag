"""
Pipeline for the PyCRAM hybrid RAG experiment.
"""

#! pylint: disable=arguments-renamed

import numpy as np
import time
from datetime import datetime
from typing import List

import json

from src.pipelines.d_hybrid_graph_rag.e_blueprint_retrieval import BlueprintRunner
from src.pipelines.d_hybrid_graph_rag.retrieval_experiments.result import (
    RecallExperimentResult,
)
from src.pipelines.d_hybrid_graph_rag.f_ad_generation import (
    GenerationExperimentRunner,
)
from src._global.base_classes.metadata import ActionDesignatorResult
from src._global.constants.models import ADGenerationModel, EmbeddingModel
from src._global.constants.paths import (
    GENERATION_EXPERIMENTS_DIR,
    NODES_RELATIONS_FILE,
    RECON_RESULTS_JSON,
    RECONSTRUCT_DET_DIR,
    RETRIEVAL_EXPERIMENTS_DIR,
)
from src._global.constants.pipeline_steps import Progress
from src._global.constants.pipeline_types import PipelineType
from .graph_store import Neo4jGraphStore
from src.pipelines.d_hybrid_graph_rag._config import HybridGraphRAGConfig
from src.pipelines.d_hybrid_graph_rag.constants.neo4j_config import Neo4jDefaults
from src.pipelines.d_hybrid_graph_rag.ad_generation._constants import (
    GenerationExperiment,
)
from src.pipelines.d_hybrid_graph_rag.a_preprocess import (
    HybridGraphRAGPreprocessor,
    HybridRAGPreprocessResult,
)
from src.pipelines.d_hybrid_graph_rag.ad_generation.generation_objects import (
    GenerationExperimentResult,
)
from src.pipelines.d_hybrid_graph_rag.b_embedding import (
    HybridGraphRAGEmbedder,
    HybridRAGEmbeddingResult,
)
from src.pipelines.d_hybrid_graph_rag.c_reconstruction import (
    ActionDesignatorReconstructor,
    ReconstructionResultBatch,
)
from src.pipelines.d_hybrid_graph_rag.d_retrieval_experiments import (
    run_retrieval_experiments,
)
from src.pipelines.d_hybrid_graph_rag.ad_retrieval import (
    StrategyComparisonResult,
)
from src.pipelines.d_hybrid_graph_rag.g_evaluate import (
    HybridGraphRAGEvalResult,
    HybridGraphRAGEvaluator,
)
from src._global.base_classes.abstract.pipeline import Pipeline
from src._global.mixins.casting import WithKey
from src._global.mixins.pathing import WithPath
from src.tools.pretty_print import PipelineLogger, pipeline_step
from src.utils.graph_statistics import collect_graph_statistics_from_session

_log = PipelineLogger("Hybrid Graph RAG")


class HybridGraphRAGPipeline(WithPath, WithKey, Pipeline):

    code_model: str = EmbeddingModel.CODEBERT_PY.value
    sentence_model: str = EmbeddingModel.SENTENCE_MPNET.value

    graph: Neo4jGraphStore = Neo4jGraphStore()

    preprocessor = HybridGraphRAGPreprocessor()
    embedder = HybridGraphRAGEmbedder(code_model, sentence_model)
    evaluator = HybridGraphRAGEvaluator()
    reconstructor: ActionDesignatorReconstructor = None

    pp_results: HybridRAGPreprocessResult = None
    emb_results: HybridRAGEmbeddingResult = None
    recon_results: ReconstructionResultBatch = None

    retrieval_analysis_results: dict = None
    retrieval_experiment_results: List[RecallExperimentResult] = None
    strategy_results: StrategyComparisonResult = None
    generation_results: GenerationExperimentResult = None
    eval_results: HybridGraphRAGEvalResult = None

    blueprint_runner: BlueprintRunner = None
    generation_runner: GenerationExperimentRunner = None

    # ==================================================================================================================

    @classmethod
    def from_args(
        cls,
        args,
        models: list[ADGenerationModel],
        run_name: str | None = None,
        ad_limit: int | None = None,
    ):
        """Resolve hybrid graph RAG CLI args, print config, and run."""
        exemplar_strategy = getattr(args, "e", "all")

        config = HybridGraphRAGConfig(
            only=getattr(args, "o", None),
            skip=getattr(args, "s", None),
            progress=getattr(args, "p", None),
            experiment_type=getattr(args, "x", None) or "full",
            exemplar_strategy=exemplar_strategy,
            ad_limit=ad_limit,
            llm_models=models,
        )

        _log.header()
        _log.config_dict(
            {
                "models": [m.value for m in models] if models else None,
                "exemplar_strategy": exemplar_strategy,
                "ad_limit": ad_limit,
                "only": config.only,
                "skip": config.skip,
                "experiment_type": config.experiment_type,
            }
        )

        return cls().run(config=config, run_name=run_name)

    def run(self, run_name, config: HybridGraphRAGConfig) -> HybridGraphRAGEvalResult:

        run_name = run_name or PipelineType.HYBRID_GRAPH_RAG.value
        self.initialize_run(
            pipeline=run_name, run_name=run_name, cli_args=config.to_dict()
        )

        skip = Progress.from_str(str(config.skip))
        progress = Progress.from_str(str(config.progress))
        only = Progress.from_str(str(config.only))
        self._experiment_type = config.experiment_type
        self._config = config

        _log.section("Run Config")
        _log.config_dict(
            {
                "skip": skip,
                "progress": progress,
                "only": only,
                "experiment_type": self._experiment_type,
            }
        )

        def _active(step: Progress) -> bool:
            return Progress.should_run(step, skip=skip, only=only, progress=progress)

        def _exit_after(step: Progress) -> bool:
            return Progress.should_exit_after(step, only=only, progress=progress)

        try:
            self.graph.connect()
            self.reconstructor = ActionDesignatorReconstructor(graph_store=self.graph)
        except Exception as e:
            _log.error(f"Failed to connect to Neo4j: {e}")
            raise

        try:
            if progress == Progress.DRY:
                _log.info("Dry run complete.")
                return True

            # Step 1: Preprocessing
            if _active(Progress.PREPROCESSING):
                self._step_preprocess()
            else:
                self._load_preprocess()
            if _exit_after(Progress.PREPROCESSING):
                self.run_manager.mark_completed()
                return True

            # Step 2: Embedding
            if _active(Progress.EMBEDDING):
                self._step_embed()
            else:
                self._load_embed()
            if _exit_after(Progress.EMBEDDING):
                self.run_manager.mark_completed()
                return True

            # Step 3: Neo4j Ingestion
            if _active(Progress.NEO4J_INGEST):
                self._step_ingest()
            else:
                self._skip_ingest()
            if _exit_after(Progress.NEO4J_INGEST):
                self.run_manager.mark_completed()
                return True

            # Step 4: Reconstruction
            if _active(Progress.RECONSTRUCTION):
                self._step_reconstruct()
            else:
                self._load_reconstruct()
            if _exit_after(Progress.RECONSTRUCTION):
                self.run_manager.mark_completed()
                return True

            # Step 5: Retrieval Experiments
            if _active(Progress.RETRIEVAL_EXPERIMENTS):
                self._step_retrieval_experiments()
            else:
                _log.info("Skipping retrieval experiments")
            if _exit_after(Progress.RETRIEVAL_EXPERIMENTS):
                self.run_manager.mark_completed()
                return True

            # Step 6: Blueprint Retrieval
            if _active(Progress.BLUEPRINT_RETRIEVAL):
                self._step_blueprint_retrieval()
            else:
                _log.info("Skipping blueprint retrieval")
            if _exit_after(Progress.BLUEPRINT_RETRIEVAL):
                self.run_manager.mark_completed()
                return True

            # Step 7: Generation Experiments
            if _active(Progress.GENERATION_EXPERIMENTS):
                self._step_generation_experiments()
            else:
                _log.info("Skipping generation experiments")
            if _exit_after(Progress.GENERATION_EXPERIMENTS):
                self.run_manager.mark_completed()
                return True

            # Step 8: Evaluation
            if _active(Progress.EVALUATION):
                self._step_evaluate()
            if _exit_after(Progress.EVALUATION):
                self.run_manager.mark_completed()
                return True

            self.run_manager.mark_completed()
            _log.success("Hybrid RAG pipeline complete.")
            self.graph.close()
            return True

        except Exception as e:
            self.graph.close()
            self.run_manager.mark_failed(str(e))
            _log.error(f"Pipeline failed: {e}")
            raise

    # ==================================================================================================================
    # Per-step methods

    @pipeline_step("Preprocessing", step_num=1, total_steps=8)
    def _step_preprocess(self):
        self.pp_results = self.preprocessor.run()
        self.pp_results.show()

        if hasattr(self.preprocessor, "get_metadata"):
            metadata = self.preprocessor.get_metadata()
            self.run_manager.save_component_metadata(metadata)

        return self.pp_results

    def _load_preprocess(self):
        self.pp_results = HybridRAGPreprocessResult.load()
        _log.info(
            f"Loaded {len(self.pp_results.nodes_relations_data)} existing graph nodes"
        )

    @pipeline_step("Embedding", step_num=2, total_steps=8)
    def _step_embed(self):
        self.emb_results = self.embedder.run(self.pp_results)
        self.emb_results.save()
        _log.result("nodes embedded", self.emb_results.total_nodes)

        if hasattr(self.embedder, "get_metadata"):
            metadata = self.embedder.get_metadata()
            self.run_manager.save_component_metadata(metadata)

        return self.emb_results

    def _load_embed(self):
        self.emb_results = HybridRAGEmbeddingResult.load(graph_store=self.graph)
        _log.info(
            f"Loaded existing embeddings for {self.emb_results.total_nodes} nodes"
        )

    @pipeline_step("Neo4j Ingestion", step_num=3, total_steps=8)
    def _step_ingest(self):
        neo4j_stats = self.graph.ingest_from_json(
            embeddings_path=PipelineType.HYBRID_GRAPH_RAG.outpath()
            / NODES_RELATIONS_FILE,
            batch_size=Neo4jDefaults.BATCH_SIZE_NODES.value,
            clear_existing=True,
            code_embeddings=self.emb_results.code_embeddings,
            text_embeddings=self.emb_results.text_embeddings,
            description_embeddings=self.emb_results.description_embeddings,
            relationship_embeddings=self.emb_results.relationship_embeddings,
        )

        with self.graph.driver.session() as session:
            graph_stats = collect_graph_statistics_from_session(session)
            self.run_manager.save_graph_statistics(graph_stats)

        _log.result_dict(
            {
                "nodes_created": neo4j_stats["nodes_created"],
                "relationships_created": neo4j_stats["relationships_created"],
            }
        )
        return neo4j_stats

    def _skip_ingest(self):
        _log.info("Skipping Neo4j ingestion (using existing graph)")
        try:
            with self.graph.driver.session() as session:
                graph_stats = collect_graph_statistics_from_session(session)
                self.run_manager.save_graph_statistics(graph_stats)
        except Exception as e:
            _log.warning(f"Could not collect graph statistics: {e}")

    @pipeline_step("Reconstruction", step_num=4, total_steps=8)
    def _step_reconstruct(self):
        reconstruction_dir = self.run_manager.run_dir / RECONSTRUCT_DET_DIR
        self.reconstructor.output_dir = reconstruction_dir
        reconstruction_dir.mkdir(parents=True, exist_ok=True)

        def embed_single_code(code: str) -> np.ndarray:
            result = self.embedder.embed_code([("temp", code)])
            return result["temp"]

        self.recon_results = self.reconstructor.reconstruct_all(
            compute_embedding=True,
            embedding_fn=embed_single_code,
        )

        _log.result("reconstructed", self.recon_results.success_count)
        _log.result("avg similarity", f"{self.recon_results.average_similarity:.2%}")

        # Save to run metadata
        for recon_res in self.recon_results.results:
            result_data = recon_res.to_dict()
            ad_result = ActionDesignatorResult(
                action_designator_name=recon_res.name,
                query_params={
                    "method": "deterministic_cypher",
                    "type": "reconstruction",
                },
                generated_code=result_data.get("reconstructed_code", ""),
                ground_truth_code=result_data.get("original_code", ""),
                metrics=result_data.get("similarity_metrics", None),
                generation_time_seconds=result_data.get("time", None),
                retrieval_time_seconds=result_data.get("retrieval_time", None),
                timestamp=result_data.get("created_at", ""),
            )
            self.run_manager.save_action_designator_result(ad_result)

        return self.recon_results

    def _load_reconstruct(self):
        results_file = (
            self.run_manager.run_dir / RECONSTRUCT_DET_DIR / RECON_RESULTS_JSON
        )
        if results_file.exists():
            with open(results_file, "r") as f:
                data = json.load(f)
                _log.info(
                    f"Loaded reconstruction: {data['successful_count']}/{data['total_count']}"
                )
        else:
            _log.warning("No reconstruction results found in current run directory")

    @pipeline_step("Retrieval Experiments", step_num=5, total_steps=8)
    def _step_retrieval_experiments(self):
        experiments_dir = self.run_manager.run_dir / RETRIEVAL_EXPERIMENTS_DIR
        experiments_dir.mkdir(parents=True, exist_ok=True)

        _log.config("experiment_type", self._experiment_type)

        self.retrieval_experiment_results = run_retrieval_experiments(
            driver=self.graph.driver,
            output_dir=experiments_dir,
            run_id=self.run_manager.run_id,
            experiment_type=self._experiment_type,
            neo4j_database=Neo4jDefaults.DATABASE.value,
        )

        successful = [r for r in self.retrieval_experiment_results if r.success]
        failed = [r for r in self.retrieval_experiment_results if not r.success]

        _log.result_dict(
            {
                "total": len(self.retrieval_experiment_results),
                "successful": len(successful),
                "failed": len(failed),
            }
        )

        # Save summary
        summary = {
            "experiment_type": self._experiment_type,
            "total_experiments": len(self.retrieval_experiment_results),
            "successful": len(successful),
            "failed": len(failed),
        }
        summary_file = experiments_dir / "pipeline_summary.json"
        with open(summary_file, "w") as f:
            json.dump(summary, f, indent=2)

        return self.retrieval_experiment_results

    @pipeline_step("Blueprint Retrieval", step_num=6, total_steps=8)
    def _step_blueprint_retrieval(self):
        blueprint_dir = self.run_manager.run_dir / "blueprint_retrieval"
        blueprint_dir.mkdir(parents=True, exist_ok=True)

        self.blueprint_runner = BlueprintRunner(
            driver=self.graph.driver,
            run_id=self.run_manager.run_id,
            output_base_dir=self.run_manager.run_dir.parent.parent,
            neo4j_database=Neo4jDefaults.DATABASE.value,
            output_dir=blueprint_dir,
        )

        strategy_results = self.blueprint_runner.run_strategy_experiment()

        _log.result("actions tested", strategy_results.total_actions)
        for name, acc in strategy_results.strategy_accuracy.items():
            _log.result(name, f"{acc:.1%}")

        return strategy_results

    @pipeline_step("Generation Experiments", step_num=7, total_steps=8)
    def _step_generation_experiments(self):
        exemplar_strategy_str = self._config.exemplar_strategy
        strategies_to_run = GenerationExperiment.from_flag(flag=exemplar_strategy_str)

        generation_dir = self.run_manager.run_dir / GENERATION_EXPERIMENTS_DIR
        generation_dir.mkdir(parents=True, exist_ok=True)

        # Models come from the typed config — no GlobalConfig fallback
        llm_models = self._config.llm_models

        all_strategy_results = {}

        for strategy in strategies_to_run:
            _log.section(f"Strategy: {strategy.value}")

            strategy_dir = generation_dir / strategy.value
            strategy_dir.mkdir(parents=True, exist_ok=True)

            start_time = time.time()

            self.generation_runner = GenerationExperimentRunner(
                driver=self.graph.driver,
                run_id=self.run_manager.run_id,
                output_base_dir=self.run_manager.run_dir.parent.parent,
                output_dir=strategy_dir,
            )

            strategy_results_by_model = self.generation_runner.run(
                strategy=strategy,
                ad_limit=self._config.ad_limit,
                llm_models=llm_models,
            )

            strategy_time = time.time() - start_time

            first_model = next(iter(strategy_results_by_model.keys()))
            strategy_results = strategy_results_by_model[first_model]
            is_multi_model = len(strategy_results_by_model) > 1

            _log.elapsed(f"{strategy.value}", strategy_time)
            if is_multi_model:
                _log.config("models tested", list(strategy_results_by_model.keys()))
            _log.result_dict(
                {
                    "total": strategy_results.total_actions,
                    "successful": strategy_results.successful_count,
                    "syntax_valid": strategy_results.syntax_valid_count,
                    "avg_char_similarity": strategy_results.avg_char_similarity,
                    "avg_ast_similarity": strategy_results.avg_ast_similarity,
                    "avg_framework_score": strategy_results.avg_framework_score,
                }
            )

            # Build and save strategy summary
            strategy_summary = {
                "exemplar_strategy": strategy.value,
                "execution_time_seconds": strategy_time,
                "is_multi_model": is_multi_model,
                "models_tested": list(strategy_results_by_model.keys()),
            }

            if is_multi_model:
                strategy_summary["per_model_results"] = {
                    model_name: result.to_summary_dict()
                    for model_name, result in strategy_results_by_model.items()
                }
            strategy_summary.update(strategy_results.to_summary_dict())

            summary_file = strategy_dir / "strategy_summary.json"
            with open(summary_file, "w") as f:
                json.dump(strategy_summary, f, indent=2)

            all_strategy_results[strategy.value] = strategy_summary
            self.generation_results = strategy_results

        # Save combined summary
        combined_summary = {
            "strategies_run": [s.value for s in strategies_to_run],
            "per_strategy_results": all_strategy_results,
        }
        combined_file = generation_dir / "all_strategies_summary.json"
        with open(combined_file, "w") as f:
            json.dump(combined_summary, f, indent=2)

        _log.section("Generation Summary")
        _log.config("strategies", [s.value for s in strategies_to_run])

        return all_strategy_results

    @pipeline_step("Evaluation", step_num=8, total_steps=8)
    def _step_evaluate(self):
        eval_results = self.evaluator.run()
        eval_results.show()
        eval_results.save()

        if hasattr(self.evaluator, "get_metadata"):
            metadata = self.evaluator.get_metadata()
            self.run_manager.save_component_metadata(metadata)

        return eval_results

    # ==================================================================================================================
    # Inherited methods

    def dictkey(self):
        return f"hybrid_run_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    def path(self) -> str:
        return PipelineType.HYBRID_GRAPH_RAG.outpath() / self.dictkey()

    def store_run(self):
        """Store the pipeline run results."""
        self.save(self.path())
