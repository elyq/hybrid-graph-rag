#!/usr/bin/env python3
"""
Utility to view and analyze graph construction metadata.

Usage:
    python view_metadata.py                    # View summary
    python view_metadata.py --detailed         # View detailed statistics
    python view_metadata.py --report           # Generate markdown report
    python view_metadata.py --json nodes       # View node details as JSON
    python view_metadata.py --json edges       # View edge details as JSON
"""

import json
import argparse
from pathlib import Path
from typing import Dict, Any

from src.pipelines.d_hybrid_graph_rag.constants.field_key import FieldKey
from src._global.constants.paths import GRAPH_METADATA, GRAPH_REPORT
from src._global.constants.pipeline_types import PipelineType


# ==============================================================================
# Constants

# 1 Designators Pairs

# 2 Long Context

# 3 Naive RAG graph

# 4 Hybrid RAG graph

METADATA_PATH_HYBRID = PipelineType.HYBRID_GRAPH_RAG.outpath() / GRAPH_METADATA
GRAPH_REPORT_HYBRID = PipelineType.HYBRID_GRAPH_RAG.outpath() / GRAPH_REPORT

# 5 Reasoning graph

# ==============================================================================


def load_metadata(metadata_path: Path = None) -> Dict[str, Any]:
    """Load metadata from file."""
    if metadata_path is None:
        metadata_path = METADATA_PATH_HYBRID

    if not metadata_path.exists():
        print(f"(!) Metadata file not found: {metadata_path}")
        print("   Run preprocessing first: python -m src.main -r hg")
        return None

    with open(metadata_path, "r", encoding="utf-8") as f:
        return json.load(f)


def print_summary(metadata: Dict[str, Any]):
    """Print a summary of the metadata."""
    print("\n" + "=" * 70)
    print("GRAPH CONSTRUCTION METADATA SUMMARY")
    print("=" * 70)

    doc_sum = metadata["document_summary"]
    node_sum = metadata["node_summary"]
    edge_sum = metadata["edge_summary"]

    print(f"\n DOCUMENTS:")
    print(f"   Total processed: {doc_sum['total_documents_processed']}")

    print(f"   Each type:")
    for file_type, count in doc_sum["documents_by_type"].items():
        print(f"     • {file_type}: {count}")

    if doc_sum.get("total_processing_time_ms"):
        print(
            f"   Has Processing time: {doc_sum['total_processing_time_ms'] / 1000:.2f}s"
        )

    print(
        f"   Errors: {'None' if doc_sum['parsing_errors'] == 0 else doc_sum['parsing_errors']}"
    )

    print(f"\n🔵 NODES:")
    print(f"   Total: {node_sum['total_nodes']}")
    print(f"   By modality:")
    for modality, count in node_sum["nodes_by_modality"].items():
        print(f"     • {modality}: {count}")
    print(f"   By file type:")
    for file_type, count in node_sum["nodes_by_file_type"].items():
        print(f"     • {file_type}: {count}")
    print(f"   Avg degree: {node_sum['avg_node_degree']:.2f} edges/node")
    print(f"   Max degree: {node_sum['max_node_degree']}")
    print(f"   Isolated: {node_sum['isolated_nodes_count']}")

    print(f"\n> EDGES:")
    print(f"   Total: {edge_sum['total_edges']}")
    print(f"   By source modality:")
    for modality, count in edge_sum["edges_by_source_modality"].items():
        print(f"     • {modality}: {count}")

    if metadata.get("high_degree_nodes"):
        print(f"\nTOP 10 MOST CONNECTED NODES:")
        for i, node in enumerate(metadata["high_degree_nodes"][:10], 1):
            name = node[FieldKey.NAME.value][:50]
            print(f"   {i:2}. {name:50} ({node['type']:20}) - {node['degree']:3} edges")

    print("\n" + "=" * 70 + "\n")


def print_detailed(metadata: Dict[str, Any]):
    """Print detailed statistics."""
    print("\n" + "=" * 70)
    print("DETAILED GRAPH STATISTICS")
    print("=" * 70)

    # Node type details
    print("\n NODE TYPE DETAILS:")
    for node_type, stats in metadata["node_type_details"].items():
        print(f"\n  {node_type}:")
        print(f"    Count: {stats['count']}")
        print(f"    Avg content length: {stats['avg_content_length']:.0f} chars")
        print(
            f"    Avg description length: {stats['avg_description_length']:.0f} chars"
        )
        print(
            f"    Min/Max content: {stats['min_content_length']} / {stats['max_content_length']} chars"
        )
        print(f"    Avg relationships: {stats['avg_relationships']:.2f}")
        print(f"    Source files: {len(stats['files_sources'])}")
        if stats["sample_names"]:
            print(f"    Examples: {', '.join(stats['sample_names'][:3])}")

    # Edge type details
    print("\n> EDGE TYPE DETAILS:")
    for edge_type, stats in metadata["edge_type_details"].items():
        print(f"\n  {edge_type}:")
        print(f"    Count: {stats['count']}")
        print(
            f"    Min/Max weight: {stats['min_weight']:.3f} / {stats['max_weight']:.3f}"
        )
        print(f"    Source node types:")
        for src_type, count in sorted(
            stats["source_node_types"].items(), key=lambda x: -x[1]
        )[:5]:
            print(f"      • {src_type}: {count}")
        print(f"    Target node types:")
        for tgt_type, count in sorted(
            stats["target_node_types"].items(), key=lambda x: -x[1]
        )[:5]:
            print(f"      • {tgt_type}: {count}")

    print("\n" + "=" * 70 + "\n")


def generate_report(metadata: Dict[str, Any], output_path: Path = None):
    """Generate a markdown report."""
    if output_path is None:
        output_path = GRAPH_REPORT_HYBRID

    doc_sum = metadata["document_summary"]
    node_sum = metadata["node_summary"]
    edge_sum = metadata["edge_summary"]

    report = f"""# Knowledge Graph Construction Report

Generated from: `graph_metadata.json`

## Processing Summary

- **Documents processed**: {doc_sum['total_documents_processed']}
"""

    for file_type, count in sorted(doc_sum["documents_by_type"].items()):
        report += f"  - {file_type}: {count}\n"

    if doc_sum.get("total_processing_time_ms"):
        report += f"- **Processing time**: {doc_sum['total_processing_time_ms'] / 1000:.2f}s\n"

    report += f"- **Parsing errors**: {doc_sum['parsing_errors']}\n"
    report += f"- **Parsing warnings**: {doc_sum['parsing_warnings']}\n"

    report += f"""
## Graph Structure

- **Total nodes**: {node_sum['total_nodes']}
"""

    for modality, count in sorted(node_sum["nodes_by_modality"].items()):
        report += f"  - {modality}: {count}\n"

    report += f"""- **Total edges**: {edge_sum['total_edges']}
- **Average connectivity**: {node_sum['avg_node_degree']:.2f} edges per node
- **Max connectivity**: {node_sum['max_node_degree']} edges
- **Isolated nodes**: {node_sum['isolated_nodes_count']}

## Node Types

| Type | Count | Avg Content | Avg Relationships | Source Files |
|------|-------|-------------|-------------------|--------------|
"""

    for node_type, stats in sorted(
        metadata["node_type_details"].items(), key=lambda x: -x[1]["count"]
    ):
        report += f"| {node_type} | {stats['count']} | {stats['avg_content_length']:.0f} chars | {stats['avg_relationships']:.1f} | {len(stats['files_sources'])} |\n"

    report += f"""
## Relationship Types

| Type | Count | Avg Weight | Top Source Type | Top Target Type |
|------|-------|------------|-----------------|-----------------|
"""

    for edge_type, stats in sorted(
        metadata["edge_type_details"].items(), key=lambda x: -x[1]["count"]
    ):
        top_source = (
            max(stats["source_node_types"].items(), key=lambda x: x[1])[0]
            if stats["source_node_types"]
            else "N/A"
        )
        top_target = (
            max(stats["target_node_types"].items(), key=lambda x: x[1])[0]
            if stats["target_node_types"]
            else "N/A"
        )
        report += f"| {edge_type} | {stats['count']} | {stats['avg_weight']:.2f} | {top_source} | {top_target} |\n"

    report += f"""
## Most Connected Nodes (Top 10)

| Rank | Name | Type | modality | Connections |
|------|------|------|----------|-------------|
"""

    for i, node in enumerate(metadata["high_degree_nodes"][:10], 1):
        report += f"| {i} | {node[FieldKey.NAME.value]} | {node['type']} | {node['modality']} | {node['degree']} |\n"

    report += (
        "\n---\n*Report generated automatically from graph construction metadata*\n"
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(report)

    print(f"✓ Report saved to: {output_path}")


def print_json_section(metadata: Dict[str, Any], section: str):
    """Print a specific section as formatted JSON."""

    section_map = {
        "nodes": "node_type_details",
        "edges": "edge_type_details",
        "documents": "document_details",
        "summary": "document_summary",
    }

    if section not in section_map:
        print(f"(!) Unknown section: {section}")
        print(f"   Available sections: {', '.join(section_map.keys())}")
        return

    data = metadata.get(section_map[section], {})
    print(json.dumps(data, indent=2, ensure_ascii=False))


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="View and analyze graph construction metadata",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "--detailed", "-d", action="store_true", help="Show detailed statistics"
    )

    parser.add_argument(
        "--report", "-r", action="store_true", help="Generate markdown report"
    )

    parser.add_argument(
        "--json",
        "-j",
        choices=["nodes", "edges", "documents", "summary"],
        help="Print specific section as JSON",
    )

    parser.add_argument(
        "--file",
        "-f",
        type=Path,
        help=f"Path to metadata file (default: ${METADATA_PATH_HYBRID} )",
    )

    args = parser.parse_args()

    # Load metadata
    metadata = load_metadata(args.file)
    if metadata is None:
        return 1

    # Execute requested action
    if args.json:
        print_json_section(metadata, args.json)
    elif args.report:
        generate_report(metadata)
    elif args.detailed:
        print_detailed(metadata)
    else:
        print_summary(metadata)

    return 0


if __name__ == "__main__":
    exit(main())
