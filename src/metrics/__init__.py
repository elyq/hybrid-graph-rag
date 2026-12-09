"""
# Metrics module

Provides comprehensive metrics for evaluating retrieval quality, generation quality,
and overall RAG system performance.
"""

from .code_similarity import (
    CodeSimilarityMetrics,
    compute_code_similarity,
    print_diff,
)
from .similarity_metrics import (
    cosine_similarity,
    euclidean_distance,
    manhattan_distance,
    text_similarity_jaccard,
    keyword_overlap,
    embedding_similarity_batch,
)

from .retrieval_metrics import (
    retrieval_precision,
    retrieval_recall,
    retrieval_f1,
)


__all__ = [
    # Code similarity
    "CodeSimilarityMetrics",
    "compute_code_similarity",
    "print_diff",
    # Similarity metrics
    "cosine_similarity",
    "euclidean_distance",
    "manhattan_distance",
    "text_similarity_jaccard",
    "text_similarity_tfidf",
    "sequence_similarity_ratio",
    "keyword_overlap",
    "embedding_similarity_batch",
    "analyze_similarity_distribution",
    "validate_similarity_scores",
    # Retrieval metrics
    "retrieval_precision",
    "retrieval_recall",
    "retrieval_f1",
]
