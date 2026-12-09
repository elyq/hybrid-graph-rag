"""
Comprehensive Metadata Tracker for Graph Construction

This module provides utilities to track and export detailed metadata about:
- Documents being processed
- Nodes created (by type, modality, source)
- Edges/relationships (by type, weight distribution)
- Processing statistics

The metadata helps understand the structure and composition of the knowledge graph.
"""

from typing import Dict, List, Any, Set, Optional
from dataclasses import dataclass, field, asdict
from pathlib import Path
from collections import Counter
import json

from src._global.constants.paths import GRAPH_METADATA
from src.pipelines.d_hybrid_graph_rag.constants.field_key import FieldKey
from src.pipelines.d_hybrid_graph_rag.constants.nodes_rel_types import (
    NodeModality,
    NodeType,
)


@dataclass
class DocumentMetadata:
    """Metadata about a processed document."""

    file_path: str
    file_type: str  # 'python', 'rst', 'markdown'
    file_size_bytes: int
    line_count: int
    nodes_created: int
    types: List[str]
    processing_time_ms: Optional[float] = None
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


@dataclass
class NodeTypeStats:
    """Statistics for a specific node type."""

    count: int = 0
    total_content_length: int = 0
    total_description_length: int = 0
    avg_content_length: float = 0.0
    avg_description_length: float = 0.0
    min_content_length: int = 999999
    max_content_length: int = 0
    files_sources: Set[str] = field(default_factory=set)
    sample_names: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dict with sets as lists."""
        data = asdict(self)
        data["files_sources"] = sorted(list(self.files_sources))
        return data


@dataclass
class EdgeTypeStats:
    """Statistics for a specific edge/relationship type."""

    count: int = 0
    total_weight: float = 0.0
    avg_weight: float = 0.0
    min_weight: float = 999999.0
    max_weight: float = 0.0
    source_node_types: Counter = field(default_factory=Counter)
    # target_node_types: Counter = field(default_factory=Counter)
    sample_edges: List[Dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dict with Counter as dict."""
        data = asdict(self)
        data["source_node_types"] = dict(self.source_node_types)
        # data["target_node_types"] = dict(self.target_node_types)
        return data


@dataclass
class GraphConstructionMetadata:
    """Comprehensive metadata about the entire graph construction process."""

    # Document-level metadata
    total_documents_processed: int = 0
    documents_by_type: Dict[str, int] = field(default_factory=dict)
    document_details: List[DocumentMetadata] = field(default_factory=list)

    # Node-level metadata
    total_nodes: int = 0
    nodes_by_type: Dict[str, NodeTypeStats] = field(default_factory=dict)
    nodes_by_modality: Dict[str, int] = field(default_factory=dict)
    nodes_by_file_type: Dict[str, int] = field(default_factory=dict)

    # Edge-level metadata
    total_edges: int = 0
    edges_by_type: Dict[str, EdgeTypeStats] = field(default_factory=dict)
    edges_by_source_modality: Dict[str, int] = field(default_factory=dict)
    edges_by_target_modality: Dict[str, int] = field(default_factory=dict)

    # Graph structure metadata
    avg_node_degree: float = 0.0
    max_node_degree: int = 0
    min_node_degree: int = 999999
    isolated_nodes_count: int = 0
    nodes_with_high_degree: List[Dict[str, Any]] = field(default_factory=list)  # Top 10

    # Processing metadata
    total_processing_time_ms: Optional[float] = None
    parsing_errors: int = 0
    parsing_warnings: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to JSON-serializable dictionary."""
        return {
            "document_summary": {
                "total_documents_processed": self.total_documents_processed,
                "documents_by_type": self.documents_by_type,
                "total_processing_time_ms": self.total_processing_time_ms,
                "parsing_errors": self.parsing_errors,
                "parsing_warnings": self.parsing_warnings,
            },
            "document_details": [asdict(doc) for doc in self.document_details],
            "node_summary": {
                "total_nodes": self.total_nodes,
                "nodes_by_modality": self.nodes_by_modality,
                "nodes_by_file_type": self.nodes_by_file_type,
                "avg_node_degree": round(self.avg_node_degree, 2),
                "max_node_degree": self.max_node_degree,
                "min_node_degree": (
                    self.min_node_degree if self.min_node_degree != 999999 else 0
                ),
                "isolated_nodes_count": self.isolated_nodes_count,
            },
            "node_type_details": {
                node_type: stats.to_dict()
                for node_type, stats in self.nodes_by_type.items()
            },
            "edge_summary": {
                "total_edges": self.total_edges,
                "edges_by_source_modality": self.edges_by_source_modality,
                "edges_by_target_modality": self.edges_by_target_modality,
            },
            "edge_type_details": {
                edge_type: stats.to_dict()
                for edge_type, stats in self.edges_by_type.items()
            },
            "high_degree_nodes": self.nodes_with_high_degree,
        }


class MetadataTracker:
    """
    Tracks comprehensive metadata during graph construction.

    Usage:
        tracker = MetadataTracker()

        # Track document processing
        tracker.start_document(file_path, file_type)
        # ... process file ...
        tracker.finish_document(nodes_created, node_types)

        # Track node creation
        tracker.add_node(node_id, node_type, modality, content, description, file_path)

        # Track edge creation
        tracker.add_edge(source_id, target_id, edge_type, weight, source_type, target_type)

        # Generate and save metadata
        metadata = tracker.generate_metadata()
        tracker.save(output_path)
    """

    def __init__(self):
        self.metadata = GraphConstructionMetadata()
        self._current_doc: Optional[Dict[str, Any]] = None
        self._node_data: Dict[str, Dict[str, Any]] = {}  # node_id -> node info
        self._pending_docs: Dict[str, Dict[str, Any]] = {}  # file_path -> doc info

    def start_document(
        self, file_path: str, file_type: str, file_size: int = 0, line_count: int = 0
    ):
        """Start tracking a new document."""
        doc_info = {
            "file_path": file_path,
            "file_type": file_type,
            "file_size_bytes": file_size,
            "line_count": line_count,
            "nodes_created": 0,
            "types": [],
            "errors": [],
            "warnings": [],
        }
        self._pending_docs[file_path] = doc_info
        self._current_doc = doc_info

    def finish_document(
        self, file_path: str = None, processing_time_ms: Optional[float] = None
    ):
        """Finish tracking a document. If file_path is provided, finish that specific document."""
        if file_path and file_path in self._pending_docs:
            doc_to_finish = self._pending_docs[file_path]
        elif self._current_doc:
            doc_to_finish = self._current_doc
            file_path = doc_to_finish.get("file_path")
        else:
            return  # Nothing to finish

        if processing_time_ms:
            doc_to_finish["processing_time_ms"] = processing_time_ms

        doc_metadata = DocumentMetadata(**doc_to_finish)
        self.metadata.document_details.append(doc_metadata)
        self.metadata.total_documents_processed += 1

        file_type = doc_to_finish["file_type"]
        self.metadata.documents_by_type[file_type] = (
            self.metadata.documents_by_type.get(file_type, 0) + 1
        )

        self.metadata.parsing_errors += len(doc_to_finish["errors"])
        self.metadata.parsing_warnings += len(doc_to_finish["warnings"])

        # Remove from pending
        if file_path and file_path in self._pending_docs:
            del self._pending_docs[file_path]

        # Clear current doc if it was the one we just finished
        if self._current_doc and self._current_doc.get("file_path") == file_path:
            self._current_doc = None

    def add_document_node(self, node_type: str, file_path: str = None):
        """Record that a node was created from a document."""
        # Try to find the document this node belongs to
        doc = None
        if file_path and file_path in self._pending_docs:
            doc = self._pending_docs[file_path]
        elif self._current_doc:
            doc = self._current_doc

        if doc:
            doc["nodes_created"] += 1
            if node_type not in doc["types"]:
                doc["types"].append(node_type)

    def add_document_error(self, error: str):
        """Add an error message for the current document."""
        if self._current_doc:
            self._current_doc["errors"].append(error)

    def add_document_warning(self, warning: str):
        """Add a warning message for the current document."""
        if self._current_doc:
            self._current_doc["warnings"].append(warning)

    def add_node(
        self,
        node_id: str,
        node_type: str,
        modality: str,
        content: str,
        description: str = "",
        file_path: str = "",
        file_type: str = "",
        name: str = "",
    ):
        """Track a newly created node."""
        self.metadata.total_nodes += 1

        # Track by type
        if node_type not in self.metadata.nodes_by_type:
            self.metadata.nodes_by_type[node_type] = NodeTypeStats()

        stats = self.metadata.nodes_by_type[node_type]
        stats.count += 1

        content_len = len(content)
        desc_len = len(description)

        stats.total_content_length += content_len
        stats.total_description_length += desc_len
        stats.min_content_length = min(stats.min_content_length, content_len)
        stats.max_content_length = max(stats.max_content_length, content_len)

        if file_path:
            stats.files_sources.add(file_path)

        # Store sample names (max 5 per type)
        if len(stats.sample_names) < 5 and name:
            stats.sample_names.append(name)

        # Track by modality
        self.metadata.nodes_by_modality[modality] = (
            self.metadata.nodes_by_modality.get(modality, 0) + 1
        )

        # Track by file type
        if file_type:
            self.metadata.nodes_by_file_type[file_type] = (
                self.metadata.nodes_by_file_type.get(file_type, 0) + 1
            )

        # Store node data for later edge analysis
        self._node_data[node_id] = {
            NodeType.dictkey(): node_type,
            NodeModality.dictkey(): modality,
            FieldKey.NAME.value: name,
            "degree": 0,
        }

        # Update document tracking
        self.add_document_node(node_type, file_path)

    def add_edge(
        self,
        source_id: str,
        target_id: str,
        edge_type: str,
        weight: float,
        source_type: str = "",
        target_type: str = "",
        source_modality: str = "",
        target_modality: str = "",
    ):
        """Track a newly created edge/relationship."""
        self.metadata.total_edges += 1

        # Track by edge type
        if edge_type not in self.metadata.edges_by_type:
            self.metadata.edges_by_type[edge_type] = EdgeTypeStats()

        stats = self.metadata.edges_by_type[edge_type]
        stats.count += 1
        stats.total_weight += weight
        stats.min_weight = min(stats.min_weight, weight)
        stats.max_weight = max(stats.max_weight, weight)

        # Track source/target node types
        if source_type:
            stats.source_node_types[source_type] += 1
        # if target_type:
        # stats.target_node_types[target_type] += 1

        # Store sample edges (max 5 per type)
        if len(stats.sample_edges) < 5:
            sample = {
                "source": source_id,
                "target": target_id,
                "weight": weight,
            }
            if source_type:
                sample["source_type"] = source_type
            if target_type:
                sample["target_type"] = target_type
            stats.sample_edges.append(sample)

        # Track by modality
        if source_modality:
            self.metadata.edges_by_source_modality[source_modality] = (
                self.metadata.edges_by_source_modality.get(source_modality, 0) + 1
            )
        if target_modality:
            self.metadata.edges_by_target_modality[target_modality] = (
                self.metadata.edges_by_target_modality.get(target_modality, 0) + 1
            )

        # Update node degrees (out-degree only for directed graph)
        # Only increment source node's degree since this is an outgoing edge
        if source_id in self._node_data:
            self._node_data[source_id]["degree"] += 1
        # Note: We don't increment target's degree here because we're tracking out-degree
        # If we wanted in-degree, we'd need separate tracking

    def generate_metadata(self) -> GraphConstructionMetadata:
        """Compute final statistics and return complete metadata."""

        # Calculate average content/description lengths
        for node_type, stats in self.metadata.nodes_by_type.items():
            if stats.count > 0:
                stats.avg_content_length = stats.total_content_length / stats.count
                stats.avg_description_length = (
                    stats.total_description_length / stats.count
                )
                # stats.avg_relationships = stats.total_relationships / stats.count

        # Calculate node degree statistics
        if self._node_data:
            degrees = [node["degree"] for node in self._node_data.values()]
            self.metadata.avg_node_degree = sum(degrees) / len(degrees)
            self.metadata.max_node_degree = max(degrees) if degrees else 0
            self.metadata.min_node_degree = min(degrees) if degrees else 0
            self.metadata.isolated_nodes_count = sum(1 for d in degrees if d == 0)

            # Find top 10 high-degree nodes
            sorted_nodes = sorted(
                self._node_data.items(), key=lambda x: x[1]["degree"], reverse=True
            )[:10]

            self.metadata.nodes_with_high_degree = [
                {
                    "id": node_id,
                    FieldKey.NAME.value: node_info.get(FieldKey.NAME.value),
                    NodeType.dictkey(): node_info.get(NodeType.dictkey()),
                    NodeModality.dictkey(): node_info.get(NodeModality.dictkey()),
                    "degree": node_info["degree"],
                }
                for node_id, node_info in sorted_nodes
            ]

        return self.metadata

    def save(self, output_path: Path, filename: str = GRAPH_METADATA):

        output_path = Path(output_path)
        output_path.mkdir(parents=True, exist_ok=True)

        self.generate_metadata()

        # Save:
        filepath = output_path / filename
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(self.metadata.to_dict(), f, indent=2, ensure_ascii=False)

        print(f" Saved graph construction metadata to {filepath}")

    def print_summary(self):
        """Print a summary of the metadata to console."""

        self.generate_metadata()

        print("\n" + "=" * 70)
        print("GRAPH CONSTRUCTION METADATA SUMMARY")
        print("=" * 70)

        print(f"\n DOCUMENTS:")
        print(f"   Total processed: {self.metadata.total_documents_processed}")
        print(f"   By type: {dict(self.metadata.documents_by_type)}")
        print(f"   Errors: {self.metadata.parsing_errors}")
        print(f"   Warnings: {self.metadata.parsing_warnings}")

        print(f"\n🔵 NODES:")
        print(f"   Total: {self.metadata.total_nodes}")
        print(f"   By modality: {dict(self.metadata.nodes_by_modality)}")
        print(f"   Avg degree: {self.metadata.avg_node_degree:.2f}")
        print(f"   Isolated: {self.metadata.isolated_nodes_count}")

        print(f"\n   Each type:")
        for node_type, stats in self.metadata.nodes_by_type.items():
            print(f"     - {node_type}: {stats.count} nodes")
            print(f"       - Avg content length: {stats.avg_content_length:.0f} chars")
            print(f"       - Files: {len(stats.files_sources)}")

        print(f"\n🔗 EDGES:")
        print(f"   Total: {self.metadata.total_edges}")
        print(f"   By source modality: {dict(self.metadata.edges_by_source_modality)}")

        print(f"\n   Each type:")
        for edge_type, stats in self.metadata.edges_by_type.items():
            print(f"     - {edge_type}: {stats.count} edges")
            print(f"       - Source types: {dict(stats.source_node_types)}")

        if self.metadata.nodes_with_high_degree:
            print(f"\n🌟 TOP 10 HIGH-DEGREE NODES:")
            for node in self.metadata.nodes_with_high_degree[:10]:
                print(
                    f"   - {node[FieldKey.NAME.value][:40]:40} ({node[NodeType.dictkey()]:20}) - {node['degree']} edges"
                )

        print("\n" + "=" * 70 + "\n")
