#!/usr/bin/env python3
"""
Setup / utility script for PyCRAM-RAG.

Provides commands for managing the Neo4j graph database:
  neo    — Start the Neo4j server
  stats  — Show graph statistics
  view   — Open Neo4j Browser
"""

__author__ = ["Janne Elias Gorsolke"]
__credits__ = [
    "Janne Elias Gorsolke",
    "Jan-Philipp Töberg",
    "Prof. Dr. Philipp Cimiano",
]
__license__ = "MIT"
__version__ = "0.0.1"
__status__ = "Development"

import argparse
import sys

from src.pipelines.d_hybrid_graph_rag.constants.neo4j_config import Neo4jDefaults
from src.pipelines.d_hybrid_graph_rag.graph_store.neo4j_store import (
    Neo4jConfig,
    Neo4jGraphStore,
)


# ==============================================================================
# NEO4J COMMANDS
# ==============================================================================


def neo4j_start(_args):
    """Start Neo4j server."""
    import subprocess

    try:
        result = subprocess.run("NEO4J_HOME=.neo4j neo4j console", shell=True)
        return result.returncode
    except FileNotFoundError:
        print("(!) FileNotFoundError: Is Neo4j installed?")
        return 1
    except Exception as e:
        print(f"(!) Failed to start Neo4j: {e}")
        return 1


def neo4j_stats(_args):
    """Show Neo4j graph statistics."""
    print("\n Neo4j Graph Statistics\n")

    try:
        with Neo4jGraphStore(Neo4jConfig()) as store:
            stats = store.get_statistics()

            print(f"Total Nodes: {stats['total_nodes']}")
            print(f"Total Relationships: {stats['total_relationships']}")
            print("\nModality Distribution:")
            for modality, count in stats["modality_distribution"].items():
                print(f"  {modality}: {count}")

        return 0
    except Exception as e:
        print(f"\n(!) Failed to get statistics: {e}")
        return 1


def neo4j_browser(_args):
    """Open Neo4j Browser."""
    print("\n🌐 Opening Neo4j Browser...\n")
    import webbrowser

    url = "http://localhost:7474"
    print(f"Opening {url} in browser...")
    webbrowser.open(url)
    print("Browser opened")
    return 0


# ==============================================================================


EPILOG = """
Commands:
  %(prog)s start      Start Neo4j server
  %(prog)s stats      Show Neo4j graph statistics
  %(prog)s view       Open Neo4j Browser (http://localhost:7474)
"""


def main():
    """Main entry point for the setup script."""
    parser = argparse.ArgumentParser(
        description="PyCRAM-RAG Setup & Utilities",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=EPILOG,
    )

    commands = {
        "start": neo4j_start,
        "stats": neo4j_stats,
        "view": neo4j_browser,
    }

    parser.add_argument(
        "command",
        choices=commands.keys(),
        help="Command to execute",
    )
    parser.add_argument(
        "--nj-uri",
        type=str,
        default=Neo4jDefaults.URI.value,
        help=f"Neo4j URI (default: {Neo4jDefaults.URI.value})",
    )
    parser.add_argument(
        "--nj-passwd",
        type=str,
        default=Neo4jDefaults.PASSWORD.value,
        help=f"Neo4j password (default: {Neo4jDefaults.PASSWORD.value})",
    )

    args = parser.parse_args()

    try:
        return commands[args.command](args)
    except KeyboardInterrupt:
        print("\n\nOperation cancelled by user.")
        return 130
    except Exception as e:
        print(f"\n(!) Error: {e}")
        import traceback

        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
