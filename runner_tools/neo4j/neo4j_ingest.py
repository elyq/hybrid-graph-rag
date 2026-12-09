"""
Neo4j Ingestion Script

Ingests preprocessed graph data into Neo4j database.
Run this after preprocessing to populate Neo4j.

Dense embeddings are loaded from .npy files and stored as node properties.
Fulltext search uses Neo4j Lucene indexes (created during ingestion).

Usage:
    python runner_tools/neo4j_ingest.py [--clear]
"""

import sys
import numpy as np

from pathlib import Path
from src._global.constants.pipeline_types import PipelineType
from src._global.constants.paths import Paths, NODES_RELATIONS_FILE
from src.pipelines.d_hybrid_graph_rag.graph_store.neo4j_store import (
    Neo4jGraphStore,
    Neo4jConfig,
)
from src.pipelines.d_hybrid_graph_rag.constants.neo4j_config import Neo4jDefaults


sys.path.insert(0, str(Path(__file__).parent.parent))


def ingest_to_neo4j(
    embeddings_path: Path = None,
    clear_existing: bool = True,
    config: Neo4jConfig = None,
) -> None:
    """
    Ingest graph data into Neo4j.

    Args:
        embeddings_path: Path to nodes_relations.json (default: hybrid_graph_rag output)
        clear_existing: Clear database before ingestion
        config: Neo4j configuration (default: from env or defaults)
    """
    if embeddings_path is None:
        embeddings_path = PipelineType.HYBRID_GRAPH_RAG.outpath() / NODES_RELATIONS_FILE

    if not embeddings_path.exists():
        print(f"(!) Embeddings file not found: {embeddings_path}")
        print("   Run preprocessing first: python -m src.main -r hg")
        sys.exit(1)

    print("=" * 70)
    print("Neo4j Graph Ingestion")
    print("=" * 70)

    print("> Loading dense embedding files...")
    code_embeddings = None
    text_embeddings = None
    description_embeddings = None
    # NOTE: Relationship embeddings disabled - not used in experiments (see query_strategy.py)
    # relationship_embeddings = None

    vectors_dir = Paths.VECTORS.into() / PipelineType.HYBRID_GRAPH_RAG.value
    code_emb_file = vectors_dir / "code_embeddings.npy"
    text_emb_file = vectors_dir / "text_embeddings.npy"
    desc_emb_file = vectors_dir / "description_embeddings.npy"
    # rel_emb_file = vectors_dir / "relationship_embeddings.npy"

    if text_emb_file.exists():
        text_embeddings = np.load(text_emb_file, allow_pickle=True).item()
        print(f"   ✓ Loaded {len(text_embeddings)} content embeddings")

    if code_emb_file.exists():
        code_embeddings = np.load(code_emb_file, allow_pickle=True).item()
        print(f"   ✓ Loaded {len(code_embeddings)} code embeddings")

    if desc_emb_file.exists():
        description_embeddings = np.load(desc_emb_file, allow_pickle=True).item()
        print(f"   ✓ Loaded {len(description_embeddings)} description embeddings")

    if not (code_embeddings or description_embeddings):
        print("   (!) **Critical** : NO embeddings found at all")

    print("> Fulltext search will use Neo4j Lucene indexes (created during ingestion)")

    with Neo4jGraphStore(config) as store:
        stats = store.ingest_from_json(
            embeddings_path=embeddings_path,
            code_embeddings=code_embeddings or {},
            text_embeddings=text_embeddings or {},
            description_embeddings=description_embeddings or {},
            # NOTE: Relationship embeddings disabled - not used in experiments
            relationship_embeddings={},
            batch_size=Neo4jDefaults.BATCH_SIZE_NODES.value,
            clear_existing=clear_existing,
        )

    print("✓ Ingestion successful!")
    print("=" * 70)


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Ingest graph data into Neo4j")
    parser.add_argument(
        "--embeddings",
        type=Path,
        help="Path to nodes_relations.json (default: _output/hybrid_graph_rag/nodes_relations.json)",
    )
    parser.add_argument(
        "--no-clear",
        action="store_true",
        help="Don't clear existing data (append mode)",
    )
    parser.add_argument(
        "--uri",
        default="bolt://localhost:7687",
        help="Neo4j URI (default: bolt://localhost:7687)",
    )
    parser.add_argument(
        "--username", default="neo4j", help="Neo4j username (default: neo4j)"
    )
    parser.add_argument(
        "--password", default="security", help="Neo4j password (default: security)"
    )

    args = parser.parse_args()

    config = Neo4jConfig(uri=args.uri, username=args.username, password=args.password)

    ingest_to_neo4j(
        embeddings_path=args.embeddings, clear_existing=not args.no_clear, config=config
    )


if __name__ == "__main__":
    main()
