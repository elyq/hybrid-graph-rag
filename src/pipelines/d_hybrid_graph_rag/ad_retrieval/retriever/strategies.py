"""Retrieval strategy implementations for ActionDesignator blueprint retrieval."""

__author__ = ["Janne Elias Gorsolke"]

import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from typing import Dict, List, Any, Optional

from ..models import (
    ActionDesignatorNode,
    ActionDesignatorBlueprint,
    CandidateResult,
    RetrievalPath,
)
from ...ad_retrieval._config import ADRetrievalConfig
from ...ad_retrieval._constants import (
    QUERY_TIMEOUT_SECONDS,
    RetrievalExpType,
)
from src._global.constants.action_designators import ActionDesignatorType
from src.pipelines.d_hybrid_graph_rag.graph_store.queries import BlueprintCypherQueries

from .helpers import compute_description_similarity, compute_code_structure_similarity


def execute_strategy(
    retriever,  # ActionDesigntorRetriever instance
    target_action: ActionDesignatorType,
    config: ADRetrievalConfig,
    query: str,
    exclusions: List[str],
    blueprint: ActionDesignatorBlueprint,
) -> Optional[ActionDesignatorNode]:
    """
    Execute a specific retrieval strategy.

    Returns the best candidate found, or None.
    """
    target_name = target_action.value  # e.g., "PickUp"

    if config.strategy == RetrievalExpType.SEMANTIC_ONLY:
        return retrieve_semantic_only(retriever, query, blueprint)

    elif config.strategy == RetrievalExpType.KEYWORD_ASSISTED:
        return retrieve_with_keywords(
            retriever=retriever,
            query=query,
            target_name=target_name,
            exclusions=exclusions,
            blueprint=blueprint,
            config=config,
            exclude_orm=False,
        )

    elif config.strategy == RetrievalExpType.KEYWORD_EXCLUDE_ORM:
        return retrieve_with_keywords(
            retriever=retriever,
            query=query,
            target_name=target_name,
            exclusions=exclusions,
            blueprint=blueprint,
            config=config,
            exclude_orm=True,
        )

    elif config.strategy == RetrievalExpType.STRUCTURE_MODULE:
        return retrieve_with_module_constraint(
            retriever=retriever,
            query=query,
            target_name=target_name,
            exclusions=exclusions,
            blueprint=blueprint,
        )

    elif config.strategy == RetrievalExpType.STRUCTURE_INHERITANCE:
        return retrieve_with_inheritance_constraint(
            retriever=retriever,
            query=query,
            target_name=target_name,
            exclusions=exclusions,
            blueprint=blueprint,
        )

    elif config.strategy == RetrievalExpType.FULL_GRAPH:
        return retrieve_full_graph(
            retriever=retriever,
            query=query,
            target_name=target_name,
            exclusions=exclusions,
            blueprint=blueprint,
        )

    elif config.strategy == RetrievalExpType.DETERMINISTIC:
        return retrieve_deterministic(
            retriever=retriever,
            target_name=target_name,
            blueprint=blueprint,
        )

    elif config.strategy == RetrievalExpType.RERANK_ALL_DESCRIPTIONS:
        return retrieve_rerank_all_descriptions(
            retriever=retriever,
            query=query,
            target_name=target_name,
            blueprint=blueprint,
        )

    elif config.strategy == RetrievalExpType.EXEMPLAR_SIMILARITY:
        return retrieve_exemplar_similarity(
            retriever=retriever,
            target_name=target_name,
            blueprint=blueprint,
        )

    elif config.strategy == RetrievalExpType.CONCEPT_PATH_RERANK:
        return retrieve_concept_path_rerank(
            retriever=retriever,
            target_name=target_name,
            exclusions=exclusions,
            blueprint=blueprint,
        )

    return None


def retrieve_semantic_only(
    retriever,
    query: str,
    blueprint: ActionDesignatorBlueprint,
) -> Optional[ActionDesignatorNode]:
    """
    Strategy: SEMANTIC_ONLY
    Pure semantic search on description embeddings, no structural constraints.
    """
    result = retriever.neo4j_retriever.search_descriptions(
        query=query,
        top_k=20,
        filters={"node_types": ["class"]},
    )

    for match in result.matches:
        if match.node_type and match.node_type.lower() == "class":
            if "Action" in (match.name or ""):
                provenance = RetrievalPath(
                    start_node_id="query",
                    end_node_id=match.node_id,
                    discovery_phase="semantic_only",
                    accumulated_score=match.score,
                )
                node = ActionDesignatorNode.from_query_match(match, provenance)

                candidate_result = CandidateResult(
                    node_id=match.node_id,
                    name=match.name or "",
                    node_type=match.node_type or "",
                    score=match.score,
                    keyword_matches=[],
                    description_score=match.score,
                    is_valid=True,
                    semantic_score=match.score,
                    keyword_score=0.0,
                    structure_score=0.0,
                    score_formula="score = semantic_similarity (100% weight)",
                )
                blueprint.candidates_evaluated.append(candidate_result)

                return node

    return None


def retrieve_with_keywords(
    retriever,
    query: str,
    target_name: str,
    exclusions: List[str],
    blueprint: ActionDesignatorBlueprint,
    config: ADRetrievalConfig,
    exclude_orm: bool = False,
) -> Optional[ActionDesignatorNode]:
    """
    Strategy: KEYWORD_ASSISTED / KEYWORD_EXCLUDE_ORM
    Semantic search + keyword filtering by target name and 'Action'.

    Args:
        config: Strategy configuration with scoring weights
        exclude_orm: If True, also filter out classes with SQLAlchemy patterns
    """
    # First get semantic candidates
    result = retriever.neo4j_retriever.search_descriptions(
        query=query,
        top_k=config.semantic_top_k,
        filters={"node_types": ["class"]},
    )

    candidates = []
    for match in result.matches:
        name = match.name or ""
        content = match.node_data.get("content", "") if match.node_data else ""

        # Keyword filtering
        has_target = target_name.lower() in name.lower()
        has_action = "action" in name.lower()
        is_excluded = any(exc.lower() in name.lower() for exc in exclusions)

        # ORM/SQLAlchemy content filtering
        is_orm = False
        if exclude_orm:
            orm_patterns = ["__tablename__", "sqlalchemy", "ForeignKey", "Column("]
            is_orm = any(pattern in content for pattern in orm_patterns)

        if has_target and has_action and not is_excluded and not is_orm:
            # Compute keyword score (normalized to 0-1)
            keyword_score = (0.5 if has_target else 0.0) + (0.5 if has_action else 0.0)
            # Use config weights for combined scoring
            combined_score = (
                match.score * config.semantic_weight
                + keyword_score * config.keyword_weight
            )
            # Normalize if weights don't sum to 1
            weight_sum = config.semantic_weight + config.keyword_weight
            if weight_sum > 0:
                combined_score /= weight_sum

            kw_list = []
            if has_target:
                kw_list.append(f"name_contains:{target_name}")
            if has_action:
                kw_list.append("name_contains:Action")
            if exclude_orm:
                kw_list.append("orm_excluded")
            candidates.append((match, combined_score, kw_list, keyword_score))

    # Sort by combined score
    candidates.sort(key=lambda x: x[1], reverse=True)

    for match, score, kw_matches, kw_score in candidates:
        provenance = RetrievalPath(
            start_node_id="query",
            end_node_id=match.node_id,
            discovery_phase=(
                "keyword_assisted" if not exclude_orm else "keyword_exclude_orm"
            ),
            accumulated_score=score,
        )
        node = ActionDesignatorNode.from_query_match(match, provenance)
        node.score = score

        # Build score formula description
        formula = (
            f"score = (semantic:{match.score:.3f} * {config.semantic_weight}) + "
            f"(keyword:{kw_score:.3f} * {config.keyword_weight})"
        )

        candidate_result = CandidateResult(
            node_id=match.node_id,
            name=match.name or "",
            node_type=match.node_type or "",
            score=score,
            keyword_matches=kw_matches,
            description_score=match.score,
            is_valid=True,
            semantic_score=match.score * config.semantic_weight,
            keyword_score=kw_score * config.keyword_weight,
            structure_score=0.0,
            score_formula=formula,
        )
        blueprint.candidates_evaluated.append(candidate_result)

        return node

    return None


def retrieve_with_module_constraint(
    retriever,
    query: str,
    target_name: str,
    exclusions: List[str],
    blueprint: ActionDesignatorBlueprint,
) -> Optional[ActionDesignatorNode]:
    """
    Strategy: STRUCTURE_MODULE
    Semantic search + MODULE-DEFINES constraint to find outer classes.
    """
    # Query for classes with structural info
    cypher = BlueprintCypherQueries.validated_action_designator_search(
        target_name=target_name,
        require_module_defines=True,  # Key constraint
        require_inheritance=False,
        exclude_names=exclusions,
    )

    results = retriever.graph_store.query(cypher, {"top_k": 10})

    for record in results:
        if record.get("has_module_defines"):
            provenance = RetrievalPath(
                start_node_id="query",
                end_node_id=record.get("id", ""),
                discovery_phase="structure_module",
                accumulated_score=1.0,
            )
            node = ActionDesignatorNode.from_neo4j_record(record, provenance)
            node.score = 1.0  # High confidence due to structural match

            candidate_result = CandidateResult(
                node_id=record.get("id", ""),
                name=record.get("name", ""),
                node_type=record.get("type", ""),
                score=1.0,
                keyword_matches=["MODULE-DEFINES"],
                description_score=0.0,
                is_valid=True,
                semantic_score=0.0,
                keyword_score=0.0,
                structure_score=1.0,
                score_formula="score = 1.0 (MODULE-DEFINES constraint matched)",
            )
            blueprint.candidates_evaluated.append(candidate_result)

            return node

    return None


def retrieve_with_inheritance_constraint(
    retriever,
    query: str,
    target_name: str,
    exclusions: List[str],
    blueprint: ActionDesignatorBlueprint,
) -> Optional[ActionDesignatorNode]:
    """
    Strategy: STRUCTURE_INHERITANCE
    Semantic search + INHERITS_FROM ActionDesignatorDescription constraint.
    """
    t0 = time.time()
    # print(f"  [TIMING] Starting structure_inheritance retrieval...")

    t1 = time.time()
    cypher = BlueprintCypherQueries.validated_action_designator_search(
        target_name=target_name,
        require_module_defines=False,
        require_inheritance=True,  # Key constraint
        exclude_names=exclusions,
    )
    # print(f"  [TIMING] Cypher query built in {(time.time()-t1)*1000:.1f}ms")

    t1 = time.time()
    results = retriever.graph_store.query(cypher, {"top_k": 10})
    # print(f"  [TIMING] Graph query executed in {(time.time()-t1)*1000:.1f}ms")
    # print(f"  [TIMING] Found {len(results)} results")

    t1 = time.time()
    for record in results:
        if record.get("has_valid_inheritance"):
            provenance = RetrievalPath(
                start_node_id="query",
                end_node_id=record.get("id", ""),
                discovery_phase="structure_inheritance",
                accumulated_score=1.0,
            )
            t2 = time.time()
            node = ActionDesignatorNode.from_neo4j_record(record, provenance)
            node.score = 1.0

            candidate_result = CandidateResult(
                node_id=record.get("id", ""),
                name=record.get("name", ""),
                node_type=record.get("type", ""),
                score=1.0,
                keyword_matches=["INHERITS_FROM:ActionDesignatorDescription"],
                description_score=0.0,
                is_valid=True,
                semantic_score=0.0,
                keyword_score=0.0,
                structure_score=1.0,
                score_formula="score = 1.0 (INHERITS_FROM constraint matched)",
            )
            blueprint.candidates_evaluated.append(candidate_result)

            return node

    return None


def retrieve_full_graph(
    retriever,
    query: str,
    target_name: str,
    exclusions: List[str],
    blueprint: ActionDesignatorBlueprint,
) -> Optional[ActionDesignatorNode]:
    """
    Strategy: FULL_GRAPH
    All constraints: semantic + keywords + MODULE-DEFINES + INHERITS_FROM.
    """
    cypher = BlueprintCypherQueries.validated_action_designator_search(
        target_name=target_name,
        require_module_defines=True,
        require_inheritance=True,
        exclude_names=exclusions,
        exclude_orm=True,
    )

    results = retriever.graph_store.query(cypher, {"top_k": 10})

    for record in results:
        if record.get("has_module_defines") and record.get("has_valid_inheritance"):
            provenance = RetrievalPath(
                start_node_id="query",
                end_node_id=record.get("id", ""),
                discovery_phase="full_graph",
                accumulated_score=1.0,
            )
            node = ActionDesignatorNode.from_neo4j_record(record, provenance)
            node.score = 1.0

            candidate_result = CandidateResult(
                node_id=record.get("id", ""),
                name=record.get("name", ""),
                node_type=record.get("type", ""),
                score=1.0,
                keyword_matches=["MODULE-DEFINES", "INHERITS_FROM", "ORM_EXCLUDED"],
                description_score=0.0,
                is_valid=True,
                semantic_score=0.0,
                keyword_score=0.0,
                structure_score=1.0,
                score_formula="score = 1.0 (all graph constraints matched: MODULE-DEFINES + INHERITS_FROM + ORM_EXCLUDED)",
            )
            blueprint.candidates_evaluated.append(candidate_result)

            return node

    return None


def retrieve_deterministic(
    retriever,
    target_name: str,
    blueprint: ActionDesignatorBlueprint,
) -> Optional[ActionDesignatorNode]:
    """
    Strategy: DETERMINISTIC
    Direct graph query using exact INHERITS_FROM pattern.

    This is NOT conceptual retrieval - it demonstrates that concrete
    structural understanding guarantees correct retrieval when
    conceptual queries fail.

    Query pattern:
    MATCH (n:CLASS)-[:INHERITS_FROM]->(a:CLASS {name: "ActionDesignatorDescription"})
    WHERE n.name STARTS WITH '{target_name}'
    """
    cypher = BlueprintCypherQueries.deterministic_action_designator_search(
        target_name=target_name
    )

    results = retriever.graph_store.query(cypher, {})

    for record in results:
        provenance = RetrievalPath(
            start_node_id="query",
            end_node_id=record.get("id", ""),
            discovery_phase="deterministic",
            accumulated_score=1.0,
        )
        node = ActionDesignatorNode.from_neo4j_record(record, provenance)
        node.score = 1.0
        node.has_valid_inheritance = True  # Guaranteed by query
        node.parent_class_name = "ActionDesignatorDescription"

        candidate_result = CandidateResult(
            node_id=record.get("id", ""),
            name=record.get("name", ""),
            node_type=record.get("type", ""),
            score=1.0,
            keyword_matches=[
                "DETERMINISTIC",
                "INHERITS_FROM_ActionDesignatorDescription",
            ],
            description_score=0.0,
            is_valid=True,
            semantic_score=0.0,
            keyword_score=0.0,
            structure_score=1.0,
            score_formula="score = 1.0 (exact INHERITS_FROM pattern match)",
        )
        blueprint.candidates_evaluated.append(candidate_result)

        return node

    return None


def retrieve_rerank_all_descriptions(
    retriever,
    query: str,
    target_name: str,
    blueprint: ActionDesignatorBlueprint,
) -> Optional[ActionDesignatorNode]:
    """
    Strategy: RERANK_ALL_DESCRIPTIONS

    Retrieves ALL ActionDesignator classes from the graph, then reranks
    them by semantic similarity of their descriptions to the input query.

    This tests whether the correct ActionDesignator has the most semantically
    similar description to the user's query.

    Steps:
    1. Fetch all ActionDesignators via structural query
    2. Compute semantic similarity between query and each description
    3. Rank by similarity and return the top candidate
    """
    # Step 1: Get all ActionDesignators
    cypher = BlueprintCypherQueries.all_action_designators_with_descriptions()
    results = retriever.graph_store.query(cypher, {})

    if not results:
        print("  No ActionDesignators found in graph")
        return None

    print(f"  Retrieved {len(results)} ActionDesignators for reranking")

    # Step 2: Compute semantic similarity for each
    candidates_with_scores = []
    for record in results:
        description = record.get("description", "") or ""
        name = record.get("name", "")

        if not description:
            # Use name as fallback for similarity
            description = name

        # Compute semantic similarity using the retriever's embedding function
        similarity = compute_description_similarity(retriever, query, description)

        candidates_with_scores.append((record, similarity, name))

    # Step 3: Sort by similarity (descending)
    candidates_with_scores.sort(key=lambda x: x[1], reverse=True)

    # Log top candidates for debugging
    print("  Top 5 candidates by description similarity:")
    for record, sim, name in candidates_with_scores[:5]:
        is_target = target_name.lower() in name.lower()
        marker = " [TARGET]" if is_target else ""
        print(f"    {name}: {sim:.4f}{marker}")

    # Create CandidateResult for each evaluated candidate
    for i, (record, similarity, name) in enumerate(candidates_with_scores):
        is_target = target_name.lower() in name.lower()
        candidate_result = CandidateResult(
            node_id=record.get("id", ""),
            name=name,
            node_type=record.get("type", "class"),
            score=similarity,
            keyword_matches=["RERANK_ALL"],
            description_score=similarity,
            is_valid=True,
            semantic_score=similarity,
            keyword_score=0.0,
            structure_score=0.0,
            score_formula=f"score = semantic_similarity(query, description) = {similarity:.4f}",
            rejection_reason=None if i == 0 else f"Ranked #{i+1}",
        )
        blueprint.candidates_evaluated.append(candidate_result)

    # Return the top candidate
    if candidates_with_scores:
        top_record, top_score, _ = candidates_with_scores[0]
        provenance = RetrievalPath(
            start_node_id="query",
            end_node_id=top_record.get("id", ""),
            discovery_phase="rerank_all_descriptions",
            accumulated_score=top_score,
        )
        node = ActionDesignatorNode.from_neo4j_record(top_record, provenance)
        node.score = top_score
        return node

    return None


def retrieve_exemplar_similarity(
    retriever,
    target_name: str,
    blueprint: ActionDesignatorBlueprint,
) -> Optional[ActionDesignatorNode]:
    """
    Strategy: EXEMPLAR_SIMILARITY

    Uses a random OTHER ActionDesignator as an exemplar, then finds the
    target by name constraint with code structure similarity comparison.

    Steps:
    1. Fetch a random ActionDesignator (excluding target) as exemplar
    2. Query for candidates matching name constraint: WHERE n.name CONTAINS '{target_name}'
    3. Compare code structure similarity between exemplar and candidates
    4. Return best match by combined name + structure score
    """
    # Step 1: Get random exemplar (excluding target)
    exemplar_cypher = BlueprintCypherQueries.random_other_action_designator(
        exclude_name=target_name
    )
    exemplar_results = retriever.graph_store.query(exemplar_cypher, {})

    if not exemplar_results:
        print("  No exemplar ActionDesignator found")
        return None

    exemplar = exemplar_results[0]
    exemplar_name = exemplar.get("name", "")
    exemplar_content = exemplar.get("content", "")
    print(f"  Using exemplar: {exemplar_name}")

    # Step 2: Find candidates by name constraint
    candidate_cypher = BlueprintCypherQueries.action_designator_by_name_constraint(
        target_name=target_name
    )
    candidate_results = retriever.graph_store.query(candidate_cypher, {"top_k": 10})

    if not candidate_results:
        print(f"  No candidates found matching name constraint: {target_name}")
        return None

    print(f"  Found {len(candidate_results)} candidates matching name constraint")

    # Step 3: Compute code structure similarity
    candidates_with_scores = []
    for record in candidate_results:
        candidate_content = record.get("content", "")
        candidate_name = record.get("name", "")

        # Compute structural similarity based on code patterns
        structure_sim = compute_code_structure_similarity(
            exemplar_content, candidate_content
        )

        # Name match bonus (exact pattern match gets higher score)
        name_score = 1.0 if f"{target_name}Action" == candidate_name else 0.8

        # Combined score: 60% structure, 40% name match
        combined_score = 0.6 * structure_sim + 0.4 * name_score

        candidates_with_scores.append(
            (record, combined_score, structure_sim, name_score, candidate_name)
        )

    # Sort by combined score
    candidates_with_scores.sort(key=lambda x: x[1], reverse=True)

    # Log results
    print("  Candidates ranked by exemplar similarity:")
    for record, combined, struct, name_sc, name in candidates_with_scores:
        print(
            f"    {name}: combined={combined:.3f} (struct={struct:.3f}, name={name_sc:.3f})"
        )

    # Create CandidateResults
    for i, (record, combined, struct_sim, name_sc, name) in enumerate(
        candidates_with_scores
    ):
        candidate_result = CandidateResult(
            node_id=record.get("id", ""),
            name=name,
            node_type=record.get("type", "class"),
            score=combined,
            keyword_matches=[
                f"exemplar:{exemplar_name}",
                f"name_contains:{target_name}",
            ],
            description_score=0.0,
            is_valid=True,
            semantic_score=struct_sim,
            keyword_score=name_sc,
            structure_score=struct_sim,
            score_formula=f"score = 0.6*structure({struct_sim:.3f}) + 0.4*name({name_sc:.3f})",
            rejection_reason=None if i == 0 else f"Ranked #{i+1}",
        )
        blueprint.candidates_evaluated.append(candidate_result)

    # Return top candidate
    if candidates_with_scores:
        top_record, top_score, _, _, _ = candidates_with_scores[0]
        provenance = RetrievalPath(
            start_node_id=exemplar.get("id", ""),
            end_node_id=top_record.get("id", ""),
            discovery_phase="exemplar_similarity",
            accumulated_score=top_score,
        )
        node = ActionDesignatorNode.from_neo4j_record(top_record, provenance)
        node.score = top_score

        # Store exemplar info in blueprint metadata
        blueprint.retrieval_paths.append(
            RetrievalPath(
                start_node_id="random_exemplar",
                end_node_id=exemplar.get("id", ""),
                discovery_phase="exemplar_selection",
                accumulated_score=1.0,
                path_node_ids=[exemplar_name],
            )
        )
        return node

    return None


def retrieve_concept_path_rerank(
    retriever,
    target_name: str,
    exclusions: List[str],
    blueprint: ActionDesignatorBlueprint,
    timeout_seconds: float = QUERY_TIMEOUT_SECONDS,
) -> Optional[ActionDesignatorNode]:
    """
    Strategy: CONCEPT_PATH_RERANK

    Finds CLASS nodes along shortest paths between ActionDesignator concept
    and target action concept, then reranks by code similarity to a random
    exemplar ActionDesignator.

    Rationale: Uses conceptual intersection (graph paths) combined with
    structural specificity (code similarity) to retrieve highly specific code.

    Steps:
    1. Get random exemplar ActionDesignator (excluding target) for comparison
    2. Query shortest paths between "ActionDesignator" concept and target concept
       - Filter for CLASS nodes in-query
       - Apply ORM exclusions in-query
       - Require outer class (not defined by another CLASS)
    3. Rerank candidates by code structure similarity to exemplar
    4. Return best match

    Args:
        target_name: Name of the target action (e.g., "PickUp")
        exclusions: Names to exclude from results
        blueprint: Blueprint to populate with results
        timeout_seconds: Timeout for the concept path query (default: 40s)
    """
    # Step 1: Get random exemplar (excluding target)
    exemplar_cypher = BlueprintCypherQueries.random_other_action_designator(
        exclude_name=target_name
    )
    exemplar_results = retriever.graph_store.query(exemplar_cypher, {})

    if not exemplar_results:
        print("  No exemplar ActionDesignator found for reranking")
        return None

    exemplar = exemplar_results[0]
    exemplar_name = exemplar.get("name", "")
    exemplar_content = exemplar.get("content", "")
    print(f"  Using exemplar for rerank: {exemplar_name}")

    # Step 2: Query concept paths with in-query filtering (with timeout)
    cypher = BlueprintCypherQueries.concept_path_class_candidates(
        system_concept_pattern="ActionDesignator",
        target_concept_pattern=target_name,
        exclude_names=exclusions,
    )

    # Execute query with timeout to handle slow SHORTEST path queries
    candidate_results = query_with_timeout(
        retriever=retriever,
        cypher=cypher,
        params={"top_k": 20},
        timeout_seconds=timeout_seconds,
        operation_name=f"concept_path_query({target_name})",
    )

    if candidate_results is None:
        # Timeout occurred
        print(
            f"  TIMEOUT: Concept path query exceeded {timeout_seconds}s for: {target_name}"
        )
        blueprint.correctness_reason = f"Query timeout after {timeout_seconds}s"
        return None

    if not candidate_results:
        print(f"  No candidates found on concept paths for: {target_name}")
        print(f"  FALLBACK: Using keyword-based retrieval instead")
        # Fallback: Use keyword-based search
        return fallback_keyword_search(
            retriever=retriever,
            target_name=target_name,
            exclusions=exclusions,
            blueprint=blueprint,
            exemplar_content=exemplar_content,
            exemplar_name=exemplar_name,
        )

    print(f"  Found {len(candidate_results)} CLASS candidates on concept paths")

    # Step 3: Rerank by code structure similarity to exemplar
    candidates_with_scores = []
    for record in candidate_results:
        candidate_content = record.get("content", "")
        candidate_name = record.get("name", "")
        path_score = record.get("path_score", 0.5)

        # Compute structural similarity to exemplar
        structure_sim = compute_code_structure_similarity(
            exemplar_content, candidate_content
        )

        # Name match bonus
        name_score = 1.0 if f"{target_name}Action" == candidate_name else 0.8

        # Combined score: 40% path proximity, 40% structure, 20% name
        combined_score = 0.4 * path_score + 0.4 * structure_sim + 0.2 * name_score

        candidates_with_scores.append(
            (
                record,
                combined_score,
                path_score,
                structure_sim,
                name_score,
                candidate_name,
            )
        )

    # Sort by combined score
    candidates_with_scores.sort(key=lambda x: x[1], reverse=True)

    # Log results
    print("  Candidates ranked by concept path + exemplar similarity:")
    for (
        record,
        combined,
        path_sc,
        struct_sc,
        name_sc,
        name,
    ) in candidates_with_scores[:5]:
        print(
            f"    {name}: combined={combined:.3f} "
            f"(path={path_sc:.3f}, struct={struct_sc:.3f}, name={name_sc:.3f})"
        )

    # Create CandidateResults
    for i, (record, combined, path_sc, struct_sim, name_sc, name) in enumerate(
        candidates_with_scores
    ):
        candidate_result = CandidateResult(
            node_id=record.get("id", ""),
            name=name,
            node_type=record.get("type", "class"),
            score=combined,
            keyword_matches=[
                f"concept_path:{target_name}",
                f"exemplar:{exemplar_name}",
            ],
            description_score=0.0,
            is_valid=True,
            semantic_score=struct_sim,
            keyword_score=name_sc,
            structure_score=path_sc,
            score_formula=(
                f"score = 0.4*path({path_sc:.3f}) + "
                f"0.4*structure({struct_sim:.3f}) + 0.2*name({name_sc:.3f})"
            ),
            rejection_reason=None if i == 0 else f"Ranked #{i+1}",
        )
        blueprint.candidates_evaluated.append(candidate_result)

    # Return top candidate
    if candidates_with_scores:
        top_record, top_score, _, _, _, _ = candidates_with_scores[0]
        provenance = RetrievalPath(
            start_node_id=f"concept:ActionDesignator",
            end_node_id=top_record.get("id", ""),
            discovery_phase="concept_path_rerank",
            accumulated_score=top_score,
            path_node_ids=[f"concept:{target_name}"],
        )
        node = ActionDesignatorNode.from_neo4j_record(top_record, provenance)
        node.score = top_score

        # Store retrieval path info
        blueprint.retrieval_paths.append(
            RetrievalPath(
                start_node_id="concept:ActionDesignator",
                end_node_id=f"concept:{target_name}",
                discovery_phase="concept_path_search",
                accumulated_score=top_score,
            )
        )
        blueprint.retrieval_paths.append(
            RetrievalPath(
                start_node_id="random_exemplar",
                end_node_id=exemplar.get("id", ""),
                discovery_phase="exemplar_rerank",
                accumulated_score=1.0,
                path_node_ids=[exemplar_name],
            )
        )
        return node

    return None


def fallback_keyword_search(
    retriever,
    target_name: str,
    exclusions: List[str],
    blueprint: ActionDesignatorBlueprint,
    exemplar_content: str,
    exemplar_name: str,
) -> Optional[ActionDesignatorNode]:
    """
    Fallback strategy when concept paths don't exist in the graph.

    Uses keyword-based filtering + exemplar similarity reranking.

    Steps:
    1. Direct Cypher query for classes matching target name pattern
    2. Filter out exclusions and ORM classes
    3. Rerank by code structure similarity to exemplar
    4. Return best match

    Args:
        target_name: Target action name (e.g., "PickUp")
        exclusions: Names to exclude
        blueprint: Blueprint to populate
        exemplar_content: Code content of random exemplar for similarity
        exemplar_name: Name of exemplar for provenance

    Returns:
        Best matching ActionDesignatorNode or None
    """
    print(f"  Fallback: Direct keyword search for '{target_name}Action'")

    # Direct query for ActionDesignator classes
    cypher = BlueprintCypherQueries.validated_action_designator_search(
        target_name=target_name,
        require_module_defines=False,
        require_inheritance=True,  # Ensure it's an ActionDesignator
        exclude_names=exclusions,
        exclude_orm=True,
    )

    results = retriever.graph_store.query(cypher, {"top_k": 10})

    if not results:
        print(f"  Fallback failed: No classes found for '{target_name}'")
        blueprint.correctness_reason = (
            "No concept paths exist and fallback keyword search found no candidates"
        )
        return None

    print(
        f"  Fallback found {len(results)} candidates, reranking by exemplar similarity"
    )

    # Rerank by structure similarity to exemplar
    candidates_with_scores = []
    for record in results:
        candidate_content = record.get("content", "")
        candidate_name = record.get("name", "")

        # Compute structural similarity to exemplar
        structure_sim = compute_code_structure_similarity(
            exemplar_content, candidate_content
        )

        # Name match bonus
        name_score = 1.0 if f"{target_name}Action" == candidate_name else 0.8

        # Combined score: 60% structure, 40% name (no path score available)
        combined_score = 0.6 * structure_sim + 0.4 * name_score

        candidates_with_scores.append(
            (record, combined_score, structure_sim, name_score, candidate_name)
        )

    # Sort by combined score
    candidates_with_scores.sort(key=lambda x: x[1], reverse=True)

    # Log results
    print("  Fallback candidates ranked by exemplar similarity:")
    for record, combined, struct_sc, name_sc, name in candidates_with_scores[:5]:
        print(
            f"    {name}: combined={combined:.3f} "
            f"(struct={struct_sc:.3f}, name={name_sc:.3f})"
        )

    # Create CandidateResults
    for i, (record, combined, struct_sim, name_sc, name) in enumerate(
        candidates_with_scores
    ):
        candidate_result = CandidateResult(
            node_id=record.get("id", ""),
            name=name,
            node_type=record.get("type", "class"),
            score=combined,
            keyword_matches=[
                f"fallback:keyword_search",
                f"exemplar:{exemplar_name}",
            ],
            description_score=0.0,
            is_valid=True,
            semantic_score=struct_sim,
            keyword_score=name_sc,
            structure_score=0.0,  # No path score
            score_formula=(
                f"score = 0.6*structure({struct_sim:.3f}) + "
                f"0.4*name({name_sc:.3f}) [FALLBACK]"
            ),
            rejection_reason=None if i == 0 else f"Ranked #{i+1}",
        )
        blueprint.candidates_evaluated.append(candidate_result)

    # Return top candidate
    if candidates_with_scores:
        top_record, top_score, _, _, _ = candidates_with_scores[0]
        provenance = RetrievalPath(
            start_node_id=f"fallback:keyword_search",
            end_node_id=top_record.get("id", ""),
            discovery_phase="concept_path_rerank_fallback",
            accumulated_score=top_score,
            path_node_ids=[f"target:{target_name}"],
        )
        node = ActionDesignatorNode.from_neo4j_record(top_record, provenance)
        node.score = top_score

        blueprint.retrieval_paths.append(
            RetrievalPath(
                start_node_id="fallback:keyword_search",
                end_node_id=top_record.get("id", ""),
                discovery_phase="fallback_rerank",
                accumulated_score=top_score,
            )
        )
        return node

    return None


def query_with_timeout(
    retriever,
    cypher: str,
    params: Dict[str, Any],
    timeout_seconds: float,
    operation_name: str = "query",
) -> Optional[List[Dict[str, Any]]]:
    """
    Execute a Cypher query with a timeout.

    Uses ThreadPoolExecutor to run the query in a separate thread
    and enforces a timeout. If the query exceeds the timeout,
    returns None instead of blocking indefinitely.

    Args:
        retriever: ActionDesigntorRetriever instance
        cypher: Cypher query string
        params: Query parameters
        timeout_seconds: Maximum time to wait for query completion
        operation_name: Name for logging purposes

    Returns:
        Query results as list of dicts, or None if timeout occurred
    """

    def run_query():
        return retriever.graph_store.query(cypher, params)

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(run_query)
        try:
            result = future.result(timeout=timeout_seconds)
            return result
        except FuturesTimeoutError:
            print(f"  TIMEOUT: {operation_name} exceeded {timeout_seconds}s")
            # Note: The query may still be running in Neo4j
            # Consider adding session.cancel() if using Neo4j 5.x+
            return None
        except Exception as e:
            print(f"  ERROR in {operation_name}: {e}")
            return None
