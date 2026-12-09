"""
Neo4j Hybrid Vector Retriever

Custom retriever for hybrid search across:
- Code embeddings (CodeBERT)
- Description embeddings (SentenceTransformer)
- Fulltext search (Neo4j Lucene TF-IDF indexes)
- Graph traversal (relationship-based context expansion)

Fulltext search uses Neo4j's native Lucene indexes instead of custom BM25.
See _docs/FULLTEXT_MIGRATION.md for migration details.

Extends neo4j-graphrag library's Retriever base class.

Structure:
    - Initialization & Setup (lines ~77-140)
    - Embedding Methods (lines ~142-164)
    - Filter Building (lines ~165-216)
    - Vector Search Core (lines ~218-294)
    - Public Search Methods (lines ~313-741)
        - search_code()
        - search_descriptions()
        - search_fulltext()
        - search_code_via_description()
        - search_hybrid()
    - Action Designator Retrieval (lines ~743-1104)
        - find_action_designator() - Main entry point
        - Strategy-specific methods
    - Graph Expansion (lines ~1106-1159)
    - Utility Methods (lines ~1256+)
"""

from typing import List, Optional, Dict, Any, Callable

import numpy as np
import torch

from neo4j import Driver, Record
from transformers import AutoTokenizer, AutoModel
from sentence_transformers import SentenceTransformer

from neo4j_graphrag.retrievers.base import Retriever
from neo4j_graphrag.types import RetrieverResultItem, RawSearchResult

from src._global.constants.action_designators import ActionDesignatorType
from src._global.constants.models import EmbeddingModel
from src.metrics.similarity_metrics import cosine_similarity
from src.pipelines.d_hybrid_graph_rag.base_classes.graph_query_config import (
    GraphQueryConfig,
)
from src.pipelines.d_hybrid_graph_rag.base_classes.query_result import (
    QueryResult,
)
from src.pipelines.d_hybrid_graph_rag.base_classes.query_match import QueryMatch

from .queries import (
    FilterBuilder,
    FulltextSearchCypher,
    KeywordSearchCypher,
)

from ..constants.neo4j_config import IndexType
from ..constants.nodes_rel_types import NodeModality, NodeType

from ..constants.query_strategy import QueryStrategy
from ..constants.index_weights import ModalityWeights


TOP_K_DEFAULT: int = 10


class Neo4jHybridRetriever(Retriever):
    """
    Custom hybrid retriever for Neo4j graph store.

    Features:
    - Modality-aware embedding: CodeBERT for code, SentenceTransformer for text
    - Vector similarity search using Neo4j vector indexes
    - Fulltext search for keyword/term matching
    - Graph traversal for context expansion
    - Hybrid scoring combining vector similarity + fulltext + graph structure

    Compatible with neo4j-graphrag GraphRAG pipeline.
    """

    @property
    def index_name(self) -> str:
        """Return a representative index name (required by base class)."""
        return "hybrid_retriever"

    def __init__(
        self,
        driver: Driver,
        neo4j_database: str = "neo4j",
        code_model: EmbeddingModel = EmbeddingModel.CODEBERT_PY,
        sentence_model: EmbeddingModel = EmbeddingModel.SENTENCE_MPNET,
        result_formatter: Optional[Callable[[Record], RetrieverResultItem]] = None,
    ):
        """
        Initialize hybrid retriever.

        Args:
            driver: Neo4j driver instance
            neo4j_database: Database name
            code_model: HuggingFace model for code embedding
            sentence_model: SentenceTransformer model for descriptions
            result_formatter: Custom formatter for neo4j.Record -> RetrieverResultItem
        """
        super().__init__(driver=driver, neo4j_database=neo4j_database)

        self._result_formatter = result_formatter

        # Initialize embedding models
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

        print("> Initializing hybrid graph rag retriever models...")

        # CodeBERT for code
        self.codebert_tokenizer = AutoTokenizer.from_pretrained(code_model.value)
        self.codebert_model = AutoModel.from_pretrained(code_model.value)
        self.codebert_model.to(self.device)
        self.codebert_model.eval()

        # SentenceTransformer for text
        self.sentence_model = SentenceTransformer(sentence_model.value)

        # Initialize NLTK for synonym expansion (download if needed)
        self._init_nltk()

        print("   All models loaded")

    def _init_nltk(self) -> None:
        """
        Initialize NLTK WordNet for synonym expansion.
        Downloads required data if not present.
        """
        try:
            import nltk

            try:
                from nltk.corpus import wordnet

                list(wordnet.all_synsets())[:1]
            except LookupError:
                print("> Downloading NLTK WordNet data ..")
                nltk.download("wordnet", quiet=True)
                nltk.download("omw-1.4", quiet=True)
                print("   WordNet data downloaded")

        except ImportError:
            print("  (!) NLTK not available, synonym expansion disabled")

    # ==========================================================================
    # Vector Embedding Helper Methods

    def _embed_code_query(self, code: str) -> np.ndarray:
        """Embed code using CodeBERT."""
        inputs = self.codebert_tokenizer(
            code,
            truncation=True,
            padding=True,
            max_length=512,
            return_tensors="pt",
        )
        inputs = {k: v.to(self.device) for k, v in inputs.items()}

        with torch.no_grad():
            outputs = self.codebert_model(**inputs)
            embedding = outputs.last_hidden_state[:, 0, :].cpu().numpy()
            return embedding.flatten()

    def _embed_text_query(self, text: str) -> np.ndarray:
        """Embed text using SentenceTransformer."""
        return self.sentence_model.encode(text)

    # ==========================================================================
    # Filter Helper Methods

    def _build_filters(
        self,
        exclude_names: Optional[List[str]] = None,
        include_keywords: Optional[List[str]] = None,
        ad_type: Optional[ActionDesignatorType] = None,
        additional_filters: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Unified filter builder for all search methods.

        Args:
            exclude_names: List of names/keywords to exclude from results
            include_keywords: List of keywords that must be present
            ad_type: ActionDesignatorType for context-aware filtering
            additional_filters: Any additional property filters

        Returns:
            Unified filter dict with exclude_name_contains/include_name_contains keys
        """
        filters = {}

        # Handle exclusions
        if exclude_names:
            exclude_list = []
            for name in exclude_names:
                if hasattr(name, "class_name"):
                    exclude_list.append(name.class_name())
                elif hasattr(name, "value"):
                    exclude_list.append(name.value)
                else:
                    exclude_list.append(str(name))

            if exclude_list:
                filters["exclude_name_contains"] = exclude_list

        # Handle inclusions
        if include_keywords:
            filters["include_name_contains"] = include_keywords

        # Add action designator context if provided
        if ad_type is not None:
            # Can be used for additional context-aware filtering in the future
            filters["_ad_type_context"] = ad_type.value

        # Merge additional filters
        if additional_filters:
            filters.update(additional_filters)

        return filters if filters else None

    # ==========================================================================
    # Search Helper Methods

    def _vector_search(
        self,
        query_vector: List[float],
        node_types: List["NodeType"],  # not used yet
        index_type: IndexType,
        top_k: int = TOP_K_DEFAULT,
        filter_clause: str = "",
        keyword_filter: list[str] = [],
    ) -> List[QueryMatch]:

        from .queries import VectorSearchCypher

        all_results = []

        with self.driver.session(database=self.neo4j_database) as session:
            try:
                # Determine which multi-index query to use based on embedding_type
                match index_type:
                    case IndexType.CODE:
                        # (CLASS, METHOD, FUNCTION, CODEEXAMPLE)
                        cypher = VectorSearchCypher.code_embedding_search(filter_clause)
                    case IndexType.TEXT:
                        # (DOCUMENTATION, EXAMPLE)
                        cypher = VectorSearchCypher.text_content_search(filter_clause)
                    case IndexType.FULLTEXT:
                        # ALL NODES VIA FULLTEXT
                        cypher = FulltextSearchCypher.content_fulltext_search(
                            filter_clause
                        )
                    case IndexType.NONE:
                        # No vector search - strategy should handle this separately
                        # (e.g., KEYWORDS_FILTER, GRAPH_TRAVERSAL)
                        return []
                    case IndexType.DESCRIPTION | IndexType.ALL:
                        # ALL NODES VIA DESCRIPTION EMBEDDINGS
                        cypher = VectorSearchCypher.description_embedding_search(
                            filter_clause
                        )
                    case _:
                        raise ValueError(f"Unknown embedding_type: {index_type}")

                result = session.run(cypher, query_vector=query_vector, top_k=top_k)

                for record in result:
                    node = dict(record["n"])
                    score = record["score"]

                    # Build similarity breakdown based on index type
                    breakdown = {}

                    if index_type == IndexType.CODE:
                        breakdown["code_similarity"] = score
                    elif index_type == IndexType.TEXT:
                        breakdown["text_similarity"] = score
                    elif index_type == IndexType.FULLTEXT:
                        breakdown["fulltext_tfidf"] = score
                    elif index_type in (IndexType.DESCRIPTION, IndexType.ALL):
                        breakdown["description_similarity"] = score

                    all_results.append(
                        QueryMatch(
                            node_id=node.get("id"),
                            score=score,
                            node_type=node.get("type"),
                            modality=node.get("modality"),
                            content=node.get("content"),
                            description=node.get("description"),
                            name=node.get("name"),
                            node_data=node,
                            similarity_breakdown=breakdown,
                        )
                    )
            except Exception as e:
                print(f"Warning: Vector search failed for {index_type}: {e}")
                pass

        return all_results

    def _create_query_result(
        self,
        matches: List[QueryMatch],
        query_text: str = "",
        strategy: Optional[QueryStrategy] = None,
    ) -> QueryResult:
        """Helper to create QueryResult from matches."""
        return QueryResult(
            query_text=query_text,
            matches=matches,
            strategy=strategy,
            total_candidates=len(matches),
        )

    # ==========================================================================
    # 'Search' Methods

    def search_code(
        self,
        query: str,
        top_k: int = TOP_K_DEFAULT,
        filters: Optional[Dict[str, Any]] = None,
    ) -> QueryResult:
        """
        Search for similar code using CodeBERT embeddings.

        WARNING: This method should ONLY be used with actual code as query.
        For natural language queries, use search_code_via_description() instead.

        Args:
            query: Code query string (NOT natural language)
            top_k: Number of results
            filters: Optional filters (e.g., {'exclude_name_contains': ['PickUp']})
        """

        # NL guardrail
        if self._is_probably_natural_language(query):
            print(
                "Warning: search_code() called with probable natural language query."
                "Redirecting to search_code_via_description() ..."
            )
            return self.search_code_via_description(
                query=query,
                top_k=top_k,
                filters=filters,
            )

        query_vector = self._embed_code_query(query).tolist()
        code_node_types = NodeModality.CODE.into_node_types()

        # Convert filters to Cypher WHERE clause
        filter_clause = FilterBuilder.to_cypher_clause(filters)

        all_results = self._vector_search(
            query_vector=query_vector,
            node_types=code_node_types,
            index_type=IndexType.CODE,
            top_k=top_k,
            filter_clause=filter_clause,
        )

        all_results.sort(key=lambda x: x.score, reverse=True)
        results = all_results[:top_k]

        return self._create_query_result(
            matches=results,
            query_text=query,
            strategy=QueryStrategy.CODE_SIMILARITY,
        )

    def search_descriptions(
        self,
        query: str,
        top_k: int = TOP_K_DEFAULT,
        filters: Optional[Dict[str, Any]] = None,
    ) -> QueryResult:
        """
        Search for similar descriptions using SentenceTransformer embeddings.

        Args:
            query: Text query string
            top_k: Number of results
            filters: Optional filters (e.g., {'exclude_name_contains': ['PickUp']})
        """
        from ..constants.nodes_rel_types import NodeType

        query_vector = self._embed_text_query(query).tolist()

        filter_clause = FilterBuilder.to_cypher_clause(filters)

        all_results = self._vector_search(
            query_vector=query_vector,
            node_types=list(NodeType),
            index_type=IndexType.DESCRIPTION,
            top_k=top_k,
            filter_clause=filter_clause,
        )

        all_results.sort(key=lambda x: x.score, reverse=True)
        results = all_results[:top_k]

        return self._create_query_result(
            matches=results,
            query_text=query,
            strategy=QueryStrategy.TEXT_SIMILARITY,
        )

    def search_fulltext(
        self,
        query: str,
        top_k: int = TOP_K_DEFAULT,
        filters: Optional[Dict[str, Any]] = None,
        search_mode: str = "combined",
    ) -> QueryResult:
        """
        Search using Neo4j's Lucene fulltext indexes (TF-IDF scoring).

        Uses native Neo4j fulltext indexes instead of custom BM25.
        See _docs/FULLTEXT_MIGRATION.md for migration details.

        Args:
            query: Text query string (keywords/terms)
            top_k: Number of results
            filters: Optional filters (e.g., {'exclude_name_contains': ['PickUp']})
            search_mode: Search mode - 'content', 'description', 'name', or 'combined'

        Returns:
            QueryResult with fulltext-ranked nodes (Lucene TF-IDF scores)
        """
        filter_clause = FilterBuilder.to_cypher_clause(filters)

        results = []

        with self.driver.session(database=self.neo4j_database) as session:
            try:
                # Select appropriate fulltext query based on mode
                match search_mode:
                    case "content":
                        cypher = FulltextSearchCypher.content_fulltext_search(
                            filter_clause
                        )
                    case "description":
                        cypher = FulltextSearchCypher.description_fulltext_search(
                            filter_clause
                        )
                    case "name":
                        cypher = FulltextSearchCypher.name_fulltext_search(
                            filter_clause
                        )
                    case "combined" | _:
                        cypher = FulltextSearchCypher.combined_fulltext_search(
                            filter_clause
                        )

                result = session.run(cypher, query_text=query, top_k=top_k)

                for record in result:
                    node = dict(record["n"])
                    score = record["score"]

                    # Create QueryMatch with fulltext score
                    match = QueryMatch(
                        node_id=node.get("id"),
                        score=score,
                        node_type=node.get("type"),
                        modality=node.get("modality"),
                        name=node.get("name"),
                        content=node.get("content"),
                        description=node.get("description"),
                        node_data=node,
                        similarity_breakdown={
                            "fulltext_tfidf": score,
                        },
                        strategy=QueryStrategy.SPARSE,
                    )

                    # Add metadata about search
                    match.retrieval_metadata = {
                        "search_mode": search_mode,
                        "query_text": query,
                    }

                    results.append(match)

            except Exception as e:
                print(f"Error in fulltext search: {e}")
                import traceback

                traceback.print_exc()

        # Sort by score (descending)
        results.sort(key=lambda x: x.score, reverse=True)

        # Normalize fulltext scores to [0,1] while keeping raw scores
        if results:
            max_score = results[0].score if results else 1.0
            if max_score > 0:
                for match in results:
                    raw_score = match.score
                    normalized_score = raw_score / max_score
                    # Store raw score
                    match.similarity_breakdown_raw = {"fulltext_tfidf": raw_score}
                    # Update to normalized score
                    match.similarity_breakdown = {"fulltext_tfidf": normalized_score}
                    match.score = normalized_score

        # Limit to top_k
        results = results[:top_k]

        return self._create_query_result(
            matches=results,
            query_text=query,
            strategy=QueryStrategy.SPARSE,
        )

    def search_code_via_description(
        self,
        query: str,
        top_k: int = 5,
        intermediate_k: int = TOP_K_DEFAULT,
        filters: Optional[Dict[str, Any]] = None,
    ) -> QueryResult:
        """
        Two-step code retrieval: NL query -> descriptions -> code snippets -> CodeBERT.

        Step 1: Use NL query with description embeddings to find relevant nodes
        Step 2: Extract code content from top results and use it as CodeBERT-embedded query

        This is considered a 'base method' since we compare the same initial NL input
        between different strategies - this one nessesitates two steps to get to code.
        """

        # Step 1: Find relevant nodes via description similarity
        descr_results = self.search_descriptions(
            query=query,
            top_k=intermediate_k,
            filters=filters,
        )

        if not descr_results.matches:
            # Fallback to empty result
            return self._create_query_result(
                matches=[],
                query_text="No descriptions found for:\n" + query,
                strategy=QueryStrategy.CODE_VIA_DESCRIPTION,
            )

        # Step 2: Extract code content from code-type nodes
        code_snippets = []
        for match in descr_results.matches:
            if match.is_code_node and match.content:
                code_snippets.append(match.content)

        if not code_snippets:
            # No code found in description results, return empty
            return self._create_query_result(
                matches=[],
                query_text="No code snippets found for:\n" + query,
                strategy=QueryStrategy.CODE_VIA_DESCRIPTION,
            )

        # Step 3: Combine code snippets into query (use most relevant one)
        # We use the top-scored code snippet as the query
        code_query = code_snippets[0]

        # Step 4: Use code snippet for CodeBERT similarity search
        code_results = self.search_code(
            query=code_query,
            top_k=top_k,
            filters=filters,
        )

        # Update strategy in result and add metadata about the intermediate step
        code_results.strategy = QueryStrategy.CODE_VIA_DESCRIPTION
        code_results.query_text = query  # Keep original NL query for tracking

        # Add metadata about which action designator was retrieved in intermediate step
        intermediate_sources = []
        for match in descr_results.matches:  # Top 3 intermediate results
            source_info = {
                "node_id": match.node_id,
                "score": match.score,
                "node_type": match.node_type,
                "name": match.name,
            }
            # Try to extract action designator info from node
            if match.node_data:
                if "action_designator" in str(match.node_data).lower():
                    source_info["contains_action_designator"] = True
                source_info["node_keywords"] = match.node_data.get("keywords", [])
            intermediate_sources.append(source_info)

        code_results.strategy_metadata = {
            "intermediate_query": query,
            "intermediate_results_count": len(descr_results.matches),
            "code_query_used": (
                code_query[:200] + "..." if len(code_query) > 200 else code_query
            ),
            "intermediate_sources": intermediate_sources,
            "extracted_code_snippets_count": len(code_snippets),
        }

        # Also add metadata to individual matches
        for match in code_results.matches:
            match.retrieval_metadata = {
                "two_step_retrieval": True,
                "original_nl_query": query,
                "intermediate_step_score": (
                    descr_results.matches[0].score if descr_results.matches else 0.0
                ),
            }

        return code_results

    def search_hybrid(
        self,
        query: str,
        config: Optional["GraphQueryConfig"] = None,
        top_k: Optional[int] = TOP_K_DEFAULT,
        filters: Optional[Dict[str, Any]] = None,
    ) -> QueryResult:

        if config is None:
            strategy = QueryStrategy.HYBRID_HETEROGENEOUS
            config = GraphQueryConfig(
                strategy=strategy,
                top_k=top_k,
                weights=ModalityWeights.def_from(strategy),
            )
        else:
            config.weights = ModalityWeights.normalize(config.weights)

        k = top_k or config.top_k

        # Step 1: Retrieve top-k*3 candidates from each modality
        code_results = self.search_code_via_description(
            query, top_k=k * 3, filters=filters
        )

        desc_results = self.search_descriptions(query, top_k=k * 3, filters=filters)

        # Step 2: Collect all unique node IDs
        all_node_ids = set()
        node_metadata = {}  # Store QueryMatch objects for later

        for result in code_results.matches + desc_results.matches:
            all_node_ids.add(result.node_id)
            if result.node_id not in node_metadata:
                node_metadata[result.node_id] = result

        # Step 3: Compute cross-modality scores for ALL nodes
        query_code_vector = self._embed_code_query(query)
        query_text_vector = self._embed_text_query(query)

        # Prepare for batch re-ranking
        composite_scores = {}

        # Get fulltext scores for all candidates in one query
        fulltext_scores = {}
        with self.driver.session(database=self.neo4j_database) as session:
            # Run fulltext search to get TF-IDF scores
            try:
                cypher = FulltextSearchCypher.combined_fulltext_search("")
                result = session.run(
                    cypher, query_text=query, top_k=len(all_node_ids) * 2
                )
                for record in result:
                    node = dict(record["n"])
                    node_id = node.get("id")
                    if node_id in all_node_ids:
                        fulltext_scores[node_id] = record["score"]
            except Exception as e:
                print(f"Warning: Fulltext scoring failed: {e}")

        # Normalize fulltext scores to [0, 1] range
        if fulltext_scores:
            max_ft_score = max(fulltext_scores.values()) if fulltext_scores else 1.0
            if max_ft_score > 0:
                fulltext_scores = {
                    k: v / max_ft_score for k, v in fulltext_scores.items()
                }

        with self.driver.session(database=self.neo4j_database) as session:
            for node_id in all_node_ids:
                # Fetch node embeddings (dense only) from Neo4j
                node_data = session.run(
                    """
                    MATCH (n {id: $node_id})
                    RETURN n.code_embedding AS code_emb,
                           n.description_embedding AS desc_emb
                    """,
                    node_id=node_id,
                ).single()

                if not node_data:
                    continue

                # Calculate similarity scores across all modalities
                code_sim = 0.0
                text_sim = 0.0
                fulltext_sim = fulltext_scores.get(node_id, 0.0)

                if node_data["code_emb"]:
                    code_sim = cosine_similarity(
                        query_code_vector, np.array(node_data["code_emb"])
                    )

                if node_data["desc_emb"]:
                    text_sim = cosine_similarity(
                        query_text_vector, np.array(node_data["desc_emb"])
                    )

                composite_score = ModalityWeights.sum(
                    config.weights, code_sim, text_sim, fulltext_sim
                )

                composite_scores[node_id] = {
                    "score": composite_score,
                    "result": node_metadata[node_id],
                    "breakdown": {
                        "code_similarity": float(code_sim),
                        "description_similarity": float(text_sim),
                        "fulltext_tfidf": float(fulltext_sim),
                    },
                }

        # Step 4: Sort by composite score and return top-k
        sorted_results = sorted(
            composite_scores.values(), key=lambda x: x["score"], reverse=True
        )[:k]

        results = []
        for item in sorted_results:
            result = item["result"]
            result.score = item["score"]
            result.similarity_breakdown = item["breakdown"]
            results.append(result)

        return self._create_query_result(
            matches=results,
            query_text=query,
            strategy=QueryStrategy.HYBRID_HETEROGENEOUS,
        )

    # ==========================================================================
    # ActionDesignator-Specific Retrieval Methods (used in _retrieval.py)

    def find_action_designator(
        self,
        ad_type: ActionDesignatorType,
        query_text: str,
        strategy: QueryStrategy,
        top_k: int = TOP_K_DEFAULT,
        exclude_action_names: Optional[List[str]] = None,
        include_keywords: Optional[List[str]] = None,
        node_types: Optional[List["NodeType"]] = None,
        additional_filters: Optional[Dict[str, Any]] = None,
    ) -> QueryResult:
        """
        Find an ActionDesignator using various retrieval strategies.

        Returns:
            QueryResult containing matched nodes and a lot of metadata.
        """

        # Compose filter statement
        filters = self._build_filters(
            exclude_names=exclude_action_names,
            include_keywords=include_keywords,
            ad_type=ad_type,
            additional_filters=additional_filters,
        )

        # Route to appropriate search method
        match strategy:
            case QueryStrategy.HYBRID_HETEROGENEOUS:
                result = self.search_hybrid(
                    query=query_text,
                    top_k=top_k,
                    filters=filters,
                )

            case QueryStrategy.CODE_SIMILARITY:
                result = self.search_code(
                    query=query_text,
                    top_k=top_k,
                    filters=filters,
                )

            case QueryStrategy.CODE_VIA_DESCRIPTION:
                result = self.search_code_via_description(
                    query=query_text,
                    top_k=top_k,
                    filters=filters,
                )

            case QueryStrategy.SPARSE:
                result = self.search_fulltext(
                    query=query_text,
                    top_k=top_k,
                    filters=filters,
                )

            case QueryStrategy.KEYWORDS_FILTER:
                result = self._find_via_keywords_field(
                    ad_type=ad_type,
                    top_k=top_k,
                    filters=filters,
                )

            case QueryStrategy.RELATIONSHIP_SIMILARITY:
                # NOTE: DEPRECATED - Relationship embeddings disabled (not used in experiments)
                print(
                    "  (!) Warning: RELATIONSHIP_SIMILARITY is deprecated and may not work"
                )
                result = self._find_via_relationship_similarity(
                    query_text=query_text,
                    top_k=top_k,
                    filters=filters,
                )

            case QueryStrategy.GRAPH_TRAVERSAL:
                # Graph traversal needs initial nodes - use description search first
                initial_results = self.search_descriptions(
                    query=query_text,
                    top_k=top_k,
                    filters=filters,
                )
                if initial_results.matches:
                    expanded = self._get_neighbors(initial_results.matches, max_depth=1)
                    result = self._create_query_result(
                        matches=expanded[:top_k],
                        query_text=query_text,
                        strategy=QueryStrategy.GRAPH_TRAVERSAL,
                    )
                else:
                    result = initial_results
                    result.strategy = QueryStrategy.GRAPH_TRAVERSAL

            case QueryStrategy.CONCEPT_BASED:
                # Search via CONCEPT nodes using description embeddings
                result = self.search_descriptions(
                    query=query_text,
                    top_k=top_k * 5,
                    filters=filters,
                )
                # Filter to CONCEPT nodes only
                result.matches = [
                    m for m in result.matches if m.node_type == "concept"
                ][:top_k]
                result.strategy = QueryStrategy.CONCEPT_BASED

            case _:
                result = self._find_via_strategy(
                    query_text=query_text,
                    top_k=top_k,
                    filters=filters,
                    strategy=strategy,
                )

        return self._apply_node_type_filter(result, node_types)

    # --------------------------------------------------------------------------
    # Private Helper Methods for ActionDesignator Retrieval

    def _find_via_strategy(
        self,
        query_text: str,
        strategy: QueryStrategy,
        top_k: int = TOP_K_DEFAULT,
        filters: Optional[Dict[str, Any]] = None,
    ) -> QueryResult:
        """
        Generic method for finding nodes via some similarity strategy.
        Selects node types based on given strategy.
        Calls _vector_search under the hood.

        Args:
            query_text: Natural language query
            strategy: Which similarity strategy to use
            top_k: Number of results to be retrieved
            filters: Optional filters

        Returns:
            QueryResult with returned nodes through given strategy
        """
        from ..constants.nodes_rel_types import NodeType

        query_vector = self._embed_text_query(query_text).tolist()

        # Select node types based on strategy
        match strategy:
            case QueryStrategy.TEXT_SIMILARITY:
                node_types = NodeModality.TEXT.into_node_types()
            case QueryStrategy.CONCEPT_BASED:
                node_types = [NodeType.CONCEPT]
            case QueryStrategy.CODE_SIMILARITY:
                node_types = NodeModality.CODE.into_node_types()
            case _:
                node_types = list(NodeType)

        # Convert filters to Cypher WHERE clause
        filter_clause = FilterBuilder.to_cypher_clause(filters)

        all_results = self._vector_search(
            query_vector=query_vector,
            node_types=node_types,
            index_type=IndexType.from_strategy(strategy),
            top_k=top_k,
            filter_clause=filter_clause,
        )

        all_results.sort(key=lambda x: x.score, reverse=True)
        results = all_results[:top_k]

        return self._create_query_result(
            matches=results,
            query_text=query_text,
            strategy=strategy,
        )

    def _find_code_for_actiondesig_via_nl(
        self,
        action_desig: ActionDesignatorType,
        query_text: str,
        top_k: int,
        filters: Optional[Dict[str, Any]] = None,
    ) -> QueryResult:
        """
        Two-step code similarity search for ActionDesignators via natural language.

        Steps:
            1. Retrieve similar ActionDesignators via description similarity
            2. Use retrieved class code for code-similarity search

        Args:
            action_desig: Target ActionDesignator type
            query_text: Natural language query
            top_k: Number of results
            filters: Optional filters

        Returns:
            QueryResult with code-similar CLASS nodes
        """
        from ..constants.nodes_rel_types import NodeType

        # Stage 1: Find similar ActionDesignators via description
        ad_info_candidates = self._find_via_strategy(
            query_text=query_text,
            strategy=QueryStrategy.DESCRIPTION_SIMILARITY,
            top_k=5,
            filters=filters,
        )

        # Filter for CLASS nodes only
        similar_classes = [
            r for r in ad_info_candidates.matches if r.node_type == "class"
        ]

        if not similar_classes or not similar_classes[0].content:
            # Fallback: search all CLASS nodes by description
            return self._find_via_strategy(
                query_text=query_text,
                strategy=QueryStrategy.DESCRIPTION_SIMILARITY,
                top_k=top_k,
                filters=filters,
            )

        # Stage 2: Use retrieved class code for code-similarity search
        reference_code = similar_classes[0].content
        query_vector = self._embed_code_query(reference_code).tolist()

        # Convert filters to Cypher WHERE clause
        filter_clause = FilterBuilder.to_cypher_clause(filters)

        # Search CLASS|METHOD nodes
        all_results = self._vector_search(
            query_vector=query_vector,
            node_types=[NodeType.CLASS, NodeType.METHOD],
            index_type=IndexType.CODE,
            top_k=top_k,
            filter_clause=filter_clause,
            keyword_filter=action_desig.value,
        )

        all_results.sort(key=lambda x: x.score, reverse=True)
        results = all_results[:top_k]

        return self._create_query_result(
            matches=results,
            query_text=query_text
            + " => extracted code node id = "
            + similar_classes[0].node_id,
            strategy=QueryStrategy.CODE_SIMILARITY,
        )

    def _find_via_keywords_field(
        self,
        ad_type: ActionDesignatorType,
        top_k: int,
        filters: Optional[Dict[str, Any]] = None,
    ) -> QueryResult:
        """
        Find nodes via keyword search on .keywords property.

        Args:
            ad_type: ActionDesignator type for keyword matching
            top_k: Number of results
            filters: Optional filters

        Returns:
            QueryResult with keyword-matched nodes
        """
        # Convert filters to Cypher WHERE clauses
        filter_clause = FilterBuilder.to_cypher_clause(filters)

        with self.driver.session(database=self.neo4j_database) as session:
            cypher = KeywordSearchCypher.keyword_match(
                ad_type.class_name(),
                ad_type.value,
                filter_clause,
            )
            result = session.run(cypher, top_k=top_k)

            all_results = []
            for record in result:
                node = dict(record["n"])
                score = record["score"]
                all_results.append(
                    QueryMatch(
                        node_id=node.get("id"),
                        score=score,
                        node_type=node.get("type"),
                        modality=node.get("modality"),
                        content=node.get("content"),
                        description=node.get("description"),
                        name=node.get("name"),
                        node_data=node,
                        similarity_breakdown={"keywords": score},
                    )
                )

        return self._create_query_result(
            matches=all_results,
            query_text=ad_type.class_name(),
            strategy=QueryStrategy.KEYWORDS_FILTER,
        )

    def _find_via_relationship_similarity(
        self,
        query_text: str,
        top_k: int,
        filters: Optional[Dict[str, Any]] = None,
    ) -> QueryResult:
        """
        Find nodes via relationship description similarity.

        Args:
            query_text: Natural language query
            top_k: Number of results
            filters: Optional filters

        Returns:
            QueryResult with nodes connected via similar relationships
        """
        from .queries import VectorSearchCypher

        query_vector = self._embed_text_query(query_text).tolist()

        # Convert filters to Cypher WHERE clause
        filter_clause = FilterBuilder.to_cypher_clause(filters)

        all_results = []
        seen_node_ids = set()

        with self.driver.session(database=self.neo4j_database) as session:
            cypher = VectorSearchCypher.relationship_similarity_search(filter_clause)

            result = session.run(cypher, query_vector=query_vector, top_k=top_k)

            for record in result:
                node = dict(record["n"])
                score = record["score"]
                node_id = node.get("id")

                if node_id and node_id not in seen_node_ids:
                    seen_node_ids.add(node_id)
                    all_results.append(
                        QueryMatch(
                            node_id=node_id,
                            score=score,
                            node_type=node.get("type"),
                            modality=node.get("modality"),
                            content=node.get("content"),
                            description=node.get("description"),
                            name=node.get("name"),
                            node_data={
                                **node,
                                "found_via": "relationship_similarity",
                            },
                            similarity_breakdown={"relationship_similarity": score},
                        )
                    )

        all_results.sort(key=lambda x: x.score, reverse=True)

        return self._create_query_result(
            matches=all_results[:top_k],
            query_text=query_text,
            strategy=QueryStrategy.RELATIONSHIP_SIMILARITY,
        )

    def _get_neighbors(
        self, results: List[QueryMatch], max_depth: int = 1, top_k: int = 50
    ) -> List[QueryMatch]:
        """
        Expand search results by traversing the graph.

        Adds related nodes (neighbors) to the result set with decayed scores.
        """
        from .queries import GraphTraversalCypher

        expanded_results = {r.node_id: r for r in results}

        with self.driver.session(database=self.neo4j_database) as session:
            for depth in range(1, max_depth + 1):
                cypher = GraphTraversalCypher.get_neighbors(depth)

                # Query neighbors for each source node
                for source_match in results:
                    result = session.run(
                        cypher,
                        node_id=source_match.node_id,
                        top_k=top_k,
                    )

                    for record in result:
                        neighbor = dict(record["neighbor"])
                        neighbor_id = neighbor.get("id")

                        if neighbor_id not in expanded_results:
                            # Use source_match score directly
                            source_score = source_match.score

                            # Decay score based on graph distance
                            decayed_score = source_score / (2**depth)

                            expanded_results[neighbor_id] = QueryMatch(
                                node_id=neighbor_id,
                                score=decayed_score,
                                node_type=neighbor.get("type"),
                                modality=neighbor.get("modality"),
                                content=neighbor.get("content"),
                                description=neighbor.get("description"),
                                name=neighbor.get("name"),
                                node_data=neighbor,
                            )

        # Return sorted by score
        all_results = sorted(
            expanded_results.values(), key=lambda x: x.score, reverse=True
        )
        return all_results

    # ==========================================================================
    # Neo4j-GraphRAG Compatibility Layer
    # ==========================================================================

    def get_result_formatter(self) -> Callable[[Record], RetrieverResultItem]:
        """
        Return the formatter function for converting Records to RetrieverResultItems.

        Required by Retriever base class.
        """
        if self._result_formatter:
            return self._result_formatter

        def format_result(record: Record) -> RetrieverResultItem:
            """Format a neo4j Record into a RetrieverResultItem."""
            node = record.get("node", record.get("n", {}))

            if hasattr(node, "__getitem__"):
                node_dict = dict(node)
            else:
                node_dict = node

            content_parts = []

            if node_dict.get("name"):
                content_parts.append(f"Name: {node_dict['name']}")

            if node_dict.get("type"):
                content_parts.append(f"Type: {node_dict['type']}")

            if node_dict.get("description"):
                content_parts.append(f"Description: {node_dict['description']}")

            if node_dict.get("content"):
                content_parts.append(f"Content:\n{node_dict['content']}")

            content = "\n".join(content_parts) if content_parts else str(node_dict)

            return RetrieverResultItem(
                content=content,
                metadata=node_dict,
            )

        return format_result

    def _apply_node_type_filter(
        self, result: QueryResult, node_types: Optional[List["NodeType"]] = None
    ) -> QueryResult:
        """
        Filter QueryResult matches by node types if given, possibly None. (post-retrieval).
        """

        if not node_types:
            return result

        allowed_types = {nt.value for nt in node_types}

        filtered_matches = [
            match for match in result.matches if match.node_type in allowed_types
        ]

        result.matches = filtered_matches
        return result

    def _is_probably_natural_language(self, text: str) -> bool:
        """
        Heuristic to detect if text is natural language vs code.

        Uses regex patterns for more robust code detection.

        Args:
            text: Input text to analyze

        Returns:
            True if text appears to be natural language, False if code-like
        """
        import re

        text_stripped = text.strip()
        text_lower = text_stripped.lower()

        # ==========================================================================
        # Regex patterns for Python code detection (check these FIRST)

        code_patterns = [
            # Function/method definitions
            r"\bdef\s+\w+\s*\(",
            # Class definitions
            r"\bclass\s+\w+\s*[:\(]",
            # Import statements
            r"^(from\s+[\w.]+\s+)?import\s+",
            # Decorators
            r"^@\w+",
            # Variable assignments with type hints
            r"\w+\s*:\s*\w+\s*=",
            # Simple assignments
            r"^\s*\w+\s*=\s*",
            # Function calls: word followed by parentheses with args
            r"\w+\s*\([^)]*\)",
            # Method chaining: .method()
            r"\.\w+\s*\(",
            # List/dict comprehensions
            r"\[.+\s+for\s+.+\s+in\s+.+\]",
            r"\{.+\s+for\s+.+\s+in\s+.+\}",
            # Lambda expressions
            r"\blambda\s+\w*\s*:",
            # Control flow with colon
            r"\b(if|elif|else|for|while|with|try|except|finally)\b.*:",
            # Return statements
            r"\breturn\s+",
            # Self reference (common in classes)
            r"\bself\.\w+",
            # Type annotations
            r"->\s*\w+",
            # f-strings
            r'f["\']',
            # Triple quotes (docstrings/multiline)
            r'"""',
            r"'''",
        ]

        # Check regex patterns - if ANY match, it's likely code
        for pattern in code_patterns:
            if re.search(pattern, text_stripped, re.MULTILINE | re.IGNORECASE):
                return False

        # ==========================================================================
        # Additional non-regex code indicators

        code_indicators = [
            # Contains typical code symbols
            any(
                symbol in text for symbol in ["()", "{}", "[]", "==", "!=", ">=", "<="]
            ),
            # Indentation pattern (multiple lines with leading spaces)
            bool(re.search(r"^\s{2,}\S", text_stripped, re.MULTILINE)),
            # snake_case identifiers (common in Python)
            bool(re.search(r"\b\w+_\w+\b", text_stripped)) and "(" in text,
            # CamelCase with parentheses (class instantiation)
            bool(re.search(r"\b[A-Z][a-z]+[A-Z]\w*\s*\(", text_stripped)),
        ]

        if any(code_indicators):
            return False

        print("Heuristic: Text appears to be natural language.")
        print(f"Text snippet: {text_stripped[:100]}...")

        return True
