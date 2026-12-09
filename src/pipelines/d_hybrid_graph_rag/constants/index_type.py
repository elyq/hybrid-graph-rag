from enum import Enum


class IndexType(Enum):

    ALL = "all"  # collect results over all vector indexes
    NONE = "none"  # simple cypher query, no embeddings - poperties only
    CODE = "code"  # content embeddings for code nodes
    TEXT = "text"  # content embeddings for text/documentation nodes
    DESCRIPTION = "description"  # description embeddings for all nodes
    # NOTE: DEPRECATED - Relationship embeddings disabled (not used in experiments)
    RELATIONSHIP = "relationship"  # DEPRECATED - relationship description embeddings
    FULLTEXT = "fulltext"  # Fulltext index for sparse retrieval

    def index_name(self) -> str:
        """Return the vector index name for this index type."""
        return f"{self.value}_embedding_index"

    @staticmethod
    def from_strategy(strat: "QueryStrategy") -> "IndexType":  # type: ignore
        """Map a QueryStrategy to its corresponding IndexType."""
        from src.pipelines.d_hybrid_graph_rag.constants.query_strategy import (
            QueryStrategy,
        )

        match strat:
            case QueryStrategy.CODE_SIMILARITY:
                return IndexType.CODE

            case QueryStrategy.TEXT_SIMILARITY:
                return IndexType.TEXT

            case QueryStrategy.DESCRIPTION_SIMILARITY:
                return IndexType.DESCRIPTION

            case QueryStrategy.CODE_VIA_DESCRIPTION:
                # only for initial retrieval (!)
                return IndexType.DESCRIPTION

            case QueryStrategy.CONCEPT_BASED:

                return IndexType.DESCRIPTION

            case QueryStrategy.RELATIONSHIP_SIMILARITY:
                return IndexType.RELATIONSHIP

            case QueryStrategy.KEYWORDS_FILTER:
                # Should use embeddings to find semantically relevant nodes,
                # then filter by keywords (not pure keyword-only search)
                return IndexType.ALL

            case QueryStrategy.SPARSE:
                # Lucene fulltext index
                return IndexType.FULLTEXT

            case (
                QueryStrategy.HETEROGENEOUS
                | QueryStrategy.HETEROGENEOUS_CODE_HEAVY
                | QueryStrategy.HETEROGENEOUS_TEXT_HEAVY
            ):
                # Heterogeneous: multi-dense embeddings (code + text)
                return IndexType.ALL

            case (
                QueryStrategy.HYBRID_HETEROGENEOUS
                | QueryStrategy.HYBRID_CODE
                | QueryStrategy.HYBRID_TEXT
            ):
                # hybrid: dense + sparse embeddings
                return IndexType.ALL

            case QueryStrategy.FLEXIBLE:
                return IndexType.ALL

            case QueryStrategy.GRAPH_TRAVERSAL:
                # if using only the graph, we don't need any vector index - just traversal
                return IndexType.NONE

            case _:
                raise ValueError(
                    f"Unknown QueryStrategy: {strat} - can not map to IndexType."
                )
