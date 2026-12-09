"""
Step 4: Retrieval Strategy Experiments

Systematic evaluation of retrieval strategies for ActionDesignator reconstruction.
Tests combinations of:
- Embedding modalities (CODE, TEXT, DESCRIPTION)
- Query strategies (HETEROGENEOUS, CODE_SIMILARITY, TEXT_SIMILARITY, etc.)
- ActionDesignators (all 13 known designators)
- Keyword filtering (exclude/include specific keywords, i.e. target AD name, test recall)

Goals:
    1. Determine which retrieval approach best finds relevant nodes for reconstruction.
    2. Analyze impact of embedding modality and query strategy on retrieval quality.


- **Heterogeneous**: Multiple dense embeddings from different models (code + text)
  - Uses CodeBERT for code, SentenceTransformer for documentation
  - When using CodeXEmbed, this is used for both code + text embeddings

- **Hybrid**: Dense + Fulltext embeddings
  - Combines vector similarity (dense) with Lucene TF-IDF scoring (fulltext)
  - E.g., HYBRID_CODE, HYBRID_HETEROGENEOUS

Architecture:
- ExperimentConfig: Declarative experiment definition
- generate_experiment_grid(): Combinatorial experiment generation
- RetrievalExperimentRunner: Execution engine with progress tracking
- Uses existing infrastructure: ActionDesigRetriever, Neo4jHybridRetriever
"""

__author__ = ["Janne Elias Gorsolke"]

import json
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from neo4j import Driver

from src.pipelines.d_hybrid_graph_rag.ad_retrieval.retrieval_objects import (
    HybridRAGRetriever,
)
from src.pipelines.d_hybrid_graph_rag.constants.index_type import IndexType
from src.pipelines.d_hybrid_graph_rag.constants.nodes_rel_types import (
    NodeModality,
    NodeType,
)
from src.pipelines.d_hybrid_graph_rag.constants.query_strategy import QueryStrategy
from src.pipelines.d_hybrid_graph_rag.retrieval_experiments._config import (
    RecallExperimentConfig,
)
from src.pipelines.d_hybrid_graph_rag.retrieval_experiments.result import (
    RecallExperimentResult,
)
from src._global.constants.action_designators import (
    ActionDesignatorType,
)
from src._global.constants.pipeline_types import PipelineType


def generate_experiment_grid(
    run_id: str,
    output_base_dir: Path,
    top_k_values: Optional[List[int]] = [10],
    exclude_current_ad: Optional[bool] = None,  # None = do both
    excluded_keywords: Optional[List[str]] = None,  # to *always* exclude
    included_keywords: Optional[List[str]] = None,  # to *always* include
    experiment_group: str = "full_grid",  # simple label
    action_designators: Optional[List[ActionDesignatorType]] = list(
        ActionDesignatorType
    ),
    strategies: Optional[List[QueryStrategy]] = list(QueryStrategy),
) -> List[RecallExperimentConfig]:
    """
    Generate all experiment configurations based on combinatorial grid.

    Note: CODE_SIMILARITY is auto-redirected to CODE_VIA_DESCRIPTION since
    our experiments use NL queries (from ActionDesignator prompts). Use
    CODE_SIMILARITY only when providing actual code as query input.

    Returns:
        List of ExperimentConfig objects
    """

    # do both by default, else wrap specific value in list to be iterable
    if exclude_current_ad is None:
        exclude_current_ad = [True, False]
    else:
        exclude_current_ad = [exclude_current_ad]

    experiments = []

    # Generate all combinations

    for do_exclude_current_ad_kw in exclude_current_ad:
        for ad in action_designators:
            for strategy in strategies:
                # Skip CODE_SIMILARITY for NL queries - redirect to CODE_VIA_DESCRIPTION
                # CODE_SIMILARITY requires actual code input, not NL
                if strategy.requires_code_input():
                    continue

                for top_k in top_k_values:

                    # Generate unique ID
                    exp_id = f"{ad.class_name()}_{strategy.value}_k{top_k}"

                    # 'Human readable'
                    name = f"{ad.class_name()} via {strategy.value} (top-{top_k})"

                    # Auto-generate query text
                    query_text = ad.simple_user_prompt()

                    # Determine excluded keywords
                    ad_excluded = (
                        [ad] + (excluded_keywords or [])
                        if do_exclude_current_ad_kw
                        else None
                    )

                    experiments.append(
                        RecallExperimentConfig(
                            run_id=run_id,
                            output_base_dir=output_base_dir,
                            pipeline_type=PipelineType.HYBRID_GRAPH_RAG,
                            step_name="retrieval_experiments",
                            experiment_id=exp_id,
                            name=name,
                            action_designator=ad,
                            index_type=IndexType.from_strategy(strategy),
                            strategy=strategy,
                            top_k=top_k,
                            query_text=query_text,
                            excluded_keywords=ad_excluded or excluded_keywords,
                            included_keywords=included_keywords,
                            experiment_group=experiment_group,
                        )
                    )

    return experiments


def generate_index_type_ablation(
    run_id: str,
    output_base_dir: Path,
    exclude_current_ad: bool = True,
) -> List[RecallExperimentConfig]:
    """
    Ablation study: Only vary **index_type**, corresponding
        to a specific modality or property of the nodes.

    Tests contribution of different embedding modalities.

    Keep one fixed strategy (HYBRID) for all experiments.

    Args:
        run_id: Run ID for the experiment
        output_base_dir: Base output directory
        exclude_current_ad: Whether to exclude target AD from retrieval
    """

    all_ads = list(ActionDesignatorType)

    index_types = list(IndexType)
    index_types.remove(IndexType.NONE)

    fixed_strat = QueryStrategy.HYBRID_HETEROGENEOUS

    return generate_experiment_grid(
        run_id=run_id,
        output_base_dir=output_base_dir,
        action_designators=all_ads,
        strategies=[fixed_strat],
        exclude_current_ad=exclude_current_ad,
        experiment_group="modality_ablation",
    )


def generate_strategy_ablation(
    run_id: str,
    output_base_dir: Path,
    exclude_current_ad: bool = True,
) -> List[RecallExperimentConfig]:
    """
    Ablation study: Only vary strategy, fix index_type to CODE.

    Tests contribution of different query strategies.

    Args:
        run_id: Run ID for the experiment
        output_base_dir: Base output directory
        exclude_current_ad: Whether to exclude target AD from retrieval
    """
    return generate_experiment_grid(
        run_id=run_id,
        output_base_dir=output_base_dir,
        action_designators=list(ActionDesignatorType),
        strategies=list(QueryStrategy),
        exclude_current_ad=exclude_current_ad,
        experiment_group="strategy_ablation",
    )


def generate_validation_set(
    run_id: str,
    output_base_dir: Path,
    exclude_current_ad: bool = True,
) -> List[RecallExperimentConfig]:
    """
    Small validation set for quick testing (3 ADs x 3 strategies = 9).

    Args:
        run_id: Run ID for the experiment
        output_base_dir: Base output directory
        exclude_current_ad: Whether to exclude target AD from retrieval
    """
    return generate_experiment_grid(
        run_id=run_id,
        output_base_dir=output_base_dir,
        action_designators=list(ActionDesignatorType)[:3],
        strategies=[
            QueryStrategy.HYBRID_HETEROGENEOUS,
            QueryStrategy.CODE_VIA_DESCRIPTION,  # NL-compatible alternative to CODE_SIMILARITY
            QueryStrategy.TEXT_SIMILARITY,
        ],
        exclude_current_ad=exclude_current_ad,
        experiment_group="validation",
    )


def generate_keyword_filtering_ablation(
    run_id: str,
    output_base_dir: Path,
) -> List[RecallExperimentConfig]:
    """
    Ablation study: Test impact of keyword filtering on retrieval.

    Generates 3 variants for each AD:
    1. With exclusion (exclude target AD) - default behavior
    2. Without exclusion (no filtering) - allow overfitting
    3. With inclusion (require specific keywords) - focused retrieval
    4. With inclusion + exclusion (require general AD keywords, exclude target AD)

    Args:
        run_id: Run ID for the experiment
        output_base_dir: Base output directory

    Returns 13 ADs * 3 variants = 39 experiments
    """
    all_configs = []

    strategy = QueryStrategy.HYBRID_HETEROGENEOUS
    top_k = 10

    for ad in ActionDesignatorType:
        query_text = ad.simple_user_prompt()

        # Variant 1: WITH exclusion (default anti-overfitting)
        # - get any Node similar to query, but EXCLUDE target Action-name
        all_configs.append(
            RecallExperimentConfig(
                run_id=run_id,
                output_base_dir=output_base_dir,
                pipeline_type=PipelineType.HYBRID_GRAPH_RAG,
                step_name="retrieval_experiments",
                experiment_id=f"{ad.class_name()}_EXCLUDE_k{top_k}",
                name=f"{ad.class_name()} with exclusion",
                action_designator=ad,
                index_type=IndexType.from_strategy(strategy),
                strategy=strategy,
                top_k=top_k,
                query_text=query_text,
                excluded_keywords=[ad.value],
                included_keywords=None,
                experiment_group="keyword_filtering_ablation",
                notes="Exclude target AD to prevent overfitting",
            )
        )

        # Variant 2: NO filtering (try to retrieve target AD)
        # - get any Node similar to query, no filtering -- baseline
        all_configs.append(
            RecallExperimentConfig(
                run_id=run_id,
                output_base_dir=output_base_dir,
                pipeline_type=PipelineType.HYBRID_GRAPH_RAG,
                step_name="retrieval_experiments",
                experiment_id=f"{ad.class_name()}_NOFILTER_k{top_k}",
                name=f"{ad.class_name()} without filtering",
                action_designator=ad,
                index_type=IndexType.from_strategy(strategy),
                strategy=strategy,
                top_k=top_k,
                query_text=query_text,
                excluded_keywords=None,
                included_keywords=None,
                experiment_group="keyword_filtering_ablation",
                notes="No keyword filtering - allows retrieval of target AD",
            )
        )

        # Variant 3: WITH 'Action'-'Designator' nodes WITHOUT Action-name
        # - get similar ActionDesignator nodes, not being able to retrieve target AD
        all_configs.append(
            RecallExperimentConfig(
                run_id=run_id,
                output_base_dir=output_base_dir,
                pipeline_type=PipelineType.HYBRID_GRAPH_RAG,
                step_name="retrieval_experiments",
                experiment_id=f"{ad.class_name()}_IN+EXCLUDE_k{top_k}",
                name=f"{ad.class_name()} with inclusion",
                action_designator=ad,
                index_type=IndexType.from_strategy(strategy),
                strategy=strategy,
                top_k=top_k,
                query_text=query_text,
                excluded_keywords=[ad.value],  # Still exclude target
                included_keywords=[
                    "Designator",
                    "Action",
                ],  # Require general AD keywords
                experiment_group="keyword_filtering_ablation",
                notes="Include required keywords for focused retrieval",
            )
        )

        # Variant 4: WITH 'Adtion'-'Designator' nodes WITH Action-name
        # - tries to retrieve target AD, shows best-case scenario for keyword filtering
        all_configs.append(
            RecallExperimentConfig(
                run_id=run_id,
                output_base_dir=output_base_dir,
                pipeline_type=PipelineType.HYBRID_GRAPH_RAG,
                step_name="retrieval_experiments",
                experiment_id=f"{ad.class_name()}_INCLUDE_k{top_k}",
                name=f"{ad.class_name()} with inclusion",
                action_designator=ad,
                index_type=IndexType.from_strategy(strategy),
                strategy=strategy,
                top_k=top_k,
                query_text=query_text,
                excluded_keywords=[],  # Still exclude target
                included_keywords=[
                    "Designator",
                    "Action",
                    ad.value,
                ],
                experiment_group="keyword_filtering_ablation",
                notes="Include required keywords for focused retrieval",
            )
        )

    return all_configs


def generate_fulltext_experiments(
    run_id: str,
    output_base_dir: Path,
    exclude_current_ad: Optional[bool] = None,
) -> List[RecallExperimentConfig]:
    """
    Pure fulltext (Lucene TF-IDF) search experiments.

    Args:
        run_id: Run ID for the experiment
        output_base_dir: Base output directory
        exclude_current_ad: Whether to exclude target AD from retrieval, or do both (None)

    Returns:
        List of 13 experiments (one per ActionDesignator)
    """

    fulltext_strat = QueryStrategy.SPARSE

    return generate_experiment_grid(
        run_id=run_id,
        output_base_dir=output_base_dir,
        action_designators=list(ActionDesignatorType),
        strategies=[fulltext_strat],
        exclude_current_ad=exclude_current_ad,
        experiment_group="fulltext",
    )


def generate_node_type_filtering_experiments(
    run_id: str,
    output_base_dir: Path,
    exclude_current_ad: bool = True,
) -> List[RecallExperimentConfig]:
    """
    Ablation study: Test impact of node type filtering on retrieval.

    Generates experiments for each ActionDesignator with filtering by each node type.

    Strategy selection is adaptive based on node type:
    - Code nodes (CLASS, METHOD, FUNCTION, CODEEXAMPLE): HYBRID strategy
    - Text nodes (DOCUMENTATION, EXAMPLE, CONCEPT): TEXT_SIMILARITY strategy
    - MODULE: HYBRID (can contain both)

    For each AD, creates:
    - 1 baseline (no node type filtering, HYBRID strategy)
    - 8 experiments (one per node type with appropriate strategy)

    Args:
        run_id: Run ID for the experiment
        output_base_dir: Base output directory
        exclude_current_ad: Whether to exclude target AD from retrieval

    Returns:
        List of ExperimentConfig objects capturing node retrievals
    """
    all_configs = []

    CODE_NODE_TYPES = NodeModality.CODE.into_node_types()
    TEXT_NODE_TYPES = NodeModality.TEXT.into_node_types()
    STRUCTURE_NODE_TYPES = NodeModality.STRUCTURAL.into_node_types()

    top_k = 10

    for ad in ActionDesignatorType:
        query_text = ad.simple_user_prompt()
        excluded_kw = [ad] if exclude_current_ad else None

        # Baseline: No node type filtering, use HYBRID
        all_configs.append(
            RecallExperimentConfig(
                run_id=run_id,
                output_base_dir=output_base_dir,
                pipeline_type=PipelineType.HYBRID_GRAPH_RAG,
                step_name="retrieval_experiments",
                experiment_id=f"{ad.class_name()}_NODETYPE_BASELINE_k{top_k}",
                name=f"{ad.class_name()} - all node types",
                action_designator=ad,
                index_type=IndexType.from_strategy(QueryStrategy.HYBRID_HETEROGENEOUS),
                strategy=QueryStrategy.HYBRID_HETEROGENEOUS,
                top_k=top_k,
                query_text=query_text,
                excluded_keywords=excluded_kw,
                included_keywords=None,
                node_types=None,  # No filtering
                experiment_group="node_type_filtering",
                notes="Baseline - retrieve all node types with HYBRID strategy",
            )
        )

        # One experiment per node type with adaptive strategy
        for node_type in NodeType:
            if node_type in CODE_NODE_TYPES:
                strategy = QueryStrategy.HYBRID_CODE
                notes = f"Filter to only {node_type.value} nodes (code-based search)"
            elif node_type in TEXT_NODE_TYPES:
                strategy = QueryStrategy.HYBRID_TEXT
                notes = f"Filter to only {node_type.value} nodes (text-based search)"
            else:  # MODULE
                strategy = QueryStrategy.HYBRID_HETEROGENEOUS
                notes = f"Filter to only {node_type.value} nodes (hybrid search)"

            all_configs.append(
                RecallExperimentConfig(
                    run_id=run_id,
                    output_base_dir=output_base_dir,
                    pipeline_type=PipelineType.HYBRID_GRAPH_RAG,
                    step_name="retrieval_experiments",
                    experiment_id=f"{ad.class_name()}_NODETYPE_{node_type.value.upper()}_k{top_k}",
                    name=f"{ad.class_name()} - only {node_type.value}",
                    action_designator=ad,
                    index_type=IndexType.from_strategy(strategy),
                    strategy=strategy,
                    top_k=top_k,
                    query_text=query_text,
                    excluded_keywords=excluded_kw,
                    included_keywords=None,
                    node_types=[node_type],  # Filter by single type
                    experiment_group="node_type_filtering",
                    notes=notes,
                )
            )

    return all_configs


def generate_heterogeneous_ablation(
    run_id: str,
    output_base_dir: Path,
    exclude_current_ad: bool = True,
) -> List[RecallExperimentConfig]:
    """
    Ablation study: Test heterogeneous embedding strategies (code + text).

    Uses multiple dense embeddings from different models:
    - CodeBERT for code content
    - SentenceTransformer for text/descriptions

    Compares balanced vs. weighted combinations.

    Args:
        run_id: Run ID for the experiment
        output_base_dir: Base output directory
        exclude_current_ad: Whether to exclude target AD from retrieval
    """
    return generate_experiment_grid(
        run_id=run_id,
        output_base_dir=output_base_dir,
        action_designators=list(ActionDesignatorType),
        strategies=[
            QueryStrategy.HETEROGENEOUS,
            QueryStrategy.HETEROGENEOUS_CODE_HEAVY,
            QueryStrategy.HETEROGENEOUS_TEXT_HEAVY,
        ],
        exclude_current_ad=exclude_current_ad,
        experiment_group="heterogeneous_ablation",
    )


def generate_hybrid_ablation(
    run_id: str,
    output_base_dir: Path,
    exclude_current_ad: bool = True,
) -> List[RecallExperimentConfig]:
    """
    Ablation study: Test true hybrid strategies (dense + fulltext).

    Combines:
    - Dense embeddings (CodeBERT / SentenceTransformer)
    - Fulltext search (Lucene TF-IDF scoring)

    This tests the traditional "hybrid search" definition.

    Args:
        run_id: Run ID for the experiment
        output_base_dir: Base output directory
        exclude_current_ad: Whether to exclude target AD from retrieval
    """
    return generate_experiment_grid(
        run_id=run_id,
        output_base_dir=output_base_dir,
        action_designators=list(ActionDesignatorType),
        strategies=[
            QueryStrategy.HYBRID_CODE,
            QueryStrategy.HYBRID_TEXT,
            QueryStrategy.HYBRID_HETEROGENEOUS,
        ],
        exclude_current_ad=exclude_current_ad,
        experiment_group="hybrid_ablation",
    )


# ==============================================================================
# Experiment Execution


class RecallExperimentRunner:
    """
    Executes retrieval experiments defined by ExperimentConfig.

    NEVER hardcodes experiment logic - only executes configurations.
    All experiment variations come from ExperimentConfig objects.

    Features:
    - Progress tracking with incremental saves
    - Error handling and recovery
    - Structured output organization
    - Integration with existing retrieval infrastructure
    """

    def __init__(
        self,
        driver: Driver,
        output_dir: Path,
        neo4j_database: str = "neo4j",
    ):
        """
        Initialize experiment runner.

        Args:
            driver: Neo4j driver connection
            output_dir: Base directory for experiment results
            neo4j_database: Neo4j database name
        """
        self.driver = driver
        self.output_dir = Path(output_dir)
        self.neo4j_database = neo4j_database

        self.hybrid_rag_retriever = HybridRAGRetriever(
            driver=driver,
            neo4j_database=neo4j_database,
        )

        # Create output structure

        self.output_dir.mkdir(parents=True, exist_ok=True)
        (self.output_dir / "by_experiment").mkdir(exist_ok=True)
        (self.output_dir / "by_action_designator").mkdir(exist_ok=True)
        (self.output_dir / "by_modality").mkdir(exist_ok=True)
        (self.output_dir / "by_strategy").mkdir(exist_ok=True)
        (self.output_dir / "by_kw_filter").mkdir(exist_ok=True)
        (self.output_dir / "by_node_type").mkdir(exist_ok=True)

    def execute_experiment(
        self, config: RecallExperimentConfig
    ) -> RecallExperimentResult:
        """
        Execute single experiment based on configuration.

        This method should NEVER change regardless of experiment type.
        All variations are expressed through ExperimentConfig.

        Args:
            config: Experiment configuration

        Returns:
            ExperimentResult with retrieval results and metadata
        """
        try:
            result = self.hybrid_rag_retriever.retrieve(
                action_name=config.action_designator,
                strategy=config.strategy,
                query_text=config.query_text,
                excluded_keywords=config.excluded_keywords,
                included_keywords=config.included_keywords,
                node_types=config.node_types,
                top_k=config.top_k,
            )

            return RecallExperimentResult(
                config=config,
                retrieval_result=result,
                success=True,
            )

        except Exception as e:
            print(f"  (!) Error: {e}")
            return RecallExperimentResult(
                config=config,
                retrieval_result=None,
                success=False,
                error_message=str(e),
            )

    def execute_all(
        self,
        configs: List[RecallExperimentConfig],
        save_incremental: bool = True,
    ) -> List[RecallExperimentResult]:

        results = []
        total = len(configs)

        print(f"\n{'='*80}")
        print(f"RETRIEVAL EXPERIMENTS")
        print(f"{'='*80}")
        print(f"Total experiments: {total}")
        print(f"Output directory: {self.output_dir}")
        print(f"{'='*80}\n")

        # Save experiment plan
        self._save_experiment_plan(configs)

        for i, config in enumerate(configs, 1):
            print(f"\n[{i}/{total}] {config.experiment_id}")
            print(f"   {config.name}")

            # Execute experiment
            result = self.execute_experiment(config)
            results.append(result)

            # Log results

            if result.success and result.retrieval_result:
                print(f"    Retrieved {result.retrieval_result.total_retrieved} nodes")
                print(f"   ⏱  {result.retrieval_result.execution_time_ms:.1f}ms")
                print(f" Avg score: {result.retrieval_result.avg_score:.3f}")

                if result.retrieval_result.avg_similarity_breakdown:
                    breakdown_str = ", ".join(
                        f"{k}: {v:.3f}"
                        for k, v in result.retrieval_result.avg_similarity_breakdown.items()
                    )
                    print(f"    Breakdown: {breakdown_str}")
            else:
                print(f"   (!) Failed: {result.error_message}")

            if save_incremental:
                self._save_result(result)

        self._save_aggregated_results(results)

        self._print_summary(results)

        return results

    def _save_experiment_plan(self, configs: List[RecallExperimentConfig]) -> None:
        """Save experiment plan to JSON."""
        plan_file = self.output_dir / "00_experiment_plan.json"

        plan = {
            "total_experiments": len(configs),
            "created_at": datetime.now().isoformat(),
            "experiments": [c.to_dict() for c in configs],
        }

        with open(plan_file, "w", encoding="utf-8") as f:
            json.dump(plan, f, indent=2)

        print(f" Saved experiment plan: {plan_file}")

    def _save_result(self, result: RecallExperimentResult) -> None:
        """Save individual experiment result."""
        filepath = (
            self.output_dir / "by_experiment" / f"{result.config.experiment_id}.json"
        )

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(result.to_dict(), f, indent=2)

    def _save_aggregated_results(self, results: List[RecallExperimentResult]) -> None:
        """Save results aggregated by different dimensions."""

        # Aggregate by ActionDesignator
        by_ad = {}
        for result in results:
            ad_name = result.config.action_designator.class_name()
            if ad_name not in by_ad:
                by_ad[ad_name] = []
            by_ad[ad_name].append(result.to_dict())

        for ad_name, ad_results in by_ad.items():
            filepath = self.output_dir / "by_action_designator" / f"{ad_name}.json"
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(ad_results, f, indent=2)

        # Aggregate by modality (IndexType)
        by_modality = {}
        for result in results:
            modality = result.config.index_type.value
            if modality not in by_modality:
                by_modality[modality] = []
            by_modality[modality].append(result.to_dict())

        for modality, mod_results in by_modality.items():
            filepath = self.output_dir / "by_modality" / f"{modality}.json"
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(mod_results, f, indent=2)

        # Aggregate by strategy
        by_strategy = {}
        for result in results:
            strategy = result.config.strategy.value
            if strategy not in by_strategy:
                by_strategy[strategy] = []
            by_strategy[strategy].append(result.to_dict())

        for strategy, strat_results in by_strategy.items():
            filepath = self.output_dir / "by_strategy" / f"{strategy}.json"
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(strat_results, f, indent=2)

        # Aggregate by keyword filter type
        by_kw_filter = {}
        for result in results:
            # Determine filter type
            has_excluded = (
                result.config.excluded_keywords is not None
                and len(result.config.excluded_keywords) > 0
            )
            has_included = (
                result.config.included_keywords is not None
                and len(result.config.included_keywords) > 0
            )

            if has_excluded and has_included:
                filter_type = "excluded_and_included"
            elif has_excluded:
                filter_type = "excluded_only"
            elif has_included:
                filter_type = "included_only"
            else:
                filter_type = "no_filtering"

            if filter_type not in by_kw_filter:
                by_kw_filter[filter_type] = []
            by_kw_filter[filter_type].append(result.to_dict())

        for filter_type, filter_results in by_kw_filter.items():
            filepath = self.output_dir / "by_kw_filter" / f"{filter_type}.json"
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(filter_results, f, indent=2)

        by_node_type = {}
        for result in results:
            node_types = (
                result.config.node_types
                if result.config.node_types is not None
                else ["all_types"]
            )
            for nt in node_types:
                nt_name = nt.value if isinstance(nt, NodeType) else str(nt)
                if nt_name not in by_node_type:
                    by_node_type[nt_name] = []
                by_node_type[nt_name].append(result.to_dict())
        for node_type, node_type_results in by_node_type.items():
            filepath = self.output_dir / "by_node_type" / f"{node_type}.json"
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(node_type_results, f, indent=2)

        # Save overall summary
        summary_file = self.output_dir / "01_execution_summary.json"
        summary = {
            "total_experiments": len(results),
            "successful": sum(1 for r in results if r.success),
            "failed": sum(1 for r in results if not r.success),
            "by_action_designator": {k: len(v) for k, v in by_ad.items()},
            "by_modality": {k: len(v) for k, v in by_modality.items()},
            "by_strategy": {k: len(v) for k, v in by_strategy.items()},
            "by_kw_filter": {k: len(v) for k, v in by_kw_filter.items()},
            "by_node_type": {k: len(v) for k, v in by_node_type.items()},
            "completed_at": datetime.now().isoformat(),
        }

        with open(summary_file, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)

    def _print_summary(self, results: List[RecallExperimentResult]) -> None:
        """Print execution summary."""
        successful = [r for r in results if r.success]
        failed = [r for r in results if not r.success]

        print(f"\n{'='*80}")
        print(f"EXPERIMENT SUMMARY")
        print(f"{'='*80}")
        print(f"Total: {len(results)}")
        print(f"Successful: {len(successful)}")
        print(f"Failed: {len(failed)}")

        if successful:
            # Filter to only results that have retrieval_result (double safety check)
            successful_with_results = [
                r for r in successful if r.retrieval_result is not None
            ]

            if successful_with_results:
                avg_time = sum(
                    r.retrieval_result.execution_time_ms
                    for r in successful_with_results
                ) / len(successful_with_results)
                avg_nodes = sum(
                    r.retrieval_result.total_retrieved for r in successful_with_results
                ) / len(successful_with_results)

                # Filter out None scores when calculating average
                valid_scores = [
                    r.retrieval_result.avg_score
                    for r in successful_with_results
                    if r.retrieval_result.avg_score is not None
                ]
                avg_score = (
                    sum(valid_scores) / len(valid_scores) if valid_scores else None
                )

                print(f"\nAverages (successful experiments):")
                print(f"  Time: {avg_time:.1f}ms")
                print(f"  Nodes retrieved: {avg_nodes:.1f}")
                if avg_score is not None:
                    print(f"  Score: {avg_score:.3f}")
                else:
                    print(f"  Score: N/A (no valid scores)")

                # Calculate average similarity breakdown across all experiments
                all_breakdown_keys = set()
                for r in successful_with_results:
                    if r.retrieval_result.avg_similarity_breakdown:
                        all_breakdown_keys.update(
                            r.retrieval_result.avg_similarity_breakdown.keys()
                        )

                if all_breakdown_keys:
                    print(f"\n  Avg Similarity Breakdown:")
                    for key in sorted(all_breakdown_keys):
                        scores = [
                            r.retrieval_result.avg_similarity_breakdown.get(key)
                            for r in successful_with_results
                            if r.retrieval_result.avg_similarity_breakdown
                            and r.retrieval_result.avg_similarity_breakdown.get(key)
                            is not None
                        ]
                        if scores:
                            avg_component = sum(scores) / len(scores)
                            print(f"    {key}: {avg_component:.3f}")
                        else:
                            print(f"    {key}: N/A (no valid scores)")

        print(f"\nResults saved to: {self.output_dir}")
        print(f"{'='*80}\n")


# ==============================================================================
# Main Entry Point


def run_retrieval_experiments(
    driver: Driver,
    output_dir: Path,
    run_id: str,
    experiment_type: str = "validation",
    neo4j_database: str = "neo4j",
) -> List[RecallExperimentResult]:
    """
    Main entry point for running retrieval experiments.

    Args:
        driver: Neo4j driver connection
        output_dir: Directory for experiment results
        run_id: Run ID for the experiment
        experiment_type: Type of experiments to run:
            - 'validation': Small validation set
            - 'full': Full grid fo all ablations, including keyword filtering
            - 'strategy_ablation': Test strategy contributions
            - 'keyword_ablation': Test keyword filtering impact
            - 'fulltext': Lucene TF-IDF fulltext search
            - 'node_type_ablation': Test node type filtering impact
            - 'heterogeneous': Code + text embeddings
            - 'hybrid': Dense + fulltext embeddings
        neo4j_database: Neo4j database name

    Returns:
        List of ExperimentResult objects
    """

    # Get output_base_dir from output_dir (it should be the run directory)
    output_base_dir = output_dir.parent.parent

    match experiment_type:

        # small validation set
        case "validation" | "val" | "v":
            configs = generate_validation_set(run_id, output_base_dir)

        # only modulate `QueryStrategy``
        case "strategy_ablation" | "strategy" | "strat" | "qs":
            configs = generate_strategy_ablation(run_id, output_base_dir)

        # test impact of keyword filtering
        case "keyword_ablation" | "keywords" | "kw":
            configs = generate_keyword_filtering_ablation(run_id, output_base_dir)

        # Fulltext search experiments (Lucene TF-IDF)
        case "fulltext" | "sparse" | "ft" | "tfidf":
            configs = generate_fulltext_experiments(run_id, output_base_dir)

        # test impact of node type filtering
        case "node_type_ablation" | "node_type" | "nt":
            configs = generate_node_type_filtering_experiments(run_id, output_base_dir)

        # test heterogeneous embeddings (code + text with different models)
        case "heterogeneous" | "multi_modal" | "het" | "mm":
            configs = generate_heterogeneous_ablation(run_id, output_base_dir)

        # test true hybrid search (dense + fulltext)
        case "hybrid" | "hyb":
            configs = generate_hybrid_ablation(run_id, output_base_dir)

        # default: full grid over all parameters (includes keyword filtering variants)
        case "full" | "f" | _:
            base_configs = generate_experiment_grid(
                run_id=run_id,
                output_base_dir=output_base_dir,
                action_designators=list(ActionDesignatorType),
                experiment_group="full_grid",
            )
            kw_configs = generate_keyword_filtering_ablation(run_id, output_base_dir)
            configs = base_configs + kw_configs

    runner = RecallExperimentRunner(
        driver=driver,
        output_dir=output_dir,
        neo4j_database=neo4j_database,
    )

    return runner.execute_all(configs)
