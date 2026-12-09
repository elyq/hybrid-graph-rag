"""
Filter builder utility for constructing Cypher WHERE clauses.

Converts filter dictionaries to Cypher WHERE clause strings for query filtering.
"""

from typing import Any, Dict, Optional


class FilterBuilder:
    """
    Utility class to convert filter dictionaries to Cypher WHERE clause strings.

    Supports common filter patterns:
    - exclude_name_contains: List of substrings to exclude from n.name
    - include_name_contains: List of substrings that must be in n.name
    - node_types: List of node types to include
    - exclude_node_types: List of node types to exclude

    Example:
        filters = {
            "exclude_name_contains": ["PickUp", "Test"],
            "include_name_contains": ["Action"],
        }
        clause = FilterBuilder.to_cypher_clause(filters)
        # -> "NOT n.name CONTAINS 'PickUp' AND NOT n.name CONTAINS 'Test' AND n.name CONTAINS 'Action'"
    """

    @staticmethod
    def to_cypher_clause(
        filters: Optional[Dict[str, Any]],
        node_var: str = "n",
    ) -> str:
        """
        Convert a filter dictionary to a Cypher WHERE clause string.

        Args:
            filters: Filter dictionary with supported keys
            node_var: Variable name for the node (default: "n")

        Returns:
            Cypher WHERE clause conditions (without 'WHERE' prefix)
        """
        if not filters:
            return ""

        conditions = []

        # Handle exclude_name_contains
        exclude_names = filters.get("exclude_name_contains", [])
        for name in exclude_names:
            # Check name, keywords array, and description (case-insensitive)
            conditions.append(
                f"""(
                NOT toLower({node_var}.name) CONTAINS toLower('{name}')
                AND NOT toLower('{name}') IN [k IN coalesce({node_var}.keywords, []) | toLower(k)]
                AND NOT toLower(coalesce({node_var}.description, '')) CONTAINS toLower('{name}')
            )"""
            )

        # Handle include_name_contains (ANY match, not ALL)
        include_names = filters.get("include_name_contains", [])
        if include_names:
            # Build OR conditions for each keyword (at least ONE must match)
            include_conditions = []
            for name in include_names:
                # Check name, keywords array, or description (case-insensitive)
                include_conditions.append(
                    f"""(
                    toLower({node_var}.name) CONTAINS toLower('{name}')
                    OR toLower('{name}') IN [k IN coalesce({node_var}.keywords, []) | toLower(k)]
                    OR toLower(coalesce({node_var}.description, '')) CONTAINS toLower('{name}')
                )"""
                )
            # Require at least ONE keyword match
            conditions.append(f"({' OR '.join(include_conditions)})")

        # Handle node_types (include specific types)
        node_types = filters.get("node_types", [])
        if node_types:
            types_str = ", ".join(f"'{t}'" for t in node_types)
            conditions.append(f"{node_var}.type IN [{types_str}]")

        # Handle exclude_node_types
        exclude_types = filters.get("exclude_node_types", [])
        if exclude_types:
            types_str = ", ".join(f"'{t}'" for t in exclude_types)
            conditions.append(f"NOT {node_var}.type IN [{types_str}]")

        # Handle exact name match
        exact_name = filters.get("name_equals")
        if exact_name:
            conditions.append(f"{node_var}.name = '{exact_name}'")

        # Handle id exclusion
        exclude_ids = filters.get("exclude_ids", [])
        if exclude_ids:
            ids_str = ", ".join(f"'{id}'" for id in exclude_ids)
            conditions.append(f"NOT {node_var}.id IN [{ids_str}]")

        # Handle file_path filter
        file_path = filters.get("file_path")
        if file_path:
            conditions.append(f"{node_var}.file_path = '{file_path}'")

        exclude_file_paths = filters.get("exclude_file_paths", [])
        for path in exclude_file_paths:
            conditions.append(f"NOT {node_var}.file_path CONTAINS '{path}'")

        # Build final clause
        if not conditions:
            return ""

        return " AND ".join(conditions)
