"""
Defines Node and Relationship dataclasses for representing nodes and their relationships
in a knowledge graph.
"""

from dataclasses import dataclass, field
from typing import Dict, Set, Any
from src.pipelines.d_hybrid_graph_rag.constants.nodes_rel_types import RelationType
from src._global.mixins.casting import WithFields, WithKey


@dataclass
class Relationship(WithKey, WithFields):
    """Represents a typed, weighted relationship between nodes."""

    target_id: str
    relationship_type: RelationType
    metadata: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def get_fields(cls) -> Set[str]:
        return set(cls.__dataclass_fields__.keys())

    @classmethod
    def dictkey(cls) -> str:
        return "relationship"

    @classmethod
    def plural_key(cls) -> str:
        return "relationships"

    @classmethod
    def from_json(cls, data: dict) -> "Relationship":
        return cls(
            target_id=data["target_id"],
            relationship_type=RelationType(data[RelationType.dictkey()]),
            metadata=data.get("metadata", {}),
        )

    def to_json(self) -> dict:
        return {
            "target_id": self.target_id,
            RelationType.dictkey(): self.relationship_type.value,
            "metadata": self.metadata,
        }
