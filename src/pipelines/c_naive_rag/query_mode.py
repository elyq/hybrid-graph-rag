"""
Query mode strategies for Naive RAG retrieval.

Simple design:
- TEXT_ONLY: NL query → MPNet → search text embeddings
- CODE_ANCHORED: Code-anchored query → CodeBERT → search code embeddings
- HETEROGENEOUS: Both queries → both embeddings → combined results
"""

from enum import Enum
from src._global.mixins.casting import WithKey


class QueryMode(WithKey, Enum):
    """
    Query modes determine which embeddings to search.

    Each mode uses the appropriate embedding model for both chunks and queries:
    - TEXT_ONLY: MPNet for docs (RST/Markdown)
    - CODE_ANCHORED: CodeBERT for code (Python)
    - HETEROGENEOUS: Both
    """

    TEXT_ONLY = "text_only"
    """NL query → MPNet embeddings → search documentation chunks."""

    CODE_ANCHORED = "code_anchored"
    """Code-anchored query → CodeBERT embeddings → search Python chunks."""

    HETEROGENEOUS = "heterogeneous"
    """Query both modalities → search all chunks → combine by score."""

    @classmethod
    def dictkey(cls) -> str:
        return "query_mode"

    @classmethod
    def from_flag(cls, flag: str) -> "QueryMode":
        """Get QueryMode from CLI flag."""
        flag_map = {
            "t": cls.TEXT_ONLY,
            "c": cls.CODE_ANCHORED,
            "h": cls.HETEROGENEOUS,
            "text_only": cls.TEXT_ONLY,
            "code_anchored": cls.CODE_ANCHORED,
            "heterogeneous": cls.HETEROGENEOUS,
        }
        if flag not in flag_map:
            raise ValueError(f"Unknown query mode flag: {flag}")
        return flag_map[flag]


class ReferenceCodeStrategy(WithKey, Enum):
    """Strategy for selecting reference code in CODE_ANCHORED mode."""

    MOST_SIMILAR_NAME = "most_similar_name"
    """Select the AD with most semantically similar name to target."""

    RANDOM = "random"
    """Select a random existing AD."""

    PROTOTYPE = "prototype"
    """Use a generic ActionDesignator template."""

    @classmethod
    def dictkey(cls) -> str:
        return "reference_strategy"
