"""
Defines Node and Relationship dataclasses for representing nodes and their relationships
in a knowledge graph.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Any

from src.pipelines.d_hybrid_graph_rag.constants.field_key import FieldKey
from src.pipelines.d_hybrid_graph_rag.constants.nodes_rel_types import (
    NodeModality,
    NodeType,
)
from src.preprocessing.graph_construction.rag_objects.relationship import Relationship
from src._global.mixins.casting import WithFields, WithKey


@dataclass
class Node(WithKey, WithFields):
    """
    The node type determines which fields are relevant.
    """

    # ==========================================================================
    # Base Fields

    id: str
    name: str
    node_type: NodeType
    content: str
    description: str = ""
    relationships: List[Relationship] = field(default_factory=list)
    file_path: Optional[str] = None
    line_range: Optional[Tuple[int, int]] = None

    # Code-Specific
    parameters: List[str] = field(default_factory=list)
    """Function/method parameters (code nodes only)."""
    return_type: Optional[str] = None
    """Return type annotation (code nodes only)."""
    decorators: List[str] = field(default_factory=list)
    """Decorators applied (code nodes only)."""
    inheritance: List[str] = field(default_factory=list)
    """Base classes (class nodes only)."""

    # Text-Specific
    keywords: List[str] = field(default_factory=list)
    """Keywords/concept tags (used across all node types for entity linking)."""
    prerequisites: List[str] = field(default_factory=list)
    """Required knowledge (documentation only)."""

    # Module-Specific Metadata
    imports: List[str] = field(default_factory=list)
    """External imports (for modules)."""
    exported_classes: List[str] = field(default_factory=list)
    """Class IDs exported by module (module nodes only)."""
    exported_functions: List[str] = field(default_factory=list)
    """Function IDs exported by module (module nodes only)."""

    # unnused for now but possible to implement later
    submodules: List[str] = field(default_factory=list)
    # unnused for now but possible to implement later
    parent_module: Optional[str] = None

    # ==========================================================================
    # Class Methods

    @classmethod
    def get_fields(cls) -> Dict[str, str]:
        """Return a JSON-serializable mapping of dataclass field name -> type (as string)."""
        fields: Dict[str, str] = {}
        for name, f in cls.__dataclass_fields__.items():
            t = f.type
            type_name = getattr(t, "__name__", None) or str(t)
            fields[name] = type_name
        return fields

    @classmethod
    def dictkey(cls) -> str:
        return "node"

    @classmethod
    def plural_key(cls) -> str:
        return "nodes"

    @classmethod
    def neigh_key(cls) -> str:
        return "neighbors"

    @classmethod
    def from_neo4j_dict(cls, data: Dict[str, Any]) -> "Node":
        """
        Create Node from Neo4j query result dictionary.

        Handles field name variations between Neo4j storage and Node dataclass.
        Relationships are NOT populated (stored separately in Neo4j).

        Args:
            data: Dictionary from Neo4j node properties

        Returns:
            Node instance with available fields populated
        """
        # Handle node_type - could be string or already NodeType
        node_type_val = data.get("type") or data.get("node_type")
        if isinstance(node_type_val, str):
            node_type = NodeType(node_type_val)
        elif isinstance(node_type_val, NodeType):
            node_type = node_type_val
        else:
            node_type = NodeType.DOCUMENTATION  # fallback

        # Handle line_range tuple
        line_range = data.get("line_range")
        if line_range and isinstance(line_range, (list, tuple)):
            line_range = tuple(line_range)

        return cls(
            id=data.get("id", ""),
            name=data.get("name", ""),
            node_type=node_type,
            content=data.get("content", ""),
            description=data.get("description", ""),
            relationships=[],  # Not stored in node properties
            file_path=data.get("file_path"),
            line_range=line_range,
            # Code-specific
            parameters=data.get("parameters", []),
            return_type=data.get("return_type"),
            decorators=data.get("decorators", []),
            inheritance=data.get("inheritance", []),
            # Text-specific
            keywords=data.get("keywords", []),
            prerequisites=data.get("prerequisites", []),
            # Module-specific
            imports=data.get("imports", []),
            exported_classes=data.get("exported_classes", []),
            exported_functions=data.get("exported_functions", []),
            submodules=data.get("submodules", []),
            parent_module=data.get("parent_module"),
        )

    # ==========================================================================
    # Properties

    @property
    def modality(self) -> NodeModality:
        """Return the content modality from node_type."""
        return NodeModality.from_node_type(self.node_type)

    @property
    def is_code(self) -> bool:
        """Check if this is a code node."""
        return self.modality == NodeModality.CODE

    @property
    def is_text(self) -> bool:
        """Check if this is a text node."""
        return self.modality == NodeModality.TEXT

    @property
    def is_structural(self) -> bool:
        """Check if this is a structural node - a whole file representing a part of pycram."""
        return self.modality == NodeModality.STRUCTURAL

    @property
    def is_example(self) -> bool:
        """Check if this is an example node."""
        return self.modality == NodeModality.EXAMPLE

    # ==========================================================================
    # Serialization

    def to_json(self) -> dict:
        """Typed dependent serialization to JSON dictionary. Not a trivial dump."""

        base = {
            "id": self.id,
            FieldKey.NAME.value: self.name,
            NodeType.dictkey(): self.node_type.value,
            NodeModality.dictkey(): self.modality.value,
            FieldKey.CONTENT.value: self.content,
            FieldKey.DESCRIPTION.value: self.description,
            Relationship.plural_key(): [r.to_json() for r in self.relationships],
            "file_path": self.file_path,
            "line_range": self.line_range,
            "keywords": self.keywords,  # Universal field for all node types
        }

        match self.modality:
            case NodeModality.CODE:
                base.update(
                    {
                        "parameters": self.parameters,
                        "return_type": self.return_type,
                        "decorators": self.decorators,
                        "inheritance": self.inheritance,
                    }
                )
            case NodeModality.TEXT:
                base.update(
                    {
                        "prerequisites": self.prerequisites,
                    }
                )
            case NodeModality.STRUCTURAL:
                base.update(
                    {
                        "exported_classes": self.exported_classes,
                        "exported_functions": self.exported_functions,
                        "submodules": self.submodules,
                        "parent_module": self.parent_module,
                    }
                )
        return base
