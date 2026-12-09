"""Enums for RAG Graph Structure.
- Nodes: NodeType, NodeModality
- Relationships: RelationType
"""

from typing import Union
from enum import Enum

from src._global.mixins.casting import FromStr, WithFields, WithKey


class NodeModality(WithKey, WithFields, FromStr, Enum):
    """'Modality' of nodes to map to embedding/querying strategies."""

    CODE = "code"
    TEXT = "text"
    STRUCTURAL = "structural"

    @classmethod
    def get_fields(cls) -> set[str]:
        """Returns the list of fields associated with NodeModality."""
        return {modality.value for modality in cls}

    @classmethod
    def from_str(cls, modality: str) -> "NodeModality":
        """Convert string to NodeModality enum."""
        modality = modality.lower()
        try:
            return cls(modality)
        except ValueError:
            raise ValueError(f"Unknown modality: {modality}")

    @classmethod
    def dictkey(cls) -> str:
        """Return 'modality' as the dictionary key."""
        return "modality"

    @classmethod
    def plural_key(cls) -> str:
        """Return 'modalities' as the plural dictionary key."""
        return "modalities"

    @classmethod
    def from_node_type(cls, node_type: Union[str, "NodeType"]) -> "NodeModality":
        """Map NodeType to NodeModality."""
        if isinstance(node_type, str):
            node_type = node_type.lower()
            try:
                node_type = NodeType(node_type)
            except ValueError:
                return None

        match node_type:
            case (
                NodeType.CLASS
                | NodeType.METHOD
                | NodeType.FUNCTION
                | NodeType.CODE_EXAMPLE
            ):
                return cls.CODE

            case NodeType.DOCUMENTATION:
                return cls.TEXT

            case NodeType.MODULE | NodeType.CONCEPT | NodeType.EXAMPLE:
                return cls.STRUCTURAL

            case _:
                raise ValueError(f"Unknown NodeType: {node_type}")

    def into_node_types(self) -> list["NodeType"]:
        """Return selection of NodeTypes based on NodeModality."""
        match self:
            case NodeModality.CODE:
                return [
                    NodeType.CLASS,
                    NodeType.METHOD,
                    NodeType.FUNCTION,
                    NodeType.CODE_EXAMPLE,
                ]
            case NodeModality.TEXT:
                return [
                    NodeType.DOCUMENTATION,
                    NodeType.EXAMPLE,
                ]
            case NodeModality.STRUCTURAL:
                return [
                    NodeType.MODULE,
                    NodeType.CONCEPT,
                    NodeType.EXAMPLE,
                ]
            case _:
                raise ValueError(f"*Should be impossible*: {self}")


class NodeType(WithKey, WithFields, FromStr, Enum):
    """Types of nodes in the RAG graph."""

    # Code nodes
    CLASS = "class"
    METHOD = "method"
    FUNCTION = "function"
    # Text nodes
    DOCUMENTATION = "documentation"  # Individual documentation sections (RST)
    CODE_EXAMPLE = "code_example"  # Code blocks from RST/MD files
    # Structural nodes
    MODULE = "module"  # Represents Python source file (groups classes/functions)
    EXAMPLE = "example"  # Represents Markdown example file (groups tutorials/interactive examples)
    CONCEPT = "concept"  # Abstract node (llm-extracted and llm-linked)

    # --------------------------------------------------------------------------
    # Methods

    @classmethod
    def neo4j_labels(cls) -> list[str]:
        """Return list of Neo4j labels for NodeType."""
        return [nt.value.lower().replace("_", "") for nt in cls]

    @classmethod
    def get_fields(cls) -> set[str]:
        """Returns the list of fields associated with NodeType."""
        return {nt.value for nt in cls}

    @classmethod
    def from_str(cls, value: str) -> "NodeType":
        """Convert string to NodeType enum."""
        try:
            value = value.lower()
            return cls(value)
        except ValueError:
            raise ValueError(f"Unknown NodeType: {value}")

    @classmethod
    def dictkey(cls) -> str:
        return "type"

    @classmethod
    def plural_key(cls) -> str:
        return "types"

    def into_modality(self) -> NodeModality:
        """Convert NodeType to NodeModality."""
        return NodeModality.from_node_type(self)


class RelationType(WithKey, WithFields, FromStr, Enum):
    """
    Types of relationships between nodes in the RAG graph.
    """

    # ==========================================================================
    # Code-to-Code relationships (directed by execution/dependency flow)

    DEFINES = "defines"  # class/module -defines-> method/function
    INHERITS_FROM = "inherits_from"  # class -inherits_from-> parent-class
    IMPLEMENTS = "implements"  # class -implements-> interface-class

    # ==========================================================================
    # Structural relationships (membership - prototype pattern)

    BELONGS_TO = "belongs_to"  # nested-content-node -belong_to-> parent-content-node
    RELATES_TO = "relates_to"  # concept<-relates_to->conecept | concept <- relates_to- content-node
    IMPORTS = "imports"  # module -imports-> module

    # ==========================================================================
    # Code-to-Documentation relationship (unified)

    DOCUMENTS = "documents"  # Documentation/Tutorial -> Code (what it documents)

    # ==========================================================================
    # Example relationships (demonstration)

    DEMONSTRATES = "demonstrates"  # example -> code (what it demonstrates)
    ILLUSTRATES = "illustrates"  # example -> structural node (what it illustrates)

    # ==========================================================================
    # Class methods

    @classmethod
    def get_fields(cls) -> set[str]:
        """Returns the list of fields associated with RelationType."""
        return {rel_type.value for rel_type in cls}

    @classmethod
    def dictkey(cls) -> str:
        """Return 'relation_type' as the dictionary key."""
        return "relation_type"

    @classmethod
    def plural_key(cls) -> str:
        """Return 'relation_types' as the plural dictionary key."""
        return "relation_types"

    @classmethod
    def from_str(cls, value: str) -> "RelationType":
        """Convert string to RelationType enum."""
        value = value.lower()
        try:
            return cls(value)
        except ValueError:
            raise ValueError(f"Unknown RelationType: {value}")

    # ==========================================================================
    # Instance methods / Properties

    @property
    def weight(self) -> float:
        """Get the default weight for this relationship type.
        We prefer strategy dependent weights after querying.

        Returns:
            float: Default weight for the relationship type = 1.0
        """

        return 1.0  # generic default weight for all relations, keep as an **option** after querying
