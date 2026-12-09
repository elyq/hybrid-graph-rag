"""
Utility functions for collecting graph statistics from Neo4j.
"""

from neo4j import GraphDatabase
from src._global.base_classes.metadata import GraphStatistics


def collect_graph_statistics(
    uri: str = "bolt://localhost:7687",
    user: str = "neo4j",
    password: str = "password",
) -> GraphStatistics:
    """
    Collect comprehensive statistics about the knowledge graph.

    Args:
        uri: Neo4j database URI
        user: Database username
        password: Database password

    Returns:
        GraphStatistics object with all collected metrics
    """
    driver = GraphDatabase.driver(uri, auth=(user, password))
    stats = GraphStatistics()

    try:
        with driver.session() as session:
            # Total nodes and edges
            result = session.run("MATCH (n) RETURN count(n) as total")
            stats.total_nodes = result.single()["total"]

            result = session.run("MATCH ()-[r]->() RETURN count(r) as total")
            stats.total_edges = result.single()["total"]

            # Nodes by label
            result = session.run(
                """
                MATCH (n)
                UNWIND labels(n) as label
                RETURN label, count(*) as count
                ORDER BY count DESC
                """
            )
            stats.nodes_by_label = {
                record["label"]: record["count"] for record in result
            }

            # Edges by type
            result = session.run(
                """
                MATCH ()-[r]->()
                RETURN type(r) as rel_type, count(*) as count
                ORDER BY count DESC
                """
            )
            stats.edges_by_type = {
                record["rel_type"]: record["count"] for record in result
            }

            # Nodes with embeddings
            result = session.run(
                """
                MATCH (n)
                WHERE n.text_embedding IS NOT NULL OR n.code_embedding IS NOT NULL
                RETURN count(n) as count
                """
            )
            stats.nodes_with_embeddings = result.single()["count"]

            if stats.total_nodes > 0:
                stats.embedding_coverage_percent = (
                    stats.nodes_with_embeddings / stats.total_nodes * 100
                )

            # Vector indexes
            try:
                result = session.run("SHOW INDEXES")
                indexes = []
                for record in result:
                    if "vector" in str(record).lower():
                        indexes.append(record.get("name", "unnamed"))
                stats.vector_indexes = indexes
            except Exception:
                # Older Neo4j versions might not support SHOW INDEXES
                stats.vector_indexes = ["unknown"]

    finally:
        driver.close()

    return stats


def collect_graph_statistics_from_session(session) -> GraphStatistics:
    """
    Collect graph statistics using an existing Neo4j session.

    Args:
        session: Active Neo4j session

    Returns:
        GraphStatistics object with all collected metrics
    """
    stats = GraphStatistics()

    # Total nodes and edges
    result = session.run("MATCH (n) RETURN count(n) as total")
    stats.total_nodes = result.single()["total"]

    result = session.run("MATCH ()-[r]->() RETURN count(r) as total")
    stats.total_edges = result.single()["total"]

    # Nodes by label
    result = session.run(
        """
        MATCH (n)
        UNWIND labels(n) as label
        RETURN label, count(*) as count
        ORDER BY count DESC
        """
    )
    stats.nodes_by_label = {record["label"]: record["count"] for record in result}

    # Edges by type
    result = session.run(
        """
        MATCH ()-[r]->()
        RETURN type(r) as rel_type, count(*) as count
        ORDER BY count DESC
        """
    )
    stats.edges_by_type = {record["rel_type"]: record["count"] for record in result}

    # Nodes with embeddings
    result = session.run(
        """
        MATCH (n)
        WHERE n.text_embedding IS NOT NULL OR n.code_embedding IS NOT NULL
        RETURN count(n) as count
        """
    )
    stats.nodes_with_embeddings = result.single()["count"]

    if stats.total_nodes > 0:
        stats.embedding_coverage_percent = (
            stats.nodes_with_embeddings / stats.total_nodes * 100
        )

    # Vector indexes
    try:
        result = session.run("SHOW INDEXES")
        indexes = []
        for record in result:
            if "vector" in str(record).lower():
                indexes.append(record.get("name", "unnamed"))
        stats.vector_indexes = indexes
    except Exception:
        stats.vector_indexes = ["unknown"]

    return stats
