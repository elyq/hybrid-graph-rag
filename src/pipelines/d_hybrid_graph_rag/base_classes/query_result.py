"""
Query Result and Query Base Classes for Hybrid Graph RAG Pipeline

This module contains pipeline-specific query result structures and base classes.
Previously incorrectly located in _global/base_classes/.
"""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

from src._global.constants.paths import Paths
from src.pipelines.d_hybrid_graph_rag.base_classes.graph_query_config import (
    GraphQueryConfig,
)
from src.pipelines.d_hybrid_graph_rag.base_classes.query_match import QueryMatch
from src._global.base_classes.embedder import EmbeddingResult
from src._global.base_classes.abstract.pipeline_component import (
    PipelineResult,
    PipelineComponent,
)
from src._global.base_classes.metadata import QuerierMetadata
from src.pipelines.d_hybrid_graph_rag.constants.query_strategy import QueryStrategy


# ==============================================================================
# Query Result Class (Hybrid Graph RAG specific)
# ==============================================================================


@dataclass
class QueryResult(PipelineResult):
    """
    Base result from any query operation.

    Enhanced with display and save capabilities for all pipelines.
    """

    query_text: str = ""
    matches: List[QueryMatch] = field(default_factory=list)
    strategy: Optional[QueryStrategy] = None
    total_candidates: int = 0
    retrieval_metrics: Dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    # Metadata for complex retrieval strategies
    strategy_metadata: Dict[str, Any] = field(default_factory=dict)

    def show(self, top_k: int = 5, snippet_len: int = 150) -> None:
        """Display query results in a readable format."""
        if not self.query_text:
            print("\n Query Results")
        else:
            print(f"\n> Query: '{self.query_text}'")

        if self.strategy:
            print(f"   Strategy: {self.strategy}")

        print(
            f"   Found {len(self.matches)} matches from {self.total_candidates} candidates"
        )
        print("=" * 80)

        for i, match in enumerate(self.matches[:top_k]):
            strategy_str = f"[{match.strategy}] " if match.strategy else ""
            print(f"\n#{i+1} {strategy_str}{match.node_id} (Score: {match.score:.4f})")

            if match.similarity_breakdown:
                breakdown = ", ".join(
                    [f"{k}: {v:.3f}" for k, v in match.similarity_breakdown.items()]
                )
                print(f" Breakdown: {breakdown}")

            content = match.content or ""
            if content:
                snippet = content[:snippet_len].replace("\n", " ")
                print(f"     Content: {snippet}...")

            print(f"    🏷️  Modality: {match.modality} | Type: {match.node_type}")

        print("\n" + "=" * 80)

    def save(
        self, out_path: Optional[Path] = None, default_dir: Optional[Path] = None
    ) -> Path:
        """
        Save query result to JSON.
        """

        import json

        if out_path is None:
            if default_dir is None:
                default_dir = Paths.QUERIES.into() / "results"

            default_dir.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            out_path = default_dir / f"query_result_{timestamp}.json"

        out_path.parent.mkdir(parents=True, exist_ok=True)

        # Convert to serializable dict
        data = {
            "query_text": self.query_text,
            "strategy": self.strategy.value if self.strategy else None,
            "total_candidates": self.total_candidates,
            "num_matches": len(self.matches),
            "created_at": self.created_at,
            "retrieval_metrics": self.retrieval_metrics,
            "strategy_metadata": self.strategy_metadata,
            "matches": [],
        }

        for m in self.matches:
            data["matches"].append(
                {
                    "node_id": m.node_id,
                    "score": float(m.score),
                    "node_type": m.node_type,
                    "modality": m.modality,
                    "name": m.name,
                    "strategy": m.strategy.value if m.strategy else None,
                    "has_content": bool(m.content),
                    "has_description": bool(m.description),
                }
            )

            # Always include similarity breakdown if present
            if m.similarity_breakdown:
                data["matches"][-1]["similarity_breakdown"] = m.similarity_breakdown

            # Include raw scores if available (for fulltext normalization comparison)
            if m.similarity_breakdown_raw:
                data["matches"][-1][
                    "similarity_breakdown_raw"
                ] = m.similarity_breakdown_raw

            if m.retrieval_metadata and len(m.retrieval_metadata) > 0:
                data["matches"][-1]["retrieval_metadata"] = m.retrieval_metadata

        with open(out_path, "w") as f:
            json.dump(data, f, indent=2)

        return out_path


class Query(PipelineComponent):
    """Generic querier class for any Pipeline.

    #### Attributes:
        config: `UnifiedQueryConfig` (handles both LLM and retrieval config)

    #### Methods:
        query(self, query_text: str,
        config: Optional[`UnifiedQueryConfig`] = None,
    ) -> `QueryResult`
    """

    def __init__(self, config: GraphQueryConfig):
        super().__init__(config)
        self.config = config

    # pylint: disable=arguments-renamed
    def run(self, embedded_data: EmbeddingResult) -> QueryResult:
        """Apply querying to the embedded data"""
        raise NotImplementedError()

    def get_metadata(self) -> QuerierMetadata:
        """Return metadata about the querying step.

        Subclasses should override this to provide specific metrics.
        """
        return QuerierMetadata(
            component_name=self.__class__.__name__,
            component_type="querier",
            config=getattr(self, "config", {}),
        )
