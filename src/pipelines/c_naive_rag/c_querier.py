"""
Querier for Naive RAG Pipeline

Retrieves relevant chunks using cosine similarity and generates ActionDesignators.

Query Modes:
- CODE_ANCHORED: Query code embeddings with code-anchored query
- TEXT_ONLY: Query text embeddings with NL query
- HETEROGENEOUS: Query both, combine results
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
import numpy as np
from pathlib import Path
import time

from src._global.llm.service import LLMService
from src._global.embedding.service import EmbeddingService
from src._global.base_classes.abstract.pipeline_component import PipelineResult
from src._global.constants.prompt_templates import BASELINE_NAIVE_RAG_PROMPT
from src._global.base_classes.query import Query
from src._global.base_classes.metadata import ComponentMetadata
from src.metrics.similarity_metrics import cosine_similarity
from src.pipelines.c_naive_rag.a_preprocessor import (
    ActionDesignator,
    DocumentChunk,
)
from src.pipelines.c_naive_rag.b_embedder import NaiveRAGEmbedResult
from src.pipelines.c_naive_rag.placeholder_resolver import (
    expand_retrieved_context,
)
from src.pipelines.c_naive_rag.query_mode import (
    QueryMode,
    ReferenceCodeStrategy,
)
from src._global.constants.models import ADGenerationModel, EmbeddingModel


@dataclass
class RetrievalResult:
    """Result of retrieving chunks for a single query."""

    target_name: str
    retrieved_chunks: List[Dict[str, Any]]
    retrieval_time_ms: float
    similarity_scores: List[float]


@dataclass
class GenerationResult:
    """Result of generating code for a single action designator."""

    target_name: str
    generated_code: str
    ground_truth_code: str
    prompt: str
    generation_time_ms: float
    retrieval_result: RetrievalResult
    model_used: str
    strategy: str


@dataclass
class NaiveRAGQueryResult(PipelineResult):
    """Result of querying with naive RAG."""

    generation_results: List[GenerationResult] = field(default_factory=list)
    retrieval_results: List[RetrievalResult] = field(default_factory=list)
    total_generations: int = 0
    total_time_seconds: float = 0.0
    model_used: str = ""
    retrieval_strategy: str = ""

    @property
    def body(self) -> Dict[str, Any]:
        return {
            "total_generations": self.total_generations,
            "total_time_seconds": round(self.total_time_seconds, 2),
            "average_time_per_generation_ms": (
                round(self.total_time_seconds * 1000 / self.total_generations, 2)
                if self.total_generations > 0
                else 0
            ),
            "model_used": self.model_used,
            "retrieval_strategy": self.retrieval_strategy,
        }

    def save(self, path: str) -> None:
        """Save generation and retrieval results."""
        import json

        path_obj = Path(path)
        results_dir = path_obj.parent / "results"
        results_dir.mkdir(parents=True, exist_ok=True)

        # Save summary
        summary_path = results_dir / "generation_summary.json"
        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump(self.body, f, indent=2)

        # Save individual generations
        generations_dir = results_dir / "generations"
        generations_dir.mkdir(exist_ok=True)

        for result in self.generation_results:
            gen_file = generations_dir / f"{result.target_name}.json"
            with open(gen_file, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "target_name": result.target_name,
                        "generated_code": result.generated_code,
                        "ground_truth_code": result.ground_truth_code,
                        "generation_time_ms": result.generation_time_ms,
                        "model_used": result.model_used,
                        "strategy": result.strategy,
                        "retrieval": {
                            "num_chunks": len(result.retrieval_result.retrieved_chunks),
                            "retrieval_time_ms": result.retrieval_result.retrieval_time_ms,
                            "similarity_scores": result.retrieval_result.similarity_scores,
                            "chunks": result.retrieval_result.retrieved_chunks,
                        },
                    },
                    f,
                    indent=2,
                )

        # Save prompts
        prompts_dir = results_dir / "prompts"
        prompts_dir.mkdir(exist_ok=True)

        for result in self.generation_results:
            prompt_file = prompts_dir / f"{result.target_name}.txt"
            with open(prompt_file, "w", encoding="utf-8") as f:
                f.write(result.prompt)

        # Save retrieval analysis
        retrieval_dir = results_dir / "retrieval_analysis"
        retrieval_dir.mkdir(exist_ok=True)

        for result in self.retrieval_results:
            retrieval_file = retrieval_dir / f"{result.target_name}.json"
            with open(retrieval_file, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "target_name": result.target_name,
                        "num_chunks": len(result.retrieved_chunks),
                        "retrieval_time_ms": result.retrieval_time_ms,
                        "similarity_scores": result.similarity_scores,
                        "chunks": result.retrieved_chunks,
                    },
                    f,
                    indent=2,
                )


class NaiveRAGQuerier(Query):
    """
    Dual-modal querier for naive RAG.

    Query modes select which embeddings to search:
    - CODE_ANCHORED: code_embeddings only (CodeBERT → CodeBERT)
    - TEXT_ONLY: text_embeddings only (MPNet → MPNet)
    - HETEROGENEOUS: both, with score fusion
    """

    def __init__(
        self,
        model: ADGenerationModel = ADGenerationModel.LLAMA_3,
        top_k: int = 10,
        similarity_threshold: Optional[float] = None,
        resolve_placeholders: bool = True,
        query_mode: QueryMode = QueryMode.TEXT_ONLY,
        reference_strategy: ReferenceCodeStrategy = ReferenceCodeStrategy.MOST_SIMILAR_NAME,
        heterogeneous_code_weight: float = 0.6,
    ):
        """
        Initialize querier.

        Args:
            model: LLM model for generation
            top_k: Number of top chunks to retrieve
            similarity_threshold: Minimum similarity score (optional)
            resolve_placeholders: Whether to resolve placeholders
            query_mode: Which embeddings to search
            reference_strategy: How to select reference code for CODE_ANCHORED
            heterogeneous_code_weight: Weight for code similarity in HETEROGENEOUS (0-1)
        """
        self.model = model
        self.top_k = top_k if top_k is not None else 10
        self.similarity_threshold = similarity_threshold
        self.resolve_placeholders = resolve_placeholders
        self.query_mode = query_mode
        self.reference_strategy = reference_strategy
        self.heterogeneous_code_weight = heterogeneous_code_weight

        self.llm = LLMService.from_model(model)

        # Initialize embedding services for queries
        # Code queries use CodeBERT, text queries use MPNet
        self.code_query_embedder = EmbeddingService.from_model(
            model=EmbeddingModel.CODEBERT_PY,
            batch_size=100,
        )
        self.text_query_embedder = EmbeddingService.from_model(
            model=EmbeddingModel.SENTENCE_MPNET,
            batch_size=100,
        )

        # Determine strategy name
        if similarity_threshold is not None:
            self.strategy = f"hybrid_k{top_k}_t{similarity_threshold}"
        else:
            self.strategy = f"top_k_{top_k}"

        self.config = {
            "model": model.value,
            "top_k": top_k,
            "similarity_threshold": similarity_threshold,
            "strategy": self.strategy,
            "resolve_placeholders": resolve_placeholders,
            "query_mode": query_mode.value,
            "reference_strategy": reference_strategy.value,
            "heterogeneous_code_weight": heterogeneous_code_weight,
        }

    def run(self, input: NaiveRAGEmbedResult) -> NaiveRAGQueryResult:
        """
        Retrieve chunks and generate ActionDesignators.
        """
        action_designators = getattr(input, "action_designators", [])

        if not action_designators:
            raise ValueError("No action designators found in input")

        generation_results = []
        retrieval_results = []

        total_start = time.time()

        for ad in action_designators:
            print(f"\nGenerating {ad.name}...")

            # Retrieve using query mode
            retrieval_result = self._retrieve_chunks(
                query=ad.user_prompt,
                target_action_name=ad.name,
                available_ads=action_designators,
                embed_result=input,
                exclude_class_name=ad.class_name,
            )
            retrieval_results.append(retrieval_result)

            # Generate code with retrieved context
            gen_result = self._generate_with_context(
                action_designator=ad,
                retrieval_result=retrieval_result,
                all_chunks=input.chunks,
            )
            generation_results.append(gen_result)

            print(f"  Retrieved {len(retrieval_result.retrieved_chunks)} chunks")
            print(f"  Generation time: {gen_result.generation_time_ms:.2f}ms")

        total_time = time.time() - total_start

        result = NaiveRAGQueryResult(
            generation_results=generation_results,
            retrieval_results=retrieval_results,
            total_generations=len(generation_results),
            total_time_seconds=total_time,
            model_used=self.model.value,
            retrieval_strategy=self.strategy,
        )

        print(f"\nCompleted {len(generation_results)} generations in {total_time:.2f}s")

        return result

    def _retrieve_chunks(
        self,
        query: str,
        target_action_name: str,
        available_ads: List,
        embed_result: NaiveRAGEmbedResult,
        exclude_class_name: Optional[str] = None,
    ) -> RetrievalResult:
        """
        Retrieve chunks based on query mode.

        - CODE_ANCHORED: search code_embeddings with code-anchored query
        - TEXT_ONLY: search text_embeddings with NL query
        - HETEROGENEOUS: search both, combine by weighted score
        """
        start_time = time.time()

        match self.query_mode:
            case QueryMode.CODE_ANCHORED:
                results = self._retrieve_code_only(
                    query,
                    target_action_name,
                    available_ads,
                    embed_result.code_embeddings,
                    embed_result.code_chunks,
                    exclude_class_name,
                )
            case QueryMode.TEXT_ONLY:
                results = self._retrieve_text_only(
                    query,
                    embed_result.text_embeddings,
                    embed_result.text_chunks,
                    exclude_class_name,
                )
            case QueryMode.HETEROGENEOUS:
                results = self._retrieve_heterogeneous(
                    query,
                    target_action_name,
                    available_ads,
                    embed_result,
                    exclude_class_name,
                )
            case _:
                raise ValueError(f"Unknown query mode: {self.query_mode}")

        elapsed_ms = (time.time() - start_time) * 1000

        return RetrievalResult(
            target_name=query[:50],
            retrieved_chunks=results["chunks"],
            retrieval_time_ms=elapsed_ms,
            similarity_scores=results["scores"],
        )

    def _retrieve_code_only(
        self,
        query: str,
        target_action_name: str,
        available_ads: List,
        code_embeddings: np.ndarray,
        code_chunks: List[DocumentChunk],
        exclude_class_name: Optional[str],
    ) -> Dict[str, Any]:
        """Search code embeddings with code-anchored query."""
        if code_embeddings is None or len(code_chunks) == 0:
            print("  [WARN] No code chunks available for CODE_ANCHORED mode")
            return {"chunks": [], "scores": []}

        # Build code-anchored query: reference_code + "# Task: {query}"
        reference_code = self._get_reference_code(target_action_name, available_ads)
        anchored_query = f"{reference_code}\n\n# Task: {query}"

        # Embed with CodeBERT (same as chunks)
        query_embedding = self.code_query_embedder.embed(anchored_query)

        print(f"  [CODE_ANCHORED] Searching {len(code_chunks)} code chunks")

        return self._search_embeddings(
            query_embedding, code_embeddings, code_chunks, exclude_class_name
        )

    def _retrieve_text_only(
        self,
        query: str,
        text_embeddings: np.ndarray,
        text_chunks: List[DocumentChunk],
        exclude_class_name: Optional[str],
    ) -> Dict[str, Any]:
        """Search text embeddings with NL query."""
        if text_embeddings is None or len(text_chunks) == 0:
            print("  [WARN] No text chunks available for TEXT_ONLY mode")
            return {"chunks": [], "scores": []}

        # Embed NL query with MPNet (same as chunks)
        query_embedding = self.text_query_embedder.embed(query)

        print(f"  [TEXT_ONLY] Searching {len(text_chunks)} text chunks")

        return self._search_embeddings(
            query_embedding, text_embeddings, text_chunks, exclude_class_name
        )

    def _retrieve_heterogeneous(
        self,
        query: str,
        target_action_name: str,
        available_ads: List,
        embed_result: NaiveRAGEmbedResult,
        exclude_class_name: Optional[str],
    ) -> Dict[str, Any]:
        """
        Search both code and text embeddings, combine results.

        Each modality searched with matching query:
        - Code chunks (CodeBERT) ← code-anchored query (CodeBERT)
        - Text chunks (MPNet) ← NL query (MPNet)

        Results combined by weighted score fusion.
        """
        print(
            f"  [HETEROGENEOUS] Searching code + text (weight={self.heterogeneous_code_weight})"
        )

        all_results = []

        # Search code embeddings
        if (
            embed_result.code_embeddings is not None
            and len(embed_result.code_chunks) > 0
        ):
            reference_code = self._get_reference_code(target_action_name, available_ads)
            anchored_query = f"{reference_code}\n\n# Task: {query}"
            code_query_emb = self.code_query_embedder.embed(anchored_query)

            for i, chunk in enumerate(embed_result.code_chunks):
                if self._should_exclude(chunk, exclude_class_name):
                    continue
                sim = cosine_similarity(code_query_emb, embed_result.code_embeddings[i])
                all_results.append((chunk, sim, "code"))

        # Search text embeddings
        if (
            embed_result.text_embeddings is not None
            and len(embed_result.text_chunks) > 0
        ):
            text_query_emb = self.text_query_embedder.embed(query)

            for i, chunk in enumerate(embed_result.text_chunks):
                if self._should_exclude(chunk, exclude_class_name):
                    continue
                sim = cosine_similarity(text_query_emb, embed_result.text_embeddings[i])
                all_results.append((chunk, sim, "text"))

        # Sort by similarity, take top-k
        all_results.sort(key=lambda x: x[1], reverse=True)
        top_results = all_results[: self.top_k]

        chunks = []
        scores = []
        for chunk, sim, modality in top_results:
            chunks.append(
                {
                    "content": chunk.content,
                    "source_type": chunk.source_type.value,
                    "file_path": chunk.file_path,
                    "chunk_id": chunk.chunk_id,
                    "similarity": float(sim),
                    "metadata": chunk.metadata,
                    "modality": modality,
                }
            )
            scores.append(float(sim))

        return {"chunks": chunks, "scores": scores}

    def _search_embeddings(
        self,
        query_embedding: np.ndarray,
        embeddings: np.ndarray,
        chunks: List[DocumentChunk],
        exclude_class_name: Optional[str],
    ) -> Dict[str, Any]:
        """Generic search over embeddings with exclusion filtering."""
        # Compute similarities
        similarities = np.array(
            [cosine_similarity(query_embedding, emb) for emb in embeddings]
        )

        # Filter excluded chunks
        valid_indices = [
            i
            for i, chunk in enumerate(chunks)
            if not self._should_exclude(chunk, exclude_class_name)
        ]

        if not valid_indices:
            return {"chunks": [], "scores": []}

        # Get top-k from valid indices
        valid_sims = [(i, similarities[i]) for i in valid_indices]
        valid_sims.sort(key=lambda x: x[1], reverse=True)
        top_k = valid_sims[: self.top_k]

        # Apply threshold if set
        if self.similarity_threshold is not None:
            top_k = [(i, s) for i, s in top_k if s >= self.similarity_threshold]

        # Build result
        result_chunks = []
        result_scores = []
        for idx, sim in top_k:
            chunk = chunks[idx]
            result_chunks.append(
                {
                    "content": chunk.content,
                    "source_type": chunk.source_type.value,
                    "file_path": chunk.file_path,
                    "chunk_id": chunk.chunk_id,
                    "similarity": float(sim),
                    "metadata": chunk.metadata,
                }
            )
            result_scores.append(float(sim))

        return {"chunks": result_chunks, "scores": result_scores}

    def _should_exclude(
        self, chunk: DocumentChunk, exclude_class_name: Optional[str]
    ) -> bool:
        """Check if chunk should be excluded (e.g., target class)."""
        if not exclude_class_name:
            return False
        chunk_class = chunk.metadata.get("class_name") or chunk.metadata.get("class")
        return chunk_class == exclude_class_name

    def _get_reference_code(self, target_action_name: str, available_ads: List) -> str:
        """Get reference code for code-anchored queries."""
        # Filter out target
        candidates = [
            ad for ad in available_ads if ad.name.lower() != target_action_name.lower()
        ]

        if not candidates:
            # Fallback to prototype
            return self._get_prototype(target_action_name)

        match self.reference_strategy:
            case ReferenceCodeStrategy.MOST_SIMILAR_NAME:
                # Find most similar by name embedding
                target_emb = self.text_query_embedder.embed(target_action_name)
                candidate_embs = self.text_query_embedder.embed(
                    [ad.name for ad in candidates]
                )
                sims = [cosine_similarity(target_emb, emb) for emb in candidate_embs]
                best_idx = np.argmax(sims)
                return candidates[best_idx].code

            case ReferenceCodeStrategy.RANDOM:
                import random

                return random.choice(candidates).code

            case ReferenceCodeStrategy.PROTOTYPE:
                return self._get_prototype(target_action_name)

            case _:
                return candidates[0].code

    def _get_prototype(self, action_name: str) -> str:
        """Generate a prototype ActionDesignator structure."""
        return f'''class {action_name.title()}Action(ActionDesignatorDescription):
    """Designator for {action_name.replace('_', ' ')} action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        def perform(self) -> None:
            pass

    def ground(self) -> Action:
        pass
'''

    def _generate_with_context(
        self,
        action_designator: ActionDesignator,
        retrieval_result: RetrievalResult,
        all_chunks: List[DocumentChunk] = None,
    ) -> GenerationResult:
        """Generate code with retrieved context."""
        retrieved_chunks = retrieval_result.retrieved_chunks

        # Resolve placeholders if enabled
        if self.resolve_placeholders and all_chunks:
            retrieved_chunks = expand_retrieved_context(
                retrieved_chunks=retrieved_chunks,
                all_chunks=all_chunks,
                max_depth=5,
            )
            total_resolved = sum(
                c.get("placeholders_resolved", 0) for c in retrieved_chunks
            )
            if total_resolved > 0:
                print(f"    Resolved {total_resolved} placeholders")

        # Build context from chunks
        context_parts = []
        for i, chunk_data in enumerate(retrieved_chunks, 1):
            metadata_str = self._format_metadata(chunk_data)
            header = f"Example {i} (similarity: {chunk_data['similarity']:.3f}"
            if metadata_str:
                header += f", {metadata_str}"
            header += "):"
            context_parts.append(f"{header}\n```python\n{chunk_data['content']}\n```\n")

        context = "\n".join(context_parts)

        # Create prompt
        prompt = BASELINE_NAIVE_RAG_PROMPT.format(
            USER_PROMPT=action_designator.user_prompt,
            RETRIEVED_EXAMPLES=context,
            ACTION_NAME=action_designator.name,
        )

        # Generate
        response, gen_time = self.llm.generate(prompt)
        generated_code = self.llm.extract_code(response)

        return GenerationResult(
            target_name=action_designator.name,
            generated_code=generated_code,
            ground_truth_code=action_designator.code,
            prompt=prompt,
            generation_time_ms=gen_time,
            retrieval_result=retrieval_result,
            model_used=self.model.value,
            strategy=self.strategy,
        )

    def _format_metadata(self, chunk_data: Dict) -> str:
        """Format chunk metadata for display."""
        metadata = chunk_data.get("metadata", {})
        chunk_type = metadata.get("type", "")
        chunk_name = metadata.get("name", "")

        if chunk_type == "class":
            return f"Class: {chunk_name}"
        elif chunk_type == "method":
            class_name = metadata.get("class", "")
            return f"Method: {class_name}.{chunk_name}"
        elif chunk_type == "function":
            return f"Function: {chunk_name}"
        return ""

    def get_metadata(self) -> ComponentMetadata:
        """Return metadata about querying."""
        return ComponentMetadata(
            component_name="NaiveRAGQuerier",
            component_type="querier",
            config=self.config,
        )
