"""
Generation Data Structures and Metrics

Contains metadata tracking, result structures, and metrics computation
for ActionDesignator generation experiments.

Used in `f_ad_generation.py` pipeline component.
"""

import ast
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from src.pipelines.d_hybrid_graph_rag.ad_generation._constants import (
    METHOD_PLACEMENT,
    GenerationComponent,
    MethodPlacement,
)
from src.pipelines.d_hybrid_graph_rag.ad_generation.metrics import (
    ComponentRetrievalMetrics,
    FrameworkUtilizationMetrics,
    StructuralCompletenessMetrics,
)
from src._global.constants.pipeline_types import PipelineType
from src._global.constants.action_designators import (
    ActionDesignatorType,
)
from src.pipelines.d_hybrid_graph_rag.constants import RetrievalSourceType
from src.pipelines.d_hybrid_graph_rag.base_classes.query_result import QueryMatch

from src.metrics.code_similarity import CodeSimilarityMetrics, MethodLevelMetrics


@dataclass
class RetrievedNode:
    """A single retrieved node with its similarity score."""

    node_id: str
    name: str
    score: float  # Overall hybrid score
    action_type: Optional[ActionDesignatorType] = None
    method_name: Optional[str] = None
    content: str = ""

    source_type: RetrievalSourceType = RetrievalSourceType.SIBLING

    # Hybrid score breakdown
    semantic_score: Optional[float] = None
    fulltext_score: Optional[float] = None
    keyword_score: Optional[float] = None

    # Metadata
    concept: Optional[str] = None
    node_type: Optional[str] = None  # NODE, CONCEPT, DOCUMENTATION, etc.


@dataclass
class ADStructuralBlueprint:
    """
    Structural blueprint for ActionDesignator generation.

    Uses placeholder expansion strategy from c_reconstruction.py.
    Retrieves only the outer class with placeholder content, then expands
    nested structures recursively - no assumptions about method placement.
    """

    # Outer class info (with placeholder content)
    outer_class_name: str
    outer_class_id: Optional[str] = None
    outer_class_content_raw: Optional[str] = None  # Raw content with placeholders

    # Resolved structures (populated by expand_structure)
    _resolved_content: Optional[str] = None
    _all_nodes: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    _inner_class_node: Optional[Dict[str, Any]] = None
    _method_nodes: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    def get_method_placement(self, method_name: str) -> MethodPlacement:
        """
        Determine which class a method belongs to by analyzing resolved structure.

        No longer relies on hardcoded assumptions - discovers placement from graph.
        """
        if not self._resolved_content:
            # Fallback to static mapping if not yet resolved
            return METHOD_PLACEMENT.get(method_name, MethodPlacement.OUTER)

        # Parse the resolved content to find method placement
        try:
            tree = ast.parse(self._resolved_content)
        except SyntaxError:
            return METHOD_PLACEMENT.get(method_name, MethodPlacement.OUTER)

        # Find outer class
        outer_class = None
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and node.name == self.outer_class_name:
                outer_class = node
                break

        if not outer_class:
            return METHOD_PLACEMENT.get(method_name, MethodPlacement.OUTER)

        # Check outer class methods
        for node in outer_class.body:
            if isinstance(node, ast.FunctionDef) and node.name == method_name:
                return MethodPlacement.OUTER

        # Find inner Action class
        for node in outer_class.body:
            if isinstance(node, ast.ClassDef) and node.name == "Action":
                # Check inner class methods
                for inner_node in node.body:
                    if (
                        isinstance(inner_node, ast.FunctionDef)
                        and inner_node.name == method_name
                    ):
                        return MethodPlacement.INNER
                break

        # Fallback
        return METHOD_PLACEMENT.get(method_name, MethodPlacement.OUTER)

    def get_method_content(self, method_name: str) -> Optional[str]:
        """Get method content from resolved nodes."""
        # First, try qualified name matches (these have content from placeholder resolution)
        for name, node in self._method_nodes.items():
            if name.endswith(f".{method_name}"):
                content = node.get("content")
                if content:  # Only return if content exists
                    return content

        # Fallback to exact match (might be synthetic node without content)
        node = self._method_nodes.get(method_name)
        if node:
            return node.get("content")

        return None

    def get_method_id(self, method_name: str) -> Optional[str]:
        """Get method ID from resolved nodes."""
        # First, try qualified name matches (these have IDs from placeholder resolution)
        for name, node in self._method_nodes.items():
            if name.endswith(f".{method_name}"):
                node_id = node.get("id")
                if node_id:  # Only return if ID exists
                    return node_id

        # Fallback to exact match (might be synthetic node without ID)
        node = self._method_nodes.get(method_name)
        if node:
            return node.get("id")

        return None

    def get_inner_class_content(self) -> Optional[str]:
        """
        Extract inner Action class content from resolved structure.

        Returns the inner class code if available, used for extracting
        dataclass attributes.
        """
        if self._inner_class_node:
            return self._inner_class_node.get("content")

        # Fallback: extract from resolved content via AST
        if not self._resolved_content:
            return None

        try:
            tree = ast.parse(self._resolved_content)
        except SyntaxError:
            return None

        # Find outer class
        outer_class = None
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and node.name == self.outer_class_name:
                outer_class = node
                break

        if not outer_class:
            return None

        # Find inner Action class
        for node in outer_class.body:
            if isinstance(node, ast.ClassDef) and node.name == "Action":
                # Extract source code for this class node
                return ast.unparse(node)

        return None

    def get_inner_class_id(self) -> Optional[str]:
        """Get the node ID of the inner Action class."""
        if self._inner_class_node:
            return self._inner_class_node.get("id")

        # Try to find in all nodes
        for node_id, node_data in self._all_nodes.items():
            if node_data.get("type") == "CLASS" and "Action" in node_data.get(
                "name", ""
            ):
                return node_id

        return None

    @property
    def inner_class_content(self) -> Optional[str]:
        """Backward compatibility: get inner class content."""
        return self.get_inner_class_content()

    @property
    def inner_class_id(self) -> Optional[str]:
        """Backward compatibility: get inner class ID."""
        return self.get_inner_class_id()

    @property
    def required_methods(self) -> List[str]:
        """
        Get list of required method names from resolved structure.

        Returns method names from both outer and inner classes,
        extracted from the resolved nodes.
        """
        if not self._method_nodes:
            return []

        # Extract base method names (without class prefix)
        method_names = []
        for qualified_name in self._method_nodes.keys():
            # Extract last component: "OuterClass.InnerClass.method" -> "method"
            base_name = qualified_name.split(".")[-1]
            if base_name not in method_names:
                method_names.append(base_name)

        return method_names

    def to_structural_template(self) -> str:
        """
        Generate a structural template from resolved content.

        If structure hasn't been expanded yet, returns a simple placeholder template.
        """
        if self._resolved_content:
            # Use actual resolved structure
            return self._resolved_content

        # Fallback: return placeholder content as-is
        return self.outer_class_content_raw or f"class {self.outer_class_name}: pass"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "outer_class_name": self.outer_class_name,
            "outer_class_id": self.outer_class_id,
            "outer_class_content_raw": self.outer_class_content_raw,
            "has_resolved_content": self._resolved_content is not None,
            "num_resolved_nodes": len(self._all_nodes),
        }

    @classmethod
    def from_graph_record(cls, record: Dict[str, Any]) -> "ADStructuralBlueprint":
        """
        Create blueprint from Neo4j query result.

        Only requires outer class with placeholder content.
        Structure expansion happens later via expand_structure().
        """
        return cls(
            outer_class_name=record.get("name", "UnknownAction"),
            outer_class_id=record.get("node_id"),
            outer_class_content_raw=record.get("content"),
        )

    def expand_structure(self, graph_store) -> None:
        """
        Expand placeholder structure by recursively resolving all nested nodes.

        Similar to c_reconstruction.py approach - fetches nodes from graph
        and discovers structure dynamically.

        Args:
            graph_store: Neo4jGraphStore instance for querying nodes
        """
        if not self.outer_class_content_raw:
            return

        self._resolved_content = self._resolve_all_placeholders(
            self.outer_class_content_raw, graph_store
        )

        # Parse resolved content to extract method and class nodes
        self._extract_structure_from_resolved()

    def _resolve_all_placeholders(
        self, content: str, graph_store, base_indent: int = 0
    ) -> str:
        """
        Recursively resolve all placeholders in content.

        Args:
            content: Code content with placeholders like {:CLASS:Name_abc123}
            graph_store: Neo4jGraphStore instance
            base_indent: Base indentation level

        Returns:
            Content with all placeholders resolved
        """
        lines = content.split("\n")
        result_lines = []

        for line in lines:
            # Find all placeholders in this line
            placeholders = re.findall(r"\{:[A-Z]+:[^}]+\}", line)

            if not placeholders:
                result_lines.append(line)
                continue

            # Get the indentation of the line containing the placeholder
            placeholder_indent = len(line) - len(line.lstrip())
            target_indent = base_indent + placeholder_indent

            # Replace each placeholder
            for placeholder in placeholders:
                resolved = self._resolve_placeholder(
                    placeholder, graph_store, target_indent
                )

                if resolved:
                    # If line only contains placeholder, replace entire line
                    if line.strip() == placeholder:
                        adjusted_resolved = self._adjust_indentation(
                            resolved, target_indent
                        )
                        resolved_lines = adjusted_resolved.split("\n")
                        result_lines.extend(resolved_lines)
                        break
                    else:
                        # Inline replacement
                        line = line.replace(placeholder, resolved)
                else:
                    # Keep placeholder if resolution failed
                    line = line.replace(placeholder, f"# UNRESOLVED: {placeholder}")
            else:
                # If we didn't break, append the modified line
                result_lines.append(line)

        return "\n".join(result_lines)

    def _resolve_placeholder(
        self, placeholder: str, graph_store, current_indent: int = 0
    ) -> Optional[str]:
        """
        Resolve a single placeholder by fetching from Neo4j.

        Args:
            placeholder: Placeholder like {:CLASS:Name_abc123}
            graph_store: Neo4jGraphStore instance
            current_indent: Current indentation level

        Returns:
            Resolved code content or None
        """
        # Extract node ID from placeholder
        match = re.search(r"\{:([A-Z]+):(.+?)_([a-f0-9]+)\}", placeholder)
        if not match:
            return None

        node_type, name_part, node_id_suffix = match.groups()

        # Fetch node from graph
        node_data = self._fetch_node_by_id(graph_store, node_id_suffix)
        if not node_data:
            # Try with full name_suffix
            full_id = f"{name_part}_{node_id_suffix}"
            node_data = self._fetch_node_by_id(graph_store, full_id)

        if not node_data:
            return None

        # Store node for later reference
        node_name = node_data.get("name", name_part)
        if node_type == "METHOD":
            self._method_nodes[node_name] = node_data
        elif node_type == "CLASS" and "Action" in node_name:
            self._inner_class_node = node_data

        self._all_nodes[node_data["id"]] = node_data

        # Get content and recursively resolve nested placeholders
        content = node_data.get("content", "")
        if "{:" in content:
            # Resolve nested placeholders with base_indent=0 since the content
            # from Neo4j already has its own relative indentation
            content = self._resolve_all_placeholders(
                content, graph_store, base_indent=0
            )

        return content

    @staticmethod
    def _fetch_node_by_id(graph_store, node_id: str) -> Optional[Dict[str, Any]]:
        """Fetch node by ID from Neo4j."""
        query = """
        MATCH (n {id: $node_id})
        RETURN n.id AS id, n.name AS name, n.type AS type,
               n.content AS content, n.description AS description
        """
        try:
            results = graph_store.query(query, {"node_id": node_id})
            return results[0] if results else None
        except Exception:
            return None

    @staticmethod
    def _adjust_indentation(code: str, target_indent: int) -> str:
        """Adjust code indentation to target level."""
        lines = code.split("\n")
        if not lines:
            return code

        # Find minimum indentation (excluding empty lines)
        min_indent = float("inf")
        for line in lines:
            if line.strip():
                indent = len(line) - len(line.lstrip())
                min_indent = min(min_indent, indent)

        if min_indent == float("inf"):
            min_indent = 0

        # Adjust all lines
        adjusted_lines = []
        for line in lines:
            if not line.strip():
                adjusted_lines.append("")
            else:
                current_indent = len(line) - len(line.lstrip())
                relative_indent = current_indent - min_indent
                new_indent = target_indent + relative_indent
                adjusted_lines.append(" " * new_indent + line.lstrip())

        return "\n".join(adjusted_lines)

    def _extract_structure_from_resolved(self) -> None:
        """
        Parse resolved content to extract structural information.

        Populates _inner_class_node and _method_nodes from AST analysis.
        """
        if not self._resolved_content:
            return

        try:
            tree = ast.parse(self._resolved_content)
        except SyntaxError:
            return

        # Find outer class
        outer_class = None
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and node.name == self.outer_class_name:
                outer_class = node
                break

        if not outer_class:
            return

        # Extract methods from outer class
        for node in outer_class.body:
            if isinstance(node, ast.FunctionDef):
                method_name = node.name
                # Try to find in stored nodes
                if method_name not in self._method_nodes:
                    # Store synthetic node info
                    self._method_nodes[method_name] = {
                        "name": method_name,
                        "type": "METHOD",
                        "placement": "outer",
                    }

        # Find inner Action class
        for node in outer_class.body:
            if isinstance(node, ast.ClassDef) and node.name == "Action":
                # Extract methods from inner class
                for inner_node in node.body:
                    if isinstance(inner_node, ast.FunctionDef):
                        method_name = inner_node.name
                        if method_name not in self._method_nodes:
                            self._method_nodes[method_name] = {
                                "name": method_name,
                                "type": "METHOD",
                                "placement": "inner",
                            }
                break


# ==============================================================================
# Retrieval Tracking Dataclasses


@dataclass
class RetrievalStep:
    """
    Captures a single retrieval operation with provenance.

    Records query -> result mapping for analysis.
    """

    step_id: str = ""
    step_name: str = ""
    step_order: int = 0

    # Query
    query_text: str = ""
    query_type: str = ""  # "semantic_search", "graph_traversal", "hybrid_search"

    # Filters
    filters_applied: Dict[str, Any] = field(default_factory=dict)
    exclusion_keywords: List[str] = field(default_factory=list)

    # Targets
    target_node_types: List[str] = field(default_factory=list)
    target_modalities: List[str] = field(default_factory=list)

    # Timing
    duration_ms: float = 0.0

    # Results
    candidates_scanned: int = 0
    matches_returned: int = 0

    # Score stats (computed)
    score_min: float = 0.0
    score_max: float = 0.0
    score_mean: float = 0.0
    score_std: float = 0.0

    # Match details
    match_details: List[Dict[str, Any]] = field(default_factory=list)

    # Graph traversal info
    source_node_ids: List[str] = field(default_factory=list)
    relationship_types_traversed: List[str] = field(default_factory=list)
    traversal_depth: int = 0

    # Error tracking
    had_error: bool = False
    error_message: str = ""

    def add_match_detail(
        self,
        node_id: str,
        score: float,
        node_type: str,
        modality: str,
        name: str,
        discovery_method: str,
        score_breakdown: Optional[Dict[str, float]] = None,
        source_node_id: Optional[str] = None,
        relationship_type: Optional[str] = None,
    ) -> None:
        """Add detailed info for a retrieved match."""
        detail = {
            "node_id": node_id,
            "score": score,
            "node_type": node_type,
            "modality": modality,
            "name": name,
            "discovery_method": discovery_method,
            "rank": len(self.match_details) + 1,
        }
        if score_breakdown:
            detail["score_breakdown"] = score_breakdown
        if source_node_id:
            detail["source_node_id"] = source_node_id
        if relationship_type:
            detail["relationship_type"] = relationship_type
        self.match_details.append(detail)

    def compute_score_stats(self) -> None:
        """Compute score statistics from match details."""
        if not self.match_details:
            return
        scores = [m["score"] for m in self.match_details]
        self.score_min = min(scores)
        self.score_max = max(scores)
        self.score_mean = sum(scores) / len(scores)
        if len(scores) > 1:
            mean = self.score_mean
            self.score_std = (sum((s - mean) ** 2 for s in scores) / len(scores)) ** 0.5

    def to_dict(self) -> Dict[str, Any]:
        return {
            "step_id": self.step_id,
            "step_name": self.step_name,
            "step_order": self.step_order,
            "query_text": self.query_text,
            "query_type": self.query_type,
            "filters_applied": self.filters_applied,
            "exclusion_keywords": self.exclusion_keywords,
            "target_node_types": self.target_node_types,
            "target_modalities": self.target_modalities,
            "duration_ms": self.duration_ms,
            "candidates_scanned": self.candidates_scanned,
            "matches_returned": self.matches_returned,
            "score_stats": {
                "min": self.score_min,
                "max": self.score_max,
                "mean": self.score_mean,
                "std": self.score_std,
            },
            "match_details": self.match_details,
            "graph_traversal": (
                {
                    "source_node_ids": self.source_node_ids,
                    "relationship_types": self.relationship_types_traversed,
                    "depth": self.traversal_depth,
                }
                if self.source_node_ids
                else None
            ),
            "had_error": self.had_error,
            "error_message": self.error_message if self.had_error else None,
        }


@dataclass
class RetrievalTrace:
    """
    Complete trace of all retrieval operations for a component.

    Tracks: Concept Query -> Document Expansion -> Code Retrieval
    """

    component: str = ""
    target_action: str = ""

    steps: List[RetrievalStep] = field(default_factory=list)

    # Timing
    total_retrieval_time_ms: float = 0.0

    # Aggregates
    total_nodes_retrieved: int = 0
    unique_node_ids: List[str] = field(default_factory=list)

    # Distributions
    node_types_distribution: Dict[str, int] = field(default_factory=dict)
    modalities_distribution: Dict[str, int] = field(default_factory=dict)
    discovery_methods_distribution: Dict[str, int] = field(default_factory=dict)

    # source path (source_id -> [target_ids])
    node_source_graph: Dict[str, List[str]] = field(default_factory=dict)

    def add_step(self, step: RetrievalStep) -> None:
        """Add a retrieval step and update aggregates."""
        step.step_order = len(self.steps) + 1
        self.steps.append(step)

        for match in step.match_details:
            node_id = match["node_id"]
            if node_id not in self.unique_node_ids:
                self.unique_node_ids.append(node_id)
                self.total_nodes_retrieved += 1

            # Update distributions
            nt = match.get("node_type", "UNKNOWN")
            self.node_types_distribution[nt] = (
                self.node_types_distribution.get(nt, 0) + 1
            )

            mod = match.get("modality", "UNKNOWN")
            self.modalities_distribution[mod] = (
                self.modalities_distribution.get(mod, 0) + 1
            )

            dm = match.get("discovery_method", "unknown")
            self.discovery_methods_distribution[dm] = (
                self.discovery_methods_distribution.get(dm, 0) + 1
            )

            # Track provenance
            source = match.get("source_node_id")
            if source:
                if source not in self.node_source_graph:
                    self.node_source_graph[source] = []
                self.node_source_graph[source].append(node_id)

    def finalize(self) -> None:
        """Compute final aggregates."""
        self.total_retrieval_time_ms = sum(s.duration_ms for s in self.steps)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "component": self.component,
            "target_action": self.target_action,
            "steps": [s.to_dict() for s in self.steps],
            "total_retrieval_time_ms": self.total_retrieval_time_ms,
            "total_nodes_retrieved": self.total_nodes_retrieved,
            "unique_node_count": len(self.unique_node_ids),
            "node_types_distribution": self.node_types_distribution,
            "modalities_distribution": self.modalities_distribution,
            "discovery_methods_distribution": self.discovery_methods_distribution,
            "node_provenance_graph": self.node_source_graph,
            "summary": {
                "total_steps": len(self.steps),
                "steps_with_errors": sum(1 for s in self.steps if s.had_error),
                "avg_matches_per_step": (
                    sum(s.matches_returned for s in self.steps) / len(self.steps)
                    if self.steps
                    else 0
                ),
            },
        }


# ==============================================================================
# Context and Result Dataclasses


@dataclass
class ComponentContext:
    """Retrieved context for a single component generation."""

    component: GenerationComponent

    # Retrieved results by category
    concepts: List[QueryMatch] = field(default_factory=list)
    documentation: List[QueryMatch] = field(default_factory=list)
    examples: List[QueryMatch] = field(default_factory=list)
    code_snippets: List[QueryMatch] = field(default_factory=list)

    # Metadata
    retrieval_time_ms: float = 0.0
    total_nodes_retrieved: int = 0

    # Metrics
    retrieval_metrics: Optional[ComponentRetrievalMetrics] = None
    retrieval_trace: Optional[RetrievalTrace] = None

    def compute_metrics(self) -> ComponentRetrievalMetrics:
        """Compute and store retrieval metrics."""
        self.retrieval_metrics = ComponentRetrievalMetrics()
        self.retrieval_metrics.compute_from_matches(
            self.concepts, self.documentation, self.examples, self.code_snippets
        )
        return self.retrieval_metrics

    def format_for_prompt(self, max_snippets: int = 5) -> str:
        """Format context for LLM prompt."""
        sections = []

        if self.concepts:
            sections.append("**Relevant Concepts:**")
            for c in self.concepts[:max_snippets]:
                desc = c.description or c.content or "(no description)"
                sections.append(f"- {c.name}: {desc[:200]}...")

        if self.documentation:
            sections.append("\n**Documentation:**")
            for d in self.documentation[:max_snippets]:
                content = d.content or d.description or "(no content)"
                sections.append(f"- {d.name}:\n{content[:500]}...")

        if self.code_snippets:
            sections.append("\n**Code Examples:**")
            for s in self.code_snippets[:max_snippets]:
                code = s.content or "(no code)"
                sections.append(f"```python\n# {s.name}\n{code[:800]}\n```")

        return "\n".join(sections) if sections else "(No context retrieved)"

    def to_dict(self) -> Dict[str, Any]:
        # Serialize code snippets with detailed retrieval metadata
        code_snippets_data = []
        for s in self.code_snippets:
            snippet_dict = {
                "node_id": s.node_id,
                "name": s.name,
                "score": s.score,
                "node_type": s.node_type,
            }
            # Include retrieval metadata if available
            if s.retrieval_metadata:
                snippet_dict["source_class"] = s.retrieval_metadata.get("source_class")
                snippet_dict["action_type"] = s.retrieval_metadata.get("action_type")
                snippet_dict["method_name"] = s.retrieval_metadata.get("method_name")
            # Include similarity breakdown if available
            if s.similarity_breakdown:
                snippet_dict["similarity_breakdown"] = s.similarity_breakdown
            code_snippets_data.append(snippet_dict)

        return {
            "component": self.component.value,
            "concepts_count": len(self.concepts),
            "documentation_count": len(self.documentation),
            "examples_count": len(self.examples),
            "code_snippets_count": len(self.code_snippets),
            "retrieval_time_ms": self.retrieval_time_ms,
            "total_nodes_retrieved": self.total_nodes_retrieved,
            "avg_retrieval_score": (
                sum(s.score for s in self.code_snippets) / len(self.code_snippets)
                if self.code_snippets
                else 0.0
            ),
            "retrieved_nodes": code_snippets_data,
            "retrieval_metrics": (
                self.retrieval_metrics.to_dict() if self.retrieval_metrics else None
            ),
            "retrieval_trace": (
                self.retrieval_trace.to_dict() if self.retrieval_trace else None
            ),
        }


@dataclass
class ComponentGenerationResult:
    """Result from generating a single component."""

    component: GenerationComponent
    generated_code: str

    # LLM interaction
    llm_prompt: str
    llm_response: str

    # Timing
    generation_time_ms: float
    llm_time_ms: float

    # Validation
    syntax_valid: bool = False
    validation_errors: List[str] = field(default_factory=list)
    retrieval_context: Optional[ComponentContext] = None

    # Metrics (for S3 pipeline)
    metrics: Optional[Any] = None  # MetricsResult from _s3_metrics

    def to_dict(self) -> Dict[str, Any]:
        return {
            "component": self.component.value,
            "generated_code": self.generated_code,
            "retrieval_context": (
                self.retrieval_context.to_dict() if self.retrieval_context else None
            ),
            "generation_time_ms": self.generation_time_ms,
            "llm_time_ms": self.llm_time_ms,
            "syntax_valid": self.syntax_valid,
            "validation_errors": self.validation_errors,
        }


# ==============================================================================
# Generation Result


@dataclass
class GenerationResult:
    """Complete result from generating an ActionDesignator."""

    # Identification
    target_action: ActionDesignatorType
    exemplar_used: Optional[ActionDesignatorType]

    # Output
    generated_code: str
    ground_truth_code: Optional[str]

    # Per-component results
    components: List[ComponentGenerationResult] = field(default_factory=list)

    # Metrics (imported types)
    similarity_metrics: Optional["CodeSimilarityMetrics"] = None
    framework_metrics: Optional[FrameworkUtilizationMetrics] = None
    structural_metrics: Optional[StructuralCompletenessMetrics] = None
    method_level_metrics: Optional["MethodLevelMetrics"] = None

    # Metadata
    config: Optional[Any] = None  # GenerationConfig
    total_time_ms: float = 0.0
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    # Validation
    syntax_valid: bool = False
    validation_errors: List[str] = field(default_factory=list)

    # Aggregate retrieval metrics
    aggregate_retrieval_metrics: Optional[Dict[str, Any]] = None
    all_retrieval_traces: Optional[Dict[str, Any]] = None

    def compute_aggregate_retrieval_metrics(self) -> Dict[str, Any]:
        """Compute aggregate retrieval metrics across all components."""
        if not self.components:
            return {}

        total_node_types: Dict[str, int] = {}
        total_modalities: Dict[str, int] = {}
        all_scores: List[float] = []
        all_depths: List[int] = []
        all_rel_types: set = set()
        discovery_methods: Dict[str, int] = {}

        total_retrieval_time_ms = 0.0
        component_traces: Dict[str, Any] = {}
        all_steps_summary: List[Dict[str, Any]] = []
        total_nodes_count = 0

        for comp_result in self.components:
            ctx = comp_result.retrieval_context

            # Skip if no retrieval context (e.g., S3 components)
            if ctx is None:
                continue

            total_retrieval_time_ms += ctx.retrieval_time_ms

            # Try retrieval_metrics first, fall back to direct code_snippets
            if ctx.retrieval_metrics:
                metrics = ctx.retrieval_metrics
                for nt, count in metrics.node_types_retrieved.items():
                    total_node_types[nt] = total_node_types.get(nt, 0) + count
                for mod, count in metrics.modalities_retrieved.items():
                    total_modalities[mod] = total_modalities.get(mod, 0) + count
                if metrics.avg_similarity_score > 0:
                    all_scores.append(metrics.avg_similarity_score)
                if metrics.max_traversal_depth > 0:
                    all_depths.append(metrics.max_traversal_depth)
                all_rel_types.update(metrics.relationship_types_used)
                total_nodes_count += (
                    metrics.concepts_retrieved
                    + metrics.documentation_retrieved
                    + metrics.examples_retrieved
                    + metrics.code_snippets_retrieved
                )
            elif ctx.code_snippets:
                # Fallback: aggregate directly from code_snippets
                for snippet in ctx.code_snippets:
                    node_type = snippet.node_type or "CODE"
                    total_node_types[node_type] = total_node_types.get(node_type, 0) + 1
                    modality = snippet.modality or "code"
                    total_modalities[modality] = total_modalities.get(modality, 0) + 1
                    if snippet.score > 0:
                        all_scores.append(snippet.score)

                total_nodes_count += len(ctx.code_snippets)

            if ctx.retrieval_trace:
                trace = ctx.retrieval_trace
                component_traces[comp_result.component.value] = trace.to_dict()

                for step in trace.steps:
                    for match in step.match_details:
                        dm = match.get("discovery_method", "unknown")
                        discovery_methods[dm] = discovery_methods.get(dm, 0) + 1

                    all_steps_summary.append(
                        {
                            "component": comp_result.component.value,
                            "step_name": step.step_name,
                            "query_type": step.query_type,
                            "query_text": step.query_text,
                            "matches_returned": step.matches_returned,
                            "duration_ms": step.duration_ms,
                            "had_error": step.had_error,
                            "score_mean": step.score_mean,
                        }
                    )

        self.aggregate_retrieval_metrics = {
            "total_nodes_retrieved": total_nodes_count
            or sum(total_node_types.values()),
            "node_types_distribution": total_node_types,
            "modalities_distribution": total_modalities,
            "avg_similarity_score": (
                sum(all_scores) / len(all_scores) if all_scores else 0.0
            ),
            "max_traversal_depth": max(all_depths) if all_depths else 0,
            "avg_traversal_depth": (
                sum(all_depths) / len(all_depths) if all_depths else 0.0
            ),
            "relationship_types_used": list(all_rel_types),
            "discovery_method_distribution": discovery_methods,
            "total_retrieval_time_ms": total_retrieval_time_ms,
            "components_with_context": len(
                [
                    c
                    for c in self.components
                    if c.retrieval_context is not None
                    and c.retrieval_context.total_nodes_retrieved > 0
                ]
            ),
            "total_retrieval_steps": len(all_steps_summary),
            "steps_with_errors": sum(
                1 for s in all_steps_summary if s.get("had_error")
            ),
        }

        self.all_retrieval_traces = {
            "component_traces": component_traces,
            "all_steps_summary": all_steps_summary,
        }

        return self.aggregate_retrieval_metrics

    def to_dict(self, include_traces: bool = True) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        if self.aggregate_retrieval_metrics is None:
            self.compute_aggregate_retrieval_metrics()

        result = {
            "target_action": self.target_action.value,
            "exemplar_used": self.exemplar_used.value if self.exemplar_used else None,
            "generated_code": self.generated_code,
            "ground_truth_available": self.ground_truth_code is not None,
            "metrics_explanation": {
                "char_similarity": "Character-level similarity using difflib.SequenceMatcher on normalized code (imports/docstrings/comments stripped). Range: 0-1.",
                "ast_similarity": "Structural similarity comparing parsed AST trees. Captures code structure regardless of naming. Range: 0-1.",
                "line_match_ratio": "Proportion of lines that match between generated and ground truth. Range: 0-1.",
                "framework_score": "Combined score: 40% structure checks + 60% concept F1. Measures PyCRAM pattern adherence. Range: 0-1.",
                "concept_precision": "Fraction of generated PyCRAM concepts that appear in ground truth.",
                "concept_recall": "Fraction of ground truth PyCRAM concepts that appear in generated code.",
            },
            "components": [c.to_dict() for c in self.components],
            "similarity_metrics": (
                self.similarity_metrics
                if isinstance(self.similarity_metrics, dict)
                else (
                    self.similarity_metrics.to_dict()
                    if self.similarity_metrics
                    else None
                )
            ),
            "framework_metrics": (
                self.framework_metrics
                if isinstance(self.framework_metrics, dict)
                else (
                    self.framework_metrics.to_dict() if self.framework_metrics else None
                )
            ),
            "structural_metrics": (
                self.structural_metrics
                if isinstance(self.structural_metrics, dict)
                else (
                    self.structural_metrics.to_dict()
                    if self.structural_metrics
                    else None
                )
            ),
            "method_level_metrics": (
                self.method_level_metrics
                if isinstance(self.method_level_metrics, dict)
                else (
                    self.method_level_metrics.to_dict()
                    if self.method_level_metrics
                    else None
                )
            ),
            "aggregate_retrieval_metrics": self.aggregate_retrieval_metrics,
            "config": (
                self.config.to_dict() if hasattr(self.config, "to_dict") else None
            ),
            "total_time_ms": self.total_time_ms,
            "created_at": self.created_at,
            "syntax_valid": self.syntax_valid,
            "validation_errors": self.validation_errors,
        }

        if include_traces and self.all_retrieval_traces:
            result["retrieval_traces"] = self.all_retrieval_traces

        return result

    def save_retrieval_traces(self, output_dir: Path) -> Path:
        """Save retrieval traces to separate file."""
        if self.all_retrieval_traces is None:
            self.compute_aggregate_retrieval_metrics()

        output_dir.mkdir(parents=True, exist_ok=True)
        trace_file = output_dir / f"{self.target_action.value}_retrieval_traces.json"

        trace_data = {
            "target_action": self.target_action.value,
            "created_at": self.created_at,
            **self.all_retrieval_traces,
        }

        with open(trace_file, "w", encoding="utf-8") as f:
            json.dump(trace_data, f, indent=2)

        return trace_file


# ==============================================================================
# Experiment Result


@dataclass
class GenerationExperimentResult:
    """Aggregated results from generation experiments."""

    results: List[GenerationResult] = field(default_factory=list)
    exemplar_strategy: Optional[Any] = None  # ExemplarStrategy
    total_actions: int = 0
    successful_count: int = 0
    syntax_valid_count: int = 0

    # Code similarity aggregates (vs ground truth)
    avg_char_similarity: float = 0.0
    avg_ast_similarity: float = 0.0
    avg_line_match_ratio: float = 0.0

    # Framework/structural aggregates
    avg_framework_score: float = 0.0
    avg_structural_completeness: float = 0.0

    # Method-level aggregates (excluding stubs)
    avg_method_char_similarity: float = 0.0
    avg_method_ast_similarity: float = 0.0
    avg_method_line_match_ratio: float = 0.0
    total_methods_evaluated: int = 0
    total_methods_excluded: int = 0

    # Timing
    avg_generation_time_ms: float = 0.0

    # Retrieval aggregates
    avg_nodes_retrieved: float = 0.0
    avg_retrieval_score: float = 0.0
    total_node_types_distribution: Dict[str, int] = field(default_factory=dict)
    total_discovery_methods: Dict[str, int] = field(default_factory=dict)

    # Per-action breakdown
    per_action_metrics: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_summary_dict(self) -> dict:
        """Structured summary for JSON serialization and reporting."""
        return {
            "total_actions": self.total_actions,
            "successful_count": self.successful_count,
            "syntax_valid_count": self.syntax_valid_count,
            "similarity_metrics": {
                "avg_char_similarity": self.avg_char_similarity,
                "avg_ast_similarity": self.avg_ast_similarity,
                "avg_line_match_ratio": self.avg_line_match_ratio,
            },
            "method_level_metrics": {
                "avg_char_similarity": self.avg_method_char_similarity,
                "avg_ast_similarity": self.avg_method_ast_similarity,
                "avg_line_match_ratio": self.avg_method_line_match_ratio,
                "total_methods_evaluated": self.total_methods_evaluated,
                "total_methods_excluded": self.total_methods_excluded,
            },
            "framework_metrics": {
                "avg_framework_score": self.avg_framework_score,
                "avg_structural_completeness": self.avg_structural_completeness,
            },
            "retrieval_metrics": {
                "avg_nodes_retrieved": self.avg_nodes_retrieved,
                "avg_retrieval_score": self.avg_retrieval_score,
            },
            "avg_generation_time_ms": self.avg_generation_time_ms,
            "per_action_metrics": self.per_action_metrics,
        }

    def compute_averages(self) -> None:
        """Compute averages from all individual results."""
        if not self.results:
            return

        self.total_actions = len(self.results)
        self.successful_count = sum(1 for r in self.results if r.generated_code)
        self.syntax_valid_count = sum(1 for r in self.results if r.syntax_valid)

        # Collect values for code similarity
        char_similarities = []
        ast_similarities = []
        line_match_ratios = []

        # Framework/structural
        framework_scores = []
        structural_scores = []

        # Method-level
        method_char_sims = []
        method_ast_sims = []
        method_line_ratios = []
        methods_evaluated = 0
        methods_excluded = 0

        # Timing
        times = []

        # Retrieval
        nodes_counts = []
        retrieval_scores = []

        for r in self.results:
            times.append(r.total_time_ms)

            # Code similarity metrics
            if r.similarity_metrics:
                char_similarities.append(r.similarity_metrics.char_similarity)
                ast_similarities.append(r.similarity_metrics.ast_similarity)
                line_match_ratios.append(r.similarity_metrics.line_match_ratio)

            # Framework metrics (handle both object and dict)
            if r.framework_metrics:
                if isinstance(r.framework_metrics, dict):
                    framework_scores.append(
                        r.framework_metrics.get("framework_score", 0.0)
                    )
                else:
                    framework_scores.append(r.framework_metrics.framework_score)

            # Structural metrics (handle both object and dict)
            if r.structural_metrics:
                if isinstance(r.structural_metrics, dict):
                    structural_scores.append(
                        r.structural_metrics.get("required_completeness", 0.0)
                    )
                else:
                    structural_scores.append(r.structural_metrics.required_completeness)

            # Method-level metrics (handle both object and dict)
            if r.method_level_metrics:
                mlm = r.method_level_metrics
                if isinstance(mlm, dict):
                    if mlm.get("avg_char_similarity", 0) > 0:
                        method_char_sims.append(mlm.get("avg_char_similarity", 0))
                    if mlm.get("avg_ast_similarity", 0) > 0:
                        method_ast_sims.append(mlm.get("avg_ast_similarity", 0))
                    if mlm.get("avg_line_match_ratio", 0) > 0:
                        method_line_ratios.append(mlm.get("avg_line_match_ratio", 0))
                    methods_evaluated += mlm.get("methods_evaluated", 0)
                    methods_excluded += mlm.get("methods_excluded", 0)
                else:
                    if mlm.avg_char_similarity > 0:
                        method_char_sims.append(mlm.avg_char_similarity)
                    if mlm.avg_ast_similarity > 0:
                        method_ast_sims.append(mlm.avg_ast_similarity)
                    if mlm.avg_line_match_ratio > 0:
                        method_line_ratios.append(mlm.avg_line_match_ratio)
                    methods_evaluated += mlm.methods_evaluated
                    methods_excluded += mlm.methods_excluded

            # Retrieval metrics
            if r.aggregate_retrieval_metrics:
                agg = r.aggregate_retrieval_metrics
                nodes_counts.append(agg.get("total_nodes_retrieved", 0))
                retrieval_scores.append(agg.get("avg_similarity_score", 0))

                for nt, count in agg.get("node_types_distribution", {}).items():
                    self.total_node_types_distribution[nt] = (
                        self.total_node_types_distribution.get(nt, 0) + count
                    )
                for method, count in agg.get(
                    "discovery_method_distribution", {}
                ).items():
                    self.total_discovery_methods[method] = (
                        self.total_discovery_methods.get(method, 0) + count
                    )

            # Per-action metrics breakdown
            per_action_data = {
                "syntax_valid": r.syntax_valid,
                "exemplar_used": r.exemplar_used.value if r.exemplar_used else None,
                "generation_time_ms": r.total_time_ms,
            }

            # Extract metrics from standard fields (works for all pipelines)
            per_action_data.update(
                {
                    "char_similarity": (
                        r.similarity_metrics.char_similarity
                        if r.similarity_metrics
                        else None
                    ),
                    "ast_similarity": (
                        r.similarity_metrics.ast_similarity
                        if r.similarity_metrics
                        else None
                    ),
                    "line_match_ratio": (
                        r.similarity_metrics.line_match_ratio
                        if r.similarity_metrics
                        else None
                    ),
                    "framework_score": (
                        r.framework_metrics.get("framework_score", 0.0)
                        if isinstance(r.framework_metrics, dict)
                        else (
                            r.framework_metrics.framework_score
                            if r.framework_metrics
                            else None
                        )
                    ),
                    "structural_completeness": (
                        r.structural_metrics.get("required_completeness", 0.0)
                        if isinstance(r.structural_metrics, dict)
                        else (
                            r.structural_metrics.required_completeness
                            if r.structural_metrics
                            else None
                        )
                    ),
                    "component_ast_similarity": (
                        r.method_level_metrics.get("avg_ast_similarity", 0.0)
                        if isinstance(r.method_level_metrics, dict)
                        else (
                            r.method_level_metrics.avg_ast_similarity
                            if r.method_level_metrics
                            else None
                        )
                    ),
                }
            )

            # Extract S3-specific metadata if available (from component.metrics)
            if (
                r.components
                and hasattr(r.components[0], "metrics")
                and r.components[0].metrics
            ):
                s3_metrics = r.components[0].metrics
                per_action_data.update(
                    {
                        "lines_of_code": getattr(s3_metrics, "lines_of_code", None),
                        "num_classes": getattr(s3_metrics, "num_classes", None),
                        "num_methods": getattr(s3_metrics, "num_methods", None),
                        "num_attributes": getattr(s3_metrics, "num_attributes", None),
                        "complexity_ratio": getattr(
                            s3_metrics, "complexity_ratio", None
                        ),
                        "apis_used": getattr(s3_metrics, "apis_used", []),
                        "hallucinated_apis": getattr(
                            s3_metrics, "hallucinated_apis", []
                        ),
                        "hallucinated_apis_count": len(
                            getattr(s3_metrics, "hallucinated_apis", [])
                        ),
                        "valid_apis_count": len(getattr(s3_metrics, "valid_apis", [])),
                        "missing_methods": getattr(s3_metrics, "missing_methods", []),
                        "extra_methods": getattr(s3_metrics, "extra_methods", []),
                    }
                )

            self.per_action_metrics[r.target_action.value] = per_action_data

        # Compute and store averages (None if no valid samples)
        self.avg_char_similarity = (
            sum(char_similarities) / len(char_similarities)
            if char_similarities
            else None
        )
        self.avg_ast_similarity = (
            sum(ast_similarities) / len(ast_similarities) if ast_similarities else None
        )
        self.avg_line_match_ratio = (
            sum(line_match_ratios) / len(line_match_ratios)
            if line_match_ratios
            else None
        )

        self.avg_framework_score = (
            sum(framework_scores) / len(framework_scores) if framework_scores else None
        )
        self.avg_structural_completeness = (
            sum(structural_scores) / len(structural_scores)
            if structural_scores
            else None
        )

        self.avg_method_char_similarity = (
            sum(method_char_sims) / len(method_char_sims) if method_char_sims else None
        )
        self.avg_method_ast_similarity = (
            sum(method_ast_sims) / len(method_ast_sims) if method_ast_sims else None
        )
        self.avg_method_line_match_ratio = (
            sum(method_line_ratios) / len(method_line_ratios)
            if method_line_ratios
            else None
        )
        self.total_methods_evaluated = methods_evaluated
        self.total_methods_excluded = methods_excluded

        self.avg_generation_time_ms = sum(times) / len(times) if times else 0.0

        self.avg_nodes_retrieved = (
            sum(nodes_counts) / len(nodes_counts) if nodes_counts else None
        )
        self.avg_retrieval_score = (
            sum(retrieval_scores) / len(retrieval_scores) if retrieval_scores else None
        )

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        self.compute_averages()

        # Check if this is S3 pipeline (has S3-specific metrics)
        s3_metrics = self._compute_s3_specific_metrics()

        result = {
            "exemplar_strategy": (
                self.exemplar_strategy.value
                if hasattr(self.exemplar_strategy, "value")
                else None
            ),
            # Counts
            "total_actions": self.total_actions,
            "successful_count": self.successful_count,
            "syntax_valid_count": self.syntax_valid_count,
            # Code similarity averages (whole-class level)
            "similarity_metrics": {
                "avg_char_similarity": self.avg_char_similarity,
                "avg_ast_similarity": self.avg_ast_similarity,
                "avg_line_match_ratio": self.avg_line_match_ratio,
            },
            # Method-level averages (excluding stubs)
            "method_level_metrics": {
                "avg_char_similarity": self.avg_method_char_similarity,
                "avg_ast_similarity": self.avg_method_ast_similarity,
                "avg_line_match_ratio": self.avg_method_line_match_ratio,
                "total_methods_evaluated": self.total_methods_evaluated,
                "total_methods_excluded": self.total_methods_excluded,
            },
            # Framework/structural
            "framework_metrics": {
                "avg_framework_score": self.avg_framework_score,
                "avg_structural_completeness": self.avg_structural_completeness,
            },
            # Retrieval
            "retrieval_metrics": {
                "avg_nodes_retrieved": self.avg_nodes_retrieved,
                "avg_retrieval_score": self.avg_retrieval_score,
                "total_node_types_distribution": self.total_node_types_distribution,
                "total_discovery_methods": self.total_discovery_methods,
            },
            # Timing
            "avg_generation_time_ms": self.avg_generation_time_ms,
            # Per-action breakdown
            "per_action_metrics": self.per_action_metrics,
            "created_at": self.created_at,
        }

        # Add S3-specific metrics if present
        if s3_metrics:
            result["s3_specific_metrics"] = s3_metrics

        return result

    def get_method_performance_ranking(self) -> Dict[str, List[Tuple[str, str, float]]]:
        """
        Rank method performance across all ActionDesignators.

        Returns:
            Dictionary with 'best' and 'worst' keys, each containing list of
            (action_name, method_name, ast_similarity) tuples.
        """
        method_scores = []

        for result in self.results:
            if not result.method_level_metrics:
                continue

            action_name = result.target_action.value

            for (
                method_name,
                method_result,
            ) in result.method_level_metrics.method_results.items():
                if (
                    method_result.included_in_evaluation
                    and method_result.ast_similarity > 0
                ):
                    method_scores.append(
                        (action_name, method_name, method_result.ast_similarity)
                    )

        if not method_scores:
            return {"best": [], "worst": []}

        # Sort by AST similarity
        method_scores.sort(key=lambda x: x[2], reverse=True)

        return {
            "best": method_scores[:5],  # Top 5
            "worst": method_scores[-5:],  # Bottom 5
        }

    def _parse_s3_metadata(self, llm_prompt: str) -> Dict[str, Any]:
        """Extract S3-specific metadata from the llm_prompt field."""
        import re

        metadata = {}

        # Extract escalation count
        match = re.search(r"Escalations:\s*(\d+)", llm_prompt)
        if match:
            metadata["escalation_count"] = int(match.group(1))

        # Extract total iterations
        match = re.search(r"Total Iterations:\s*(\d+)", llm_prompt)
        if match:
            metadata["total_iterations"] = int(match.group(1))

        # Extract final reference
        match = re.search(r"Final Reference:\s*([^\n]+)", llm_prompt)
        if match:
            metadata["final_reference"] = match.group(1).strip()

        # Extract complexity score
        match = re.search(r"Complexity Score:\s*([\d.]+)", llm_prompt)
        if match:
            metadata["complexity_score"] = float(match.group(1))

        return metadata

    def _compute_s3_specific_metrics(self) -> Optional[Dict[str, Any]]:
        """Compute S3-specific aggregated metrics from per-action data."""
        if not self.per_action_metrics:
            return None

        # Check if any action has S3-specific fields
        has_s3_data = any(
            "escalation_count" in metrics or "total_iterations" in metrics
            for metrics in self.per_action_metrics.values()
        )

        if not has_s3_data:
            return None

        # Aggregate S3-specific metrics
        total_escalations = 0
        total_iterations = 0
        total_hallucinated = 0
        total_apis_used = 0
        total_lines_of_code = 0
        references_used = {}
        actions_with_s3_data = 0

        for action, metrics in self.per_action_metrics.items():
            if "escalation_count" in metrics:
                actions_with_s3_data += 1
                total_escalations += metrics.get("escalation_count", 0)
                total_iterations += metrics.get("total_iterations", 0)
                total_hallucinated += metrics.get("hallucinated_apis_count", 0)
                total_apis_used += len(metrics.get("apis_used", []))
                total_lines_of_code += metrics.get("lines_of_code", 0)

                ref = metrics.get("final_reference", "unknown")
                references_used[ref] = references_used.get(ref, 0) + 1

        if actions_with_s3_data == 0:
            return None

        return {
            "avg_escalations_per_action": total_escalations / actions_with_s3_data,
            "avg_iterations_per_action": total_iterations / actions_with_s3_data,
            "total_escalations": total_escalations,
            "total_iterations": total_iterations,
            "escalation_rate": total_escalations / actions_with_s3_data,
            "reference_distribution": references_used,
            "avg_hallucinated_apis": (
                total_hallucinated / actions_with_s3_data
                if actions_with_s3_data > 0
                else 0
            ),
            "avg_apis_per_action": (
                total_apis_used / actions_with_s3_data
                if actions_with_s3_data > 0
                else 0
            ),
            "avg_lines_per_action": (
                total_lines_of_code / actions_with_s3_data
                if actions_with_s3_data > 0
                else 0
            ),
            "hallucination_rate": (
                (total_hallucinated / total_apis_used) if total_apis_used > 0 else 0
            ),
        }

    def summary(self) -> str:
        """Generate human-readable summary with metric explanations."""
        self.compute_averages()
        strategy_str = (
            self.exemplar_strategy.value
            if hasattr(self.exemplar_strategy, "value")
            else "unknown"
        )

        lines = [
            "",
            "╔" + "═" * 78 + "╗",
            "║" + " Generation Experiment Results".center(78) + "║",
            "╚" + "═" * 78 + "╝",
            "",
            f"Strategy: {strategy_str}",
            f"Total Actions: {self.total_actions} | Valid Syntax: {self.syntax_valid_count}/{self.total_actions}",
            "",
        ]

        # === Code Similarity Section ===
        # Helper to format percentages, handling None
        def fmt_pct(val):
            return f"{val:>6.2%}" if val is not None else "   N/A"

        lines.extend(
            [
                "┌─ Code Similarity (Whole Class vs Ground Truth) " + "─" * 28,
                f"│ Character Similarity:      {fmt_pct(self.avg_char_similarity)}  (difflib.SequenceMatcher)",
                f"│ AST Similarity:            {fmt_pct(self.avg_ast_similarity)}  (structural tree comparison)",
                f"│ Line Match Ratio:          {fmt_pct(self.avg_line_match_ratio)}  (matching lines proportion)",
                "└" + "─" * 78,
                "",
            ]
        )

        # === Method-Level Section ===
        lines.extend(
            [
                "┌─ Method-Level Similarity (Excluding Stubs) " + "─" * 33,
                f"│ Character Similarity:      {fmt_pct(self.avg_method_char_similarity)}",
                f"│ AST Similarity:            {fmt_pct(self.avg_method_ast_similarity)}",
                f"│ Line Match Ratio:          {fmt_pct(self.avg_method_line_match_ratio)}",
                f"│",
                f"│ Methods Evaluated:         {self.total_methods_evaluated:>6}",
                f"│ Methods Excluded (stubs):  {self.total_methods_excluded:>6}",
                "└" + "─" * 78,
                "",
            ]
        )

        # === Framework & Structure Section ===
        lines.extend(
            [
                "┌─ Framework & Structure " + "─" * 54,
                f"│ Framework Score:           {fmt_pct(self.avg_framework_score)}  (PyCRAM concepts precision/recall)",
                f"│ Structural Completeness:   {fmt_pct(self.avg_structural_completeness)}  (required components present)",
                "└" + "─" * 78,
                "",
            ]
        )

        # === Retrieval & Timing Section ===
        avg_nodes = (
            self.avg_nodes_retrieved if self.avg_nodes_retrieved is not None else 0.0
        )
        avg_gen_time = (
            self.avg_generation_time_ms
            if self.avg_generation_time_ms is not None
            else 0
        )

        lines.extend(
            [
                "┌─ Retrieval & Performance " + "─" * 52,
                f"│ Avg Nodes Retrieved:       {avg_nodes:>6.1f}",
                f"│ Avg Retrieval Score:       {fmt_pct(self.avg_retrieval_score)}",
                f"│ Avg Generation Time:       {avg_gen_time:>6.0f} ms",
                "└" + "─" * 78,
                "",
            ]
        )

        # === Best/Worst Performers ===
        if self.per_action_metrics:
            # Sort by AST similarity (primary metric)
            sorted_actions = sorted(
                [
                    (action, metrics)
                    for action, metrics in self.per_action_metrics.items()
                    if metrics.get("ast_similarity") is not None
                ],
                key=lambda x: x[1].get("ast_similarity", 0),
                reverse=True,
            )

            if sorted_actions:
                best_action, best_metrics = sorted_actions[0]
                worst_action, worst_metrics = sorted_actions[-1]

                lines.extend(
                    [
                        "┌─ Performance Highlights " + "─" * 54,
                        f"│ Best:  {best_action:<20} (AST: {fmt_pct(best_metrics.get('ast_similarity'))}, Char: {fmt_pct(best_metrics.get('char_similarity'))})",
                        f"│  Worst:  {worst_action:<20} (AST: {fmt_pct(worst_metrics.get('ast_similarity'))}, Char: {fmt_pct(worst_metrics.get('char_similarity'))})",
                        "└" + "─" * 78,
                        "",
                    ]
                )

        # === Per-Action Breakdown ===
        lines.extend(
            [
                "┌─ Per-Action Results " + "─" * 57,
                "│ Status  Action                 AST      Char     Framework Comp-AST",
                "│" + "─" * 78,
            ]
        )

        # Helper function for formatting metrics in table (reuse fmt_pct logic)
        def fmt_metric(val):
            return f"{val:.2%}" if val is not None else "  N/A "

        for action, metrics in sorted(self.per_action_metrics.items()):
            status = "" if metrics["syntax_valid"] else "✗"
            ast_sim = fmt_metric(metrics.get("ast_similarity"))
            char_sim = fmt_metric(metrics.get("char_similarity"))
            framework = fmt_metric(metrics.get("framework_score"))
            component_ast = fmt_metric(metrics.get("component_ast_similarity"))

            lines.append(
                f"│   {status}    {action:<20}   {ast_sim}    {char_sim}      {framework}     {component_ast}"
            )

        lines.extend(
            [
                "└" + "─" * 78,
                "",
            ]
        )

        # === Method-Level Best/Worst Performers ===
        method_ranking = self.get_method_performance_ranking()
        if method_ranking["best"] or method_ranking["worst"]:
            lines.extend(
                [
                    "┌─ Method-Level Performance (Top/Bottom by AST Similarity) "
                    + "─" * 19,
                ]
            )

            if method_ranking["best"]:
                lines.append("│ Best Methods:")
                for action, method, score in method_ranking["best"]:
                    lines.append(f"│    {action:<20} {method:<25} {score:>6.2%}")

            if method_ranking["worst"]:
                lines.append("│")
                lines.append("│  Worst Methods:")
                for action, method, score in method_ranking["worst"]:
                    lines.append(f"│    {action:<20} {method:<25} {score:>6.2%}")

            lines.extend(
                [
                    "└" + "─" * 78,
                    "",
                ]
            )

        return "\n".join(lines)
