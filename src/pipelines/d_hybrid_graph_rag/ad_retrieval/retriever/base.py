"""Base retriever class for ActionDesignator blueprint retrieval."""

__author__ = ["Janne Elias Gorsolke"]

import re
import time
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple

from neo4j import Driver

from ..models import (
    ActionDesignatorNode,
    ActionDesignatorBlueprint,
    CandidateResult,
    RetrievalPath,
)
from ...ad_retrieval._config import ADRetrievalConfig, build_configs
from ...ad_retrieval._constants import (
    AD_INPUT_DIR,
    AD_KEYWORDS,
    MAX_SHORTEST_K,
    MIN_CANDIDATE_SCORE,
    MIN_REQUIRED_KEYWORD_MATCHES,
    QUERY_TIMEOUT_SECONDS,
    SYSTEM_QUERIES,
    RetrievalExpType,
)
from src._global.constants.action_designators import ActionDesignatorType
from src.pipelines.d_hybrid_graph_rag.constants.nodes_rel_types import NodeType
from src.pipelines.d_hybrid_graph_rag.graph_store import Neo4jConfig
from src.pipelines.d_hybrid_graph_rag.graph_store.queries import BlueprintCypherQueries
from src.pipelines.d_hybrid_graph_rag.graph_store.neo4j_retriever import (
    Neo4jHybridRetriever,
)
from src.pipelines.d_hybrid_graph_rag.graph_store.neo4j_store import Neo4jGraphStore


class ActionDesigntorRetriever:
    """
    Retrieves ActionDesignator subgraph structure using configurable strategies.

    Strategies tested:
    1. SEMANTIC_ONLY: Pure embedding similarity (baseline)
    2. KEYWORD_ASSISTED: Semantic + keyword filtering
    3. STRUCTURE_MODULE: Semantic + MODULE-DEFINES constraint
    4. STRUCTURE_INHERITANCE: Semantic + INHERITS_FROM constraint
    5. FULL_GRAPH: All constraints combined
    6. RERANKING: Get all Designators, then rerank by description
    7. EXEMPLAR_BASED: Use random ActionDesignator and force desired Action name
    """

    def __init__(
        self,
        driver: Driver,
        run_id: str,
        output_base_dir: Path,
        neo4j_database: str = "neo4j",
    ):
        """Initialize with Neo4j connection."""
        self.driver = driver
        self.run_id = run_id
        self.output_base_dir = output_base_dir
        self.database = neo4j_database

        self.neo4j_retriever = Neo4jHybridRetriever(
            driver=driver,
            neo4j_database=neo4j_database,
        )

        self.graph_store = Neo4jGraphStore(Neo4jConfig())
        self.graph_store.driver = driver

        print("BlueprintRetriever initialized")

    # ==========================================================================
    # Strategy-Based Retrieval

    def retrieve_with_strategy(
        self,
        target_action: ActionDesignatorType,
        strategy: RetrievalExpType,
        user_query: Optional[str] = None,
    ) -> ActionDesignatorBlueprint:
        """
        Retrieve ActionDesignator using a specific strategy.

        This is the main entry point for the experiment comparing different
        retrieval approaches.

        Args:
            target_action: The ActionDesignator to find
            strategy: Which retrieval strategy to use
            user_query: Optional custom query (defaults to action's prompt)

        Returns:
            ActionDesignatorBlueprint with candidate and metrics
        """
        from .helpers import (
            build_exclusions_for_other_actions,
            get_system_query_for_strategy,
        )
        from .strategies import execute_strategy

        start_time = time.time()

        blueprint = ActionDesignatorBlueprint(
            target_action=target_action.class_name(),
            graph_store=self.graph_store,  # Pass graph store for on-demand node fetching
        )

        # Get strategy configuration
        all_action_names = [a.value for a in ActionDesignatorType]
        configs = build_configs(
            run_id=self.run_id,
            output_base_dir=self.output_base_dir,
            target_action_name=target_action.value,
            all_action_names=all_action_names,
        )
        config = configs[strategy]

        query = user_query or target_action.simple_user_prompt()

        t0 = time.time()
        print(
            f"Retrieving {target_action.class_name()} with strategy: {strategy.value}"
        )
        print(f"  Config: {config.describe()}")
        print(f"  Query: {query}")

        # Build exclusion list (other actions, not target!)
        t1 = time.time()
        exclusions = build_exclusions_for_other_actions(target_action)
        # print(f"  [TIMING] Built exclusions in {(time.time()-t1)*1000:.1f}ms")

        # Store configuration metadata in blueprint for traceability
        blueprint.strategy_config = config
        blueprint.user_query = query
        blueprint.system_query = get_system_query_for_strategy(strategy)
        blueprint.exclusions_applied = (
            exclusions if config.exclude_other_actions else []
        )

        # Execute strategy-specific retrieval
        t1 = time.time()
        # print(f"  [TIMING] Executing strategy: {strategy.value}")
        candidate = execute_strategy(
            retriever=self,
            target_action=target_action,
            config=config,
            query=query,
            exclusions=exclusions,
            blueprint=blueprint,
        )
        # print(f"  [TIMING] Strategy executed in {(time.time()-t1)*1000:.1f}ms")

        if candidate:
            blueprint.candidate_found = True
            blueprint.candidate_score = candidate.score
            blueprint.root_class = candidate

            # Validate structure via Neo4j query
            t1 = time.time()
            # print(f"  [TIMING] Validating candidate structure...")
            self._validate_candidate_structure(candidate)
            # print(f"  [TIMING] Validation done in {(time.time()-t1)*1000:.1f}ms")

            # Expand structure
            t1 = time.time()
            # print(f"  [TIMING] Expanding structure...")
            self._phase3_expand_structure(candidate, blueprint, exclusions=[])
            # print(f"  [TIMING] Structure expanded in {(time.time()-t1)*1000:.1f}ms")

            # Check correctness (now uses structural info)
            blueprint.candidate_correct = blueprint.is_correct_candidate(strict=True)

            print(f"  Result: {candidate.name} (score={candidate.score:.3f})")
            print(f"  Correct: {blueprint.candidate_correct}")
            print(f"  Reason: {blueprint.correctness_reason}")
        else:
            # No candidate found - populate failure reason
            candidates_count = len(blueprint.candidates_evaluated)
            if candidates_count == 0:
                blueprint.correctness_reason = (
                    f"No candidates returned by {config.strategy.value} query. "
                    f"Check: graph relationships, exclusion filters ({len(exclusions)} names excluded), "
                    f"or constraint requirements (module_defines={config.require_module_defines}, "
                    f"inheritance={config.require_inheritance})"
                )
            else:
                blueprint.correctness_reason = (
                    f"{candidates_count} candidates evaluated but none valid. "
                    f"All rejected during validation (check structural constraints or keyword matching)"
                )
            print(f"  Result: No candidate found")
            print(f"  Reason: {blueprint.correctness_reason}")

        blueprint.execution_time_ms = (time.time() - start_time) * 1000
        blueprint.phases_executed.append(f"strategy_{strategy.value}")

        return blueprint

    def _validate_candidate_structure(self, candidate: ActionDesignatorNode) -> None:
        """
        Validate a candidate's structural properties via Neo4j queries.

        Populates the candidate's structural flags:
        - has_module_defines: Is it defined directly by a MODULE?
        - has_valid_inheritance: Does it inherit from ActionDesignatorDescription?
        - is_inner_class: Is it nested inside another CLASS?
        - is_orm_class: Does it contain SQLAlchemy patterns?
        """
        node_id = candidate.node_id

        # Query 1: Check MODULE-DEFINES
        module_query = """
        MATCH (mod:MODULE)-[:DEFINES]->(c:CLASS {id: $node_id})
        RETURN mod.name AS module_name
        LIMIT 1
        """
        try:
            results = self.graph_store.query(module_query, {"node_id": node_id})
            if results:
                candidate.has_module_defines = True
                candidate.defining_module_name = results[0].get("module_name")
        except Exception as e:
            print(f"  Warning: MODULE-DEFINES check failed: {e}")

        # Query 2: Check INHERITS_FROM ActionDesignatorDescription
        inheritance_query = """
        MATCH (c:CLASS {id: $node_id})-[:INHERITS_FROM]->(parent:CLASS)
        RETURN parent.name AS parent_name
        LIMIT 1
        """
        try:
            results = self.graph_store.query(inheritance_query, {"node_id": node_id})
            if results:
                parent_name = results[0].get("parent_name", "")
                candidate.parent_class_name = parent_name
                candidate.has_valid_inheritance = (
                    "ActionDesignatorDescription" in parent_name
                    or "DesignatorDescription" in parent_name
                )
        except Exception as e:
            print(f"  Warning: INHERITS_FROM check failed: {e}")

        # Query 3: Check if inner class (defined by another CLASS)
        inner_class_query = """
        MATCH (outer:CLASS)-[:DEFINES]->(c:CLASS {id: $node_id})
        RETURN outer.name AS outer_class_name
        LIMIT 1
        """
        try:
            results = self.graph_store.query(inner_class_query, {"node_id": node_id})
            if results:
                candidate.is_inner_class = True
        except Exception as e:
            print(f"  Warning: inner class check failed: {e}")

        # ORM detection is already done in from_neo4j_record via content analysis
        # But let's also check the parent class name for "Action" (ORM pattern)
        if candidate.parent_class_name:
            if candidate.parent_class_name == "Action":
                # Inherits from just "Action" - likely ORM class
                candidate.is_orm_class = True

    # ==========================================================================
    # Phase 2: Shortest Path Search

    def _phase2_shortest_path_search(
        self,
        system_concept: ActionDesignatorNode,
        user_concept: ActionDesignatorNode,
        exclusions: List[str],
        min_score: float,
        max_k: int,
        blueprint: ActionDesignatorBlueprint,
        target_action_name: Optional[str] = None,
    ) -> Tuple[Optional[ActionDesignatorNode], int]:
        """
        Search for ActionDesignator candidate via shortest path.

        Validation is now done at the Neo4j query level via property constraints.
        Results returned are already filtered for:
        - Name contains 'Action'
        - Matches minimum keyword requirements
        - Excludes ORM nodes

        Args:
            target_action_name: Expected action name for validation constraint
                               (e.g., "PickUp" from PickUpAction)

        Returns:
            Tuple of (candidate_node, k_used) or (None, max_k)
        """
        print(
            f"Phase 2: Starting shortest path search from '{system_concept.name}' "
            f"to '{user_concept.name}' (max_k={max_k}, min_score={min_score})"
        )
        if target_action_name:
            print(f"  Target action constraint: '{target_action_name}'")

        # Build validation keywords including target action name
        validation_keywords = list(AD_KEYWORDS)
        if target_action_name:
            validation_keywords.append(target_action_name)
            if not target_action_name.endswith("Action"):
                validation_keywords.append(f"{target_action_name}Action")

        for k in range(1, max_k + 1):
            print(f"Trying shortest path with k={k}")

            candidates = self._query_shortest_path(
                start_id=system_concept.node_id,
                end_id=user_concept.node_id,
                k=k,
                exclusions=exclusions,
                validation_keywords=validation_keywords,
                min_score=min_score,
            )

            print(f"  Found {len(candidates)} validated candidates at k={k}")

            if candidates:
                # Take highest scoring candidate (already ordered by score in query)
                candidate_data = candidates[0]
                score = candidate_data.get("score", 0.0)
                keyword_matches = candidate_data.get("keyword_matches", 0)

                # Record candidate evaluation result
                result = CandidateResult(
                    node_id=candidate_data.get("id", ""),
                    name=candidate_data.get("name", ""),
                    node_type=candidate_data.get("type", ""),
                    score=score,
                    keyword_matches=[f"neo4j_matched:{keyword_matches}"],
                    description_score=0.0,
                    is_valid=True,
                    rejection_reason=None,
                )
                blueprint.candidates_evaluated.append(result)

                # Build the BlueprintNode
                provenance = RetrievalPath(
                    start_node_id=system_concept.node_id,
                    end_node_id=user_concept.node_id,
                    path_node_ids=candidate_data.get("path_nodes", []),
                    relationship_types=candidate_data.get("rel_types", []),
                    discovery_phase="shortest_path",
                    shortest_k=k,
                    accumulated_score=score,
                )
                node = ActionDesignatorNode.from_neo4j_record(
                    candidate_data, provenance
                )
                node.score = score
                print(
                    f"  FOUND valid candidate: {node.name} at k={k} "
                    f"(score={score:.3f}, keyword_matches={keyword_matches})"
                )
                return node, k

            print(f"No valid candidate at k={k}")

        print(f"Phase 2 FAILED: No valid candidate found up to k={max_k}")
        return None, max_k

    def _query_shortest_path(
        self,
        start_id: str,
        end_id: str,
        k: int,
        exclusions: List[str],
        validation_keywords: List[str],
        min_score: float,
    ) -> List[Dict[str, Any]]:
        """
        Query shortest path with validation constraints pushed into Neo4j.

        All filtering happens at the query level:
        - Exclusion by name
        - ORM exclusion
        - Action suffix requirement
        - Minimum keyword matches
        - Score threshold
        """
        # Build exclusion WHERE clause
        # NOTE: Use 'candidate' to match the variable name in shortest_path_candidates query
        exclusion_clauses = [
            f"NOT candidate.name CONTAINS '{exc}'" for exc in exclusions
        ]
        exclusion_clause = (
            " AND ".join(exclusion_clauses) if exclusion_clauses else "true"
        )

        query = BlueprintCypherQueries.shortest_path_candidates(
            k=k,
            exclusion_clause=exclusion_clause,
            validation_keywords=validation_keywords,
            min_keyword_matches=MIN_REQUIRED_KEYWORD_MATCHES,
            require_action_suffix=True,
            orm_exclude_keywords=None,  # allow mismatch on SQL classes
        )

        print(f"Shortest path query (k={k}):")
        print(f"  start_id: {start_id}")
        print(f"  end_id: {end_id}")
        print(f"  validation_keywords: {validation_keywords}")

        try:
            results = self.graph_store.query(
                query, {"start_id": start_id, "end_id": end_id, "top_k": 10}
            )

            # Filter by minimum score threshold
            validated_results = [r for r in results if r.get("score", 0.0) >= min_score]

            print(
                f"  Results: {len(results)} from Neo4j, "
                f"{len(validated_results)} passed score threshold {min_score}"
            )
            if validated_results:
                print(
                    f"  Best: {validated_results[0].get('name', 'N/A')} "
                    f"(score={validated_results[0].get('score', 0):.3f})"
                )
            return validated_results
        except Exception as e:
            print(f"Shortest path query failed: {e}")
            print(f"Query was:\n{query}")
            return []

    # ==========================================================================
    # Phase 3: Structure Expansion

    def _phase3_expand_structure(
        self,
        candidate: ActionDesignatorNode,
        blueprint: ActionDesignatorBlueprint,
        exclusions: List[str],
    ) -> None:
        """
        Expand the candidate CLASS to get full ActionDesignator structure.

        Similar to c_reconstruction.py but tracks provenance.
        """
        t0 = time.time()
        blueprint.root_class = candidate
        blueprint.add_node(candidate)

        # Query all DEFINES relationships from the candidate using BlueprintCypherQueries
        query = BlueprintCypherQueries.expand_defines()

        t1 = time.time()
        results = self.graph_store.query(
            query, {"node_id": candidate.node_id, "top_k": 100}
        )
        query_time = (time.time() - t1) * 1000
        # print(
        # f"  [TIMING] expand_defines query in {query_time:.1f}ms, found {len(results)} nodes"
        # )

        t1 = time.time()
        node_creation_times = []
        placeholder_expansion_times = []

        for i, record in enumerate(results):
            t_record = time.time()
            name = record.get("name", "")

            # Skip if excluded
            if any(exc.lower() in name.lower() for exc in exclusions):
                continue

            t_prov = time.time()
            provenance = RetrievalPath(
                start_node_id=candidate.node_id,
                end_node_id=record.get("node_id", ""),
                relationship_types=[record.get("rel_type", "DEFINES")],
                discovery_phase="structure_expansion",
            )
            prov_time = (time.time() - t_prov) * 1000

            t_node = time.time()
            child_node = ActionDesignatorNode.from_neo4j_record(record, provenance)
            child_node.parent_id = candidate.node_id
            blueprint.add_node(child_node)
            node_time = (time.time() - t_node) * 1000
            node_creation_times.append(node_time)

            # Categorize
            if child_node.node_type == NodeType.CLASS:
                # Inner Action class
                if "Action" in name and name != candidate.name:
                    blueprint.inner_action_class = child_node
            elif child_node.node_type in [NodeType.METHOD, NodeType.FUNCTION]:
                blueprint.methods.append(child_node)

            # Recursively expand if needed
            if child_node.content and "{:" in child_node.content:
                t_ph = time.time()
                self._expand_placeholders(child_node, blueprint, exclusions)
                ph_time = (time.time() - t_ph) * 1000
                placeholder_expansion_times.append(ph_time)

            record_time = (time.time() - t_record) * 1000

        processing_time = (time.time() - t1) * 1000
        avg_node_time = (
            sum(node_creation_times) / len(node_creation_times)
            if node_creation_times
            else 0
        )
        total_placeholder_time = sum(placeholder_expansion_times)

        # print(f"  [TIMING] Processed {len(results)} nodes in {processing_time:.1f}ms")
        # print(f"  [TIMING]   - Avg node creation: {avg_node_time:.1f}ms")
        print(
            # f"  [TIMING]   - Total placeholder expansion: {total_placeholder_time:.1f}ms ({len(placeholder_expansion_times)} nodes)"
        )
        # print(f"  [TIMING] Total structure expansion in {(time.time()-t0)*1000:.1f}ms")

    def _expand_placeholders(
        self,
        node: ActionDesignatorNode,
        blueprint: ActionDesignatorBlueprint,
        exclusions: List[str],
        depth: int = 0,
        max_depth: int = 10,
    ) -> None:
        """Recursively expand placeholders in node content."""
        t_start = time.time()

        if depth >= max_depth:
            return

        if not node.content:
            return

        placeholders = re.findall(r"\{:[A-Z]+:[^}]+\}", node.content)

        fetch_times = []
        for i, placeholder in enumerate(placeholders):
            match = re.search(r"\{:[A-Z]+:(.+?)_([a-f0-9]+)\}", placeholder)
            if not match:
                continue

            name_part, node_id = match.group(1), match.group(2)
            full_id = f"{name_part}_{node_id}"

            # Skip if already in blueprint
            if node_id in blueprint.all_nodes or full_id in blueprint.all_nodes:
                continue

            # Fetch the referenced node
            t_fetch = time.time()
            ref_node = self._fetch_node_by_id(node_id) or self._fetch_node_by_id(
                full_id
            )
            fetch_time = (time.time() - t_fetch) * 1000
            fetch_times.append(fetch_time)

            if not ref_node:
                continue

            name = ref_node.get("name", "")
            if any(exc.lower() in name.lower() for exc in exclusions):
                continue

            provenance = RetrievalPath(
                start_node_id=node.node_id,
                end_node_id=ref_node.get("node_id", ""),
                discovery_phase=f"placeholder_expansion_depth_{depth}",
            )

            child_node = ActionDesignatorNode.from_neo4j_record(ref_node, provenance)
            child_node.parent_id = node.node_id
            blueprint.add_node(child_node)

            # Categorize
            if child_node.node_type in [NodeType.METHOD, NodeType.FUNCTION]:
                if child_node not in blueprint.methods:
                    blueprint.methods.append(child_node)

            # Recurse
            if child_node.content and "{:" in child_node.content:
                self._expand_placeholders(child_node, blueprint, exclusions, depth + 1)

        total_time = (time.time() - t_start) * 1000
        if depth == 0 and (total_time > 100 or fetch_times):
            avg_fetch = sum(fetch_times) / len(fetch_times) if fetch_times else 0
            total_fetch = sum(fetch_times)

    def _fetch_node_by_id(self, node_id: str) -> Optional[Dict[str, Any]]:
        """Fetch a node by its ID using BlueprintCypherQueries."""
        query = BlueprintCypherQueries.fetch_node_by_id()
        results = self.graph_store.query(query, {"node_id": node_id})
        return results[0] if results else None
