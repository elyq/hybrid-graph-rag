"""
Designator context retrieval Cypher queries for S2 experiments.

Retrieves designator-related framework components:
- Motion/Object/Location designator classes and methods
- Framework utilities (poses, quaternions, transforms)
- Parent ActionDesignatorDescription class structure

Implements hybrid ranking: semantic similarity + keyword matching.
"""

from typing import List


class DesignatorContextQueries:
    """
    Cypher queries for retrieving designator-related framework components.

    Used in S2 experiment to augment generation context with:
    - Motion/Object/Location designator classes and methods
    - Framework utilities (poses, quaternions, transforms)
    - Parent ActionDesignatorDescription class structure

    Implements hybrid ranking: semantic similarity + keyword matching.
    """

    @staticmethod
    def get_framework_components_hybrid(
        top_k: int = 20,
        semantic_weight: float = 0.5,
        fulltext_weight: float = 0.3,
        keyword_weight: float = 0.2,
    ) -> str:
        """
        Retrieve framework components using normalized hybrid ranking.

        Scoring components (all normalized to [0,1] range):
        - Semantic similarity: cosine similarity of description embeddings (0-1)
        - Fulltext search: Lucene TF-IDF scores, min-max normalized (0-1)
        - Keyword overlap: fraction of keywords matching (0-1)

        Hybrid score = w_sem * semantic + w_ft * fulltext_norm + w_kw * keyword

        Includes designators, ORM classes, parent class methods, framework utilities.
        No complex path traversal - just filter by node type and exclusion.

        Args:
            top_k: Number of results to return
            semantic_weight: Weight for semantic similarity (default 0.5)
            fulltext_weight: Weight for fulltext matching (default 0.3)
            keyword_weight: Weight for keyword overlap (default 0.2)

        Returns:
            Cypher query for hybrid retrieval with parameters:
                $exclude_action_class, $query_embedding, $query_text, $keywords, $top_k

        Note:
            Fulltext scores are normalized via min-max scaling to prevent them from
            dominating the hybrid score. Raw Lucene scores (unbounded) are also
            returned as fulltext_score_raw for analysis.
        """
        return f"""

        // Step 1: Vector search candidates (semantic similarity)
        // - union across per-label description embedding indexes

        WITH $query_embedding AS query_embedding, $top_k AS top_k
        CALL (query_embedding, top_k) {{
            WITH query_embedding, top_k
            CALL db.index.vector.queryNodes(
                'class_description_embedding_index',
                top_k * 5,
                query_embedding
            )
            YIELD node, score
            RETURN node, score

            UNION ALL

            WITH query_embedding, top_k
            CALL db.index.vector.queryNodes(
                'method_description_embedding_index',
                top_k * 5,
                query_embedding
            )
            YIELD node, score
            RETURN node, score

            UNION ALL

            WITH query_embedding, top_k
            CALL db.index.vector.queryNodes(
                'function_description_embedding_index',
                top_k * 5,
                query_embedding
            )
            YIELD node, score
            RETURN node, score
        }}

        WITH node AS n, score AS semantic_score

        // Step 2: Basic filtering by 'code modality'

        WHERE n.type IN ['class', 'method', 'function']
          AND NOT n.name CONTAINS $exclude_action_class
          AND n.content IS NOT NULL

        // Step 3: Compute fulltext score (BM25 TF-IDF)

        WITH n, semantic_score
        CALL (n) {{
            WITH n
            CALL db.index.fulltext.queryNodes('node_description_fulltext', $query_text)
            YIELD node AS ft_node, score AS ft_score
            WHERE elementId(ft_node) = elementId(n)
            RETURN COALESCE(ft_score, 0.0) AS fulltext_score
        }}

        // Step 4: Compute keyword overlap score (related concepts)

        WITH n, semantic_score, fulltext_score,
             CASE
                 WHEN size($keywords) > 0 THEN
                     size([kw IN $keywords WHERE n.keywords CONTAINS kw OR n.name CONTAINS kw]) * 1.0 / size($keywords)
                 ELSE 0.0
             END AS keyword_score

        // Step 4.5: Collect all scores for normalization

        WITH COLLECT({{
            node: n,
            semantic_score: semantic_score,
            fulltext_score: fulltext_score,
            keyword_score: keyword_score
        }}) AS all_node_data

        // Step 4.6: Compute min/max for 'Fulltext Normalization'

        WITH all_node_data,
             REDUCE(min_ft = 999999.0, x IN all_node_data | CASE WHEN x.fulltext_score < min_ft THEN x.fulltext_score ELSE min_ft END) AS min_ft,
             REDUCE(max_ft = 0.0, x IN all_node_data | CASE WHEN x.fulltext_score > max_ft THEN x.fulltext_score ELSE max_ft END) AS max_ft

        // Step 4.7: Normalize and unwind

        UNWIND all_node_data AS node_data
        WITH node_data.node AS n,
             node_data.semantic_score AS semantic_score,
             CASE
                 WHEN max_ft > min_ft THEN (node_data.fulltext_score - min_ft) / (max_ft - min_ft)
                 ELSE CASE WHEN node_data.fulltext_score > 0.0 THEN 1.0 ELSE 0.0 END
             END AS fulltext_score_normalized,
             node_data.fulltext_score AS fulltext_score_raw,
             node_data.keyword_score AS keyword_score

        // Step 5: Combine scores with weights (using normalized fulltext)

        WITH n,
             ({semantic_weight} * semantic_score +
              {fulltext_weight} * fulltext_score_normalized +
              {keyword_weight} * keyword_score) AS hybrid_score,
             semantic_score,
             fulltext_score_normalized AS fulltext_score,
             fulltext_score_raw,
             keyword_score

        RETURN n.id AS node_id,
               n.name AS name,
               n.type AS type,
               n.content AS content,
               n.description AS description,
               n.keywords AS keywords,
               n.file_path AS file_path,
               hybrid_score,
               semantic_score,
               fulltext_score,
               fulltext_score_raw,
               keyword_score
        ORDER BY hybrid_score DESC
        LIMIT $top_k
        """

    @staticmethod
    def extract_keywords_from_nodes(node_ids: List[str]) -> str:
        """
        Extract unique keywords from a list of node IDs.

        Used to aggregate keywords from sibling methods for filtering.

        Args:
            node_ids: List of node IDs to extract keywords from

        Returns:
            Cypher query returning all unique keywords
        """
        return """
        MATCH (n)
        WHERE n.id IN $node_ids
          AND n.keywords IS NOT NULL
        RETURN DISTINCT n.keywords AS keywords
        """
