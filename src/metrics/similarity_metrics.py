"""
Similarity Metrics for RAG Experiments

Modularized similarity calculation functions for embeddings, text, and code.
Used across different components for consistent metric calculation.
"""

__author__ = ["Janne Elias Gorsolke"]

from typing import Dict, List
import numpy as np

# ==============================================================================


def cosine_similarity(
    vec1: np.ndarray, vec2: np.ndarray, handle_zero: str = "return_nan"
) -> float:
    """
    Calculate cosine similarity between two vectors with various edge case handling.
    """

    if vec1 is None or vec2 is None:
        if handle_zero == "return_zero":
            return 0.0
        elif handle_zero == "return_nan":
            return np.nan
        else:
            raise ValueError("One or both vectors are None")

    # Convert to numpy arrays if needed
    vec1 = np.asarray(vec1)
    vec2 = np.asarray(vec2)

    # Ensure same dimensionality
    if vec1.shape != vec2.shape:
        if handle_zero == "return_zero":
            return 0.0
        elif handle_zero == "return_nan":
            return np.nan
        else:
            raise ValueError(f"Vector shapes don't match: {vec1.shape} vs {vec2.shape}")

    # Calculate norms
    norm1 = np.linalg.norm(vec1)
    norm2 = np.linalg.norm(vec2)

    # Handle zero vectors
    if norm1 == 0 or norm2 == 0:
        if handle_zero == "return_zero":
            return 0.0
        elif handle_zero == "return_nan":
            return np.nan
        else:
            raise ValueError("One or both vectors have zero norm")

    # Calculate cosine similarity
    dot_product = np.dot(vec1, vec2)
    similarity = float(dot_product / (norm1 * norm2))

    # Clamp to valid range due to potential floating point errors
    similarity = max(-1.0, min(1.0, similarity))

    return similarity


def euclidean_distance(vec1: np.ndarray, vec2: np.ndarray) -> float:
    """
    Calculate Euclidean distance between two vectors.

    Args:
        vec1: First vector
        vec2: Second vector

    Returns:
        Euclidean distance (0 to inf, where 0 means identical)
    """
    if vec1 is None or vec2 is None:
        return float("inf")

    vec1 = np.asarray(vec1)
    vec2 = np.asarray(vec2)

    if vec1.shape != vec2.shape:
        return float("inf")

    return float(np.linalg.norm(vec1 - vec2))


def manhattan_distance(vec1: np.ndarray, vec2: np.ndarray) -> float:
    """
    Calculate Manhattan (L1) distance between two vectors.

    Args:
        vec1: First vector
        vec2: Second vector

    Returns:
        Manhattan distance (0 to inf, where 0 means identical)
    """
    if vec1 is None or vec2 is None:
        return float("inf")

    vec1 = np.asarray(vec1)
    vec2 = np.asarray(vec2)

    if vec1.shape != vec2.shape:
        return float("inf")

    return float(np.sum(np.abs(vec1 - vec2)))


def text_similarity_jaccard(text1: str, text2: str, lowercase: bool = True) -> float:
    """
    Calculate Jaccard similarity between two text strings based on token sets.

    Args:
        text1: First text string
        text2: Second text string
        lowercase: Convert to lowercase before tokenization

    Returns:
        Jaccard similarity (0 to 1, where 1 means identical token sets)
    """
    if not text1 or not text2:
        return 0.0

    if lowercase:
        text1 = text1.lower()
        text2 = text2.lower()

    tokens1 = set(text1.split())
    tokens2 = set(text2.split())

    if not tokens1 and not tokens2:
        return 1.0

    intersection = len(tokens1.intersection(tokens2))
    union = len(tokens1.union(tokens2))

    return intersection / union if union > 0 else 0.0


def keyword_overlap(keywords1: List[str], keywords2: List[str]) -> Dict[str, float]:
    """
    Calculate various keyword overlap metrics between two lists.

    Args:
        keywords1: First list of keywords
        keywords2: Second list of keywords

    Returns:
        Dictionary with overlap metrics:
        - jaccard: Jaccard similarity
        - dice: Dice coefficient
        - overlap: Simple overlap coefficient
        - precision: Precision (how many of keywords1 are in keywords2)
        - recall: Recall (how many of keywords2 are in keywords1)
    """
    set1 = set(k.lower() for k in keywords1)
    set2 = set(k.lower() for k in keywords2)

    intersection = len(set1.intersection(set2))
    union = len(set1.union(set2))

    # Jaccard similarity
    jaccard = intersection / union if union > 0 else 0.0

    # Dice coefficient (F1-like metric)
    dice = (
        2 * intersection / (len(set1) + len(set2))
        if (len(set1) + len(set2)) > 0
        else 0.0
    )

    # Overlap coefficient (min-normalized intersection)
    overlap = (
        intersection / min(len(set1), len(set2))
        if min(len(set1), len(set2)) > 0
        else 0.0
    )

    # Precision and recall
    precision = intersection / len(set1) if len(set1) > 0 else 0.0
    recall = intersection / len(set2) if len(set2) > 0 else 0.0

    return {
        "jaccard": jaccard,
        "dice": dice,
        "overlap": overlap,
        "precision": precision,
        "recall": recall,
    }


def embedding_similarity_batch(
    query_embedding: np.ndarray, embeddings: List[np.ndarray], metric: str = "cosine"
) -> List[float]:
    """
    Calculate similarity between a query embedding and a batch of embeddings.

    Args:
        query_embedding: Query vector
        embeddings: List of vectors to compare against
        metric: Similarity metric ("cosine", "euclidean", "manhattan")

    Returns:
        List of similarity scores
    """
    similarities = []

    for emb in embeddings:
        if metric == "cosine":
            sim = cosine_similarity(query_embedding, emb)
        elif metric == "euclidean":
            # Convert distance to similarity (closer = higher score)
            dist = euclidean_distance(query_embedding, emb)
            sim = 1.0 / (1.0 + dist)  # Normalize to 0-1 range
        elif metric == "manhattan":
            # Convert distance to similarity
            dist = manhattan_distance(query_embedding, emb)
            sim = 1.0 / (1.0 + dist)  # Normalize to 0-1 range
        else:
            raise ValueError(f"Unknown metric: {metric}")

        similarities.append(sim)

    return similarities


