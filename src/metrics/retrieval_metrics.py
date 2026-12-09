def retrieval_precision(retrieved: set, used: set) -> float:
    """
    Compute retrieval precision: fraction of retrieved items actually used.

    Args:
        retrieved: Set of retrieved items (e.g., API names)
        used: Set of items actually used in final output

    Returns:
        Precision (0-1), where 1.0 = all retrieved items were relevant
    """
    if not retrieved:
        return 0.0

    relevant = retrieved.intersection(used)
    return len(relevant) / len(retrieved)


def retrieval_recall(ground_truth: set, retrieved: set) -> float:
    """
    Compute retrieval recall: fraction of ground truth items retrieved.

    Args:
        ground_truth: Set of items in ground truth
        retrieved: Set of items retrieved by system

    Returns:
        Recall (0-1), where 1.0 = all ground truth items were retrieved
    """
    if not ground_truth:
        return 1.0  # No items needed = perfect recall

    relevant = ground_truth.intersection(retrieved)
    return len(relevant) / len(ground_truth)


def retrieval_f1(precision: float, recall: float) -> float:
    """
    Compute F1 score from precision and recall.

    Args:
        precision: Precision score (0-1)
        recall: Recall score (0-1)

    Returns:
        F1 score (0-1), harmonic mean of precision and recall
    """
    if precision + recall == 0:
        return 0.0

    return 2 * (precision * recall) / (precision + recall)
