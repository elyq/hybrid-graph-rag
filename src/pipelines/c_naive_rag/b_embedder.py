"""
Embedder for Naive RAG Pipeline

Creates embeddings for document chunks using unified EmbeddingService.
Supports dual-modal embeddings: CodeBERT for code, MPNet for text.

Key Design:
- Code chunks (Python) → CodeBERT embeddings
- Text chunks (RST/Markdown) → MPNet embeddings
- Query modes target specific embeddings or combine both
"""

import logging
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, TYPE_CHECKING
import numpy as np
import time

from src._global.base_classes.abstract.pipeline_component import PipelineResult
from src._global.base_classes.metadata import ComponentMetadata
from src.pipelines.c_naive_rag.a_preprocessor import (
    NaiveRAGPreprocessResult,
    DocumentChunk,
    SourceType,
)
from src._global.constants.models import EmbeddingModel
from src._global.embedding.service import EmbeddingService

if TYPE_CHECKING:
    from src.pipelines.c_naive_rag.cache_manager import NaiveRAGCacheManager


logger = logging.getLogger(__name__)


@dataclass
class NaiveRAGEmbedResult(PipelineResult):
    """
    Result of embedding document chunks.

    Stores SEPARATE embeddings for code and text:
    - code_embeddings + code_chunks: Python source files (CodeBERT)
    - text_embeddings + text_chunks: RST/Markdown docs (MPNet)

    Query modes use these independently or combined.
    """

    # Code modality (Python → CodeBERT)
    code_embeddings: Optional[np.ndarray] = None
    code_chunks: List[DocumentChunk] = field(default_factory=list)
    code_embedding_model: str = ""

    # Text modality (RST/Markdown → MPNet)
    text_embeddings: Optional[np.ndarray] = None
    text_chunks: List[DocumentChunk] = field(default_factory=list)
    text_embedding_model: str = ""

    # Metadata
    embedding_time_seconds: float = 0.0

    # Legacy: combined view (for backward compatibility)
    @property
    def embeddings(self) -> Optional[np.ndarray]:
        """Combined embeddings (code first, then text). For backward compatibility."""
        if self.code_embeddings is None and self.text_embeddings is None:
            return None
        parts = []
        if self.code_embeddings is not None and len(self.code_embeddings) > 0:
            parts.append(self.code_embeddings)
        if self.text_embeddings is not None and len(self.text_embeddings) > 0:
            parts.append(self.text_embeddings)
        return np.vstack(parts) if parts else None

    @property
    def chunks(self) -> List[DocumentChunk]:
        """Combined chunks (code first, then text). For backward compatibility."""
        return self.code_chunks + self.text_chunks

    @property
    def total_chunks(self) -> int:
        return len(self.code_chunks) + len(self.text_chunks)

    @property
    def body(self) -> Dict[str, Any]:
        return {
            "code_embedding_model": self.code_embedding_model,
            "text_embedding_model": self.text_embedding_model,
            "code_chunks": len(self.code_chunks),
            "text_chunks": len(self.text_chunks),
            "total_chunks": self.total_chunks,
            "embedding_time_seconds": round(self.embedding_time_seconds, 2),
        }


class NaiveRAGEmbedder:
    """
    Dual-modal embedder for naive RAG.

    Embeds code and text chunks with their appropriate models:
    - Code (Python) → CodeBERT (understands code structure)
    - Text (RST/Markdown) → MPNet (understands natural language)
    """

    def __init__(
        self,
        code_embedding_model: EmbeddingModel = EmbeddingModel.CODEBERT_PY,
        text_embedding_model: EmbeddingModel = EmbeddingModel.SENTENCE_MPNET,
        cache_manager: Optional["NaiveRAGCacheManager"] = None,
    ):
        """
        Initialize dual-modal embedder.

        Args:
            code_embedding_model: Model for Python code (default: CodeBERT)
            text_embedding_model: Model for docs (default: MPNet)
            cache_manager: Optional cache manager for persistent caching
        """
        self.code_embedding_model = code_embedding_model
        self.text_embedding_model = text_embedding_model
        self.cache_manager = cache_manager

        # Initialize both embedding services
        self.code_embedder = EmbeddingService.from_model(
            model=code_embedding_model,
            batch_size=100,
        )
        self.text_embedder = EmbeddingService.from_model(
            model=text_embedding_model,
            batch_size=100,
        )

        self.config = {
            "code_embedding_model": code_embedding_model.value,
            "text_embedding_model": text_embedding_model.value,
            "code_embedding_dims": code_embedding_model.get_dimensions(),
            "text_embedding_dims": text_embedding_model.get_dimensions(),
        }

    def run(self, input: NaiveRAGPreprocessResult) -> NaiveRAGEmbedResult:
        """
        Create embeddings for all document chunks.

        Separates chunks by type and embeds with appropriate model.
        """
        chunks = input.chunks

        # Try loading from cache first
        if self.cache_manager and self.cache_manager.has_embedding_cache():
            cached_result = self.cache_manager.load_embedding_cache(chunks)
            if cached_result:
                logger.info(f"Loaded embeddings from cache")
                print(
                    f"  [CACHE HIT] Loaded {cached_result.total_chunks} embeddings from cache"
                )
                return cached_result

        # Compute embeddings
        result = self._compute_embeddings(chunks)

        # Save to cache
        if self.cache_manager:
            self.cache_manager.save_embedding_cache(result)
            print(f"  [CACHE SAVE] Saved {result.total_chunks} embeddings to cache")

        return result

    def _compute_embeddings(self, chunks: List[DocumentChunk]) -> NaiveRAGEmbedResult:
        """
        Compute embeddings with modality-appropriate models.

        - Python chunks → CodeBERT
        - RST/Markdown chunks → MPNet
        """
        start_time = time.time()

        # Separate chunks by modality
        code_chunks = [c for c in chunks if c.source_type == SourceType.PYTHON]
        text_chunks = [
            c for c in chunks if c.source_type in (SourceType.RST, SourceType.MARKDOWN)
        ]

        print(
            f"[EMBEDDER] Embedding {len(code_chunks)} code chunks with {self.code_embedding_model.value}"
        )
        print(
            f"[EMBEDDER] Embedding {len(text_chunks)} text chunks with {self.text_embedding_model.value}"
        )

        # Embed code chunks with CodeBERT
        code_embeddings = None
        if code_chunks:
            code_texts = [c.content for c in code_chunks]
            code_embeddings = self.code_embedder.embed(code_texts)
            print(f"  Code: {len(code_chunks)} chunks → {code_embeddings.shape}")

        # Embed text chunks with MPNet
        text_embeddings = None
        if text_chunks:
            text_texts = [c.content for c in text_chunks]
            text_embeddings = self.text_embedder.embed(text_texts)
            print(f"  Text: {len(text_chunks)} chunks → {text_embeddings.shape}")

        elapsed = time.time() - start_time

        result = NaiveRAGEmbedResult(
            code_embeddings=code_embeddings,
            code_chunks=code_chunks,
            code_embedding_model=self.code_embedding_model.value,
            text_embeddings=text_embeddings,
            text_chunks=text_chunks,
            text_embedding_model=self.text_embedding_model.value,
            embedding_time_seconds=elapsed,
        )

        print(f"Created {result.total_chunks} embeddings in {elapsed:.2f}s")

        return result

    def get_metadata(self) -> ComponentMetadata:
        """Return metadata about embedding."""
        return ComponentMetadata(
            component_name="NaiveRAGEmbedder",
            component_type="embedder",
            config=self.config,
        )
