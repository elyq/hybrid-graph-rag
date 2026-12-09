"""
Neo4j Graph Store for PyCRAM RAG System

Manages graph data in Neo4j database:
- Ingestion from nodes_relations.json
- Query interface for RAG retrieval
- Visualization via Neo4j Browser
- Graph analysis and metrics

Embedding Strategy:
==================
This system uses TWO different embedding models for different content types:

1. **CodeBERT** (768D) - For code content:
   - Node property: `code_embedding`
   - Applied to: CLASS, METHOD, FUNCTION, CODE_EXAMPLE nodes
   - Captures structural/syntactic patterns in Python code

2. **Sentence Transformer (all-mpnet-base-v2)** - For text content:
   - Node properties:
     * `text_embedding` (for DOCUMENTATION, EXAMPLE nodes)
     * `description_embedding` (for ALL node types)
   - Relationship property: `description_embedding` (for ALL relationship types)
   - Captures semantic meaning in natural language

3. **Lucene Fulltext Indexes** - For keyword/term search:
   - Indexes: node_content_fulltext, node_description_fulltext, node_name_fulltext
   - Uses Neo4j's built-in Lucene TF-IDF scoring
   - See _docs/FULLTEXT_MIGRATION.md for details

Vector Indexes:
- Type-specific node indexes for each NodeType label
- Type-specific relationship indexes for each RelationType
- No generic indexes (Neo4j limitation - requires explicit type patterns)
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Any
import json

import numpy as np
from neo4j import GraphDatabase, Driver
from neo4j.exceptions import ServiceUnavailable
from neo4j_graphrag.indexes import create_vector_index

from ..constants.nodes_rel_types import NodeType, RelationType
from ..constants.neo4j_config import Neo4jDefaults, Neo4jEnvVars, VectorIndexConfig


# ==============================================================================
# CONFIGURATION


@dataclass
class Neo4jConfig:
    """Neo4j connection configuration."""

    uri: str = Neo4jDefaults.URI.value
    username: str = Neo4jDefaults.USERNAME.value
    password: str = Neo4jDefaults.PASSWORD.value
    database: str = Neo4jDefaults.DATABASE.value

    @classmethod
    def from_env(cls) -> "Neo4jConfig":
        """Load configuration from environment variables."""
        import os

        return cls(
            uri=os.getenv(Neo4jEnvVars.URI.value, Neo4jDefaults.URI.value),
            username=os.getenv(
                Neo4jEnvVars.USERNAME.value, Neo4jDefaults.USERNAME.value
            ),
            password=os.getenv(
                Neo4jEnvVars.PASSWORD.value, Neo4jDefaults.PASSWORD.value
            ),
            database=os.getenv(
                Neo4jEnvVars.DATABASE.value, Neo4jDefaults.DATABASE.value
            ),
        )


# ==============================================================================
# NEO4J GRAPH STORE


class Neo4jGraphStore:
    """
    Neo4j-backed graph store for PyCRAM RAG system.

    Features:
    - Efficient graph storage and retrieval
    - Complex Cypher queries for RAG
    - Built-in visualization
    - Graph algorithm support

    Node Labels:
    - Each node has a single NodeType-specific label (no generic base label):
      * CLASS, METHOD, FUNCTION (code nodes)
      * DOCUMENTATION, TUTORIALSECTION, (DOCUMENTATIONSECTION-excluded right now) (text nodes)
      * CODEEXAMPLE, INTERACTIVEEXAMPLE (example nodes)
      * MODULE, CONCEPT, EXAMPLE (structural nodes)
    - Clean visualization: each NodeType gets its own color in Neo4j Browser
    - Labels enable type-specific queries: MATCH (c:CLASS) WHERE ...
    """

    def __init__(self, config: Optional[Neo4jConfig] = None):
        self.config = config or Neo4jConfig()
        self.driver: Optional[Driver] = None

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def connect(self) -> None:
        """Establish connection to Neo4j database."""
        try:
            print(f"Connecting to Neo4j...")
            print(f"   URI:      {self.config.uri}")
            print(f"   Username: {self.config.username}")
            print(f"   Password: {'*' * len(self.config.password)}")
            print(f"   Database: {self.config.database}")

            self.driver = GraphDatabase.driver(
                self.config.uri, auth=(self.config.username, self.config.password)
            )
            # Verify connectivity
            self.driver.verify_connectivity()
            print(f" Connected to Neo4j at {self.config.uri}")
        except ServiceUnavailable as e:
            raise ConnectionError(
                f"Failed to connect to Neo4j at {self.config.uri}. "
                f"Is Neo4j running? Error: {e}"
            ) from e

    def close(self) -> None:
        """Close Neo4j connection."""
        if self.driver:
            self.driver.close()
            print(" Closed Neo4j connection")

    # ==========================================================================
    # QUERY EXECUTION

    def query(
        self, cypher: str, parameters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Execute a Cypher query and return results as list of dictionaries.

        Args:
            cypher: Cypher query string
            parameters: Optional query parameters

        Returns:
            List of result records as dictionaries
        """
        if not self.driver:
            raise RuntimeError("Not connected to Neo4j. Call connect() first.")

        with self.driver.session(database=self.config.database) as session:
            result = session.run(cypher, parameters or {})
            return [dict(record) for record in result]

    # ==========================================================================
    # DATABASE MANAGEMENT

    def clear_database(self) -> None:
        """Clear all nodes, relationships, indexes, and constraints from the database."""
        with self.driver.session(database=self.config.database) as session:
            print("Clearing existing graph data...")

            # Drop all indexes (including vector indexes)
            print("   Dropping indexes...")
            indexes_result = session.run("SHOW INDEXES")

            vector_count = 0
            regular_count = 0

            for record in indexes_result:
                index_name = record.get("name")
                index_type = record.get("type", "")

                if index_name:
                    try:
                        session.run(f"DROP INDEX {index_name} IF EXISTS")

                        # Track what we're dropping
                        if "VECTOR" in str(index_type).upper():
                            vector_count += 1
                        else:
                            regular_count += 1

                    except Exception as e:
                        print(f"   (!)  Failed to drop index {index_name}: {e}")

            if vector_count > 0:
                print(f"    Dropped {vector_count} vector indexes")
            if regular_count > 0:
                print(f"    Dropped {regular_count} regular indexes")

            # Drop all constraints
            print("   Dropping constraints...")
            constraints_result = session.run("SHOW CONSTRAINTS")
            constraint_count = 0

            for record in constraints_result:
                constraint_name = record.get("name")
                if constraint_name:
                    try:
                        session.run(f"DROP CONSTRAINT {constraint_name} IF EXISTS")
                        constraint_count += 1
                    except Exception as e:
                        print(
                            f"   (!)  Failed to drop constraint {constraint_name}: {e}"
                        )

            if constraint_count > 0:
                print(f"    Dropped {constraint_count} constraints")

            # Delete all nodes and relationships
            print("   Deleting all nodes and relationships...")
            result = session.run("MATCH (n) DETACH DELETE n")
            summary = result.consume()

            print(f"    Database completely cleared")

    def drop_vector_indexes(self) -> None:
        """
        Drop all vector indexes from the database.

        Useful for re-creating vector indexes with different configurations
        without clearing the entire database.
        """
        with self.driver.session(database=self.config.database) as session:
            print("Dropping vector indexes...")

            indexes_result = session.run("SHOW INDEXES WHERE type = 'VECTOR'")

            dropped_count = 0
            for record in indexes_result:
                index_name = record.get("name")
                if index_name:
                    try:
                        session.run(f"DROP INDEX {index_name} IF EXISTS")
                        dropped_count += 1
                        print(f"    Dropped {index_name}")
                    except Exception as e:
                        print(f"   (!)  Failed to drop {index_name}: {e}")

            if dropped_count > 0:
                print(f"    Dropped {dropped_count} vector indexes")
            else:
                print("   No vector indexes found to drop")

    def create_indexes(self) -> None:
        """
        Create indexes for optimal query performance.

        Creates indexes on commonly queried fields:
        - id: Primary lookup key
        - name: Text search and filtering
        - type/modality: Node categorization
        - file_path: Source code location queries
        - content/description: Full-text search

        Note: Sparse BM25 embeddings (sparse_name, sparse_type, etc.) are stored
        as properties but don't need indexes - they're computed at query time.
        """
        with self.driver.session(database=self.config.database) as session:
            print(" Creating indexes...")

            indexes = []

            # Add indexes for each NodeType label
            for node_type in NodeType:
                label = self._nodetype_to_label(node_type.value)
                indexes.extend(
                    [
                        f"CREATE INDEX {label.lower()}_id_index IF NOT EXISTS FOR (n:{label}) ON (n.id)",
                        f"CREATE INDEX {label.lower()}_name_index IF NOT EXISTS FOR (n:{label}) ON (n.name)",
                        f"CREATE INDEX {label.lower()}_type_index IF NOT EXISTS FOR (n:{label}) ON (n.type)",
                        f"CREATE INDEX {label.lower()}_modality_index IF NOT EXISTS FOR (n:{label}) ON (n.modality)",
                        f"CREATE INDEX {label.lower()}_filepath_index IF NOT EXISTS FOR (n:{label}) ON (n.file_path)",
                        f"CREATE FULLTEXT INDEX {label.lower()}_content_fulltext IF NOT EXISTS FOR (n:{label}) ON EACH [n.content, n.description]",
                    ]
                )

            for idx_query in indexes:
                try:
                    session.run(idx_query)
                except Exception as e:
                    # Silently skip if index already exists or field not present
                    pass

            print("    Indexes created")

    def create_vector_indexes(self) -> None:
        """
        Create vector indexes for embedding-based similarity search.

        Creates separate indexes for each node type with embeddings.
        Neo4j requires specific labels for vector indexes (no generic patterns).
        Uses neo4j-graphrag's create_vector_index API for proper index creation.
        """

        print("\nCreating vector indexes...")

        text_emb_model = VectorIndexConfig.SENTENCE_MPNET_DIM
        code_emb_model = VectorIndexConfig.CODEBERT_DIM

        # Code embedding indexes - one per code node type
        code_node_types = [
            NodeType.CLASS,
            NodeType.METHOD,
            NodeType.FUNCTION,
            NodeType.CODE_EXAMPLE,
        ]

        code_indexes_created = 0
        for node_type in code_node_types:
            label = self._nodetype_to_label(node_type.value)
            index_name = f"{label.lower()}_code_embedding_index"

            print(f"   Creating index: {index_name} for label: {label}")

            try:
                create_vector_index(
                    driver=self.driver,
                    name=index_name,
                    label=label,
                    embedding_property="code_embedding",
                    dimensions=VectorIndexConfig.CODEBERT_DIM.value,
                    similarity_fn=VectorIndexConfig.SIMILARITY_COSINE.value,
                    fail_if_exists=False,
                    neo4j_database=self.config.database,
                )
                code_indexes_created += 1
            except Exception as e:
                print(f"   (!)  Failed to create {index_name}: {e}")

        if code_indexes_created > 0:
            print(
                f"    Created {code_indexes_created} code vector indexes ({code_emb_model.value}D)"
            )

        # Content embedding indexes - for text-based content nodes
        content_node_types = [
            NodeType.DOCUMENTATION,
            NodeType.EXAMPLE,
        ]

        text_indexes_created = 0
        for node_type in content_node_types:
            label = self._nodetype_to_label(node_type.value)
            index_name = f"{label.lower()}_text_embedding_index"

            print(f"   Creating index: {index_name} for label: {label}")

            try:
                create_vector_index(
                    driver=self.driver,
                    name=index_name,
                    label=label,
                    embedding_property="text_embedding",
                    dimensions=text_emb_model.value,
                    similarity_fn=VectorIndexConfig.SIMILARITY_COSINE.value,
                    fail_if_exists=False,
                    neo4j_database=self.config.database,
                )
                text_indexes_created += 1
            except Exception as e:
                print(f"   (!)  Failed to create {index_name}: {e}")

        if text_indexes_created > 0:
            print(
                f"    Created {text_indexes_created} text vector indexes ({text_emb_model.value}D)"
            )

        # Description embedding indexes - one per node type
        desc_indexes_created = 0
        for node_type in NodeType:
            label = self._nodetype_to_label(node_type.value)
            index_name = f"{label.lower()}_description_embedding_index"

            print(f"   Creating index: {index_name} for label: {label}")

            try:
                create_vector_index(
                    driver=self.driver,
                    name=index_name,
                    label=label,
                    embedding_property="description_embedding",
                    dimensions=text_emb_model.value,
                    similarity_fn=VectorIndexConfig.SIMILARITY_COSINE.value,
                    fail_if_exists=False,
                    neo4j_database=self.config.database,
                )
                desc_indexes_created += 1
            except Exception as e:
                print(f"   (!)  Failed to create {index_name}: {e}")

        if desc_indexes_created > 0:
            print(
                f"    Created {desc_indexes_created} description vector indexes ({text_emb_model.value}D)"
            )

        print("    Node vector indexes creation complete")
        print("  -- Relationship vector indexes disabled (not used in experiments)")

    def create_relationship_vector_indexes(self) -> None:
        """
        Create vector indexes for relationship embeddings.

        NOTE: DISABLED - Relationship embeddings are not used in experiments.
        The RELATIONSHIP_SIMILARITY query strategy exists but is rarely/never called.
        Keeping this code commented out for potential future use.

        Must be called AFTER relationships are ingested into the database,
        since it queries existing relationship types to create type-specific indexes.
        Creates both type-specific and a generic index for all relationships.

        Relationship descriptions are ALWAYS text-based, so they use Sentence Transformer
        embeddings (SENTENCE_MPNET_DIM = 384D), never CodeBERT.
        """
        # NOTE: Relationship vector indexes disabled - not used in experiments
        print(
            "> Skipping relationship vector indexes (disabled - not used in experiments)"
        )
        return

    def create_fulltext_indexes(self) -> None:
        """
        Create Lucene-based fulltext indexes for keyword/term search.

        Neo4j's native fulltext indexes.
        Uses TF-IDF scoring via Lucene for efficient keyword matching.

        Indexes created:
        1. node_content_fulltext - Content field for code and documentation nodes
        2. node_description_fulltext - Description field for all node types
        3. node_name_fulltext - Name field for identifier matching
        4. rel_description_fulltext - Relationship descriptions for concept links

        See _docs/FULLTEXT_MIGRATION.md for migration details.
        """
        with self.driver.session(database=self.config.database) as session:
            print("> Creating fulltext indexes (Lucene TF-IDF)...")

            fulltext_indexes_created = 0

            # 1. Content fulltext index (code + documentation)
            # Nodes with meaningful content: CLASS, METHOD, FUNCTION, CODE_EXAMPLE,
            # DOCUMENTATION, EXAMPLE, TUTORIAL_SECTION
            content_labels = [
                "CLASS",
                "METHOD",
                "FUNCTION",
                "CODEEXAMPLE",
                "DOCUMENTATION",
                "EXAMPLE",
                "TUTORIALSECTION",
            ]
            content_labels_str = "|".join(content_labels)

            try:
                session.run(
                    f"""
                    CREATE FULLTEXT INDEX node_content_fulltext IF NOT EXISTS
                    FOR (n:{content_labels_str})
                    ON EACH [n.content]
                """
                )
                fulltext_indexes_created += 1
                print("    Created node_content_fulltext")
            except Exception as e:
                print(f"   (!) Failed to create node_content_fulltext: {e}")

            # 2. Description fulltext index (all node types)
            all_labels = [self._nodetype_to_label(nt.value) for nt in NodeType]
            all_labels_str = "|".join(all_labels)

            try:
                session.run(
                    f"""
                    CREATE FULLTEXT INDEX node_description_fulltext IF NOT EXISTS
                    FOR (n:{all_labels_str})
                    ON EACH [n.description]
                """
                )
                fulltext_indexes_created += 1
                print("    Created node_description_fulltext")
            except Exception as e:
                print(f"   (!) Failed to create node_description_fulltext: {e}")

            # 3. Name fulltext index (for identifier matching)
            try:
                session.run(
                    f"""
                    CREATE FULLTEXT INDEX node_name_fulltext IF NOT EXISTS
                    FOR (n:{all_labels_str})
                    ON EACH [n.name]
                """
                )
                fulltext_indexes_created += 1
                print("    Created node_name_fulltext")
            except Exception as e:
                print(f"   (!) Failed to create node_name_fulltext: {e}")

            # 4. Relationship description fulltext index
            # Created for meaningful relationships that have descriptions
            meaningful_rel_types = [
                "DEFINES",
                "USES",
                "CALLS",
                "INHERITS",
                "HAS_CONCEPT",
            ]
            rel_types_str = "|".join(meaningful_rel_types)

            try:
                session.run(
                    f"""
                    CREATE FULLTEXT INDEX rel_description_fulltext IF NOT EXISTS
                    FOR ()-[r:{rel_types_str}]->()
                    ON EACH [r.description]
                """
                )
                fulltext_indexes_created += 1
                print("    Created rel_description_fulltext")
            except Exception as e:
                print(f"   (!) Failed to create rel_description_fulltext: {e}")

            print(f"    Created {fulltext_indexes_created} fulltext indexes")

    def create_constraints(self) -> None:
        """Create uniqueness constraints on node IDs for each NodeType label."""
        with self.driver.session(database=self.config.database) as session:
            print("> Creating constraints...")

            for node_type in NodeType:
                label = self._nodetype_to_label(node_type.value)
                try:
                    session.run(
                        f"CREATE CONSTRAINT {label.lower()}_id_unique IF NOT EXISTS "
                        f"FOR (n:{label}) REQUIRE n.id IS UNIQUE"
                    )
                except Exception as e:
                    # Silently skip if constraint already exists
                    pass

            print("    Uniqueness constraints created")

    # ==========================================================================
    # DATA INGESTION

    @staticmethod
    def _nodetype_to_label(node_type: str) -> str:
        """
        Convert NodeType value to Neo4j label format.

        Examples:
            'class' -> 'CLASS'
            'method' -> 'METHOD'
            'documentation' -> 'DOCUMENTATION'
            'interactive_example' -> 'INTERACTIVEEXAMPLE'
        """
        return node_type.upper().replace("_", "")

    @staticmethod
    def _is_meaningful_value(value: Any) -> bool:
        """
        Check if a value is meaningful enough to store in Neo4j.

        Filters out:
        - None/null values
        - Empty strings
        - Empty lists/dicts
        - JSON representations of empty structures: '[]', '{}', 'null'
        - Whitespace-only strings

        Args:
            value: The value to check

        Returns:
            True if the value is meaningful, False otherwise
        """
        if value is None:
            return False

        if isinstance(value, str):
            # Check for empty or whitespace-only strings
            if not value or not value.strip():
                return False
            # Check for JSON representations of empty structures
            stripped = value.strip()
            if stripped in ("[]", "{}", "null", '""', "''"):
                return False

        elif isinstance(value, (list, tuple)):
            # Empty sequences
            if len(value) == 0:
                return False

        elif isinstance(value, dict):
            # Empty dictionaries
            if len(value) == 0:
                return False

        return True

    def ingest_from_json(
        self,
        embeddings_path: Path,
        code_embeddings: Dict[str, np.ndarray],
        text_embeddings: Dict[str, np.ndarray],
        description_embeddings: Dict[str, np.ndarray],
        relationship_embeddings: Dict[str, np.ndarray],
        batch_size: int = 500,
        clear_existing: bool = True,
    ) -> Dict[str, int]:
        """
        Ingest graph data from nodes_relations.json.

        Dense embeddings are stored as node/relationship properties.
        Fulltext search is handled by Lucene indexes (not embeddings).

        Args:
            embeddings_path: Path to nodes_relations.json
            batch_size: Number of nodes/relationships per batch
            clear_existing: Clear database before ingestion
            code_embeddings: Code embeddings dict (CodeBERT)
            text_embeddings: Content embeddings dict for Documentation/Example
            description_embeddings: Description embeddings dict (Sentence Transformer)
            relationship_embeddings: Relationship description embeddings dict

        Returns:
            Statistics about ingestion (nodes_created, relationships_created)
        """
        if not embeddings_path.exists():
            raise FileNotFoundError(f"Embeddings file not found: {embeddings_path}")

        print(f"\n> Ingesting graph from {embeddings_path}...")

        with open(embeddings_path, "r", encoding="utf-8") as f:
            embeddings_data = json.load(f)
            print(f"   Loaded {len(embeddings_data)} nodes")

        if clear_existing:
            self.clear_database()

        self.create_indexes()
        self.create_constraints()
        self.create_vector_indexes()
        self.create_fulltext_indexes()  # Lucene TF-IDF indexes

        nodes_created = self._ingest_nodes(
            embeddings_data,
            batch_size,
            code_embeddings,
            text_embeddings,
            description_embeddings,
        )

        relationships_created = self._ingest_relationships(
            embeddings_data, batch_size, relationship_embeddings
        )

        self.create_relationship_vector_indexes()

        stats = {
            "nodes_created": nodes_created,
            "relationships_created": relationships_created,
        }

        print(f"\n Ingestion complete:")
        print(f"   - {nodes_created} nodes created")
        print(f"   - {relationships_created} relationships created")

        return stats

    def _ingest_nodes(
        self,
        embeddings_data: Dict,
        batch_size: int,
        code_embeddings: Dict[str, np.ndarray] = {},
        text_embeddings: Dict[str, np.ndarray] = {},
        description_embeddings: Dict[str, np.ndarray] = {},
    ) -> int:
        """
        Ingest nodes in batches with dynamic field handling.

        Automatically processes ALL fields from nodes_relations.json:
        - Excludes: 'relationships' (handled separately), 'embedding' (legacy)
        - Converts complex types (lists, dicts) to JSON strings for Neo4j compatibility
        - Ensures 'id' is always set (fallback to node_id key)
        - Adds code_embedding, text_embedding, description_embedding if available

        Fulltext search is handled by Lucene indexes, not embeddings.
        """
        print("   > Ingesting nodes, please wait...")

        EXCLUDED_FIELDS = {
            "relationships",
            "embedding",
            "dense_embedding",
            "sparse_embedding",  # No longer used - fulltext indexes instead
        }

        nodes = []
        for node_id, node_data in embeddings_data.items():
            props = {}

            # Always ensure 'id' exists (use explicit 'id' field or fallback to node_id key)
            props["id"] = node_data.get("id", node_id)

            # Add dense embeddings if available
            if node_id in code_embeddings:
                props["code_embedding"] = code_embeddings[node_id].tolist()
            if node_id in text_embeddings:
                props["text_embedding"] = text_embeddings[node_id].tolist()
            if node_id in description_embeddings:
                props["description_embedding"] = description_embeddings[
                    node_id
                ].tolist()

            # Dynamically add ALL other fields from node_data
            for field, value in node_data.items():
                if field in EXCLUDED_FIELDS:
                    continue

                # Skip empty/meaningless values
                if not self._is_meaningful_value(value):
                    continue

                # Handle different value types for Neo4j compatibility
                if isinstance(value, (list, tuple, dict)):
                    # Convert complex types to JSON strings (and verify still meaningful)
                    json_str = json.dumps(value)
                    if self._is_meaningful_value(json_str):
                        props[field] = json_str
                elif isinstance(value, (str, int, float, bool)):
                    # Primitive types can be stored directly
                    props[field] = value
                else:
                    # Fallback: convert to string
                    str_value = str(value)
                    if self._is_meaningful_value(str_value):
                        props[field] = str_value

            nodes.append(props)

        # Batch insert with typed labels only (no generic 'Node' label)
        # Each node gets only its NodeType: [:CLASS], [:METHOD], [:DOCUMENTATION], etc.
        # This allows Neo4j Browser to automatically color nodes by their type
        total_created = 0
        with self.driver.session(database=self.config.database) as session:
            # Group nodes by type for efficient batch insertion
            nodes_by_type = {}
            for node in nodes:
                node_type = node.get("type", "unknown")
                if node_type not in nodes_by_type:
                    nodes_by_type[node_type] = []
                nodes_by_type[node_type].append(node)

            # Insert each type in batches
            for node_type, type_nodes in nodes_by_type.items():
                label = self._nodetype_to_label(node_type)

                for i in range(0, len(type_nodes), batch_size):
                    batch = type_nodes[i : i + batch_size]
                    result = session.run(
                        f"""
                        UNWIND $nodes AS node
                        CREATE (n:{label})
                        SET n = node
                        RETURN count(n) as created
                        """,
                        nodes=batch,
                    )
                    count = result.single()["created"]
                    total_created += count
                    print(f"      {total_created}/{len(nodes)} nodes created", end="\r")

        print(f"       {total_created} nodes created")

        # Clean up empty properties that exist across all nodes
        self._cleanup_empty_properties()

        return total_created

    def _cleanup_empty_properties(self) -> None:
        """
        Remove properties from nodes that are empty/meaningless across all instances.

        This cleans up the Neo4j Browser view by removing clutter from properties
        that were stored but contain no useful data.
        """
        print("   Cleaning up empty properties...")

        with self.driver.session(database=self.config.database) as session:
            # For each node type, find properties that are always empty
            for node_type in NodeType:
                label = self._nodetype_to_label(node_type.value)

                try:
                    # Get a sample node to check which properties exist
                    sample = session.run(f"MATCH (n:{label}) RETURN n LIMIT 1").single()

                    if not sample:
                        continue

                    node = dict(sample["n"])
                    properties_to_check = list(node.keys())

                    # Skip essential properties
                    essential_props = {
                        "id",
                        "type",
                        "name",
                        "modality",
                        "code_embedding",
                        "text_embedding",
                        "description_embedding",
                        "sparse_embedding",  # Document-based BM25 sparse embedding
                    }

                    for prop in properties_to_check:
                        if prop in essential_props:
                            continue

                        # Check if this property is empty/meaningless across all nodes
                        check_query = f"""
                        MATCH (n:{label})
                        WHERE n.{prop} IS NOT NULL
                        AND n.{prop} <> ''
                        AND n.{prop} <> '[]'
                        AND n.{prop} <> '{{}}'
                        AND n.{prop} <> 'null'
                        RETURN count(n) as meaningful_count
                        """

                        result = session.run(check_query)
                        meaningful_count = result.single()["meaningful_count"]

                        # If no nodes have meaningful values, remove the property
                        if meaningful_count == 0:
                            session.run(f"MATCH (n:{label}) REMOVE n.{prop}")
                            print(
                                f"       Removed empty property '{prop}' from {label} nodes"
                            )

                except Exception as e:
                    # Skip if there's an issue with this node type
                    pass

        print("    Property cleanup complete")

    def _ingest_relationships(
        self,
        embeddings_data: Dict,
        batch_size: int,
        relationship_embeddings: Dict[str, np.ndarray] = None,
    ) -> int:
        """Ingest relationships in batches with optional embeddings."""
        print("   🔗 Creating relationships, please wait again...")

        relationship_embeddings = relationship_embeddings or {}

        relationships = []
        for node_id, node_data in embeddings_data.items():
            # Extract relationships
            rels = node_data.get("relationships", [])
            if not isinstance(rels, list):
                continue

            for rel in rels:
                if not isinstance(rel, dict):
                    continue

                target_id = rel.get("target_id")
                if not target_id:
                    continue

                rel_id = f"{node_id}->{target_id}"
                rel_data = {
                    "source_id": node_id,
                    "target_id": target_id,
                    "type": rel.get(RelationType.dictkey(), "RELATES_TO"),
                    "weight": rel.get("weight", 1.0),
                }

                # Extract specific metadata fields as top-level properties
                # Neo4j doesn't support nested dicts, so we flatten important fields
                metadata = rel.get("metadata", {})
                if metadata:
                    # Description is the most important field
                    if "description" in metadata and self._is_meaningful_value(
                        metadata["description"]
                    ):
                        rel_data["description"] = metadata["description"]

                    # Convert entire metadata to JSON string for storage (if meaningful)
                    metadata_json = json.dumps(metadata)
                    if self._is_meaningful_value(metadata_json):
                        rel_data["metadata_json"] = metadata_json

                # Add embedding if available
                if rel_id in relationship_embeddings:
                    rel_data["description_embedding"] = relationship_embeddings[
                        rel_id
                    ].tolist()

                relationships.append(rel_data)

        print(f"      Found {len(relationships)} relationships to create")

        # Batch insert - group by relationship type for efficient creation
        total_created = 0
        with self.driver.session(database=self.config.database) as session:
            # Group relationships by type
            rels_by_type = {}
            for rel in relationships:
                rel_type = rel["type"]
                if rel_type not in rels_by_type:
                    rels_by_type[rel_type] = []
                rels_by_type[rel_type].append(rel)

            # Insert each type in batches
            for rel_type, type_rels in rels_by_type.items():
                # Convert to valid Neo4j relationship type (uppercase, no spaces)
                neo4j_type = rel_type.upper().replace(" ", "_").replace("-", "_")

                for i in range(0, len(type_rels), batch_size):
                    batch = type_rels[i : i + batch_size]

                    # Build dynamic properties for relationships
                    # Neo4j requires all properties to be primitive types or arrays
                    result = session.run(
                        f"""
                        UNWIND $rels AS rel
                        MATCH (source {{id: rel.source_id}})
                        MATCH (target {{id: rel.target_id}})
                        CREATE (source)-[r:{neo4j_type}]->(target)
                        SET r.weight = rel.weight
                        SET r.description_embedding = CASE WHEN rel.description_embedding IS NOT NULL THEN rel.description_embedding ELSE null END
                        SET r.description = CASE WHEN rel.description IS NOT NULL THEN rel.description ELSE null END
                        SET r.metadata_json = CASE WHEN rel.metadata_json IS NOT NULL THEN rel.metadata_json ELSE null END
                        RETURN count(r) as created
                        """,
                        rels=batch,
                    )
                    count = result.single()["created"]
                    total_created += count
                    print(
                        f"      {total_created}/{len(relationships)} relationships created",
                        end="\r",
                    )

        print(f"       {total_created} relationships created")

        # Clean up empty relationship properties
        self._cleanup_empty_relationship_properties()

        return total_created

    def _cleanup_empty_relationship_properties(self) -> None:
        """
        Remove properties from relationships that are empty/meaningless across all instances.
        """
        print("   Cleaning up empty relationship properties...")

        with self.driver.session(database=self.config.database) as session:
            # Get all relationship types
            rel_types_result = session.run(
                "MATCH ()-[r]->() RETURN DISTINCT type(r) as rel_type"
            )

            for record in rel_types_result:
                rel_type = record["rel_type"]

                try:
                    # Check for empty description properties
                    for prop in ["description", "metadata_json"]:
                        check_query = f"""
                        MATCH ()-[r:{rel_type}]->()
                        WHERE r.{prop} IS NOT NULL
                        AND r.{prop} <> ''
                        AND r.{prop} <> '[]'
                        AND r.{prop} <> '{{}}'
                        AND r.{prop} <> 'null'
                        RETURN count(r) as meaningful_count
                        """

                        result = session.run(check_query)
                        meaningful_count = result.single()["meaningful_count"]

                        # If no relationships have meaningful values, remove the property
                        if meaningful_count == 0:
                            session.run(f"MATCH ()-[r:{rel_type}]->() REMOVE r.{prop}")
                            print(
                                f"       Removed empty property '{prop}' from {rel_type} relationships"
                            )

                except Exception:
                    pass

        print("    Relationship property cleanup complete")

    # ==========================================================================
    # QUERY INTERFACE FOR RAG
    # ==========================================================================

    def get_node_by_id(self, node_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a single node by ID."""
        with self.driver.session(database=self.config.database) as session:
            result = session.run("MATCH (n {id: $id}) RETURN n", id=node_id)
            record = result.single()
            return dict(record["n"]) if record else None

    def get_neighbors(
        self,
        node_id: str,
        relationship_types: Optional[List[str]] = None,
        max_depth: int = 1,
    ) -> List[Dict[str, Any]]:
        """
        Get neighboring nodes connected to a given node.

        Args:
            node_id: Source node ID
            relationship_types: Filter by relationship types (None = all)
            max_depth: Maximum traversal depth
        """
        with self.driver.session(database=self.config.database) as session:
            if relationship_types:
                rel_filter = "|".join(f":{rt}" for rt in relationship_types)
                query = f"""
                MATCH (source {{id: $id}})-[r{rel_filter}*1..{max_depth}]-(neighbor)
                RETURN DISTINCT neighbor, r
                """
            else:
                query = f"""
                MATCH (source {{id: $id}})-[r*1..{max_depth}]-(neighbor)
                RETURN DISTINCT neighbor, r
                """

            result = session.run(query, id=node_id)
            return [dict(record["neighbor"]) for record in result]

    def search_by_content(
        self, query: str, node_types: Optional[List[str]] = None, limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Full-text search across node content and descriptions.

        Args:
            query: Search query
            node_types: Filter by node types (list of NodeType values like ['class', 'method'])
            limit: Maximum results
        """
        with self.driver.session(database=self.config.database) as session:
            # Try fulltext index search per NodeType label
            results = []

            if node_types:
                # Search specific node types using their fulltext indexes
                for node_type in node_types:
                    label = self._nodetype_to_label(node_type)
                    index_name = f"{label.lower()}_content_fulltext"
                    try:
                        cypher_query = f"""
                        CALL db.index.fulltext.queryNodes('{index_name}', $query)
                        YIELD node, score
                        RETURN node, score
                        ORDER BY score DESC
                        LIMIT $limit
                        """
                        result = session.run(cypher_query, query=query, limit=limit)
                        results.extend(
                            [
                                {**dict(record["node"]), "score": record["score"]}
                                for record in result
                            ]
                        )
                    except Exception:
                        # Fallback: skip this type if index doesn't exist
                        pass
            else:
                # Fallback to CONTAINS search across all nodes
                cypher_query = """
                MATCH (n)
                WHERE (n.content CONTAINS $query OR n.description CONTAINS $query)
                RETURN n, 1.0 as score
                LIMIT $limit
                """
                result = session.run(cypher_query, query=query, limit=limit)
                results = [
                    {**dict(record["n"]), "score": record["score"]} for record in result
                ]

            # Sort by score and limit
            results.sort(key=lambda x: x.get("score", 0), reverse=True)
            return results[:limit]

    def get_nodes_by_type(
        self, node_type: NodeType, limit: int = 100
    ) -> List[Dict[str, Any]]:
        """
        Query nodes by NodeType using typed labels for efficient filtering.

        Args:
            node_type: The NodeType enum to filter by
            limit: Maximum number of results

        Returns:
            List of node dictionaries

        Example:
            # Get all CLASS nodes
            classes = store.get_nodes_by_type(NodeType.CLASS)

            # Get all DOCUMENTATION nodes
            docs = store.get_nodes_by_type(NodeType.DOCUMENTATION, limit=50)
        """
        label = self._nodetype_to_label(node_type.value)
        with self.driver.session(database=self.config.database) as session:
            result = session.run(
                f"""
                MATCH (n:{label})
                RETURN n
                LIMIT $limit
                """,
                limit=limit,
            )
            return [dict(record["n"]) for record in result]

    def get_subgraph(
        self, node_ids: List[str], include_relationships: bool = True
    ) -> Dict[str, Any]:
        """
        Extract a subgraph containing specified nodes and their relationships.

        Returns:
            Dictionary with 'nodes' and 'relationships' lists
        """
        with self.driver.session(database=self.config.database) as session:
            query = """
            MATCH (n)
            WHERE n.id IN $ids
            """

            if include_relationships:
                query += """
                OPTIONAL MATCH (n)-[r]-(m)
                WHERE m.id IN $ids AND r IS NOT NULL
                WITH DISTINCT n, r
                RETURN collect(DISTINCT n) as nodes,
                       collect(DISTINCT r) as relationships
                """
            else:
                query += "RETURN collect(n) as nodes, [] as relationships"

            result = session.run(query, ids=node_ids)
            record = result.single()

            return {
                "nodes": [dict(n) for n in record["nodes"]],
                "relationships": (
                    [
                        {
                            "source": dict(r.start_node)["id"],
                            "target": dict(r.end_node)["id"],
                            "type": r.type,
                            **dict(r),
                        }
                        for r in record["relationships"]
                    ]
                    if record["relationships"]
                    else []
                ),
            }

    def get_label_distribution(self) -> Dict[str, int]:
        """
        Get distribution of NodeType labels in the graph.

        Useful for understanding graph composition and for visualization.

        Returns:
            Dictionary mapping label names to counts
        """
        with self.driver.session(database=self.config.database) as session:
            # Manually check each NodeType
            label_counts = {}
            for node_type in NodeType:
                label = self._nodetype_to_label(node_type.value)
                try:
                    result = session.run(f"MATCH (n:{label}) RETURN count(n) as count")
                    count = result.single()["count"]
                    if count > 0:
                        label_counts[label] = count
                except Exception:
                    pass
            # Sort by count descending
            return dict(sorted(label_counts.items(), key=lambda x: x[1], reverse=True))

    # ==========================================================================
    # GRAPH ANALYTICS
    # ==========================================================================

    def get_statistics(self) -> Dict[str, Any]:
        """Get graph statistics."""
        with self.driver.session(database=self.config.database) as session:
            stats_query = """
            MATCH (n)
            OPTIONAL MATCH ()-[r]->()
            WHERE r IS NOT NULL
            WITH count(DISTINCT n) as node_count, count(r) as rel_count
            MATCH (n)
            WHERE n.modality IS NOT NULL
            WITH node_count, rel_count, n.modality as modality, count(n) as modality_count
            RETURN node_count, rel_count, collect({modality: modality, count: modality_count}) as modality_dist
            """

            result = session.run(stats_query)
            record = result.single()

            return {
                "total_nodes": record["node_count"],
                "total_relationships": record["rel_count"],
                "modality_distribution": {
                    d["modality"]: d["count"] for d in record["modality_dist"]
                },
            }
