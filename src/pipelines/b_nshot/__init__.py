"""
Pipeline 2: N-Shot ActionDesignator Generation

Generates ActionDesignators using all other ADs as context (n-shot prompting).
"""

from ._pipeline import NShotPipeline
from .a_preprocessor import NShotPreprocessor, NShotPreprocessResult
from .b_querier import NShotQuerier, NShotQueryResult
from .c_evaluator import NShotEvaluator, NShotEvalResult

__all__ = [
    "NShotPipeline",
    "NShotPreprocessor",
    "NShotPreprocessResult",
    "NShotQuerier",
    "NShotQueryResult",
    "NShotEvaluator",
    "NShotEvalResult",
]
