"""
Post-processing step to fix relationship patterns that can't be handled by initial parsing rules.

This module applies fixes that require the full graph context:
1. Ensures CODE_EXAMPLE nodes use ILLUSTRATES (not BELONGS_TO) to DOCUMENTATION/EXAMPLE
2. Adds missing ILLUSTRATES relationships for CODE_EXAMPLE nodes in same file as parent docs
3. Improves hyperlink reference resolution with fuzzy matching

These fixes are applied AFTER the initial rule-based parsing, when we have the complete graph.
"""

import re
from typing import Dict, Any
from collections import defaultdict

from src.pipelines.d_hybrid_graph_rag.constants.field_key import FieldKey
from src.pipelines.d_hybrid_graph_rag.constants.nodes_rel_types import (
    NodeType,
    RelationType,
)


class RelationshipPostProcessor:
    """Post-processes relationships after initial parsing to ensure correctness."""

    def __init__(self, nodes_data: Dict[str, Dict]):
        self.nodes_data = nodes_data
        self.stats = defaultdict(int)

    def apply_fixes(self, verbose: bool = True) -> Dict[str, Any]:
        """
        Apply all relationship fixes.

        Args:
            verbose: If True, print detailed statistics

        Returns:
            Dictionary with fix statistics
        """
        if verbose:
            print("\n  Applying relationship post-processing fixes...")

        self._fix_belongs_to_to_illustrates()
        self._add_missing_illustrates()
        self._enhance_hyperlink_matching()

        if verbose:
            total = sum(self.stats.values())
            if total > 0:
                print(f"     Applied {total} relationship fixes:")
                print(
                    f"      - Fixed BELONGS_TO -> ILLUSTRATES: {self.stats['fixed_belongs_to']}"
                )
                print(
                    f"      - Added missing ILLUSTRATES: {self.stats['added_illustrates']}"
                )
                print(
                    f"      - Enhanced hyperlink refs: {self.stats['enhanced_hyperlinks']}"
                )

        return dict(self.stats)

    def _get_rel_type(self, rel: Dict[str, Any]) -> str | None:
        """Get relationship type, handling both old and new key formats."""
        return rel.get(RelationType.dictkey()) or rel.get("relationship_type")

    def _set_rel_type(self, rel: Dict[str, Any], rel_type: str) -> None:
        """Set relationship type using the correct key."""
        rel[RelationType.dictkey()] = rel_type
        # Remove old key if present
        rel.pop("relationship_type", None)

    def _fix_belongs_to_to_illustrates(self) -> None:
        """
        Fix: CODE_EXAMPLE -> BELONGS_TO -> DOCUMENTATION/EXAMPLE
        Should be: CODE_EXAMPLE -> ILLUSTRATES -> DOCUMENTATION/EXAMPLE
        """
        for node_id, node in self.nodes_data.items():
            if node.get(NodeType.dictkey()) != NodeType.CODE_EXAMPLE.value:
                continue

            relationships = node.get("relationships", [])

            for rel in relationships:
                rel_type = self._get_rel_type(rel)
                if rel_type != RelationType.BELONGS_TO.value:
                    continue

                target_id = rel.get("target_id")
                target_node = self.nodes_data.get(target_id)

                if not target_node:
                    continue

                target_type = target_node.get(NodeType.dictkey())

                if target_type in [
                    NodeType.DOCUMENTATION.value,
                    NodeType.EXAMPLE.value,
                ]:
                    self._set_rel_type(rel, RelationType.ILLUSTRATES.value)
                    rel["weight"] = 1.0

                    # Update metadata
                    if "metadata" not in rel:
                        rel["metadata"] = {}
                    rel["metadata"][
                        "relationship_source"
                    ] = "code_example_illustrates_parent"
                    rel["metadata"]["parent_type"] = target_type

                    self.stats["fixed_belongs_to"] += 1

    def _add_missing_illustrates(self) -> None:
        """
        Add missing ILLUSTRATES relationships for CODE_EXAMPLE nodes.

        Each CODE_EXAMPLE should ILLUSTRATE all DOCUMENTATION/EXAMPLE nodes in the same file.
        This catches cases where the initial parsing rules missed the relationship.
        """
        for node_id, node in self.nodes_data.items():
            if node.get(NodeType.dictkey()) != NodeType.CODE_EXAMPLE.value:
                continue

            file_path = node.get(FieldKey.FILE_PATH.value)
            if not file_path:
                continue

            # Get existing ILLUSTRATES targets
            relationships = node.get("relationships", [])
            existing_targets = {
                rel.get("target_id")
                for rel in relationships
                if self._get_rel_type(rel) == RelationType.ILLUSTRATES.value
            }

            # Find all DOCUMENTATION/EXAMPLE nodes in same file
            for parent_id, parent_node in self.nodes_data.items():
                if parent_id == node_id or parent_id in existing_targets:
                    continue

                parent_type = parent_node.get(NodeType.dictkey())
                if parent_type not in [
                    NodeType.DOCUMENTATION.value,
                    NodeType.EXAMPLE.value,
                ]:
                    continue

                if parent_node.get(FieldKey.FILE_PATH.value) != file_path:
                    continue

                # Add new ILLUSTRATES relationship
                new_rel = {
                    "target_id": parent_id,
                    RelationType.dictkey(): RelationType.ILLUSTRATES.value,
                    "weight": 0.9,
                    "metadata": {
                        "relationship_source": "code_example_illustrates_parent_postproc",
                        "parent_type": parent_type,
                    },
                }

                relationships.append(new_rel)
                self.stats["added_illustrates"] += 1

    def _enhance_hyperlink_matching(self) -> None:
        """
        Enhance hyperlink reference matching with fuzzy matching.

        Patterns: {:METHOD:...}, {:CLASS:...}, {:FUNCTION:...}
        This catches cases where the hyperlink ref doesn't exactly match the node_id.
        """
        hyperlink_pattern = re.compile(r"\{:(\w+):([^}]+)\}")

        for node_id, node in self.nodes_data.items():
            content = node.get(FieldKey.CONTENT.value, "")
            if not content:
                continue

            hyperlinks = hyperlink_pattern.findall(content)
            if not hyperlinks:
                continue

            relationships = node.get("relationships", [])
            existing_targets = {rel.get("target_id") for rel in relationships}

            for ref_type, ref_name in hyperlinks:
                # Try to find the referenced node with fuzzy matching
                referenced_node_id = self._find_node_by_hyperlink(ref_name)

                if not referenced_node_id or referenced_node_id in existing_targets:
                    continue

                # Add new BELONGS_TO relationship for hyperlink reference
                new_rel = {
                    "target_id": referenced_node_id,
                    RelationType.dictkey(): RelationType.BELONGS_TO.value,
                    "weight": 0.75,
                    "metadata": {
                        "reference_type": ref_type.lower(),
                        "hyperlink_ref": ref_name,
                        "relationship_source": "content_hyperlink_postproc",
                    },
                }

                relationships.append(new_rel)
                existing_targets.add(referenced_node_id)
                self.stats["enhanced_hyperlinks"] += 1

    def _find_node_by_hyperlink(self, hyperlink_ref: str) -> str | None:
        """
        Find a node by its hyperlink reference using fuzzy matching.

        Strategy:
        1. Try exact node_id match
        2. Try hash-based matching (name + hash suffix)
        3. Try name matching
        """
        # Try exact node_id match first
        if hyperlink_ref in self.nodes_data:
            return hyperlink_ref

        # Extract hash suffix if present (e.g., "ClassName.method_name_49d676fe")
        parts = hyperlink_ref.rsplit("_", 1)
        if len(parts) == 2:
            name_part, hash_part = parts

            # Try matching by name + hash
            for node_id in self.nodes_data:
                if node_id.endswith(f"_{hash_part}"):
                    node_base = node_id.rsplit("_", 1)[0]
                    if name_part in node_base or node_base in name_part:
                        return node_id

        # Fallback: match by exact name
        for node_id, node in self.nodes_data.items():
            if node.get(FieldKey.NAME.value) == hyperlink_ref:
                return node_id

        return None


def apply_relationship_fixes(
    nodes_data: Dict[str, Dict], verbose: bool = True
) -> Dict[str, Any]:
    """
    Apply post-processing fixes to relationships.

    Args:
        nodes_data: Dictionary of all nodes (will be modified in-place)
        verbose: If True, print statistics

    Returns:
        Dictionary with fix statistics
    """
    processor = RelationshipPostProcessor(nodes_data)
    return processor.apply_fixes(verbose=verbose)
