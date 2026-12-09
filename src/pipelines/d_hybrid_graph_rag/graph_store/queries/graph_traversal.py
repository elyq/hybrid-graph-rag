"""
Graph traversal and relationship-based Cypher queries.

Implements queries for exploring graph structure and relationships.
"""


class GraphTraversalCypher:
    """Graph traversal and relationship-based queries."""

    @staticmethod
    def get_neighbors(depth: int) -> str:
        """Get neighbors at a specific graph depth."""
        return f"""
        MATCH (source)-[r*{depth}..{depth}]-(neighbor)
        WHERE source.id = $node_id
        AND NOT neighbor.id = source.id
        RETURN DISTINCT neighbor, source.id as source_id, r
        LIMIT $top_k
        """
