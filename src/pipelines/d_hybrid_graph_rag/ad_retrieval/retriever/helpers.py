"""Helper functions for ActionDesignator retrieval."""

__author__ = ["Janne Elias Gorsolke"]

from typing import List, Dict, Any

from src._global.constants.action_designators import ActionDesignatorType
from ...ad_retrieval._constants import RetrievalExpType


def build_exclusions_for_other_actions(
    target_action: ActionDesignatorType,
) -> List[str]:
    """
    Build exclusion list for all OTHER ActionDesignator classes.

    This is the correct way to do leave-one-out evaluation:
    - We want to find target_action
    - We exclude all other actions to prevent confusion
    """
    all_actions = list(ActionDesignatorType)
    exclusions = []

    for action in all_actions:
        if action != target_action:
            # Exclude the class name (e.g., "PickUpAction")
            exclusions.append(action.class_name())
            # Also exclude the base name (e.g., "PickUp") to catch inner classes
            exclusions.append(action.value)

    return exclusions


def build_filter_dict(exclusions: List[str]) -> Dict[str, Any] | None:
    """Build filter dictionary for retriever methods."""
    if not exclusions:
        return None
    return {"exclude_name_contains": exclusions}


def get_system_query_for_strategy(strategy: RetrievalExpType) -> str:
    """
    Get the implicit system query/concept for each strategy.

    Different strategies have different 'system concepts' they're searching for:
    - SEMANTIC_ONLY: Uses description similarity to find Action classes
    - KEYWORD_*: Filters by name patterns like 'Action', target name
    - STRUCTURE_*: Uses graph relationships (DEFINES, INHERITS_FROM)
    - DETERMINISTIC: Direct pattern match on inheritance
    """
    strategy_queries = {
        RetrievalExpType.SEMANTIC_ONLY: (
            "Find CLASS nodes with descriptions matching the action, "
            "filter by 'Action' in name"
        ),
        RetrievalExpType.KEYWORD_ASSISTED: (
            "Semantic search + filter by keywords: target name + 'Action' in class name"
        ),
        RetrievalExpType.KEYWORD_EXCLUDE_ORM: (
            "Semantic search + keywords + exclude SQLAlchemy ORM patterns in content"
        ),
        RetrievalExpType.STRUCTURE_MODULE: (
            "Graph query: CLASS where (MODULE)-[:DEFINES]->(CLASS) and name contains target"
        ),
        RetrievalExpType.STRUCTURE_INHERITANCE: (
            "Graph query: CLASS where (CLASS)-[:INHERITS_FROM]->(ActionDesignatorDescription)"
        ),
        RetrievalExpType.FULL_GRAPH: (
            "Graph query: MODULE-DEFINES + INHERITS_FROM(ActionDesignatorDescription) + ORM exclusion"
        ),
        RetrievalExpType.DETERMINISTIC: (
            "Exact Cypher: MATCH (n:CLASS)-[:INHERITS_FROM]->(:CLASS {name: 'ActionDesignatorDescription'}) "
            "WHERE n.name STARTS WITH target_name"
        ),
        RetrievalExpType.RERANK_ALL_DESCRIPTIONS: (
            "Retrieve ALL ActionDesignators, rerank by semantic similarity of "
            "descriptions to input query"
        ),
        RetrievalExpType.EXEMPLAR_SIMILARITY: (
            "Use random OTHER ActionDesignator as exemplar, find target by "
            "name constraint + code structure similarity"
        ),
        RetrievalExpType.CONCEPT_PATH_RERANK: (
            "Shortest paths: MATCH p = SHORTEST 1 GROUPS (m:CONCEPT)--+(n:CONCEPT) "
            "WHERE m.name contains 'ActionDesignator' AND n.name contains target_name, "
            "filter for CLASS nodes, rerank by code similarity to random exemplar"
        ),
    }
    return strategy_queries.get(strategy, "Unknown strategy")


def create_implicit_concept(
    concept_type: str,
    strategy: RetrievalExpType,
    query: str,
    target_name: str,
) -> Dict[str, Any]:
    """
    Create an implicit concept representation for strategies that don't
    use explicit two-concept anchor search.

    This provides transparency about what the strategy is actually searching for.
    """
    if concept_type == "system":
        return {
            "type": "implicit",
            "description": get_system_query_for_strategy(strategy),
            "constraints": get_strategy_constraints(strategy),
        }
    else:  # user concept
        return {
            "type": "implicit",
            "description": f"Find ActionDesignator for: {query}",
            "target_name": target_name,
            "derived_from": "ActionDesignatorType.simple_user_prompt()",
        }


def get_strategy_constraints(strategy: RetrievalExpType) -> List[str]:
    """Get list of constraints applied by a strategy."""
    constraints = []

    if strategy in [
        RetrievalExpType.SEMANTIC_ONLY,
        RetrievalExpType.KEYWORD_ASSISTED,
        RetrievalExpType.KEYWORD_EXCLUDE_ORM,
    ]:
        constraints.append("semantic_similarity_on_description")

    if strategy in [
        RetrievalExpType.KEYWORD_ASSISTED,
        RetrievalExpType.KEYWORD_EXCLUDE_ORM,
        RetrievalExpType.FULL_GRAPH,
    ]:
        constraints.append("name_contains_target")
        constraints.append("name_contains_Action")

    if strategy in [
        RetrievalExpType.KEYWORD_EXCLUDE_ORM,
        RetrievalExpType.STRUCTURE_MODULE,
        RetrievalExpType.STRUCTURE_INHERITANCE,
        RetrievalExpType.FULL_GRAPH,
        RetrievalExpType.DETERMINISTIC,
    ]:
        constraints.append("exclude_orm_patterns")

    if strategy in [
        RetrievalExpType.STRUCTURE_MODULE,
        RetrievalExpType.FULL_GRAPH,
    ]:
        constraints.append("MODULE_DEFINES_relationship")

    if strategy in [
        RetrievalExpType.STRUCTURE_INHERITANCE,
        RetrievalExpType.FULL_GRAPH,
        RetrievalExpType.DETERMINISTIC,
    ]:
        constraints.append("INHERITS_FROM_ActionDesignatorDescription")

    return constraints


def compute_description_similarity(
    retriever,  # ActionDesigntorRetriever instance
    query: str,
    description: str,
) -> float:
    """
    Compute semantic similarity between query and description.

    Uses the same embedding model as the retriever for consistency.
    """
    try:
        query_embedding = retriever.neo4j_retriever._embed_text_query(query)
        desc_embedding = retriever.neo4j_retriever._embed_text_query(description)

        # Cosine similarity
        from numpy import dot
        from numpy.linalg import norm

        similarity = dot(query_embedding, desc_embedding) / (
            norm(query_embedding) * norm(desc_embedding)
        )
        return float(similarity)
    except Exception as e:
        print(f"  Warning: similarity computation failed: {e}")
        return 0.0


def compute_code_structure_similarity(exemplar_code: str, candidate_code: str) -> float:
    """
    Compute structural similarity between two code snippets.

    Uses AST-based comparison for structural matching.
    Falls back to character-level similarity if AST parsing fails.
    """
    from src.metrics.code_similarity import compute_code_similarity

    try:
        metrics = compute_code_similarity(
            original=exemplar_code,
            reconstructed=candidate_code,
            compute_embedding=False,
        )
        # Use AST similarity if available, otherwise char similarity
        return (
            metrics.ast_similarity
            if metrics.ast_similarity > 0
            else metrics.char_similarity
        )
    except Exception as e:
        print(f"  Warning: code similarity computation failed: {e}")
        # Fallback: simple length-based heuristic
        len_ratio = min(len(exemplar_code), len(candidate_code)) / max(
            len(exemplar_code), len(candidate_code), 1
        )
        return len_ratio
