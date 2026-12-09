"""
Baseline Pipeline 3: Naive RAG ActionDesignator Generation

Uses simple embedding-based retrieval to find similar documents/code chunks,
then generates ActionDesignators with retrieved context.
"""

from src.pipelines.c_naive_rag._pipeline import (
    BaselineNaiveRAGPipeline,
    run_naive_rag_pipeline,
)
from src.pipelines.c_naive_rag.a_preprocessor import (
    NaiveRAGPreprocessor,
    NaiveRAGPreprocessResult,
)
from src.pipelines.c_naive_rag.b_embedder import (
    NaiveRAGEmbedder,
    NaiveRAGEmbedResult,
)
from src.pipelines.c_naive_rag.c_querier import (
    NaiveRAGQuerier,
    NaiveRAGQueryResult,
)
from src.pipelines.c_naive_rag.d_evaluator import (
    NaiveRAGEvaluator,
    NaiveRAGEvalResult,
)

__all__ = [
    "BaselineNaiveRAGPipeline",
    "run_naive_rag_pipeline",
    "NaiveRAGPreprocessor",
    "NaiveRAGPreprocessResult",
    "NaiveRAGEmbedder",
    "NaiveRAGEmbedResult",
    "NaiveRAGQuerier",
    "NaiveRAGQueryResult",
    "NaiveRAGEvaluator",
    "NaiveRAGEvalResult",
]
