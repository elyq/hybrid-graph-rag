"""
Retrieval Strategies for ActionDesignator Reconstruction

This module implements different retrieval strategies to find ActionDesignator-related
nodes WITHOUT knowing their exact IDs. Used for:
1. Validating retrieval quality on known designators (reconstruction)
2. Generalizing to unknown designators (generation)

Important: Needs to filter out target action names to test retrieval quality.
"""

__author__ = ["Janne Elias Gorsolke"]

from dataclasses import dataclass
from typing import List, Dict, Any, Optional, Set

import time

from neo4j import Driver


from src.pipelines.d_hybrid_graph_rag.ad_retrieval._constants import TOP_K
from src.pipelines.d_hybrid_graph_rag.constants.nodes_rel_types import NodeType
from src.pipelines.d_hybrid_graph_rag.graph_store.neo4j_retriever import (
    Neo4jHybridRetriever,
)
from src._global.constants.action_designators import ActionDesignatorType
from src.pipelines.d_hybrid_graph_rag.base_classes.query_result import QueryMatch
from src.pipelines.d_hybrid_graph_rag.constants.query_strategy import QueryStrategy


# ==============================================================================


@dataclass
class RetrievalResult:
    """Results from a single retrieval run."""

    strategy: QueryStrategy
    action_type: ActionDesignatorType
    excluded_keywords: Optional[List[str]]
    retrieved_nodes: List[QueryMatch]
    total_retrieved: int

    # Metadata
    query_text: str
    top_k: int
    execution_time_ms: float

    # Keyword filtering
    included_keywords: Optional[List[str]] = None

    # Node type filtering
    filtered_node_types: Optional[List[NodeType]] = None

    # For Analysis
    node_types_retrieved: Dict[str, int] = None  # NodeType - count
    modalities_retrieved: Dict[str, int] = None  # Modality - count
    avg_score: Optional[float] = None  # None if no valid scores
    avg_similarity_breakdown: Dict[str, Optional[float]] = None  # component - avg score

    # Multi-step retrieval metadata ~ like CODE_VIA_DESCRIPTION
    retrieval_metadata: Dict[str, Any] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        excluded_kw_strings = None
        if self.excluded_keywords:
            excluded_kw_strings = [
                kw.class_name() if isinstance(kw, ActionDesignatorType) else str(kw)
                for kw in self.excluded_keywords
            ]

        included_kw_strings = None
        if self.included_keywords:
            included_kw_strings = [
                kw.class_name() if isinstance(kw, ActionDesignatorType) else str(kw)
                for kw in self.included_keywords
            ]

        node_type_strings = None
        if self.filtered_node_types:
            node_type_strings = [nt.value for nt in self.filtered_node_types]

        ret = {
            "strategy": self.strategy.value,
            "action_name": self.action_type.class_name(),
            "excluded_keywords": excluded_kw_strings,
            "included_keywords": included_kw_strings,
            "filtered_node_types": node_type_strings,
            "total_retrieved": self.total_retrieved,
            "query_text": self.query_text,
            "top_k": self.top_k,
            "execution_time_ms": self.execution_time_ms,
            "node_types_retrieved": self.node_types_retrieved,
            "modalities_retrieved": self.modalities_retrieved,
            "avg_score": self.avg_score,  # Can be None
            "retrieved_nodes": [],
        }

        # Filter out None values from avg_similarity_breakdown for cleaner JSON
        if self.avg_similarity_breakdown and len(self.avg_similarity_breakdown) > 1:
            filtered_breakdown = {
                k: v for k, v in self.avg_similarity_breakdown.items() if v is not None
            }
            if filtered_breakdown:
                ret["avg_similarity_breakdown"] = filtered_breakdown

        if self.retrieval_metadata and len(self.retrieval_metadata) > 0:
            ret["retrieval_metadata"] = self.retrieval_metadata

        for node in self.retrieved_nodes:
            ret["retrieved_nodes"].append(
                {
                    "node_id": node.node_id,
                    "score": float(node.score),
                    "node_type": node.node_type,
                    "modality": node.modality,
                    "name": node.name,
                }
            )

            if node.description:
                ret["retrieved_nodes"][-1]["description"] = node.description

            if node.similarity_breakdown:
                ret["retrieved_nodes"][-1][
                    "similarity_breakdown"
                ] = node.similarity_breakdown

            # Include raw scores if available (for fulltext normalization comparison)
            if node.similarity_breakdown_raw:
                ret["retrieved_nodes"][-1][
                    "similarity_breakdown_raw"
                ] = node.similarity_breakdown_raw

        return ret


@dataclass
class CrossStrategyComparison:
    """Comparison of multiple retrieval strategies for same action."""

    action_name: ActionDesignatorType
    strategies: List[RetrievalResult]

    unique_nodes_per_strategy: Dict[str, Set[str]]  # strategy -> node_ids
    overlapping_nodes: Set[str]  # Found by all strategies
    strategy_specific_nodes: Dict[str, Set[str]]  # Found by only one

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "action_name": self.action_name.class_name(),
            "strategies": [s.to_dict() for s in self.strategies],
            "unique_nodes_per_strategy": {
                k: list(v) for k, v in self.unique_nodes_per_strategy.items()
            },
            "overlapping_nodes": list(self.overlapping_nodes),
            "strategy_specific_nodes": {
                k: list(v) for k, v in self.strategy_specific_nodes.items()
            },
            "total_unique_nodes": len(
                set().union(*self.unique_nodes_per_strategy.values())
            ),
        }


# ==============================================================================
# Hybrid Graph RAG Retriever for 'ActionDesignators'


class HybridRAGRetriever:
    """
    Retriever for ActionDesignator-related nodes WITHOUT knowing their IDs.

    Use as intermediate step between deterministic reconstruction and generation.

    All actual retrieval logic delegates to Neo4jHybridRetriever.
    This class only adds timing, analysis, and the FLEXIBLE meta-strategy.
    """

    def __init__(
        self,
        driver: Driver,
        # TODO: can you default neo4j configs <- global config, neo4j config db name
        neo4j_database: str = "neo4j",
    ):
        """Initialize with Neo4j connection.

        Args:
            driver: Neo4j driver connection
            neo4j_database: Neo4j database name
        """
        self.neo4j_retriever = Neo4jHybridRetriever(
            driver=driver,
            neo4j_database=neo4j_database,
        )

    def retrieve(
        self,
        strategy: QueryStrategy,
        action_name: ActionDesignatorType,
        query_text: str,
        excluded_keywords: Optional[List[str]] = None,
        included_keywords: Optional[List[str]] = None,
        node_types: Optional[List[NodeType]] = None,
        top_k: int = TOP_K,
    ) -> RetrievalResult:
        """
        Retrieve nodes using specified strategy with timing and analysis.

        Delegates all retrieval to Neo4jHybridRetriever.find_action_designator().

        Args:
            strategy: Query strategy to use
            action_name: Target ActionDesignator
            query_text: Natural language query
            excluded_keywords: Keywords to exclude (None = no filtering)
            included_keywords: Keywords that must be present (None = no requirement)
            node_types: Filter by specific node types (None = all types)
            top_k: Number of results to retrieve
        """

        start_time = time.time()
        query_result_metadata = None

        if strategy == QueryStrategy.FLEXIBLE:
            # FLEXIBLE: parallel fusion of all base strategies
            filtered_results = self._retrieve_flexible(
                action_name=action_name,
                query_text=query_text,
                excluded_keywords=excluded_keywords,
                included_keywords=included_keywords,
                top_k=top_k,
            )
        else:
            # All other strategies: use the specified strategy directly
            result = self.neo4j_retriever.find_action_designator(
                ad_type=action_name,
                query_text=query_text,
                strategy=strategy,
                top_k=top_k,
                exclude_action_names=excluded_keywords,
                include_keywords=included_keywords,
                node_types=node_types,
            )
            filtered_results = result.matches
            # add intermediate retrieval data if CODE_VIA_DESCRIPTION
            query_result_metadata = getattr(result, "strategy_metadata", None)

        execution_time = (time.time() - start_time) * 1000  # ms

        # Analyze retrieved nodes
        node_type_counts = {}
        modalities = {}
        for node in filtered_results:
            node_type_counts[node.node_type] = (
                node_type_counts.get(node.node_type, 0) + 1
            )
            modalities[node.modality] = modalities.get(node.modality, 0) + 1

        avg_score = (
            sum(n.score for n in filtered_results) / len(filtered_results)
            if filtered_results
            else 0.0
        )

        # Calculate average similarity breakdown across all nodes

        avg_breakdown = {}
        if filtered_results:
            # Collect all breakdown keys
            all_keys = set()
            for node in filtered_results:
                if node.similarity_breakdown:
                    all_keys.update(node.similarity_breakdown.keys())

            # Calculate average for each component, excluding missing scores
            for key in all_keys:
                scores = [
                    node.similarity_breakdown.get(key)
                    for node in filtered_results
                    if node.similarity_breakdown
                    and node.similarity_breakdown.get(key) is not None
                ]
                avg_breakdown[key] = sum(scores) / len(scores) if scores else None

        return RetrievalResult(
            strategy=strategy,
            action_type=action_name,
            excluded_keywords=excluded_keywords,
            included_keywords=included_keywords,
            filtered_node_types=node_types,
            retrieved_nodes=filtered_results,
            total_retrieved=len(filtered_results),
            query_text=query_text,
            top_k=top_k,
            execution_time_ms=execution_time,
            node_types_retrieved=node_type_counts,
            modalities_retrieved=modalities,
            avg_score=avg_score,
            avg_similarity_breakdown=avg_breakdown,
            retrieval_metadata=query_result_metadata,
        )

    def _retrieve_flexible(
        self,
        action_name: ActionDesignatorType,
        query_text: str,
        excluded_keywords: List[str],
        included_keywords: Optional[List[str]] = None,
        top_k: int = TOP_K,
    ) -> List[QueryMatch]:
        """
        Called within retrieve();

        - parallel execution + fusion of all base strategies.
        - runs multiple strategies concurrently, deduplicates, tracks provenance,
            and returns top-k by combined score.

        Returns:
            Combined and re-ranked list of search results and metadata
        """
        from concurrent.futures import ThreadPoolExecutor, as_completed

        base_strategies = QueryStrategy.base_strategies()

        individual_top_k = max(5, top_k)
        all_results: Dict[str, QueryMatch] = {}

        def run_strategy(strat: QueryStrategy) -> List[QueryMatch]:
            """Execute single strategy via Neo4jHybridRetriever."""
            try:
                result = self.neo4j_retriever.find_action_designator(
                    ad_type=action_name,
                    query_text=query_text,
                    strategy=strat,
                    top_k=individual_top_k,
                    exclude_action_names=excluded_keywords,
                    include_keywords=included_keywords,
                )
                return result.matches
            except Exception as e:
                print(f"Warning: Strategy {strat.value} failed: {e}")
                return []

        # Parallel execution
        with ThreadPoolExecutor(max_workers=len(base_strategies)) as executor:
            futures = {
                executor.submit(run_strategy, strat): strat for strat in base_strategies
            }

            for future in as_completed(futures):
                strategy = futures[future]
                try:
                    results = future.result()

                    # Merge: keep highest score per node + track provenance
                    for node in results:
                        node_id = node.node_id
                        if (
                            node_id not in all_results
                            or node.score > all_results[node_id].score
                        ):
                            metadata = node.node_data or {}
                            if "found_by_strategies" not in metadata:
                                metadata["found_by_strategies"] = []
                            if strategy.value not in metadata["found_by_strategies"]:
                                metadata["found_by_strategies"].append(strategy.value)

                            all_results[node_id] = QueryMatch(
                                node_id=node.node_id,
                                score=node.score,
                                node_type=node.node_type,
                                modality=node.modality,
                                name=node.name,
                                description=node.description,
                                node_data=metadata,
                            )

                except Exception as e:
                    print(f"Warning: Failed to process {strategy.value}: {e}")

        sorted_results = sorted(
            all_results.values(), key=lambda x: x.score, reverse=True
        )
        return sorted_results[:top_k]
