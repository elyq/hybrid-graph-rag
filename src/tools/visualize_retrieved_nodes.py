"""
Tool to generate Cypher queries from retrieved nodes in JSON files.
Outputs queries in the CSV format used for Neo4j visualization.
"""

import json
import csv
from pathlib import Path
from typing import Dict, List, Set, Optional
from datetime import datetime

from src._global.constants.paths import RETRIEVAL_STRATEGY_COMPARISON, Paths
from src._global.constants.pipeline_types import PipelineType


class RetrievalVisualizationGenerator:
    """Generate Cypher queries from retrieval results for visualization."""

    def __init__(self, json_path: Optional[str] = None):

        self.json_path = (
            Path(json_path) if json_path else self.get_latest_retrieval_json()
        )

        if not self.json_path or not self.json_path.exists():
            raise FileNotFoundError(
                f"Retrieval comparison JSON file not found at: {self.json_path}"
            )

        self.data = self._load_json()

    def _load_json(self) -> Dict:
        """Load the retrieval comparison JSON file."""
        with open(self.json_path, "r") as f:
            return json.load(f)

    def get_latest_retrieval_json(self) -> Optional[Path]:
        """Get the latest retrieval_strategy_comparison.json file."""
        hybrid_rag_output_pdir = (
            Paths.OUTPUT.into() / PipelineType.HYBRID_GRAPH_RAG.value
        )

        hybrid_rag_output_run_dirs = hybrid_rag_output_pdir.glob(
            "**/" + RETRIEVAL_STRATEGY_COMPARISON
        )

        latest = max(
            hybrid_rag_output_run_dirs,
            key=lambda d: d.stat().st_mtime,
            default=None,
        )

        return latest

    def _escape_csv_field(self, text: str) -> str:
        """Escape quotes in CSV fields."""
        return text.replace('"', '""')

    def generate_cypher_for_action(
        self, action_name: str, strategy: str, node_ids: List[str]
    ) -> str:
        """Generate Cypher query to match specific nodes by their IDs."""
        if not node_ids:
            return "// No nodes retrieved"

        # Escape node IDs for Cypher
        escaped_ids = [f'"{nid}"' for nid in node_ids]
        ids_list = ", ".join(escaped_ids)

        cypher = f"""// Retrieved nodes for {action_name} using {strategy}
MATCH (n)
WHERE n.id IN [{ids_list}]
OPTIONAL MATCH (n)-[r]-(m)
RETURN n //, r, m"""

        return cypher

    def generate_cypher_for_strategy(
        self, strategy: str, all_node_ids: Set[str]
    ) -> str:
        """Generate Cypher query for all nodes from a specific strategy across all actions."""
        if not all_node_ids:
            return "// No nodes retrieved"

        escaped_ids = [f'"{nid}"' for nid in sorted(all_node_ids)]
        ids_list = ", ".join(escaped_ids)

        cypher = f"""// All nodes retrieved using {strategy} strategy
MATCH (n)
WHERE n.id IN [{ids_list}]
OPTIONAL MATCH (n)-[r]-(m)
RETURN n //, r, m"""

        return cypher

    def generate_unique_nodes_cypher(
        self, action_name: str, strategy: str, unique_node_ids: List[str]
    ) -> str:
        """Generate Cypher for nodes unique to a specific strategy."""
        if not unique_node_ids:
            return "// No unique nodes"

        escaped_ids = [f'"{nid}"' for nid in unique_node_ids]
        ids_list = ", ".join(escaped_ids)

        cypher = f"""// Nodes unique to {strategy} for {action_name}
MATCH (n)
WHERE n.id IN [{ids_list}]
OPTIONAL MATCH (n)-[r]-(m)
RETURN n //, r, m"""

        return cypher

    def generate_all_queries(self) -> List[Dict]:
        """Generate all Cypher queries from the retrieval data."""
        queries = []
        query_id = 0

        # Process each action
        for action_name, action_data in self.data.items():
            # Strategy-specific queries for this action
            for strategy_result in action_data.get("strategies", []):
                strategy = strategy_result.get("strategy")
                node_ids = [
                    node.get("node_id")
                    for node in strategy_result.get("retrieved_nodes", [])
                    if node.get("node_id")
                ]

                if node_ids:
                    cypher = self.generate_cypher_for_action(
                        action_name, strategy, node_ids
                    )
                    queries.append(
                        {
                            "name": f"{action_name} - {strategy}",
                            "description": f"Retrieved {len(node_ids)} nodes",
                            "query": cypher,
                            "id": query_id,
                            "parentId": "",
                            "isFolder": "false",
                        }
                    )
                    query_id += 1

            # Unique nodes per strategy for this action
            unique_nodes = action_data.get("unique_nodes_per_strategy", {})
            for strategy, node_ids in unique_nodes.items():
                if node_ids:
                    cypher = self.generate_cypher_for_action(
                        action_name, f"{strategy} (unique)", node_ids
                    )
                    queries.append(
                        {
                            "name": f"{action_name} - {strategy} (unique only)",
                            "description": f"{len(node_ids)} unique nodes",
                            "query": cypher,
                            "id": query_id,
                            "parentId": "",
                            "isFolder": "false",
                        }
                    )
                    query_id += 1

        # Cross-action strategy queries
        strategy_nodes = {}
        for action_data in self.data.values():
            for strategy_result in action_data.get("strategies", []):
                strategy = strategy_result.get("strategy")
                if strategy not in strategy_nodes:
                    strategy_nodes[strategy] = set()

                for node in strategy_result.get("retrieved_nodes", []):
                    if node.get("node_id"):
                        strategy_nodes[strategy].add(node["node_id"])

        for strategy, node_ids in strategy_nodes.items():
            if node_ids:
                cypher = self.generate_cypher_for_strategy(strategy, node_ids)
                queries.append(
                    {
                        "name": f"All Actions - {strategy}",
                        "description": f"{len(node_ids)} unique nodes across all actions",
                        "query": cypher,
                        "id": query_id,
                        "parentId": "",
                        "isFolder": "false",
                    }
                )
                query_id += 1

        return queries

    def write_csv(self, output_path: str, queries: List[Dict]):
        """Write queries to CSV file in the required format."""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    "name",
                    "description",
                    "query",
                    "id",
                    "parentId",
                    "isFolder",
                ],
                quoting=csv.QUOTE_MINIMAL,
            )
            writer.writeheader()
            writer.writerows(queries)

        print(f" Generated {len(queries)} Cypher queries")
        print(f" Saved to: {output_path}")

    def generate_and_save(self, output_path: Optional[str] = None):
        """Generate all queries and save to CSV."""

        json_input_path = (
            self.json_path.parent
            if self.json_path
            else "retrieval_strategy_comparison.json"
        )

        if output_path is None:
            # Auto-generate output path based on input
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = (
                json_input_path / f"retrieval_visualization_queries_{timestamp}.csv"
            )

        queries = self.generate_all_queries()
        self.write_csv(output_path, queries)
        return output_path


def main():
    """CLI entry point."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Generate Cypher visualization queries from retrieval results"
    )
    parser.add_argument("json_file", help="Path to retrieval_strategy_comparison.json")
    parser.add_argument(
        "-o", "--output", help="Output CSV file path (auto-generated if not specified)"
    )

    args = parser.parse_args()

    generator = RetrievalVisualizationGenerator(args.json_file)
    output_path = generator.generate_and_save(args.output)

    print(
        f"\nImport this CSV file into Neo4j Browser to visualize the retrieved nodes."
    )


if __name__ == "__main__":
    main()
