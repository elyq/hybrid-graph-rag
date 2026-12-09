"""
Unified Embedding Service for HuggingFace models.

Single source of truth for embedding generation using sentence-transformers.

Replaces:
- Scattered embedding logic across pipelines
- Duplicate embedding client implementations
"""

import numpy as np
from typing import List, Union, Dict, Any
from dataclasses import dataclass
import threading
import logging

from src._global.constants.models import EmbeddingModel

logger = logging.getLogger(__name__)


# Global model cache - singleton pattern to avoid loading duplicate models
_model_cache: Dict[str, Any] = {}
_cache_lock = threading.Lock()


def get_cached_model(model_name: str) -> Any:
    """
    Get a cached sentence-transformer model, loading it if not already cached.

    Thread-safe singleton pattern to prevent multiple model instances.
    """
    global _model_cache

    if model_name not in _model_cache:
        with _cache_lock:
            # Double-check after acquiring lock
            if model_name not in _model_cache:
                import time
                import torch
                from sentence_transformers import SentenceTransformer

                start = time.time()
                device = "cuda" if torch.cuda.is_available() else "cpu"

                logger.info(f"[PERF] Loading embedding model: {model_name} on {device}")
                _model_cache[model_name] = SentenceTransformer(
                    model_name, device=device
                )

                elapsed = time.time() - start
                logger.info(
                    f"[PERF] Model loaded and cached in {elapsed:.2f}s: {model_name}"
                )

    return _model_cache[model_name]


def clear_model_cache() -> None:
    """Clear all cached models to free GPU memory."""
    global _model_cache
    with _cache_lock:
        _model_cache.clear()
        logger.info("Embedding model cache cleared")


@dataclass
class EmbeddingConfig:
    """Configuration for embedding service."""

    model: EmbeddingModel
    batch_size: int = 100


class EmbeddingService:
    """
    Unified embedding service using HuggingFace sentence-transformers.

    Usage:
        # Sentence-transformers embeddings
        config = EmbeddingConfig(
            model=EmbeddingModel.SENTENCE_MPNET,
            batch_size=100
        )
        service = EmbeddingService(config)
        embeddings = service.embed(["text1", "text2"])
    """

    def __init__(self, config: EmbeddingConfig):
        self.config = config
        self._client = self._initialize_client()

    def _initialize_client(self):
        """Initialize sentence-transformers client using cached model."""
        return get_cached_model(self.config.model.value)

    def embed(self, texts: Union[str, List[str]]) -> np.ndarray:
        """
        Generate embeddings for text(s).

        Args:
            texts: Single text string or list of texts

        Returns:
            Numpy array of embeddings. Shape:
            - Single text: (embedding_dim,)
            - Multiple texts: (num_texts, embedding_dim)
        """
        # Normalize input to list
        if isinstance(texts, str):
            texts = [texts]
            single_input = True
        else:
            single_input = False

        # Handle empty texts
        texts = self._preprocess_texts(texts)

        # Generate embeddings using sentence-transformers
        embeddings = self._embed_sentence_transformers(texts)

        # Return single embedding if single input
        if single_input:
            return embeddings[0]

        return embeddings

    def _preprocess_texts(self, texts: List[str]) -> List[str]:
        """Preprocess texts, handling empty strings."""
        processed = []
        for i, text in enumerate(texts):
            text = text.strip()
            if not text:
                text = "[empty text]"
                print(f"Warning: Empty text at index {i}, using placeholder")
            processed.append(text)
        return processed

    def _embed_sentence_transformers(self, texts: List[str]) -> np.ndarray:
        """Generate embeddings using sentence-transformers."""
        try:
            embeddings = self._client.encode(
                texts,
                batch_size=self.config.batch_size,
                show_progress_bar=False,
                convert_to_numpy=True,
            )
            return embeddings.astype(np.float32)

        except Exception as e:
            raise RuntimeError(f"Sentence-transformers embedding failed: {str(e)}")

    @property
    def embedding_dim(self) -> int:
        """Get embedding dimension for current model."""
        return self.config.model.get_dimensions()

    @classmethod
    def from_model(
        cls,
        model: EmbeddingModel,
        use_openai: bool = False,  # Deprecated parameter, kept for compatibility
        batch_size: int = 100,
    ) -> "EmbeddingService":
        """
        Create embedding service from model enum.

        Args:
            model: EmbeddingModel enum value
            use_openai: DEPRECATED - ignored, always uses HuggingFace
            batch_size: Batch size for processing

        Returns:
            Configured EmbeddingService instance
        """
        config = EmbeddingConfig(
            model=model,
            batch_size=batch_size,
        )

        return cls(config)
