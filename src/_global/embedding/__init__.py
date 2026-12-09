"""Embedding service exports."""

from src._global.embedding.service import (
    EmbeddingService,
    EmbeddingConfig,
    get_cached_model,
    clear_model_cache,
)

__all__ = [
    "EmbeddingService",
    "EmbeddingConfig",
    "get_cached_model",
    "clear_model_cache",
]
