"""
Enum for all retrieval strategies used during Graph RAG experiments.
Variants correspond to different methods of querying the graph database.
Measurements of these strategies help evaluate their effectiveness in retrieving relevant
wrt. NodeType, NodeModality and IndexType as well as meta-strategies combining multiple approaches.

Consolidates previous RetrievalStrategy from c_retrieval_strategies.py.
Supports both base strategies and composite meta-strategies.
"""

from enum import Enum

from .neo4j_config import IndexType
from .nodes_rel_types import NodeType
from src._global.mixins.casting import WithKey


class QueryStrategy(WithKey, Enum):
    """
    Enum for all retrieval strategies used during Graph RAG experiments.
    Variants correspond to different methods of querying the graph database.
    Measurements of these strategies help evaluate their effectiveness in retrieving relevant
    wrt. NodeType, NodeModality and IndexType as well as meta-strategies combining multiple approaches.

    Consolidates previous RetrievalStrategy from c_retrieval_strategies.py.
    Supports both base strategies and composite meta-strategies.
    """

    # ==========================================================================
    # Base Strategies - Embedding based

    CODE_SIMILARITY = "code_similarity"  # Code embeddings (CodeBERT/CodeXEmbed)

    TEXT_SIMILARITY = "text_similarity"  #  Text embeddings (SentenceTransformer)

    SPARSE = "sparse"  # Lucene fulltext TF-IDF search (replaces BM25)

    # Description property embeddings - *all* nodes have descriptions
    DESCRIPTION_SIMILARITY = "description_similarity"

    # NOTE: DEPRECATED - Relationship embeddings disabled (not used in experiments)
    # Relationship description embedding search
    # - only concept-related relationships have meaningful descriptions as they
    #   are LLM-generated after entities have been extracted.
    RELATIONSHIP_SIMILARITY = "relationship_similarity"  # DEPRECATED - not used

    # Two-step strategy ------------------------------------------------------
    # - not quite a 'base' strategy, but used for the same NL-input since directly
    #   querying code embeddings is not possible via NL query.
    CODE_VIA_DESCRIPTION = (
        "code_via_description"  # NL -> descriptions -> code -> CodeBERT
    )

    # ==========================================================================
    # Graph-specific

    GRAPH_TRAVERSAL = "graph_traversal"  # k-hop neighbor traversal
    CONCEPT_BASED = "concept_based"  # Via CONCEPT nodes

    # ==========================================================================
    # Heterogeneous Strategies <- Multiple Dense Embeddings (Code + Text)

    HETEROGENEOUS = "heterogeneous"  # Balanced combination of code + text embeddings
    HETEROGENEOUS_CODE_HEAVY = "heterogeneous_code_heavy"  # Code-weighted (0.75/0.25)
    HETEROGENEOUS_TEXT_HEAVY = "heterogeneous_text_heavy"  # Text-weighted (0.25/0.75)

    # ==========================================================================
    # True Hybrid Strategies <- Dense + Sparse Embeddings

    HYBRID_HETEROGENEOUS = "hybrid_heterogeneous"  # Code + Text + Fulltext
    HYBRID_CODE = "hybrid_code"  # CodeBERT + Fulltext
    HYBRID_TEXT = "hybrid_text"  # SentenceTransformer + Fulltext

    # ==========================================================================
    # Meta-Strategies <- Parallel execution of all 'base strategies'

    FLEXIBLE = "flexible"  # max(scores_base_strategies)

    # ==========================================================================
    # Property / Filtering Based

    KEYWORDS_FILTER = "keywords_filter"  # Direct property filtering via Cypher

    # ==========================================================================
    # Methods

    @classmethod
    def from_index_type(cls, type: IndexType) -> "QueryStrategy":
        """Map an IndexType to its corresponding QueryStrategy."""
        match type:
            case IndexType.CODE:
                return QueryStrategy.CODE_SIMILARITY

            case IndexType.TEXT:
                return QueryStrategy.TEXT_SIMILARITY

            case IndexType.DESCRIPTION:
                return QueryStrategy.DESCRIPTION_SIMILARITY

            case IndexType.RELATIONSHIP:
                return QueryStrategy.RELATIONSHIP_SIMILARITY

            case IndexType.FULLTEXT:
                return QueryStrategy.SPARSE

            case IndexType.NONE:
                return QueryStrategy.KEYWORDS_FILTER

            case _:
                raise ValueError(
                    f"Unknown IndexType: {type} - can not map to QueryStrategy."
                )

    @classmethod
    def from_node_type(cls, type: NodeType) -> "QueryStrategy":
        """Map a NodeType to its corresponding QueryStrategy.
        (!) Does not take into account hybrid, composite or graoh traversal strategies,
        these need to be selected explicitly.
        """

        match type:
            case (
                NodeType.CLASS | NodeType.FUNCTION | NodeType.METHOD | NodeType.EXAMPLE
            ):
                return QueryStrategy.CODE_SIMILARITY

            case NodeType.DOCUMENTATION:
                return QueryStrategy.TEXT_SIMILARITY

            case NodeType.EXAMPLE | NodeType.MODULE:
                return QueryStrategy.DESCRIPTION_SIMILARITY

            case NodeType.CONCEPT:
                return QueryStrategy.CONCEPT_BASED

            case _:
                raise ValueError(
                    f"Unknown NodeType: {type} - can not map to QueryStrategy."
                )

    @classmethod
    def dictkey(cls) -> str:
        return "strategy"

    @classmethod
    def base_strategies(cls) -> list["QueryStrategy"]:
        return [
            cls.TEXT_SIMILARITY,
            cls.KEYWORDS_FILTER,
            cls.CONCEPT_BASED,
            # NOTE: RELATIONSHIP_SIMILARITY disabled - not used in experiments
            # cls.RELATIONSHIP_SIMILARITY,
            cls.CODE_VIA_DESCRIPTION,
        ]

    def is_heterogeneous(self) -> bool:
        """Check if strategy uses multiple dense embeddings (code + text)."""
        return self in {
            QueryStrategy.HETEROGENEOUS,
            QueryStrategy.HETEROGENEOUS_CODE_HEAVY,
            QueryStrategy.HETEROGENEOUS_TEXT_HEAVY,
        }

    def is_hybrid(self) -> bool:
        """Check if strategy combines dense + sparse embeddings."""
        return self in {
            QueryStrategy.HYBRID_HETEROGENEOUS,
            QueryStrategy.HYBRID_CODE,
            QueryStrategy.HYBRID_TEXT,
        }

    def is_meta(self) -> bool:
        return self == QueryStrategy.FLEXIBLE

    def is_blueprint(self) -> bool:
        """Check if strategy is multi-phase blueprint retrieval."""
        return self == QueryStrategy.SUBGRAPH_BLUEPRINT

    def requires_code_input(self) -> bool:
        """Check if strategy requires actual code as input (not NL queries)."""
        return self == QueryStrategy.CODE_SIMILARITY

    @classmethod
    def nl_compatible_strategies(cls) -> list["QueryStrategy"]:
        """Return strategies that work with natural language queries."""
        return [s for s in cls if not s.requires_code_input()]
