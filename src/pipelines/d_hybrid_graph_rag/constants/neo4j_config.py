"""
Neo4j Configuration Constants
"""

from enum import Enum

from src.pipelines.d_hybrid_graph_rag.constants.index_type import IndexType
from src._global.constants.models import EmbeddingModel


class Neo4jEnvVars(Enum):
    """Environment variable names for Neo4j configuration."""

    URI = "NEO4J_URI"
    USERNAME = "NEO4J_USERNAME"
    PASSWORD = "NEO4J_PASSWORD"
    DATABASE = "NEO4J_DATABASE"

    def __str__(self) -> str:
        """Return the value as a string."""
        return self.value


class Neo4jDefaults(Enum):
    """Default values for Neo4j configuration."""

    URI = "bolt://localhost:7687"
    USERNAME = "neo4j"
    PASSWORD = "security"
    DATABASE = "neo4j"

    # Network ports
    BOLT_PORT = 7687
    HTTP_PORT = 7474
    HTTPS_PORT = 7473

    # Batch sizes for ingestion
    BATCH_SIZE_NODES = 500
    BATCH_SIZE_RELATIONSHIPS = 500

    def __str__(self) -> str:
        return str(self.value)


class VectorIndexConfig(Enum):
    """Configuration for vector indexes in Neo4j."""

    USE_CODEXEMBED = False
    USE_CODEXEMBED_TEXT = False

    # Embedding dimensions (must match model outputs)
    CODEBERT_DIM = EmbeddingModel.CODEBERT_PY.get_dimensions()
    SENTENCE_ALL_MINI_DIM = EmbeddingModel.SENTENCE_MINI.get_dimensions()
    SENTENCE_MPNET_DIM = EmbeddingModel.SENTENCE_MPNET.get_dimensions()

    # Index names
    CODE_VECTOR_INDEX = IndexType.CODE.index_name()
    DESCRIPTION_VECTOR_INDEX = IndexType.DESCRIPTION.index_name()
    RELATIONSHIP_VECTOR_INDEX = IndexType.RELATIONSHIP.index_name()

    # Similarity functions
    SIMILARITY_COSINE = "cosine"
    SIMILARITY_EUCLIDEAN = "euclidean"

    def __str__(self) -> str:
        return str(self.value)

    @property
    def code_embedding_dim(self) -> int:
        return self.CODEBERT_DIM.value

    @property
    def text_embedding_dim(self) -> int:
        return self.SENTENCE_MPNET_DIM.value
