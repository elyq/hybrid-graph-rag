"""ActionDesignator node representation."""

__author__ = ["Janne Elias Gorsolke"]

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from src.pipelines.d_hybrid_graph_rag.base_classes.query_result import QueryMatch
from src.pipelines.d_hybrid_graph_rag.constants.nodes_rel_types import NodeType

from .provenance import RetrievalPath


@dataclass
class ActionDesignatorNode:
    """A node in the ActionDesigantor Subgraph with its retrieval context."""

    node_id: str
    name: str
    node_type: NodeType
    content: str
    description: str = ""
    score: float = 0.0
    keywords: List[str] = field(default_factory=list)
    children: List[str] = field(default_factory=list)
    parent_id: Optional[str] = None
    provenance: Optional[RetrievalPath] = None

    # Structural validation flags (populated after retrieval)
    has_module_defines: bool = False  # Defined directly by a MODULE
    has_valid_inheritance: bool = False  # Inherits from ActionDesignatorDescription
    is_inner_class: bool = False  # Defined by another CLASS (nested)
    is_orm_class: bool = False  # Contains SQLAlchemy patterns
    parent_class_name: Optional[str] = None  # Name of parent class (inheritance)
    defining_module_name: Optional[str] = None  # Name of defining module

    @classmethod
    def from_query_match(
        cls, match: QueryMatch, provenance: Optional[RetrievalPath] = None
    ) -> "ActionDesignatorNode":
        """Create from QueryMatch result."""
        return cls(
            node_id=match.node_id,
            name=match.name or "",
            node_type=NodeType(match.node_type) if match.node_type else NodeType.CLASS,
            content=match.node_data.get("content", "") if match.node_data else "",
            description=match.description or "",
            score=match.score,
            keywords=match.node_data.get("keywords", []) if match.node_data else [],
            provenance=provenance,
        )

    @classmethod
    def from_neo4j_record(
        cls, record: Dict[str, Any], provenance: Optional[RetrievalPath] = None
    ) -> "ActionDesignatorNode":
        """Create from Neo4j query result."""
        node_type_str = record.get("type", record.get("node_type", "class"))
        content = record.get("content", "")
        name = record.get("name", "")

        # Detect ORM class by content patterns
        is_orm = any(
            pattern in content
            for pattern in ["__tablename__", "sqlalchemy", "ForeignKey", "Column("]
        )

        return cls(
            node_id=record.get("id", record.get("node_id", "")),
            name=name,
            node_type=(
                NodeType(node_type_str.lower()) if node_type_str else NodeType.CLASS
            ),
            content=content,
            description=record.get("description", ""),
            score=record.get("score", 0.0),
            keywords=record.get("keywords", []) or [],
            provenance=provenance,
            # Structural fields from query results
            has_module_defines=record.get("has_module_defines", False),
            has_valid_inheritance=record.get("has_valid_inheritance", False),
            is_inner_class=record.get("is_inner_class", False),
            is_orm_class=is_orm,
            parent_class_name=record.get("parent_name"),
            defining_module_name=record.get("module_name"),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "node_id": self.node_id,
            "name": self.name,
            "node_type": self.node_type.value,
            "content_preview": self.content[:200] if self.content else "",
            "description": self.description,
            "score": self.score,
            "keywords": self.keywords,
            "children": self.children,
            "parent_id": self.parent_id,
            "provenance": self.provenance.to_dict() if self.provenance else None,
            # Structural validation
            "has_module_defines": self.has_module_defines,
            "has_valid_inheritance": self.has_valid_inheritance,
            "is_inner_class": self.is_inner_class,
            "is_orm_class": self.is_orm_class,
            "parent_class_name": self.parent_class_name,
            "defining_module_name": self.defining_module_name,
        }
