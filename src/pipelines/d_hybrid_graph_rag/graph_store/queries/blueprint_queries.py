"""
Blueprint-based ActionDesignator retrieval Cypher queries.

Implements two-concept shortest path strategy for structured code retrieval:
1. Find anchor concepts (system + user)
2. Search shortest paths for CLASS candidates
3. Expand candidate structure via DEFINES relationships
"""

from typing import List, Optional


class BlueprintCypherQueries:
    """
    Cypher queries for blueprint-based ActionDesignator retrieval.

    These queries implement the two-concept shortest path strategy:
    1. Find anchor concepts (system + user)
    2. Search shortest paths for CLASS candidates
    3. Expand candidate structure via DEFINES relationships
    """

    @staticmethod
    def get_outer_skeleton(action: str) -> str:
        """
        Retrieve ActionDesignator outer class with placeholder content.

        Args:
            action: e.g., "PickUp", "Transport"
        """
        return f"""
        MATCH (module:MODULE)-[:DEFINES]->(outer:CLASS)
        WHERE module.content = "src.designators.action_designator"
          AND outer.name CONTAINS '{action}'

        RETURN outer.id AS node_id,
               outer.name AS name,
               outer.content AS content,
               outer.description AS description
        LIMIT 1
        """

    @staticmethod
    def list_all_outer_skeletons() -> str:
        """
        Retrieve ALL ActionDesignator outer classes with placeholder content.

        Used for S1 leave-one-out strategy to get all sibling structures.
        """
        return """
        MATCH (module:MODULE)-[:DEFINES]->(outer:CLASS)
        WHERE module.content = "src.designators.action_designator"
        RETURN outer.id AS node_id,
               outer.name AS name,
               outer.content AS content,
               outer.description AS description
        ORDER BY outer.name
        """

    @staticmethod
    def get_concept_by_name_via_fulltext() -> str:
        """
        Search for a CONCEPT node by name using fulltext index.

        More flexible than exact match - handles partial matches.
        """
        return """
        CALL db.index.fulltext.queryNodes('node_name_fulltext', $concept_name)
        YIELD node, score
        WHERE node.type = 'concept'
        RETURN node.id AS id,
               node.name AS name,
               node.type AS type,
               node.content AS content,
               node.description AS description,
               node.keywords AS keywords,
               score
        ORDER BY score DESC
        LIMIT $top_k
        """

    @staticmethod
    def concept_exact_match() -> str:
        """
        Query for a CONCEPT node by exact name match.

        Fallback when fulltext search fails or for known concept names.
        """
        return """
        MATCH (n:CONCEPT)
        WHERE n.name = $concept_name OR n.name CONTAINS $concept_name
        RETURN n.id AS id,
               n.name AS name,
               n.type AS type,
               n.content AS content,
               n.description AS description,
               n.keywords AS keywords
        LIMIT 1
        """

    @staticmethod
    def shortest_path_candidates(
        k: int,
        exclusion_clause: str = "true",
        validation_keywords: Optional[List[str]] = None,
        min_keyword_matches: int = 2,
        require_action_suffix: bool = True,
        orm_exclude_keywords: Optional[List[str]] = None,
    ) -> str:
        """
        Query shortest path between concepts, extracting CLASS candidates.

        Validation is pushed into the query:
        - Exclusion by name
        - ORM exclusion
        - Action suffix requirement
        - Minimum keyword matches

        Args:
            k: Maximum path length
            exclusion_clause: Pre-built exclusion clause for filtering
            validation_keywords: Keywords to score candidates by
            min_keyword_matches: Minimum keyword matches required
            require_action_suffix: Whether name must contain 'Action'
            orm_exclude_keywords: ORM-related keywords to exclude
        """
        if validation_keywords is None:
            validation_keywords = ["Action", "ActionDesignator"]

        if orm_exclude_keywords is None:
            orm_exclude_keywords = ["ORM", "sql", "insert", "to_sql"]

        # Build ORM exclusion
        orm_exclusions = " AND ".join(
            [f"NOT candidate.name CONTAINS '{kw}'" for kw in orm_exclude_keywords]
        )

        # Build keyword scoring expression
        keyword_score_parts = []
        for kw in validation_keywords:
            keyword_score_parts.append(
                f"CASE WHEN candidate.name CONTAINS '{kw}' "
                f"OR ANY(k IN coalesce(candidate.keywords, []) WHERE k CONTAINS '{kw}') "
                f"THEN 1 ELSE 0 END"
            )
        keyword_score_expr = (
            " + ".join(keyword_score_parts) if keyword_score_parts else "0"
        )

        # Action suffix requirement
        action_check = (
            "candidate.name CONTAINS 'Action'" if require_action_suffix else "true"
        )

        return f"""
        MATCH p = SHORTEST {k} (start_node)--+(end_node)
        WHERE start_node.id = $start_id AND end_node.id = $end_id

        UNWIND nodes(p) AS candidate
        WITH p, candidate
        WHERE candidate.type = 'class'
          AND ({exclusion_clause})
          AND ({orm_exclusions})
          AND ({action_check})

        WITH DISTINCT candidate,
             [n IN nodes(p) | n.id] AS path_nodes,
             [r IN relationships(p) | type(r)] AS rel_types,
             length(p) AS path_length,
             ({keyword_score_expr}) AS keyword_matches

        WHERE keyword_matches >= {min_keyword_matches}

        RETURN
            candidate.id AS id,
            candidate.name AS name,
            candidate.type AS type,
            candidate.content AS content,
            candidate.description AS description,
            candidate.keywords AS keywords,
            path_nodes,
            rel_types,
            path_length,
            keyword_matches,
            (1.0 / (1 + path_length * 0.1) + keyword_matches * 0.3) AS score
        ORDER BY score DESC
        LIMIT $top_k
        """

    @staticmethod
    def expand_defines() -> str:
        """
        Expand a node via DEFINES relationships.

        FIXED: Simple direct query without variable-length paths.
        Just get immediate children defined by the root node.
        """
        return """
        MATCH (root {id: $node_id})-[:DEFINES]->(child)
        WHERE child.content IS NOT NULL
          AND NOT child.content CONTAINS 'raise NotImplementedError'
        RETURN DISTINCT
            child.id AS id,
            child.name AS name,
            child.type AS type,
            child.content AS content,
            child.description AS description,
            child.keywords AS keywords,
            1 AS depth
        ORDER BY child.name
        LIMIT $top_k
        """

    @staticmethod
    def fetch_node_by_id() -> str:
        """Fetch a node by its ID."""
        return """
        MATCH (n {id: $node_id})
        RETURN n.id AS id,
               n.name AS name,
               n.type AS type,
               n.content AS content,
               n.description AS description,
               n.keywords AS keywords
        """

    @staticmethod
    def validated_action_designator_search(
        target_name: str,
        require_module_defines: bool = False,
        require_inheritance: bool = False,
        exclude_names: Optional[List[str]] = None,
        exclude_orm: bool = True,
    ) -> str:
        """
        Search for ActionDesignator classes with configurable structural validation.

        This is the main query for strategy-based retrieval.

        Args:
            target_name: Action name to find (e.g., "PickUp")
            require_module_defines: If True, only return classes defined by MODULE
            require_inheritance: If True, only return classes inheriting from ActionDesignatorDescription
            exclude_names: Other action names to exclude
            exclude_orm: If True, exclude classes with SQLAlchemy patterns in content
        """
        exclusion_clauses = []
        if exclude_names:
            for name in exclude_names:
                exclusion_clauses.append(f"NOT c.name CONTAINS '{name}'")

        # ORM name-based exclusions
        for kw in ["ORM", "_sql", "to_sql", "insert"]:
            exclusion_clauses.append(f"NOT toLower(c.name) CONTAINS '{kw.lower()}'")

        exclusion_clause = (
            " AND ".join(exclusion_clauses) if exclusion_clauses else "true"
        )

        # ORM content-based exclusion (SQLAlchemy patterns)
        orm_content_filter = ""
        if exclude_orm:
            orm_content_filter = """
          AND NOT c.content CONTAINS '__tablename__'
          AND NOT c.content CONTAINS 'sqlalchemy'"""

        # Build structural requirement clauses
        struct_requirements = []
        if require_module_defines:
            struct_requirements.append("mod IS NOT NULL")
        if require_inheritance:
            struct_requirements.append("parent IS NOT NULL")

        struct_clause = (
            " AND ".join(struct_requirements) if struct_requirements else "true"
        )

        # Build parent name filter for WITH clause (if inheritance required)
        parent_filter = ""
        if require_inheritance:
            parent_filter = """
          AND (parent.name CONTAINS 'ActionDesignatorDescription'
               OR parent.name CONTAINS 'DesignatorDescription')"""

        return f"""
        MATCH (c:CLASS)
        WHERE c.name CONTAINS '{target_name}'
          AND c.name CONTAINS 'Action'
          AND ({exclusion_clause})
          {orm_content_filter}

        // Check MODULE-DEFINES (outer class)
        OPTIONAL MATCH (mod:MODULE)-[:DEFINES]->(c)

        // Check inheritance (capture ALL parents, filter later)
        OPTIONAL MATCH (c)-[:INHERITS_FROM]->(parent)

        // Filter out inner classes (defined by another CLASS)
        OPTIONAL MATCH (outer:CLASS)-[:DEFINES]->(c)

        WITH c, mod, parent, outer
        WHERE outer IS NULL  // Must NOT be defined by another class
          AND ({struct_clause}){parent_filter}

        RETURN
            c.id AS id,
            c.name AS name,
            c.type AS type,
            c.content AS content,
            c.description AS description,
            c.keywords AS keywords,
            c.file_path AS file_path,
            mod IS NOT NULL AS has_module_defines,
            parent IS NOT NULL AS has_valid_inheritance,
            mod.name AS module_name,
            parent.name AS parent_name,
            1.0 AS score
        ORDER BY c.name ASC
        LIMIT $top_k
        """

    @staticmethod
    def deterministic_action_designator_search(target_name: str) -> str:
        """
        Deterministic query that guarantees the correct ActionDesignator.

        Uses exact structural pattern matching for reliable retrieval.
        """
        return f"""
        MATCH (n:CLASS)-[:INHERITS_FROM]->(a:CLASS)
        WHERE a.name = 'ActionDesignatorDescription'
          AND n.name STARTS WITH '{target_name}'
          AND NOT n.content CONTAINS '__tablename__'
          AND NOT n.content CONTAINS 'sqlalchemy'
        RETURN
            n.id AS id,
            n.name AS name,
            n.type AS type,
            n.content AS content,
            n.description AS description,
            n.keywords AS keywords,
            n.file_path AS file_path,
            true AS has_module_defines,
            true AS has_valid_inheritance,
            a.name AS parent_name,
            1.0 AS score
        LIMIT 1
        """

    @staticmethod
    def all_action_designators_with_descriptions() -> str:
        """
        Retrieve ALL ActionDesignator classes for description-based reranking.

        Returns all classes that:
        - Inherit from ActionDesignatorDescription
        - Are defined by a MODULE (outer classes only)
        - Have descriptions for semantic comparison

        Used by RERANK_ALL_DESCRIPTIONS strategy.
        """
        return """
        MATCH (c:CLASS)-[:INHERITS_FROM]->(parent:CLASS)
        WHERE parent.name = 'ActionDesignatorDescription'

        OPTIONAL MATCH (mod:MODULE)-[:DEFINES]->(c)
        OPTIONAL MATCH (outer:CLASS)-[:DEFINES]->(c)

        WITH c, mod, parent, outer
        WHERE outer IS NULL

        RETURN
            c.id AS id,
            c.name AS name,
            c.type AS type,
            c.content AS content,
            c.description AS description,
            c.keywords AS keywords,
            c.file_path AS file_path,
            mod IS NOT NULL AS has_module_defines,
            true AS has_valid_inheritance,
            mod.name AS module_name,
            parent.name AS parent_name
        ORDER BY c.name ASC
        """

    @staticmethod
    def action_designator_by_name_constraint(target_name: str) -> str:
        """
        Find ActionDesignator by name constraint for EXEMPLAR_SIMILARITY strategy.

        Args:
            target_name: The action name to match (e.g., "Close")
        """
        return f"""
        MATCH (c:CLASS)-[:INHERITS_FROM]->(parent:CLASS)
        WHERE parent.name = 'ActionDesignatorDescription'
          AND c.name CONTAINS '{target_name}'
          AND c.name CONTAINS 'Action'

        OPTIONAL MATCH (mod:MODULE)-[:DEFINES]->(c)
        OPTIONAL MATCH (outer:CLASS)-[:DEFINES]->(c)

        WITH c, mod, parent, outer
        WHERE outer IS NULL

        RETURN
            c.id AS id,
            c.name AS name,
            c.type AS type,
            c.content AS content,
            c.description AS description,
            c.keywords AS keywords,
            c.file_path AS file_path,
            mod IS NOT NULL AS has_module_defines,
            true AS has_valid_inheritance,
            mod.name AS module_name,
            parent.name AS parent_name,
            1.0 AS score
        ORDER BY c.name ASC
        LIMIT $top_k
        """

    @staticmethod
    def random_other_action_designator(exclude_name: str) -> str:
        """
        Get a random ActionDesignator that is NOT the target.

        Args:
            exclude_name: The target action name to exclude (e.g., "Close")
        """
        return f"""
        MATCH (c:CLASS)-[:INHERITS_FROM]->(parent:CLASS)
        WHERE parent.name = 'ActionDesignatorDescription'
          AND NOT c.name CONTAINS '{exclude_name}'

        OPTIONAL MATCH (mod:MODULE)-[:DEFINES]->(c)
        OPTIONAL MATCH (outer:CLASS)-[:DEFINES]->(c)

        WITH c, mod, parent, outer, rand() AS r
        WHERE outer IS NULL

        RETURN
            c.id AS id,
            c.name AS name,
            c.type AS type,
            c.content AS content,
            c.description AS description,
            c.keywords AS keywords,
            c.file_path AS file_path,
            mod IS NOT NULL AS has_module_defines,
            true AS has_valid_inheritance,
            mod.name AS module_name,
            parent.name AS parent_name
        ORDER BY r
        LIMIT 1
        """

    @staticmethod
    def concept_path_class_candidates(
        system_concept_pattern: str = "ActionDesignator",
        target_concept_pattern: str = "",
        exclude_names: Optional[List[str]] = None,
    ) -> str:
        """
        Find CLASS nodes connected to concepts via bidirectional RELATES_TO relationships.

        Strategy: Find concepts matching patterns, then traverse RELATES_TO relationships
        bidirectionally to find connected CLASS nodes.

        NOTE: System concept "ActionDesignator" is split into granular concepts
        "Action" and "Designator" in the graph. We search for classes related to BOTH.

        Args:
            system_concept_pattern: Pattern for system concept (e.g., "ActionDesignator")
                                   Will be mapped to ['Action', 'Designator'] internally
            target_concept_pattern: Pattern for target action concept (e.g., "MoveTorso", "Torso")
            exclude_names: Action names to exclude
        """
        # Map ActionDesignator to its granular components in the graph
        if system_concept_pattern == "ActionDesignator":
            system_concepts = ["Action", "Designator"]
        else:
            system_concepts = [system_concept_pattern]

        system_concept_clause = " OR ".join(
            [f"sc.name = '{c}'" for c in system_concepts]
        )

        exclusion_clauses = []
        if exclude_names:
            for name in exclude_names:
                exclusion_clauses.append(f"NOT c.name CONTAINS '{name}'")

        for kw in ["ORM", "_sql", "to_sql", "__tablename__", "sqlalchemy"]:
            exclusion_clauses.append(
                f"NOT toLower(coalesce(c.content, '')) CONTAINS '{kw.lower()}'"
            )

        exclusion_clause = (
            " AND ".join(exclusion_clauses) if exclusion_clauses else "true"
        )

        return f"""
        // Find system concepts (e.g., "Action", "Designator")
        MATCH (sc:CONCEPT)
        WHERE ({system_concept_clause})

        // Find target-related concepts (e.g., "Torso" for MoveTorso)
        MATCH (tc:CONCEPT)
        WHERE tc.name CONTAINS '{target_concept_pattern}'

        // Find CLASS nodes related to BOTH system AND target concepts
        // Use bidirectional RELATES_TO since connections exist
        MATCH (sc)-[:RELATES_TO]-(c:CLASS)-[:RELATES_TO]-(tc)
        WHERE c.name CONTAINS 'Action'
          AND ({exclusion_clause})

        // Structural validation
        OPTIONAL MATCH (mod:MODULE)-[:DEFINES]->(c)
        OPTIONAL MATCH (c)-[:INHERITS_FROM]->(parent:CLASS)
        WHERE parent.name CONTAINS 'ActionDesignatorDescription'
        OPTIONAL MATCH (outer:CLASS)-[:DEFINES]->(c)

        WITH c, mod, parent, outer
        WHERE outer IS NULL  // Must be outer class, not inner

        RETURN DISTINCT
            c.id AS id,
            c.name AS name,
            c.type AS type,
            c.content AS content,
            c.description AS description,
            c.keywords AS keywords,
            mod IS NOT NULL AS has_module_defines,
            parent IS NOT NULL AS has_valid_inheritance,
            1.0 AS path_score  // All have same priority (direct RELATES_TO connection)
        ORDER BY c.name ASC
        LIMIT $top_k
        """
