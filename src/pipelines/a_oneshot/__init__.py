"""
Pipeline 1: One-Shot ActionDesignator Generation

Generates ActionDesignators using one-shot prompting with pairwise evaluation.
For n action designators, creates n * (n-1) generation tasks.
"""

from ._pipeline import OneShotPipeline
from .a_preprocessor import OneShotPreprocessor, OneShotPreprocessResult
from .b_querier import OneShotQuerier, OneShotQueryResult
from .c_evaluator import OneShotEvaluator, OneShotEvalResult

__all__ = [
    "OneShotPipeline",
    "OneShotPreprocessor",
    "OneShotPreprocessResult",
    "OneShotQuerier",
    "OneShotQueryResult",
    "OneShotEvaluator",
    "OneShotEvalResult",
]
