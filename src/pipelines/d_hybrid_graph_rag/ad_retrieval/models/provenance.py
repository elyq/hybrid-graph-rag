"""Provenance tracking for node discovery."""

__author__ = ["Janne Elias Gorsolke"]

from dataclasses import dataclass, field
from typing import List

from src._global.mixins.serialization import Serializable


@dataclass
class RetrievalPath(Serializable):
    """Tracks how a node was discovered for provenance."""

    start_node_id: str
    end_node_id: str
    path_node_ids: List[str] = field(default_factory=list)
    relationship_types: List[str] = field(default_factory=list)
    accumulated_score: float = 0.0
    discovery_phase: str = ""
    shortest_k: int = 1
