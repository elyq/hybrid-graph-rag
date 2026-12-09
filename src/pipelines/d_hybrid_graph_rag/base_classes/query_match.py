from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from src.pipelines.d_hybrid_graph_rag.constants.query_strategy import QueryStrategy
from src.preprocessing.graph_construction.rag_objects.node import Node


@dataclass
class QueryMatch:
    """
    Single node match from any retrieval operation.
    """

    node_id: str
    score: float
    node_type: str = ""
    modality: str = ""
    content: Optional[str] = None
    description: Optional[str] = None
    name: Optional[str] = None

    node_data: Optional[Dict[str, Any]] = None

    similarity_breakdown: Dict[str, float] = field(default_factory=dict)
    """Normalized scores [0,1] for each similarity component."""

    similarity_breakdown_raw: Dict[str, float] = field(default_factory=dict)
    """Raw (unnormalized) scores for each similarity component."""

    strategy: Optional[QueryStrategy] = None

    # Metadata for multi-step retrieval
    retrieval_metadata: Dict[str, Any] = field(default_factory=dict)

    # Cached typed node (lazy-loaded)
    _typed_node: Optional[Any] = field(default=None, repr=False)

    def as_node(self) -> Optional["Node"]:
        """
        Get typed Node object from this match.

        Lazily creates and caches Node from node_data dict.
        Returns None if node_data is not available.
        """
        if self._typed_node is not None:
            return self._typed_node

        if self.node_data is None:
            return None

        from src.preprocessing.graph_construction.rag_objects.node import Node

        self._typed_node = Node.from_neo4j_dict(self.node_data)
        return self._typed_node

    @property
    def is_code_node(self) -> bool:
        """Check if this match is a code node type."""
        return self.node_type.lower() in {"class", "method", "function", "codeexample"}

    @property
    def is_text_node(self) -> bool:
        """Check if this match is a text/documentation node type."""
        return self.node_type.lower() in {"documentation", "example", "concept"}
