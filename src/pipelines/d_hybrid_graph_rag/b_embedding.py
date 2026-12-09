"""
Hybrid Graph RAG Embedding Pipeline

Dense embeddings only - fulltext search handled by Neo4j Lucene indexes.
See _docs/FULLTEXT_MIGRATION.md for migration details.
"""

__author__ = ["Janne Elias Gorsolke"]

import json

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Any, Optional

import numpy as np
import torch

from transformers import AutoTokenizer, AutoModel
from sentence_transformers import SentenceTransformer

from src._global.constants.paths import EMBEDDINGS_METADATA, NODES_RELATIONS_FILE, Paths
from src._global.constants.pipeline_types import PipelineType
from src.pipelines.d_hybrid_graph_rag.constants.field_key import FieldKey
from src.pipelines.d_hybrid_graph_rag.constants.nodes_rel_types import (
    NodeModality,
    NodeType,
)
from src.pipelines.d_hybrid_graph_rag.graph_store.neo4j_store import Neo4jGraphStore
from src._global.constants.models import EmbeddingModel
from src.preprocessing.graph_construction.rag_objects.node import Relationship
from src._global.base_classes.embedder import EmbeddingResult, Embedder
from src._global.base_classes.metadata import EmbedderMetadata
from .a_preprocess import HybridRAGPreprocessResult

# ==============================================================================
# Constants

input_dir: Path = Paths.OUTPUT.into() / PipelineType.HYBRID_GRAPH_RAG.value
nodes_relations_file = input_dir / NODES_RELATIONS_FILE
vectors_dir: Path = Paths.VECTORS.into() / PipelineType.HYBRID_GRAPH_RAG.value

# ==============================================================================
# Embedding Components


@dataclass
class HybridRAGEmbeddingResult(EmbeddingResult):
    """Results from hybrid graph RAG embedding - dense embeddings stored in Neo4j."""

    code_embeddings: Dict[str, np.ndarray]
    text_embeddings: Dict[str, np.ndarray]
    description_embeddings: Dict[str, np.ndarray]
    # NOTE: Relationship embeddings disabled - not used in experiments
    relationship_embeddings: Dict[
        str, np.ndarray
    ]  # kept for interface compatibility, always empty
    embedding_metadata: Dict[str, Dict[str, Any]]
    total_nodes: int
    total_relationships: int

    def save(self) -> None:
        """
        Save embeddings directly to Neo4j with vector indexes.

        This replaces the old file-based storage (.npy files) with Neo4j native storage.
        Embeddings are stored as node/relationship properties and indexed for fast retrieval.

        Note: This will drop all existing vector indexes before creating new ones.
        Also saves embeddings to .npy files as backup for standalone ingestion.
        """

        print(f"Saving embeddings to Neo4j...")

        with Neo4jGraphStore() as store:
            print(f"Dropping existing vector indexes...")
            store.drop_vector_indexes()
            print(f" Vector indexes dropped")

            stats = store.ingest_from_json(
                embeddings_path=nodes_relations_file,
                code_embeddings=self.code_embeddings,
                text_embeddings=self.text_embeddings,
                description_embeddings=self.description_embeddings,
                # NOTE: Relationship embeddings disabled - not used in experiments
                relationship_embeddings={},
                clear_existing=True,
            )

        print(
            f" Saved {stats['nodes_created']} nodes and {stats['relationships_created']} relationships to Neo4j"
        )

        vectors_dir.mkdir(parents=True, exist_ok=True)

        print(f"Saving embeddings to files (backup for standalone ingestion)...")

        np.save(vectors_dir / "code_embeddings.npy", self.code_embeddings)
        print(f" Saved code embeddings ({len(self.code_embeddings)} entries)")

        np.save(vectors_dir / "text_embeddings.npy", self.text_embeddings)
        print(f" Saved text embeddings ({len(self.text_embeddings)} entries)")

        np.save(vectors_dir / "description_embeddings.npy", self.description_embeddings)
        print(
            f" Saved description embeddings ({len(self.description_embeddings)} entries)"
        )

        import json as json_module

        with open(vectors_dir / EMBEDDINGS_METADATA, "w", encoding="utf-8") as f:
            json_module.dump(self.embedding_metadata, f, indent=2)
            print(f" Saved embedding metadata to {vectors_dir}")

    def show(self) -> None:
        """Short display of the embedding results"""

        print("Hybrid RAG Embedding Results Summary:")
        print(f"  - Total nodes processed: {self.total_nodes}")
        print(f"  - Total relationships processed: {self.total_relationships}")
        print(f"  - Code embeddings: {len(self.code_embeddings)}")
        print(f"  - Content embeddings: {len(self.text_embeddings)}")
        print(f"  - Description embeddings: {len(self.description_embeddings)}")
        print(f"  - Embedding metadata entries: {len(self.embedding_metadata)}")
        print("  - Fulltext search: handled by Neo4j Lucene indexes")

    @classmethod
    def load(
        cls, graph_store: Optional[Neo4jGraphStore] = None
    ) -> "HybridRAGEmbeddingResult":
        """
        Load embedding results from Neo4j vector store.

        Dense embeddings (code, description, relationship) are loaded from Neo4j.
        Fulltext search is handled by Neo4j Lucene indexes (not loaded here).

        Args:
            graph_store: Optional existing Neo4jGraphStore instance to reuse connection
        """

        code_embeddings = {}
        text_embeddings = {}
        descr_embeddings = {}
        rel_embeddings = {}

        # Reuse existing connection or create new one
        if graph_store:
            store = graph_store
            should_close = False
        else:
            store = Neo4jGraphStore()
            store.connect()
            should_close = True

        try:
            code_nodes = store.query(
                "MATCH (n) WHERE n.code_embedding IS NOT NULL RETURN n.id as id, n.code_embedding as embedding"
            )
            for record in code_nodes:
                code_embeddings[record["id"]] = np.array(record["embedding"])

            content_nodes = store.query(
                "MATCH (n) WHERE n.text_embedding IS NOT NULL RETURN n.id as id, n.text_embedding as embedding"
            )
            for record in content_nodes:
                text_embeddings[record["id"]] = np.array(record["embedding"])

            desc_nodes = store.query(
                "MATCH (n) WHERE n.description_embedding IS NOT NULL RETURN n.id as id, n.description_embedding as embedding"
            )
            for record in desc_nodes:
                descr_embeddings[record["id"]] = np.array(record["embedding"])

            rel_data = store.query(
                "MATCH (source)-[r]->(target) WHERE r.description_embedding IS NOT NULL "
                "RETURN source.id + '->' + target.id as id, r.description_embedding as embedding"
            )
            for record in rel_data:
                rel_embeddings[record["id"]] = np.array(record["embedding"])
        finally:
            # Only close if we created the connection
            if should_close:
                store.close()

        print(f" Retrieved {len(code_embeddings)} code embeddings from Neo4j")
        print(f" Retrieved {len(text_embeddings)} text embeddings from Neo4j")
        print(f" Retrieved {len(descr_embeddings)} description embeddings from Neo4j")

        with open(vectors_dir / EMBEDDINGS_METADATA, "r", encoding="utf-8") as f:
            embedding_metadata = json.load(f)

        total_nodes = len(embedding_metadata)
        total_relationships = sum(
            meta.get("relationships_count", 0) for meta in embedding_metadata.values()
        )

        print(f" Loaded embeddings from Neo4j")

        return cls(
            code_embeddings=code_embeddings,
            text_embeddings=text_embeddings,
            description_embeddings=descr_embeddings,
            relationship_embeddings=rel_embeddings,
            embedding_metadata=embedding_metadata,
            total_nodes=total_nodes,
            total_relationships=total_relationships,
        )


class HybridGraphRAGEmbedder(Embedder):
    """
    Embedder that uses different models for different content types:
    - CodeBERT for Python code
    - SentenceTransformer for descriptions AND relationship descriptions

    Fulltext search is handled by Neo4j Lucene indexes (not embedded here).
    See _docs/FULLTEXT_MIGRATION.md for details.
    """

    def __init__(
        self,
        code_model: EmbeddingModel = EmbeddingModel.CODEBERT_PY,
        sentence_model: EmbeddingModel = EmbeddingModel.SENTENCE_MPNET,
        max_length: int = 512,
    ):
        """
        Initialize the embedder with different models

        Args:
            code_model: HuggingFace model name for code embedding (default: CodeBERT, 768 dims)
            sentence_model: SentenceTransformers model name for descriptions (default: MPNet, 768 dims)
            max_length: Maximum sequence length for tokenization
        """
        self.max_length = max_length

        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

        print(f"\n{'='*60}")
        print(f"[DEVICE] Using: {self.device}")
        if torch.cuda.is_available():
            print(f"[GPU] {torch.cuda.get_device_name(0)}")
            print(
                f"[GPU] Memory: {torch.cuda.get_device_properties(0).total_memory / 1e9:.1f} GB"
            )
        else:
            print("[WARNING] CUDA not available, using CPU (this will be slow)")
            print("[TIP] Check CUDA installation and drivers")
        print(f"{'='*60}\n")

        import time

        start = time.time()

        print("[LOADING] CodeBERT model...")
        self.codebert_tokenizer = AutoTokenizer.from_pretrained(code_model)
        self.codebert_model = AutoModel.from_pretrained(code_model)
        self.codebert_model.to(self.device)
        self.codebert_model.eval()
        codebert_time = time.time() - start
        print(f"[PERF] CodeBERT loaded in {codebert_time:.2f}s")

        start = time.time()
        print("[LOADING] SentenceTransformer model...")
        self.sentence_model = SentenceTransformer(
            sentence_model, device=str(self.device)
        )
        sentence_time = time.time() - start
        print(f"[PERF] SentenceTransformer loaded in {sentence_time:.2f}s")

        print(
            f"[SUCCESS] All models loaded ({codebert_time + sentence_time:.2f}s total)\n"
        )

    def get_metadata(self) -> EmbedderMetadata:
        """
        Collect comprehensive metadata about the embedding process.

        Returns metadata after embeddings have been generated, including:
        - Model information (names, dimensions)
        - Embedding counts (by type, modality, node type)
        - Coverage statistics
        - Text/token processing stats
        - Performance metrics
        """

        if not hasattr(self, "_last_result"):
            # Return basic metadata if no embeddings generated yet
            return EmbedderMetadata(
                component_name=self.__class__.__name__,
                component_type="embedder",
                config={
                    "code_model": str(
                        self.codebert_model.config.name_or_path
                        if hasattr(self.codebert_model, "config")
                        else "unknown"
                    ),
                    "description_model": str(
                        self.sentence_model._model_config.get("name", "unknown")
                        if hasattr(self.sentence_model, "_model_config")
                        else "unknown"
                    ),
                    "max_length": self.max_length,
                    "device": str(self.device),
                },
                device=str(self.device),
                max_sequence_length=self.max_length,
            )

        result = self._last_result

        # Calculate embedding dimensions
        code_dim = (
            len(next(iter(result.code_embeddings.values())))
            if result.code_embeddings
            else 0
        )
        desc_dim = (
            len(next(iter(result.description_embeddings.values())))
            if result.description_embeddings
            else 0
        )
        rel_dim = (
            len(next(iter(result.relationship_embeddings.values())))
            if result.relationship_embeddings
            else 0
        )

        # Count embeddings by modality and node type
        embeddings_by_modality = {}
        embeddings_by_node_type = {}

        for node_id, meta in result.embedding_metadata.items():
            modality = meta.get(NodeModality.dictkey(), "unknown")
            node_type = meta.get(NodeType.dictkey(), "unknown")

            embeddings_by_modality[modality] = (
                embeddings_by_modality.get(modality, 0) + 1
            )
            embeddings_by_node_type[node_type] = (
                embeddings_by_node_type.get(node_type, 0) + 1
            )

        # Calculate text statistics
        total_code_chars = sum(
            meta.get("code_length", 0) for meta in result.embedding_metadata.values()
        )
        total_desc_chars = sum(
            meta.get("description_length", 0)
            for meta in result.embedding_metadata.values()
        )

        code_lengths = [
            meta.get("code_length", 0)
            for meta in result.embedding_metadata.values()
            if meta.get("code_length", 0) > 0
        ]
        desc_lengths = [
            meta.get("description_length", 0)
            for meta in result.embedding_metadata.values()
            if meta.get("description_length", 0) > 0
        ]

        avg_code_length = sum(code_lengths) / len(code_lengths) if code_lengths else 0.0
        avg_description_length = (
            sum(desc_lengths) / len(desc_lengths) if desc_lengths else 0.0
        )

        # Calculate coverage percentages
        nodes_with_code = sum(
            1
            for meta in result.embedding_metadata.values()
            if meta.get("has_code_embedding", False)
        )
        nodes_with_content = sum(
            1
            for meta in result.embedding_metadata.values()
            if meta.get("has_text_embedding", False)
        )
        nodes_with_desc = sum(
            1
            for meta in result.embedding_metadata.values()
            if meta.get("has_description_embedding", False)
        )

        total_nodes = result.total_nodes or 1  # Avoid division by zero
        total_rels = result.total_relationships or 1

        p = 100

        code_coverage = (nodes_with_code / total_nodes) * p
        content_coverage = (nodes_with_content / total_nodes) * p
        desc_coverage = (nodes_with_desc / total_nodes) * p
        rel_coverage = (
            (len(result.relationship_embeddings) / total_rels) * p
            if total_rels > 0
            else 0.0
        )

        # Get model names
        code_model_name = str(
            self.codebert_model.config.name_or_path
            if hasattr(self.codebert_model, "config")
            else "unknown"
        )
        desc_model_name = str(
            self.sentence_model._model_config.get("name", "unknown")
            if hasattr(self.sentence_model, "_model_config")
            else "unknown"
        )

        return EmbedderMetadata(
            component_name=self.__class__.__name__,
            component_type="embedder",
            config={
                "code_model": code_model_name,
                "description_model": desc_model_name,
                "max_length": self.max_length,
                "device": str(self.device),
                "batch_size": 32,
                "fulltext_search": "neo4j_lucene",  # Fulltext handled by Neo4j
            },
            # Model information
            model_name=f"CodeBERT + {desc_model_name}",
            code_model=code_model_name,
            description_model=desc_model_name,
            text_embedding_dimension=max(code_dim, desc_dim, rel_dim),
            code_embedding_dimension=code_dim,
            description_embedding_dimension=desc_dim,
            relationship_embedding_dimension=rel_dim,
            # Embedding counts (dense only, fulltext handled by Neo4j)
            total_embeddings_created=(
                len(result.code_embeddings)
                + len(result.text_embeddings)
                + len(result.description_embeddings)
                + len(result.relationship_embeddings)
            ),
            total_code_embeddings=len(result.code_embeddings),
            total_text_embeddings=len(result.text_embeddings),
            total_description_embeddings=len(result.description_embeddings),
            total_relationship_embeddings=len(result.relationship_embeddings),
            # Embeddings by category
            embeddings_by_modality=embeddings_by_modality,
            embeddings_by_node_type=embeddings_by_node_type,
            # Text statistics
            total_tokens_processed=0,
            total_code_chars=total_code_chars,
            total_description_chars=total_desc_chars,
            avg_code_length=avg_code_length,
            avg_description_length=avg_description_length,
            # Coverage metrics
            embedding_coverage={
                "code": code_coverage,
                "content": content_coverage,
                "description": desc_coverage,
                "relationships": rel_coverage,
                "fulltext": "neo4j_lucene_indexes",
            },
            nodes_with_code_embedding_percent=code_coverage,
            nodes_with_text_embedding_percent=content_coverage,
            nodes_with_description_embedding_percent=desc_coverage,
            relationships_with_embedding_percent=rel_coverage,
            # Device and performance
            device=str(self.device),
            batch_size=32,
            max_sequence_length=self.max_length,
        )

    def embed_code(self, code_texts: List[str]) -> Dict[str, np.ndarray]:
        """Embed code using CodeBERT"""

        embeddings = {}

        print(f"Embedding {len(code_texts)} code samples with CodeBERT...")

        for i, (node_id, code) in enumerate(code_texts):
            inputs = self.codebert_tokenizer(
                code,
                truncation=True,
                padding=True,
                max_length=self.max_length,
                return_tensors="pt",
            )

            # Move to device
            inputs = {k: v.to(self.device) for k, v in inputs.items()}

            # Generate embedding
            with torch.no_grad():
                outputs = self.codebert_model(**inputs)
                # Use CLS token embedding
                embedding = outputs.last_hidden_state[:, 0, :].cpu().numpy()
                embeddings[node_id] = embedding.flatten()

        print(" Code embedding completed")
        return embeddings

    def _embed_descriptions(self, descriptions: List[tuple]) -> Dict[str, np.ndarray]:
        """Embed descriptions using SentenceTransformer"""

        print(f"Embedding {len(descriptions)} descriptions with SentenceTransformer...")

        node_ids = [item[0] for item in descriptions]
        texts = [item[1] for item in descriptions]

        # Batch encode
        embeddings_array = self.sentence_model.encode(
            texts, batch_size=32, show_progress_bar=True
        )

        embeddings = {}
        for node_id, embedding in zip(node_ids, embeddings_array):
            embeddings[node_id] = embedding

        print(" Description embedding completed")
        return embeddings

    def _embed_relationships(self, relationships: List[tuple]) -> Dict[str, np.ndarray]:
        """Embed relationship descriptions using SentenceTransformer

        Args:
            relationships: List of (rel_id, description) tuples

        Returns:
            Dictionary mapping relationship IDs to embeddings
        """

        print(
            f"Embedding {len(relationships)} relationship descriptions with SentenceTransformer..."
        )

        rel_ids = [item[0] for item in relationships]
        texts = [item[1] for item in relationships]

        # Batch encode
        embeddings_array = self.sentence_model.encode(
            texts, batch_size=32, show_progress_bar=True
        )

        embeddings = {}
        for rel_id, embedding in zip(rel_ids, embeddings_array):
            embeddings[rel_id] = embedding

        print(" Relationship embedding completed")
        return embeddings

    # pylint: disable=redefined-builtin
    def run(self, input: HybridRAGPreprocessResult) -> HybridRAGEmbeddingResult:
        """
        Run the embedding pipeline on preprocessed data.

        Generates dense embeddings only. Fulltext search is handled by
        Neo4j Lucene indexes created during ingestion.

        Args:
            input: Results from src.preprocessing step

        Returns:
            HybridRAGEmbeddingResult with all embeddings
        """

        print("Starting hybrid graph RAG embedding...")

        if not nodes_relations_file.exists():
            raise FileNotFoundError(
                f"Embeddings data not found at {nodes_relations_file}"
            )

        with open(nodes_relations_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        print(f"Loaded {len(data)} nodes for embedding")

        code_texts = []
        content_texts = []  # For Documentation/Example content
        description_texts = []
        relationship_texts = []
        total_relationships = 0

        for node_id, node_data in data.items():
            node_type = node_data.get(NodeType.dictkey())

            # Check if this is a code node (embed with CodeBERT)
            if (
                node_type
                in [
                    NodeType.CLASS.value,
                    NodeType.METHOD.value,
                    NodeType.FUNCTION.value,
                    NodeType.CODE_EXAMPLE.value,
                ]
                and FieldKey.CONTENT.value in node_data
            ):
                code_texts.append((node_id, node_data[FieldKey.CONTENT.value]))

            # Check if this is a text-based content node (Documentation, Example, etc.)
            # Embed content with SentenceTransformer
            elif (
                node_type in [NodeType.DOCUMENTATION.value, NodeType.EXAMPLE.value]
                and FieldKey.CONTENT.value in node_data
                and node_data[FieldKey.CONTENT.value]
            ):
                content_texts.append((node_id, node_data[FieldKey.CONTENT.value]))

            # Extract node descriptions (for all nodes that have them)
            if (
                FieldKey.DESCRIPTION.value in node_data
                and node_data[FieldKey.DESCRIPTION.value]
            ):
                description_texts.append(
                    (node_id, node_data[FieldKey.DESCRIPTION.value])
                )

            # NOTE: Relationship embeddings disabled - not used in experiments
            # Extract relationship descriptions (NEW)
            # if Relationship.plural_key() in node_data:
            #     relationships = node_data[Relationship.plural_key()]
            #     total_relationships += len(relationships)
            #
            #     for rel in relationships:
            #         # Create unique relationship ID: source_node -> target_node
            #         rel_id = f"{node_id}->{rel.get('target_id', 'unknown')}"
            #
            #         # Check if relationship has a description in metadata
            #         metadata = rel.get("metadata", {})
            #         if "description" in metadata and metadata["description"]:
            #             relationship_texts.append((rel_id, metadata["description"]))

            # Count relationships without extracting embeddings
            if Relationship.plural_key() in node_data:
                total_relationships += len(node_data[Relationship.plural_key()])

        print(
            f"Found {len(code_texts)} code items (CLASS, METHOD, FUNCTION, CODE_EXAMPLE), "
            f"{len(content_texts)} content items (DOCUMENTATION, EXAMPLE, TUTORIAL_SECTION), "
            f"{len(description_texts)} text items (descriptions)"
            # NOTE: Relationship embeddings disabled
            # f"and {len(relationship_texts)} relationship descriptions"
        )

        # Generate dense embeddings
        print("\n1. Generating code embeddings...")
        code_embeddings = self.embed_code(code_texts) if code_texts else {}

        if not code_embeddings:
            print("  (!) Warning: No code embeddings were generated.")

        print("\n2. Generating content embeddings...")
        text_embeddings = (
            self._embed_descriptions(content_texts) if content_texts else {}
        )

        if not text_embeddings:
            print("  (!) Warning: No content embeddings were generated.")

        print("\n3. Generating description embeddings...")
        description_embeddings = (
            self._embed_descriptions(description_texts) if description_texts else {}
        )

        if not description_embeddings:
            print("  (!) Warning: No description embeddings were generated.")

        # NOTE: Relationship embeddings disabled - not used in experiments
        # print("\n4. Generating relationship embeddings...")
        # relationship_embeddings = (
        #     self._embed_relationships(relationship_texts) if relationship_texts else {}
        # )
        #
        # if not relationship_embeddings:
        #     print("  (!) Warning: No relationship embeddings were generated.")
        relationship_embeddings = {}  # Empty dict for interface compatibility
        print(
            "\n4. Relationship embeddings: SKIPPED (disabled - not used in experiments)"
        )

        print("\n   Fulltext search will be handled by Neo4j Lucene indexes")

        rel_count_str = f"{Relationship.plural_key()}_count"

        embedding_metadata = {}
        for node_id, node_data in data.items():
            rel_count = len(node_data.get(Relationship.plural_key(), []))
            embedding_metadata[node_id] = {
                "has_code_embedding": node_id in code_embeddings,
                "has_text_embedding": node_id in text_embeddings,
                "has_description_embedding": node_id in description_embeddings,
                "code_length": len(node_data.get(FieldKey.CONTENT.value, "")),
                "description_length": len(
                    node_data.get(FieldKey.DESCRIPTION.value, "")
                ),
                rel_count_str: rel_count,
                "relationships_count": rel_count,
                NodeModality.dictkey(): node_data.get(NodeModality.dictkey()),
                NodeType.dictkey(): node_data.get(NodeType.dictkey()),
            }

        result = HybridRAGEmbeddingResult(
            code_embeddings=code_embeddings,
            text_embeddings=text_embeddings,
            description_embeddings=description_embeddings,
            relationship_embeddings=relationship_embeddings,  # Always empty
            embedding_metadata=embedding_metadata,
            total_nodes=len(data),
            total_relationships=total_relationships,
        )

        # Store result for metadata collection
        self._last_result = result

        result.show()

        return result
