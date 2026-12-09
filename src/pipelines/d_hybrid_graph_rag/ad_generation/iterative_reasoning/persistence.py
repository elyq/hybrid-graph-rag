"""
S4 Data Persistence

Saves comprehensive data for each S4 iterative reasoning run:
- Prompts sent to LLM at each step
- LLM responses and timing
- Skeleton with thoughts at each stage
- Generated code per component
- Cypher queries and retrieved context
- Grounding check results
- Final merged code and metrics

Following the same pattern as S3 persistence for consistency.
"""

__author__ = ["Janne Elias Gorsolke"]

import json
import logging
from pathlib import Path
from typing import Optional, Dict, List, Any
from datetime import datetime

from .data_structures import (
    S4IterState,
    SkeletonWithThoughts,
    ComponentThoughts,
    GroundingResult,
    Thought,
)

logger = logging.getLogger("s4_persistence")


class S4DataPersistence:
    """
    Persistence handler for S4 iterative reasoning pipeline.

    Saves ALL data generated during the pipeline run including:
    - Every prompt sent to the LLM
    - Every response received
    - All Cypher queries (including failed attempts)
    - All retrieved context
    - Component-level and run-level metrics

    Output structure:
    _output/{pipeline}/{run_id}/generation_experiments/iterative_reasoning/{action_name}/
        ├── prompts/
        │   ├── impressions_{component}.txt
        │   ├── questions_{component}.txt
        │   ├── plan_{component}_q{n}.txt
        │   ├── cypher_{component}_q{n}.txt
        │   ├── implementation_{component}.txt
        │   ├── merge.txt
        │   ├── grounding.txt
        │   └── final_review.txt
        ├── responses/
        │   ├── impressions_{component}.txt
        │   ├── questions_{component}.json
        │   ├── ... (mirrors prompts/)
        ├── components/
        │   ├── outer_class/
        │   │   ├── thoughts.json
        │   │   ├── generated_code.py
        │   │   └── context_summary.json
        │   └── ... (each component)
        ├── cypher_queries/
        │   ├── queries_log.json            # All executed queries with timing
        │   ├── failed_queries.json         # Failed queries with errors
        │   └── context_by_query.json       # Retrieved context per query
        ├── grounding/
        │   ├── grounding_result.json
        │   ├── sibling_comparisons.json
        │   └── fixes_applied.json
        ├── iterations/
        │   └── iteration_{n}.json          # State snapshot per iteration
        ├── metrics/
        │   ├── timing.json
        │   ├── llm_calls.json
        │   └── retrieval_stats.json
        ├── generated_code.py               # Final merged code
        ├── ground_truth.py                 # Ground truth for comparison
        ├── skeleton_with_thoughts.json     # Full reasoning trace
        └── run_summary.json                # Comprehensive summary
    """

    def __init__(
        self,
        base_output_dir: Path,
        run_id: str,
        action_name: str,
    ):
        self.action_name = action_name
        self.base_dir = base_output_dir / run_id / action_name.lower()
        self.base_dir.mkdir(parents=True, exist_ok=True)

        # Create all subdirectories
        self._ensure_structure()

        # Tracking counters
        self.cypher_query_count = 0
        self.llm_call_count = 0

        # Accumulate data for batch saves
        self._cypher_log: List[Dict] = []
        self._failed_cypher: List[Dict] = []
        self._llm_calls: List[Dict] = []
        self._timing_records: List[Dict] = []

        # Enhanced retrieval tracking
        self._node_labels: Dict[str, int] = {}  # Label -> count
        self._modules_retrieved: Dict[str, int] = {}  # Module path -> count
        self._relationship_types_used: Dict[str, int] = {}  # Relationship -> count
        self._node_ids_retrieved: set = set()  # Unique node IDs
        self._retrieval_by_component: Dict[str, Dict] = {}  # Component -> stats

        logger.info(f"S4 Persistence initialized: {self.base_dir}")

    def _ensure_structure(self) -> None:
        """Create all subdirectories."""
        subdirs = [
            "prompts",
            "responses",
            "components",
            "cypher_queries",
            "grounding",
            "iterations",
            "metrics",
        ]
        for subdir in subdirs:
            (self.base_dir / subdir).mkdir(parents=True, exist_ok=True)

    # ==========================================================================
    # Prompt & Response Saving (per LLM call)
    # ==========================================================================

    def save_prompt(
        self,
        prompt: str,
        step: str,
        component: Optional[str] = None,
        question_idx: Optional[int] = None,
        attempt: Optional[int] = None,
    ) -> None:
        """
        Save a prompt sent to the LLM.

        Args:
            prompt: The actual prompt text
            step: Step name (impressions, questions, plan, cypher, implementation, merge, grounding, final_review)
            component: Component name if applicable (e.g., "perform", "__init__")
            question_idx: Question index for plan/cypher steps
            attempt: Attempt number for retries
        """
        filename = self._build_filename(step, component, question_idx, attempt, ".txt")
        filepath = self.base_dir / "prompts" / filename
        filepath.write_text(prompt, encoding="utf-8")

    def save_response(
        self,
        response: str,
        step: str,
        component: Optional[str] = None,
        question_idx: Optional[int] = None,
        attempt: Optional[int] = None,
        llm_time_ms: float = 0.0,
        is_json: bool = False,
    ) -> None:
        """
        Save an LLM response.

        Args:
            response: The LLM response text
            step: Step name
            component: Component name if applicable
            question_idx: Question index for plan/cypher steps
            attempt: Attempt number for retries
            llm_time_ms: Time taken for LLM call
            is_json: If True, save as .json, otherwise .txt
        """
        ext = ".json" if is_json else ".txt"
        filename = self._build_filename(step, component, question_idx, attempt, ext)
        filepath = self.base_dir / "responses" / filename
        filepath.write_text(response, encoding="utf-8")

        # Track LLM call
        self.llm_call_count += 1
        self._llm_calls.append(
            {
                "call_id": self.llm_call_count,
                "timestamp": datetime.now().isoformat(),
                "step": step,
                "component": component,
                "question_idx": question_idx,
                "attempt": attempt,
                "time_ms": llm_time_ms,
                "response_length": len(response),
            }
        )

    def _build_filename(
        self,
        step: str,
        component: Optional[str],
        question_idx: Optional[int],
        attempt: Optional[int],
        ext: str,
    ) -> str:
        """Build filename from components."""
        parts = [step]
        if component:
            # Sanitize component name for filesystem
            safe_component = component.replace("__", "_dunder_")
            parts.append(safe_component)
        if question_idx is not None:
            parts.append(f"q{question_idx}")
        if attempt is not None and attempt > 1:
            parts.append(f"attempt{attempt}")
        return "_".join(parts) + ext

    # ==========================================================================
    # Cypher Query Tracking
    # ==========================================================================

    def save_cypher_query(
        self,
        query: str,
        component: str,
        question: str,
        plan: str,
        results: List[str],
        execution_time_ms: float,
        error: Optional[str] = None,
        attempt: int = 1,
        result_metadata: Optional[List[Dict]] = None,
    ) -> None:
        """
        Save a Cypher query execution record.

        Args:
            query: The Cypher query executed
            component: Component this query is for
            question: The question being answered
            plan: The retrieval plan
            results: Retrieved content (list of strings)
            execution_time_ms: Query execution time
            error: Error message if query failed
            attempt: Attempt number (for retries)
            result_metadata: Optional list of dicts with node_id, label, module_path, etc.
        """
        self.cypher_query_count += 1

        # Extract query pattern info
        query_patterns = self._extract_query_patterns(query)

        record = {
            "query_id": self.cypher_query_count,
            "timestamp": datetime.now().isoformat(),
            "component": component,
            "question": question,
            "plan": plan,
            "query": query,
            "attempt": attempt,
            "execution_time_ms": execution_time_ms,
            "num_results": len(results) if results else 0,
            "success": error is None,
            "error": error,
            "query_patterns": query_patterns,
        }

        self._cypher_log.append(record)

        # Track retrieval metadata if provided
        if result_metadata and not error:
            self._track_retrieval_metadata(component, result_metadata, query_patterns)

        if error:
            self._failed_cypher.append(
                {
                    **record,
                    "results_sample": results[:2] if results else [],
                }
            )

        # Also save individual query file for detailed inspection
        query_dir = self.base_dir / "cypher_queries" / "individual"
        query_dir.mkdir(exist_ok=True)

        safe_component = component.replace("__", "_dunder_")
        filename = (
            f"{self.cypher_query_count:03d}_{safe_component}_attempt{attempt}.json"
        )
        filepath = query_dir / filename

        query_detail = {
            **record,
            "results": results[:5] if results else [],  # Limit stored results
            "results_truncated": len(results) > 5 if results else False,
        }
        filepath.write_text(json.dumps(query_detail, indent=2), encoding="utf-8")

    def _extract_query_patterns(self, query: str) -> Dict[str, Any]:
        """Extract patterns from a Cypher query for analysis."""
        import re

        patterns = {
            "labels_matched": [],
            "relationships_used": [],
            "has_vector_search": False,
            "has_where_clause": False,
            "has_limit": False,
            "has_union": False,
        }

        # Extract node labels (e.g., :CLASS, :METHOD, :CONCEPT)
        label_pattern = r":([A-Z][A-Z_]*)"
        patterns["labels_matched"] = list(set(re.findall(label_pattern, query)))

        # Extract relationship types (e.g., [:DEFINES], [:RELATES_TO])
        rel_pattern = r"\[:([A-Z_]+)\]"
        patterns["relationships_used"] = list(set(re.findall(rel_pattern, query)))

        # Check for common query features
        patterns["has_vector_search"] = (
            "vector" in query.lower() or "embedding" in query.lower()
        )
        patterns["has_where_clause"] = "WHERE" in query.upper()
        patterns["has_limit"] = "LIMIT" in query.upper()
        patterns["has_union"] = "UNION" in query.upper()

        return patterns

    def _track_retrieval_metadata(
        self,
        component: str,
        result_metadata: List[Dict],
        query_patterns: Dict[str, Any],
    ) -> None:
        """Track retrieval metadata for aggregation."""
        # Initialize component stats if needed
        if component not in self._retrieval_by_component:
            self._retrieval_by_component[component] = {
                "node_labels": {},
                "modules": {},
                "node_count": 0,
                "unique_nodes": set(),
            }

        comp_stats = self._retrieval_by_component[component]

        # Infer possible labels from query patterns if not in result
        inferred_labels = query_patterns.get("labels_matched", [])

        for meta in result_metadata:
            node_id = meta.get("node_id")
            label = meta.get("label")
            module_path = meta.get("module_path") or meta.get("file_path", "")

            # Track node IDs for uniqueness
            if node_id:
                self._node_ids_retrieved.add(node_id)
                comp_stats["unique_nodes"].add(node_id)

            # Track labels (use inferred if not available)
            if label:
                self._node_labels[label] = self._node_labels.get(label, 0) + 1
                comp_stats["node_labels"][label] = (
                    comp_stats["node_labels"].get(label, 0) + 1
                )
            elif inferred_labels:
                # Use first inferred label as fallback
                for inf_label in inferred_labels:
                    self._node_labels[inf_label] = (
                        self._node_labels.get(inf_label, 0) + 1
                    )
                    comp_stats["node_labels"][inf_label] = (
                        comp_stats["node_labels"].get(inf_label, 0) + 1
                    )
                    break  # Only count once per result

            # Track modules (extract module name from path)
            if module_path:
                module_name = self._extract_module_name(module_path)
                if module_name:
                    self._modules_retrieved[module_name] = (
                        self._modules_retrieved.get(module_name, 0) + 1
                    )
                    comp_stats["modules"][module_name] = (
                        comp_stats["modules"].get(module_name, 0) + 1
                    )

            comp_stats["node_count"] += 1

        # Track relationship types from query patterns
        for rel_type in query_patterns.get("relationships_used", []):
            self._relationship_types_used[rel_type] = (
                self._relationship_types_used.get(rel_type, 0) + 1
            )

    def _extract_module_name(self, file_path: str) -> Optional[str]:
        """Extract module name from file path."""
        if not file_path:
            return None

        # Handle various path formats
        # e.g., "/designators/action_designator.py" -> "action_designator"
        # e.g., "src.designators.action_designator" -> "action_designator"
        import re

        # If it's a dotted module path
        if "." in file_path and "/" not in file_path:
            parts = file_path.split(".")
            return parts[-1] if parts else None

        # If it's a file path
        match = re.search(r"/([^/]+)\.py$", file_path)
        if match:
            return match.group(1)

        # Try to extract from path segments
        match = re.search(r"/designators/([^/]+)", file_path)
        if match:
            return match.group(1).replace(".py", "")

        return None

    # ==========================================================================
    # Component-Level Persistence
    # ==========================================================================

    def save_component_thoughts(self, component: ComponentThoughts) -> None:
        """Save complete component data including all thoughts."""
        safe_name = component.component_name.replace("__", "_dunder_")
        comp_dir = self.base_dir / "components" / safe_name
        comp_dir.mkdir(parents=True, exist_ok=True)

        # Save thoughts as JSON
        thoughts_path = comp_dir / "thoughts.json"
        thoughts_path.write_text(
            json.dumps(component.to_dict(), indent=2), encoding="utf-8"
        )

        # Save generated code as Python file
        if component.generated_code:
            code_path = comp_dir / "generated_code.py"
            header = f"# Component: {component.component_name}\n"
            header += f"# Status: {component.status.value}\n"
            header += f"# Generation time: {component.generation_time_ms:.0f}ms\n"
            header += f"# Total context items: {component.total_context_items}\n\n"
            code_path.write_text(header + component.generated_code, encoding="utf-8")

        # Save context summary
        context_summary = {
            "component": component.component_name,
            "impressions": component.impressions,
            "num_thoughts": len(component.thoughts),
            "total_context_items": len(component.all_context()),
            "context_by_question": [
                {
                    "question": t.question,
                    "num_items": len(t.context),
                    "sample": t.context[:2] if t.context else [],
                }
                for t in component.thoughts
            ],
        }
        summary_path = comp_dir / "context_summary.json"
        summary_path.write_text(json.dumps(context_summary, indent=2), encoding="utf-8")

        logger.debug(f"Saved component: {comp_dir}")

    def save_skeleton_with_thoughts(self, skeleton: SkeletonWithThoughts) -> None:
        """Save the full skeleton with all thoughts."""
        path = self.base_dir / "skeleton_with_thoughts.json"
        with open(path, "w") as f:
            json.dump(skeleton.to_dict(), f, indent=2)
        logger.debug(f"Saved skeleton with thoughts: {path}")

    def save_component(self, component: ComponentThoughts) -> None:
        """Save a single component's reasoning and code (alias for save_component_thoughts)."""
        self.save_component_thoughts(component)

    # ==========================================================================
    # Grounding & Final Steps
    # ==========================================================================

    def save_grounding_result(
        self,
        result: GroundingResult,
        prompt: Optional[str] = None,
        response: Optional[str] = None,
    ) -> None:
        """Save grounding check result with optional prompt/response."""
        grounding_dir = self.base_dir / "grounding"
        grounding_dir.mkdir(exist_ok=True)

        # Save result
        path = grounding_dir / "grounding_result.json"
        with open(path, "w") as f:
            json.dump(result.to_dict(), f, indent=2)

        # Save prompt and response if provided
        if prompt:
            (grounding_dir / "grounding_prompt.txt").write_text(
                prompt, encoding="utf-8"
            )
        if response:
            (grounding_dir / "grounding_response.txt").write_text(
                response, encoding="utf-8"
            )

        logger.debug(f"Saved grounding result: {path}")

    def save_sibling_comparisons(self, comparisons: List[Dict]) -> None:
        """Save sibling ActionDesignators used for grounding."""
        grounding_dir = self.base_dir / "grounding"
        grounding_dir.mkdir(exist_ok=True)
        path = grounding_dir / "sibling_comparisons.json"
        with open(path, "w") as f:
            json.dump(comparisons, f, indent=2)

    def save_grounding_fix(
        self,
        attempt: int,
        prompt: str,
        response: str,
        code_before: str,
        code_after: str,
    ) -> None:
        """Save a grounding fix attempt."""
        grounding_dir = self.base_dir / "grounding"
        grounding_dir.mkdir(exist_ok=True)

        fix_data = {
            "attempt": attempt,
            "timestamp": datetime.now().isoformat(),
            "code_before_length": len(code_before),
            "code_after_length": len(code_after),
        }
        (grounding_dir / f"fix_attempt_{attempt}.json").write_text(
            json.dumps(fix_data, indent=2), encoding="utf-8"
        )
        (grounding_dir / f"fix_attempt_{attempt}_prompt.txt").write_text(
            prompt, encoding="utf-8"
        )
        (grounding_dir / f"fix_attempt_{attempt}_response.txt").write_text(
            response, encoding="utf-8"
        )
        (grounding_dir / f"fix_attempt_{attempt}_code.py").write_text(
            code_after, encoding="utf-8"
        )

    # ==========================================================================
    # Discovery Phase Saving
    # ==========================================================================

    def save_discovery_results(self, discovery_results: Dict[str, Any]) -> None:
        """Save discovery phase results (framework context)."""
        discovery_dir = self.base_dir / "discovery"
        discovery_dir.mkdir(exist_ok=True)

        # Save full results as JSON
        results_path = discovery_dir / "discovery_results.json"
        results_path.write_text(
            json.dumps(discovery_results, indent=2, default=str),
            encoding="utf-8",
        )

        # Save human-readable summary
        summary_lines = ["# Discovery Phase Results\n"]
        for category, items in discovery_results.items():
            summary_lines.append(f"\n## {category.replace('_', ' ').title()}")

            # Handle different item types (list, dict, or scalar)
            if isinstance(items, list):
                summary_lines.append(f"Found {len(items)} items:")
                for item in items[:10]:  # Limit to first 10
                    if isinstance(item, dict):
                        summary_lines.append(f"  - {item}")
                    else:
                        summary_lines.append(f"  - {item}")
                if len(items) > 10:
                    summary_lines.append(f"  ... and {len(items) - 10} more")
            elif isinstance(items, dict):
                summary_lines.append(f"Contains {len(items)} entries:")
                for key, value in list(items.items())[:10]:
                    if isinstance(value, dict):
                        summary_lines.append(
                            f"  - {key}: {list(value.keys()) if value else '(empty)'}"
                        )
                    else:
                        value_str = str(value)[:100] if value else "(empty)"
                        summary_lines.append(f"  - {key}: {value_str}")
                if len(items) > 10:
                    summary_lines.append(f"  ... and {len(items) - 10} more")
            else:
                # Scalar value (string, int, float, etc.)
                summary_lines.append(f"  Value: {items}")

        summary_path = discovery_dir / "discovery_summary.md"
        summary_path.write_text("\n".join(summary_lines), encoding="utf-8")

    # ==========================================================================
    # Reference & Blueprint Saving
    # ==========================================================================

    def save_reference(self, reference_name: str, reference_code: str) -> None:
        """Save the reference sibling used for generation."""
        blueprints_dir = self.base_dir / "blueprints"
        blueprints_dir.mkdir(exist_ok=True)

        # Save reference code
        ref_path = blueprints_dir / "reference_sibling.py"
        header = f"# Reference ActionDesignator: {reference_name}\n"
        header += f"# Used as exemplar for generation\n\n"
        ref_path.write_text(header + reference_code, encoding="utf-8")

        # Save metadata
        meta_path = blueprints_dir / "reference_metadata.json"
        meta_path.write_text(
            json.dumps(
                {
                    "reference_name": reference_name,
                    "code_length": len(reference_code),
                    "timestamp": datetime.now().isoformat(),
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    # ==========================================================================
    # Final Code & Ground Truth
    # ==========================================================================

    def save_generated_code(self, code: str, iteration: Optional[int] = None) -> None:
        """Save generated code (optionally with iteration number)."""
        if iteration is not None:
            # Save intermediate iteration
            iter_dir = self.base_dir / "iterations"
            iter_dir.mkdir(exist_ok=True)
            path = iter_dir / f"generated_code_iter{iteration}.py"
        else:
            # Save final code
            path = self.base_dir / "generated_code.py"

        with open(path, "w") as f:
            f.write(code)
        logger.info(f"Saved generated code: {path}")

    def save_ground_truth(self, code: str) -> None:
        """Save the ground truth code for comparison."""
        path = self.base_dir / "ground_truth.py"
        with open(path, "w") as f:
            f.write(code)

    # ==========================================================================
    # Metrics & Timing
    # ==========================================================================

    def save_timing_record(
        self,
        step: str,
        duration_ms: float,
        component: Optional[str] = None,
        metadata: Optional[Dict] = None,
    ) -> None:
        """Record timing for a step."""
        self._timing_records.append(
            {
                "timestamp": datetime.now().isoformat(),
                "step": step,
                "component": component,
                "duration_ms": duration_ms,
                "metadata": metadata or {},
            }
        )

    def save_iteration_snapshot(self, iteration: int, state: S4IterState) -> None:
        """Save a snapshot of state at a given iteration."""
        iter_dir = self.base_dir / "iterations"
        iter_dir.mkdir(exist_ok=True)

        snapshot = {
            "iteration": iteration,
            "timestamp": datetime.now().isoformat(),
            "total_time_ms": state.total_time_ms,
            "total_llm_calls": state.total_llm_calls,
            "total_cypher_queries": state.total_cypher_queries,
            "components_status": {
                c.component_name: c.status.value
                for c in (state.skeleton.all_components() if state.skeleton else [])
            },
        }

        path = iter_dir / f"snapshot_iter{iteration}.json"
        path.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")

    # ==========================================================================
    # Run Summary & Finalization
    # ==========================================================================

    def save_run_summary(self, state: S4IterState) -> None:
        """Save comprehensive run summary with all metrics."""
        summary = {
            "target_action": state.target_action,
            "timestamp": datetime.now().isoformat(),
            "config": state.config.to_dict(),
            "metrics": {
                "total_time_ms": state.total_time_ms,
                "total_llm_calls": state.total_llm_calls,
                "total_cypher_queries": state.total_cypher_queries,
                "grounding_attempts": state.grounding_attempts,
                "grounding_passed": state.grounding_passed,
            },
            "skeleton_stats": {
                "total_thoughts": (
                    state.skeleton.total_thoughts() if state.skeleton else 0
                ),
                "total_context_items": (
                    state.skeleton.total_context_items() if state.skeleton else 0
                ),
                "components_complete": (
                    sum(
                        1
                        for c in state.skeleton.all_components()
                        if c.status.value == "implemented"
                    )
                    if state.skeleton
                    else 0
                ),
            },
            "final_result": {
                "syntax_valid": state.final_valid,
                "errors": state.final_errors,
            },
            # Include accumulated tracking data
            "llm_calls_detail": self._llm_calls,
            "timing_records": self._timing_records,
        }

        path = self.base_dir / "run_summary.json"
        with open(path, "w") as f:
            json.dump(summary, f, indent=2)
        logger.info(f"Saved run summary: {path}")

    def finalize(self) -> None:
        """Finalize persistence - save all accumulated data."""
        # Save Cypher query logs
        cypher_dir = self.base_dir / "cypher_queries"
        cypher_dir.mkdir(exist_ok=True)

        (cypher_dir / "queries_log.json").write_text(
            json.dumps(self._cypher_log, indent=2), encoding="utf-8"
        )

        if self._failed_cypher:
            (cypher_dir / "failed_queries.json").write_text(
                json.dumps(self._failed_cypher, indent=2), encoding="utf-8"
            )

        # Save metrics
        metrics_dir = self.base_dir / "metrics"
        metrics_dir.mkdir(exist_ok=True)

        (metrics_dir / "llm_calls.json").write_text(
            json.dumps(self._llm_calls, indent=2), encoding="utf-8"
        )

        (metrics_dir / "timing.json").write_text(
            json.dumps(self._timing_records, indent=2), encoding="utf-8"
        )

        # Compute query success/failure stats
        successful_queries = sum(1 for q in self._cypher_log if q.get("success", False))
        failed_queries = len(self._failed_cypher)

        # Enhanced retrieval stats with labels, modules, relationships
        stats = {
            "total_llm_calls": self.llm_call_count,
            "total_cypher_queries": self.cypher_query_count,
            "successful_queries": successful_queries,
            "failed_queries": failed_queries,
            "query_success_rate": (
                successful_queries / self.cypher_query_count
                if self.cypher_query_count > 0
                else 0
            ),
            "total_llm_time_ms": sum(c.get("time_ms", 0) for c in self._llm_calls),
            "unique_nodes_retrieved": len(self._node_ids_retrieved),
            # Node label distribution
            "node_labels_distribution": dict(self._node_labels),
            # Module distribution
            "modules_retrieved": dict(self._modules_retrieved),
            # Relationship types used in queries
            "relationship_types_used": dict(self._relationship_types_used),
            # Per-component breakdown
            "by_component": {
                comp: {
                    "node_labels": data.get("node_labels", {}),
                    "modules": data.get("modules", {}),
                    "node_count": data.get("node_count", 0),
                    "unique_nodes": len(data.get("unique_nodes", set())),
                }
                for comp, data in self._retrieval_by_component.items()
            },
        }
        (metrics_dir / "retrieval_stats.json").write_text(
            json.dumps(stats, indent=2), encoding="utf-8"
        )

        logger.info(f"Finalized persistence: {self.base_dir}")

    def save_comprehensive_metrics(
        self,
        state: S4IterState,
        generated_code: str,
        ground_truth_code: Optional[str],
        code_similarity_metrics: Optional[Dict] = None,
        framework_metrics: Optional[Dict] = None,
        structural_metrics: Optional[Dict] = None,
        method_level_metrics: Optional[Dict] = None,
    ) -> None:
        """
        Save comprehensive metrics in the same format as other generation experiments.

        This produces a metrics.json that matches the format used by S0/S1/S2/S3 experiments.
        """
        from datetime import datetime

        metrics = {
            "target_action": state.target_action,
            # Use "exemplar_used" to match S0-S2 format
            "exemplar_used": (
                state.skeleton.reference_exemplar if state.skeleton else None
            ),
            "generated_code": generated_code,
            "ground_truth_available": ground_truth_code is not None,
            "metrics_explanation": {
                "char_similarity": "Character-level similarity using difflib.SequenceMatcher on normalized code. Range: 0-1.",
                "ast_similarity": "Structural similarity comparing parsed AST trees. Range: 0-1.",
                "line_match_ratio": "Proportion of lines that match between generated and ground truth. Range: 0-1.",
                "framework_score": "Combined score measuring PyCRAM pattern adherence. Range: 0-1.",
                "concept_precision": "Fraction of generated PyCRAM concepts that appear in ground truth.",
                "concept_recall": "Fraction of ground truth PyCRAM concepts that appear in generated code.",
            },
            # Component-level data
            "components": self._format_components_for_metrics(state),
            # Code similarity metrics - use "similarity_metrics" to match S0-S2 format
            "similarity_metrics": code_similarity_metrics,
            # Framework utilization
            "framework_metrics": framework_metrics or {},
            # Structural completeness
            "structural_metrics": structural_metrics or {},
            # Method-level breakdown
            "method_level_metrics": method_level_metrics or {},
            # Aggregate retrieval metrics
            "aggregate_retrieval_metrics": self._compute_aggregate_retrieval_metrics(
                state
            ),
            # Configuration
            "config": {
                "target_action": state.target_action,
                "strategy": "iterative_reasoning",
                "config": state.config.to_dict(),
            },
            # Timing
            "total_time_ms": state.total_time_ms,
            "total_llm_calls": state.total_llm_calls,
            "total_cypher_queries": state.total_cypher_queries,
            "created_at": datetime.now().isoformat(),
            "syntax_valid": state.final_valid,
            "validation_errors": state.final_errors,
            "grounding_passed": state.grounding_passed,
            "grounding_attempts": state.grounding_attempts,
        }

        # Save to metrics.json (main metrics file)
        metrics_path = self.base_dir / "metrics.json"
        metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
        logger.info(f"Saved comprehensive metrics: {metrics_path}")

    def _format_components_for_metrics(self, state: S4IterState) -> List[Dict]:
        """Format components in the same structure as other experiments."""
        if not state.skeleton:
            return []

        components = []
        for comp in state.skeleton.all_components():
            comp_data = {
                "component": comp.component_name,
                "generated_code": comp.generated_code,
                "retrieval_context": {
                    "component": comp.component_name,
                    "total_thoughts": len(comp.thoughts),
                    "total_context_items": len(comp.all_context()),
                    "retrieval_time_ms": sum(
                        t.query_execution_time_ms for t in comp.thoughts
                    ),
                    "questions_asked": [t.question for t in comp.thoughts],
                    "nodes_retrieved_per_question": [
                        t.nodes_retrieved for t in comp.thoughts
                    ],
                },
                "generation_time_ms": comp.generation_time_ms,
                "syntax_valid": len(comp.validation_errors) == 0,
                "validation_errors": comp.validation_errors,
                "impressions": comp.impressions,
            }
            components.append(comp_data)

        return components

    def _compute_aggregate_retrieval_metrics(self, state: S4IterState) -> Dict:
        """Compute aggregate retrieval metrics from all components."""
        if not state.skeleton:
            return {}

        total_nodes = 0
        total_queries = 0
        total_retrieval_time = 0.0
        by_component = []

        for comp in state.skeleton.all_components():
            comp_nodes = sum(t.nodes_retrieved for t in comp.thoughts)
            comp_queries = len(comp.thoughts)
            comp_time = sum(t.query_execution_time_ms for t in comp.thoughts)

            total_nodes += comp_nodes
            total_queries += comp_queries
            total_retrieval_time += comp_time

            # Include component-level label/module breakdown if tracked
            comp_breakdown = self._retrieval_by_component.get(comp.component_name, {})

            by_component.append(
                {
                    "component": comp.component_name,
                    "nodes_retrieved": comp_nodes,
                    "queries_executed": comp_queries,
                    "retrieval_time_ms": comp_time,
                    "node_labels": comp_breakdown.get("node_labels", {}),
                    "modules": comp_breakdown.get("modules", {}),
                    "unique_nodes": len(comp_breakdown.get("unique_nodes", set())),
                    "thoughts": [
                        {
                            "question": t.question,
                            "nodes_retrieved": t.nodes_retrieved,
                            "query_time_ms": t.query_execution_time_ms,
                            "status": t.status.value,
                        }
                        for t in comp.thoughts
                    ],
                }
            )

        # Compute query statistics
        successful_queries = sum(1 for q in self._cypher_log if q.get("success", False))
        failed_queries = len(self._failed_cypher)

        return {
            "total_nodes_retrieved": total_nodes,
            "total_queries_executed": total_queries,
            "total_retrieval_time_ms": total_retrieval_time,
            "unique_nodes_retrieved": len(self._node_ids_retrieved),
            "avg_nodes_per_query": (
                total_nodes / total_queries if total_queries > 0 else 0
            ),
            # Query success/failure stats
            "query_success_rate": (
                successful_queries / (successful_queries + failed_queries)
                if (successful_queries + failed_queries) > 0
                else 0
            ),
            "successful_queries": successful_queries,
            "failed_queries": failed_queries,
            # Node label distribution (use key that aggregation expects)
            "node_types_distribution": dict(self._node_labels),
            "node_labels_distribution": dict(self._node_labels),  # Alias
            # Module distribution
            "modules_retrieved": dict(self._modules_retrieved),
            # Relationship types used in queries
            "relationship_types_used": dict(self._relationship_types_used),
            # Discovery method distribution (for compatibility)
            "discovery_method_distribution": {
                "cypher_query": total_queries,
                "vector_search": sum(
                    1
                    for q in self._cypher_log
                    if q.get("query_patterns", {}).get("has_vector_search", False)
                ),
            },
            # Per-component breakdown
            "by_component": by_component,
        }

    def save_all(self, state: S4IterState) -> None:
        """Save all data for the run."""
        # Save skeleton with all thoughts
        if state.skeleton:
            self.save_skeleton_with_thoughts(state.skeleton)

            for component in state.skeleton.all_components():
                self.save_component_thoughts(component)

        # Save final code
        if state.final_code:
            self.save_generated_code(state.final_code)

        # Save run summary
        self.save_run_summary(state)

        # Finalize (save accumulated logs)
        self.finalize()

        logger.info(f"Saved all S4 run data to: {self.base_dir}")

    def get_retrieval_summary(self) -> Dict[str, Any]:
        """
        Get a summary of all retrieval metrics.

        Returns a dict suitable for logging or quick inspection.
        """
        successful = sum(1 for q in self._cypher_log if q.get("success", False))
        total = len(self._cypher_log)

        return {
            "total_queries": total,
            "successful_queries": successful,
            "failed_queries": len(self._failed_cypher),
            "success_rate": successful / total if total > 0 else 0,
            "unique_nodes": len(self._node_ids_retrieved),
            "node_labels": dict(self._node_labels),
            "top_modules": dict(
                sorted(
                    self._modules_retrieved.items(), key=lambda x: x[1], reverse=True
                )[:10]
            ),
            "relationship_types": dict(self._relationship_types_used),
            "by_component_summary": {
                comp: {
                    "nodes": data.get("node_count", 0),
                    "unique": len(data.get("unique_nodes", set())),
                }
                for comp, data in self._retrieval_by_component.items()
            },
        }
