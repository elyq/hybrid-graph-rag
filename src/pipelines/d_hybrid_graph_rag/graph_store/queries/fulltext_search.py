"""
Lucene-based fulltext search Cypher queries using Neo4j fulltext indexes.

Implements BM25-based text search queries for keyword and content matching.
"""


class FulltextSearchCypher:
    """Lucene-based fulltext search queries using Neo4j fulltext indexes."""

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
    def content_fulltext_search(filter_clause: str = "") -> str:
        """Fulltext search across node content using Lucene TF-IDF scoring."""
        where_clause = FulltextSearchCypher._build_where_clause(filter_clause)
        return f"""
        CALL db.index.fulltext.queryNodes(
            'node_content_fulltext',
            $query_text
        )
        YIELD node as n, score
        {where_clause}
        RETURN n, score
        ORDER BY score DESC
        LIMIT $top_k
        """

    @staticmethod
    def description_fulltext_search(filter_clause: str = "") -> str:
        """Fulltext search across node descriptions."""
        where_clause = FulltextSearchCypher._build_where_clause(filter_clause)
        return f"""
        CALL db.index.fulltext.queryNodes(
            'node_description_fulltext',
            $query_text
        )
        YIELD node as n, score
        {where_clause}
        RETURN n, score
        ORDER BY score DESC
        LIMIT $top_k
        """

    @staticmethod
    def name_fulltext_search(filter_clause: str = "") -> str:
        """Fulltext search across node names (identifier matching)."""
        where_clause = FulltextSearchCypher._build_where_clause(filter_clause)
        return f"""
        CALL db.index.fulltext.queryNodes(
            'node_name_fulltext',
            $query_text
        )
        YIELD node as n, score
        {where_clause}
        RETURN n, score
        ORDER BY score DESC
        LIMIT $top_k
        """

    @staticmethod
    def combined_fulltext_search(filter_clause: str = "") -> str:
        """Search across content + description + name for maximum recall."""
        where_clause = FulltextSearchCypher._build_where_clause(filter_clause)
        return f"""
        WITH $query_text as query_text, $top_k as top_k
        CALL (query_text) {{
            CALL db.index.fulltext.queryNodes('node_content_fulltext', query_text)
            YIELD node, score
            RETURN node, score * 1.2 as weighted_score, 'content' as source

            UNION ALL

            CALL db.index.fulltext.queryNodes('node_description_fulltext', query_text)
            YIELD node, score
            RETURN node, score * 1.0 as weighted_score, 'description' as source

            UNION ALL

            CALL db.index.fulltext.queryNodes('node_name_fulltext', query_text)
            YIELD node, score
            RETURN node, score * 1.5 as weighted_score, 'name' as source
        }}
        WITH node as n, SUM(weighted_score) as combined_score
        {where_clause}
        RETURN n, combined_score as score
        ORDER BY score DESC
        LIMIT $top_k
        """

    @staticmethod
    def fulltext_search(index_name: str, exclusion_filter: str = "") -> str:
        """Generic fulltext search using specified index."""
        where_clause = FulltextSearchCypher._build_where_clause(exclusion_filter)
        return f"""
        CALL db.index.fulltext.queryNodes(
            '{index_name}',
            $query_text
        )
        YIELD node as n, score
        {where_clause}
        RETURN n, score
        ORDER BY score DESC
        LIMIT $top_k
        """
