"""
Vector similarity search Cypher queries using Neo4j vector indexes.

Implements semantic search queries using embeddings stored in vector indexes.
"""

from src.pipelines.d_hybrid_graph_rag.constants.nodes_rel_types import NodeType


class VectorSearchCypher:
    """Vector similarity search queries using Neo4j vector indexes."""

    @staticmethod
    def _build_where_clause(filter_clause: str) -> str:
        """Build WHERE clause from filter conditions, adding WHERE keyword if needed."""
        if not filter_clause or not filter_clause.strip():
            return ""
        clause = filter_clause.strip()
        if clause.upper().startswith("WHERE"):
            return clause
        return f"WHERE {clause}"

    @staticmethod
    def vector_search(
        index_name: str,
        filter_clause: str = "",
    ) -> str:
        """Generic vector similarity search across any node type."""
        where_clause = VectorSearchCypher._build_where_clause(filter_clause)
        return f"""
        CALL db.index.vector.queryNodes(
            '{index_name}',
            $top_k * 2,
            $query_vector
        )
        YIELD node as n, score
        {where_clause}
        RETURN n, score
        ORDER BY score DESC
        LIMIT $top_k
        """

    @staticmethod
    def code_embedding_search(filter_clause: str = "") -> str:
        """Search across ALL code embeddings (CodeBERT, 768D)."""
        where_clause = VectorSearchCypher._build_where_clause(filter_clause)
        code_node_types = ["class", "method", "function", "codeexample"]
        return f"""
        WITH $query_vector as query_vector, $top_k as top_k
        CALL (query_vector, top_k) {{
            UNWIND {code_node_types} as node_type
            WITH node_type + '_code_embedding_index' as index_name, query_vector, top_k
            CALL db.index.vector.queryNodes(
                index_name,
                top_k * 2,
                query_vector
            )
            YIELD node as n, score
            RETURN n, score
        }}
        WITH n, score
        {where_clause}
        RETURN n, score
        ORDER BY score DESC
        LIMIT $top_k
        """

    @staticmethod
    def description_embedding_search(filter_clause: str = "") -> str:
        """Search across ALL description embeddings (Sentence Transformer, 384D)."""
        where_clause = VectorSearchCypher._build_where_clause(filter_clause)

        return f"""
        WITH $query_vector as query_vector, $top_k as top_k
        CALL (query_vector, top_k) {{
            UNWIND {NodeType.neo4j_labels()} as node_type
            WITH node_type + '_description_embedding_index' as index_name, query_vector, top_k
            CALL db.index.vector.queryNodes(
                index_name,
                top_k * 2,
                query_vector
            )
            YIELD node as n, score
            RETURN n, score
        }}
        WITH n, score
        {where_clause}
        RETURN n, score
        ORDER BY score DESC
        LIMIT $top_k
        """

    @staticmethod
    def text_content_search(filter_clause: str = "") -> str:
        """
        Search across text content embeddings (DOCUMENTATION, EXAMPLE nodes).

        Uses text embeddings for documentation and example nodes,
        falling back to description embeddings if text embeddings unavailable.
        """
        where_clause = VectorSearchCypher._build_where_clause(filter_clause)
        text_node_types = ["documentation", "example"]

        return f"""
        WITH $query_vector as query_vector, $top_k as top_k
        CALL (query_vector, top_k) {{
            UNWIND {text_node_types} as node_type
            WITH node_type + '_text_embedding_index' as index_name, query_vector, top_k
            CALL db.index.vector.queryNodes(
                index_name,
                top_k * 2,
                query_vector
            )
            YIELD node as n, score
            RETURN n, score
        }}
        WITH n, score
        {where_clause}
        RETURN n, score
        ORDER BY score DESC
        LIMIT $top_k
        """

    @staticmethod
    def relationship_similarity_search(filter_clause: str = "") -> str:
        """
        Search using relationship embeddings/metadata.

        Retrieves nodes based on their relationship patterns and
        metadata rather than direct content similarity.

        Uses relationship description embeddings and returns connected nodes.
        Note: Relationship indexes require queryRelationships, not queryNodes.
        """
        where_clause = VectorSearchCypher._build_where_clause(filter_clause)

        # Primary relationship types with embeddings
        relationship_types = ["relates_to", "demonstrates", "illustrates", "defines"]

        return f"""
        UNWIND {relationship_types} as rel_type
        WITH rel_type + '_description_embedding_index' as index_name, $query_vector as query_vector, $top_k as top_k
        CALL db.index.vector.queryRelationships(
            index_name,
            top_k * 3,
            query_vector
        )
        YIELD relationship as r, score
        WITH r, score, startNode(r) as source, endNode(r) as target
        WITH [source, target] as nodes, score
        UNWIND nodes as n
        WITH DISTINCT n, max(score) as score
        {where_clause}
        RETURN n, score
        ORDER BY score DESC
        LIMIT $top_k
        """
