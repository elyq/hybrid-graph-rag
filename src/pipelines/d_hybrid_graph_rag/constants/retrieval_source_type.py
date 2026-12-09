"""Node source type constants for hybrid graph RAG pipeline."""

from enum import Enum


class RetrievalSourceType(str, Enum):
    """Types of sources from which nodes are retrieved.

    Used to categorize retrieved nodes by their origin in the knowledge graph.
    """

    SIBLING = "sibling"  # Retrieved from sibling action designators
    FRAMEWORK = "framework"  # Retrieved from PyCRAM framework code
    CONCEPT = "concept"  # Retrieved from concept nodes
    DOCUMENTATION = "documentation"  # Retrieved from documentation nodes
    EXAMPLE = "example"  # Retrieved from example nodes

    def __str__(self) -> str:
        """Return the string value for easy comparison."""
        return self.value
