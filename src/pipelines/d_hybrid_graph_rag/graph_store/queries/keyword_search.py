"""
Direct keyword matching Cypher queries.

Implements queries for keyword-based node retrieval.
"""


class KeywordSearchCypher:
    """Direct keyword matching queries."""

    @staticmethod
    def keyword_match(
        action_name: str,
        base_action: str,
        filter_clause: str = "",
    ) -> str:
        """Match nodes by keywords array property using flexible matching."""
        and_clause = ""
        if filter_clause:
            conditions = filter_clause.strip()
            if conditions.upper().startswith("WHERE"):
                conditions = conditions[5:].strip()
            and_clause = f"AND ({conditions})"

        return f"""
        MATCH (n)
        WHERE n.keywords IS NOT NULL
        AND (
            '{base_action}' IN n.keywords
            OR '{action_name}' IN n.keywords
            OR ANY(kw IN n.keywords WHERE kw CONTAINS '{base_action}')
        )
        {and_clause}
        WITH n,
             CASE WHEN '{action_name}' IN n.keywords THEN 1.0 ELSE 0.0 END +
             CASE WHEN '{base_action}' IN n.keywords THEN 0.8 ELSE 0.0 END +
             size([kw IN n.keywords WHERE kw CONTAINS '{base_action}']) * 0.5 AS score
        RETURN n, score
        ORDER BY score DESC
        LIMIT $top_k
        """
