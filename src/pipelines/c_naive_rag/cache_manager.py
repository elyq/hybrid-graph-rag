"""
Cache Manager for Naive RAG Pipeline

Handles persistent caching of preprocessed chunks and dual-modal embeddings.
"""

import hashlib
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from src._global.constants.paths import Paths
from src.pipelines.c_naive_rag.a_preprocessor import (
    DocumentChunk,
    ActionDesignator,
    NaiveRAGPreprocessResult,
    SourceType,
)
from src.pipelines.c_naive_rag.b_embedder import NaiveRAGEmbedResult


logger = logging.getLogger(__name__)

# Cache directory
NAIVE_RAG_CACHE_DIR = Paths.OUTPUT.into() / "naive_rag" / "_cache"

# Cache file names
CHUNKS_CACHE_FILE = "chunks.json"
CODE_EMBEDDINGS_FILE = "code_embeddings.npy"
TEXT_EMBEDDINGS_FILE = "text_embeddings.npy"
CACHE_META_FILE = "cache_meta.json"
ACTION_DESIGNATORS_FILE = "action_designators.json"


class NaiveRAGCacheManager:
    """
    Manages caching of preprocessed chunks and dual-modal embeddings.

    Cache stores:
    - chunks.json: All document chunks
    - code_embeddings.npy: CodeBERT embeddings for Python chunks
    - text_embeddings.npy: MPNet embeddings for RST/Markdown chunks
    """

    def __init__(
        self,
        source_types: List[SourceType],
        embedding_model: str = "dual_modal",
        embedding_dims: int = 768,
    ):
        self.source_types = sorted([st.value for st in source_types])
        self.embedding_model = embedding_model
        self.embedding_dims = embedding_dims

        self._cache_key = self._compute_cache_key()
        self._cache_dir = NAIVE_RAG_CACHE_DIR / self._cache_key

    def _compute_cache_key(self) -> str:
        """Compute deterministic cache key from configuration."""
        config_str = json.dumps(
            {
                "source_types": self.source_types,
                "embedding_model": self.embedding_model,
            },
            sort_keys=True,
        )

        hash_val = hashlib.md5(config_str.encode()).hexdigest()[:12]
        src_abbrev = "_".join([s[0] for s in self.source_types])

        return f"{src_abbrev}_{self.embedding_model}_{hash_val}"

    @property
    def cache_key(self) -> str:
        return self._cache_key

    @property
    def cache_dir(self) -> Path:
        return self._cache_dir

    def has_preprocess_cache(self) -> bool:
        """Check if preprocessing cache exists."""
        return (self._cache_dir / CHUNKS_CACHE_FILE).exists()

    def has_embedding_cache(self) -> bool:
        """Check if embedding cache exists."""
        meta_exists = (self._cache_dir / CACHE_META_FILE).exists()
        code_exists = (self._cache_dir / CODE_EMBEDDINGS_FILE).exists()
        text_exists = (self._cache_dir / TEXT_EMBEDDINGS_FILE).exists()
        # At least one embedding file must exist
        return meta_exists and (code_exists or text_exists)

    def load_preprocess_cache(self) -> Optional[NaiveRAGPreprocessResult]:
        """Load cached preprocessing result."""
        if not self.has_preprocess_cache():
            return None

        try:
            chunks_path = self._cache_dir / CHUNKS_CACHE_FILE
            ad_path = self._cache_dir / ACTION_DESIGNATORS_FILE

            with open(chunks_path, "r", encoding="utf-8") as f:
                chunks_data = json.load(f)

            chunks = [
                DocumentChunk(
                    content=c["content"],
                    source_type=SourceType(c["source_type"]),
                    file_path=c["file_path"],
                    chunk_id=c["chunk_id"],
                    metadata=c.get("metadata", {}),
                )
                for c in chunks_data
            ]

            action_designators = []
            if ad_path.exists():
                with open(ad_path, "r", encoding="utf-8") as f:
                    ad_data = json.load(f)
                action_designators = [
                    ActionDesignator(
                        name=ad["name"],
                        code=ad["code"],
                        user_prompt=ad["user_prompt"],
                        class_name=ad.get("class_name"),
                        file_path=ad.get("file_path"),
                    )
                    for ad in ad_data
                ]

            chunks_by_source: Dict[str, int] = {}
            for chunk in chunks:
                src = chunk.source_type.value
                chunks_by_source[src] = chunks_by_source.get(src, 0) + 1

            logger.info(f"Loaded {len(chunks)} chunks from cache: {self._cache_key}")

            return NaiveRAGPreprocessResult(
                chunks=chunks,
                action_designators=action_designators,
                total_chunks=len(chunks),
                chunks_by_source=chunks_by_source,
            )

        except Exception as e:
            logger.warning(f"Failed to load preprocess cache: {e}")
            return None

    def save_preprocess_cache(self, result: NaiveRAGPreprocessResult) -> None:
        """Save preprocessing result to cache."""
        self._cache_dir.mkdir(parents=True, exist_ok=True)

        chunks_path = self._cache_dir / CHUNKS_CACHE_FILE
        ad_path = self._cache_dir / ACTION_DESIGNATORS_FILE

        chunks_data = [chunk.to_dict() for chunk in result.chunks]
        with open(chunks_path, "w", encoding="utf-8") as f:
            json.dump(chunks_data, f, indent=2)

        ad_data = [
            {
                "name": ad.name,
                "code": ad.code,
                "user_prompt": ad.user_prompt,
                "class_name": ad.class_name,
                "file_path": ad.file_path,
            }
            for ad in result.action_designators
        ]
        with open(ad_path, "w", encoding="utf-8") as f:
            json.dump(ad_data, f, indent=2)

        logger.info(f"Saved {len(result.chunks)} chunks to cache: {self._cache_key}")

    def load_embedding_cache(
        self, chunks: List[DocumentChunk]
    ) -> Optional[NaiveRAGEmbedResult]:
        """Load cached dual-modal embeddings."""
        if not self.has_embedding_cache():
            return None

        try:
            code_emb_path = self._cache_dir / CODE_EMBEDDINGS_FILE
            text_emb_path = self._cache_dir / TEXT_EMBEDDINGS_FILE
            meta_path = self._cache_dir / CACHE_META_FILE

            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)

            # Separate chunks by type
            code_chunks = [c for c in chunks if c.source_type == SourceType.PYTHON]
            text_chunks = [
                c
                for c in chunks
                if c.source_type in (SourceType.RST, SourceType.MARKDOWN)
            ]

            # Load code embeddings
            code_embeddings = None
            if code_emb_path.exists() and code_chunks:
                code_embeddings = np.load(code_emb_path)
                if code_embeddings.shape[0] != len(code_chunks):
                    logger.warning(f"Code embedding count mismatch")
                    return None

            # Load text embeddings
            text_embeddings = None
            if text_emb_path.exists() and text_chunks:
                text_embeddings = np.load(text_emb_path)
                if text_embeddings.shape[0] != len(text_chunks):
                    logger.warning(f"Text embedding count mismatch")
                    return None

            logger.info(f"Loaded dual-modal embeddings from cache")

            return NaiveRAGEmbedResult(
                code_embeddings=code_embeddings,
                code_chunks=code_chunks,
                code_embedding_model=meta.get("code_embedding_model", ""),
                text_embeddings=text_embeddings,
                text_chunks=text_chunks,
                text_embedding_model=meta.get("text_embedding_model", ""),
                embedding_time_seconds=meta.get("embedding_time_seconds", 0.0),
            )

        except Exception as e:
            logger.warning(f"Failed to load embedding cache: {e}")
            return None

    def save_embedding_cache(self, result: NaiveRAGEmbedResult) -> None:
        """Save dual-modal embeddings to cache."""
        self._cache_dir.mkdir(parents=True, exist_ok=True)

        code_emb_path = self._cache_dir / CODE_EMBEDDINGS_FILE
        text_emb_path = self._cache_dir / TEXT_EMBEDDINGS_FILE
        meta_path = self._cache_dir / CACHE_META_FILE

        # Save code embeddings
        if result.code_embeddings is not None:
            np.save(code_emb_path, result.code_embeddings)

        # Save text embeddings
        if result.text_embeddings is not None:
            np.save(text_emb_path, result.text_embeddings)

        # Save metadata
        meta = {
            "code_embedding_model": result.code_embedding_model,
            "text_embedding_model": result.text_embedding_model,
            "code_chunks": len(result.code_chunks),
            "text_chunks": len(result.text_chunks),
            "total_chunks": result.total_chunks,
            "embedding_time_seconds": result.embedding_time_seconds,
            "cache_key": self._cache_key,
        }
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2)

        logger.info(f"Saved dual-modal embeddings to cache: {self._cache_key}")

    def clear_cache(self) -> None:
        """Clear the cache for this configuration."""
        import shutil

        if self._cache_dir.exists():
            shutil.rmtree(self._cache_dir)
            logger.info(f"Cleared cache: {self._cache_key}")

    @staticmethod
    def list_all_caches() -> List[Dict[str, Any]]:
        """List all available caches with their metadata."""
        caches = []

        if not NAIVE_RAG_CACHE_DIR.exists():
            return caches

        for cache_dir in NAIVE_RAG_CACHE_DIR.iterdir():
            if not cache_dir.is_dir():
                continue

            meta_path = cache_dir / CACHE_META_FILE
            chunks_path = cache_dir / CHUNKS_CACHE_FILE

            cache_info = {
                "cache_key": cache_dir.name,
                "has_chunks": chunks_path.exists(),
                "has_embeddings": meta_path.exists(),
            }

            if meta_path.exists():
                try:
                    with open(meta_path, "r", encoding="utf-8") as f:
                        cache_info["meta"] = json.load(f)
                except Exception:
                    pass

            caches.append(cache_info)

        return caches

    @staticmethod
    def clear_all_caches() -> int:
        """Clear all naive RAG caches. Returns count of cleared caches."""
        import shutil

        count = 0
        if NAIVE_RAG_CACHE_DIR.exists():
            for cache_dir in NAIVE_RAG_CACHE_DIR.iterdir():
                if cache_dir.is_dir():
                    shutil.rmtree(cache_dir)
                    count += 1

        logger.info(f"Cleared {count} naive RAG caches")
        return count
