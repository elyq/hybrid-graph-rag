"""
Metadata collection and management for pipeline experiments.
Provides generic, reusable classes for tracking experiment parameters and results.
"""

from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Optional
import json
import platform
import sys


# Output directory structure (directories created lazily, only when content is written):
#
# _output/{pipeline_name}/run_{timestamp}_{name}/
# ├── metadata/
# │   ├── run_info.json
# │   ├── pipeline_config.json
# │   ├── graph_stats.json
# │   └── components/              (created when component metadata is saved)
# │       ├── preprocessor.json
# │       ├── embedder.json
# │       ├── querier.json
# │       └── evaluator.json
# └── results/                     (created when results are saved)
#     └── {action_designator}/
#         ├── generated_code.py
#         ├── ground_truth.py
#         ├── metrics.json
#         └── retrieval_log.json


@dataclass
class ComponentMetadata:
    """Base metadata for a pipeline component."""

    component_name: str
    component_type: str
    config: dict[str, Any]
    execution_time_seconds: float = 0.0
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    custom_metrics: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    def save(self, path: Path) -> None:
        """Save metadata to JSON file."""
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)


@dataclass
class PreprocessorMetadata(ComponentMetadata):
    """Metadata specific to preprocessing step."""

    total_nodes: int = 0
    total_edges: int = 0
    nodes_by_type: dict[str, int] = field(default_factory=dict)
    edges_by_type: dict[str, int] = field(default_factory=dict)
    files_processed: int = 0
    parsing_errors: int = 0


@dataclass
class EmbedderMetadata(ComponentMetadata):
    """Metadata specific to embedding step."""

    # Model information
    model_name: str = ""
    code_model: str = ""
    description_model: str = ""
    text_embedding_dimension: int = 0
    code_embedding_dimension: int = 0
    text_embedding_dimension: int = 0
    description_embedding_dimension: int = 0
    relationship_embedding_dimension: int = 0

    # Embedding counts
    total_embeddings_created: int = 0
    total_code_embeddings: int = 0
    total_text_embeddings: int = 0
    total_description_embeddings: int = 0
    total_relationship_embeddings: int = 0

    # Embeddings by modality/type
    embeddings_by_modality: dict[str, int] = field(default_factory=dict)
    embeddings_by_node_type: dict[str, int] = field(default_factory=dict)

    # Token/text processing
    total_tokens_processed: int = 0
    total_code_chars: int = 0
    total_description_chars: int = 0
    avg_code_length: float = 0.0
    avg_description_length: float = 0.0

    # Coverage metrics
    embedding_coverage: dict[str, float] = field(default_factory=dict)
    nodes_with_code_embedding_percent: float = 0.0
    nodes_with_text_embedding_percent: float = 0.0
    nodes_with_description_embedding_percent: float = 0.0
    relationships_with_embedding_percent: float = 0.0

    # Device and performance
    device: str = ""
    batch_size: int = 0
    max_sequence_length: int = 0


@dataclass
class QuerierMetadata(ComponentMetadata):
    """Metadata specific to querying step."""

    retrieval_strategy: str = ""
    query_model: str = ""
    top_k: int = 0
    total_queries: int = 0
    avg_retrieval_time_seconds: float = 0.0
    retrieval_settings: dict[str, Any] = field(default_factory=dict)


@dataclass
class EvaluatorMetadata(ComponentMetadata):
    """Metadata specific to evaluation step."""

    metrics_computed: list[str] = field(default_factory=list)
    evaluation_model: str = ""
    total_comparisons: int = 0


@dataclass
class GraphStatistics:
    """Statistics about the knowledge graph structure."""

    total_nodes: int = 0
    total_edges: int = 0
    nodes_by_label: dict[str, int] = field(default_factory=dict)
    edges_by_type: dict[str, int] = field(default_factory=dict)
    nodes_with_embeddings: int = 0
    embedding_coverage_percent: float = 0.0
    vector_indexes: list[str] = field(default_factory=list)
    graph_database: str = "Neo4j"
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    def save(self, path: Path) -> None:
        """Save graph statistics to JSON file."""
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)


@dataclass
class ActionDesignatorResult:
    """Results for a single action designator generation."""

    action_designator_name: str
    query_params: dict[str, Any] = field(default_factory=dict)
    retrieved_nodes: list[dict[str, Any]] = field(default_factory=list)
    retrieved_edges: list[dict[str, Any]] = field(default_factory=list)
    retrieval_scores: dict[str, float] = field(default_factory=dict)
    generated_code: str = ""
    ground_truth_code: str = ""
    metrics: dict[str, Any] = field(default_factory=dict)
    generation_time_seconds: float = 0.0
    retrieval_time_seconds: float = 0.0
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    def save(self, base_path: Path) -> None:
        """Save all artifacts for this action designator."""
        ad_path = base_path / self.action_designator_name
        ad_path.mkdir(parents=True, exist_ok=True)

        # Save generated code
        if self.generated_code:
            with open(ad_path / "generated_code.py", "w", encoding="utf-8") as f:
                f.write(self.generated_code)

        # Save ground truth if available
        if self.ground_truth_code:
            with open(ad_path / "ground_truth.py", "w", encoding="utf-8") as f:
                f.write(self.ground_truth_code)

        # Save metrics
        with open(ad_path / "metrics.json", "w", encoding="utf-8") as f:
            json.dump(self.metrics, f, indent=2)

        # Save retrieval log
        retrieval_log = {
            "query_params": self.query_params,
            "retrieval_time_seconds": self.retrieval_time_seconds,
            "retrieved_nodes_count": len(self.retrieved_nodes),
            "retrieved_edges_count": len(self.retrieved_edges),
            "retrieval_scores": self.retrieval_scores,
            "retrieved_nodes": self.retrieved_nodes,
            "retrieved_edges": self.retrieved_edges,
        }
        with open(ad_path / "retrieval_log.json", "w", encoding="utf-8") as f:
            json.dump(retrieval_log, f, indent=2)


@dataclass
class RunMetadata:
    """Overall metadata for a complete pipeline run."""

    run_id: str
    run_name: Optional[str] = None
    pipeline_name: str = ""
    pipeline_version: str = "0.0.1"
    start_time: str = field(default_factory=lambda: datetime.now().isoformat())
    end_time: Optional[str] = None
    total_duration_seconds: float = 0.0
    cli_arguments: dict[str, Any] = field(default_factory=dict)
    system_info: dict[str, str] = field(default_factory=dict)
    action_designators: list[str] = field(default_factory=list)
    status: str = "running"  # running, completed, failed
    error_message: Optional[str] = None

    def __post_init__(self):
        """Initialize system info."""
        if not self.system_info:
            self.system_info = {
                "python_version": sys.version,
                "platform": platform.platform(),
                "machine": platform.machine(),
                "processor": platform.processor(),
            }

    def mark_completed(self) -> None:
        """Mark the run as completed."""
        self.end_time = datetime.now().isoformat()
        if self.end_time and self.start_time:
            start = datetime.fromisoformat(self.start_time)
            end = datetime.fromisoformat(self.end_time)
            self.total_duration_seconds = (end - start).total_seconds()
        self.status = "completed"

    def mark_failed(self, error: str) -> None:
        """Mark the run as failed."""
        self.end_time = datetime.now().isoformat()
        if self.end_time and self.start_time:
            start = datetime.fromisoformat(self.start_time)
            end = datetime.fromisoformat(self.end_time)
            self.total_duration_seconds = (end - start).total_seconds()
        self.status = "failed"
        self.error_message = error

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        data = asdict(self)
        # Convert Path objects to strings for JSON serialization
        if "cli_arguments" in data:
            data["cli_arguments"] = self._serialize_paths(data["cli_arguments"])
        return data

    @staticmethod
    def _serialize_paths(obj: Any) -> Any:
        """Recursively convert Path objects and Enums to JSON-serializable types."""
        if isinstance(obj, Path):
            return str(obj)
        elif isinstance(obj, Enum):
            return obj.value
        elif isinstance(obj, dict):
            return {k: RunMetadata._serialize_paths(v) for k, v in obj.items()}
        elif isinstance(obj, (list, tuple)):
            return type(obj)(RunMetadata._serialize_paths(item) for item in obj)
        return obj

    def save(self, path: Path) -> None:
        """Save run metadata to JSON file."""
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)
