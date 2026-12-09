"""
S3 Data Persistence: Save All Run Data Per Target Action

Saves comprehensive data for each S3 generation run:
- Generated code (per iteration)
- Prompts sent to LLM (per step)
- Retrieved knowledge graph nodes
- Metrics and scores
- Model decisions (reflection results)
- Reference candidates and escalation history
"""

__author__ = ["Janne Elias Gorsolke"]

import json
import logging
import re
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime

from .data_structures import (
    IterState,
    ReferenceCandidate,
    ReflectionResult,
    PatternAnalysis,
    DesignPlan,
    VerifiedAPIs,
)
from .metrics import MetricsResult

# Setup logger
logger = logging.getLogger("s3_persistence")


def extract_skeleton_from_blueprint(
    blueprint_code: str, target_action_name: Optional[str] = None
) -> str:
    """
    Extract structural skeleton from a blueprint by:
    1. Stripping method bodies to '...'
    2. Removing field-specific docstrings
    3. Optionally replacing class name with target name

    Args:
        blueprint_code: Full resolved blueprint code
        target_action_name: Optional target action name to substitute (e.g., "CuttingAction")

    Returns:
        Skeleton code showing structure without implementations
    """
    if not blueprint_code:
        return ""

    lines = blueprint_code.split("\n")
    result_lines = []
    in_method = False
    in_docstring = False
    docstring_delimiter = None
    method_indent = 0
    skip_until_dedent = False

    for i, line in enumerate(lines):
        stripped = line.lstrip()
        current_indent = len(line) - len(stripped)

        # Track docstring state
        if '"""' in stripped or "'''" in stripped:
            delimiter = '"""' if '"""' in stripped else "'''"
            if not in_docstring:
                in_docstring = True
                docstring_delimiter = delimiter
            elif docstring_delimiter in stripped:
                in_docstring = False
                docstring_delimiter = None

        # Detect method definition (but not nested in dataclass decorator)
        if stripped.startswith("def ") and not in_docstring:
            in_method = True
            method_indent = current_indent
            result_lines.append(line)
            skip_until_dedent = True
            continue

        # Inside method: skip body, add '...' placeholder
        if in_method and skip_until_dedent:
            # Check if we've dedented (end of method)
            if (
                stripped
                and current_indent <= method_indent
                and not stripped.startswith(("@", "#", '"""', "'''"))
            ):
                in_method = False
                skip_until_dedent = False
                # Add the current line (we've moved past the method)
                result_lines.append(line)
            elif stripped and not stripped.startswith(("#", '"""', "'''")):
                # First non-comment, non-docstring line in method body
                if not any("..." in l for l in result_lines[-3:]):  # Avoid duplicates
                    result_lines.append(" " * (method_indent + 4) + "...")
                skip_until_dedent = False  # Added placeholder, now skip rest
            continue

        # Skip method body lines
        if in_method:
            continue

        # Keep everything else (class def, decorators, fields, etc.)
        result_lines.append(line)

    skeleton = "\n".join(result_lines)

    # Optional: Substitute class name if target provided
    if target_action_name:
        # Replace class definition line
        skeleton = re.sub(
            r"class\s+\w+Action\(",
            f"class {target_action_name}(",
            skeleton,
            count=1,
        )

    return skeleton


class S3DataPersistence:
    """
    Manages saving all S3 run data per target action designator.
    """

    def __init__(self, base_output_dir: Path, run_id: str, action_name: str):
        self.action_name = action_name
        # base_output_dir already includes generation_experiments/graph_reasoning from caller
        self.base_dir = base_output_dir / run_id / action_name
        self._ensure_structure()

        # Iteration counter
        self.iteration_count = 0
        self.reference_count = 0

    def _ensure_structure(self):
        """Create all subdirectories."""
        subdirs = [
            "generated_code",
            "prompts",
            "retrieved_nodes",
            "metrics",
            "decisions",
        ]
        for subdir in subdirs:
            (self.base_dir / subdir).mkdir(parents=True, exist_ok=True)

    # ==========================================================================
    # Generated Code
    # ==========================================================================

    def save_generated_code(self, code: str, iteration: int, is_final: bool = False):
        """Save generated code for an iteration."""
        if is_final:
            filename = "final.py"
        else:
            filename = f"iteration_{iteration}.py"

        filepath = self.base_dir / "generated_code" / filename
        filepath.write_text(code)

    # ==========================================================================
    # Prompts
    # ==========================================================================

    def save_prompt(
        self, prompt: str, step: str, ref_idx: int, iteration: Optional[int] = None
    ):
        """
        Save a prompt sent to the LLM.

        Args:
            prompt: The actual prompt text
            step: Which S3 step (pattern_analysis, planning, generation, reflection)
            ref_idx: Reference index
            iteration: Iteration number (if in generation/reflection loop)
        """
        if iteration is not None:
            filename = f"{step}_ref{ref_idx}_iter{iteration}.txt"
        else:
            filename = f"{step}_ref{ref_idx}.txt"

        filepath = self.base_dir / "prompts" / filename
        filepath.write_text(prompt)

    # ==========================================================================
    # Retrieved Nodes
    # ==========================================================================

    def save_reference_candidates(self, candidates: List[ReferenceCandidate]):
        """Save all reference candidates (complexity-ranked siblings)."""
        data = []
        for cand in candidates:
            data.append(
                {
                    "class_name": cand.class_name,
                    "node_id": cand.node_id,
                    "complexity_score": cand.complexity_score,
                    "code_length": cand.code_length,
                    "num_methods": cand.num_methods,
                    "num_attributes": cand.num_attributes,
                }
            )

        filepath = self.base_dir / "retrieved_nodes" / "reference_candidates.json"
        filepath.write_text(json.dumps(data, indent=2))

    def save_reference_blueprint(self, candidate: ReferenceCandidate, ref_idx: int):
        """
        Save reference candidate's code as blueprint file.

        Similar to S0-S2 experiments, saves the full resolved code of each sibling
        reference for inspection and comparison.

        Args:
            candidate: Reference candidate with resolved code
            ref_idx: Reference index for filename
        """
        blueprints_dir = self.base_dir / "blueprints" / "references"
        blueprints_dir.mkdir(parents=True, exist_ok=True)

        # Save as Python file with metadata header
        filepath = blueprints_dir / f"{candidate.class_name}_ref{ref_idx}_blueprint.py"
        content = (
            f"# Node: {candidate.class_name}\n"
            f"# ID: {candidate.node_id}\n"
            f"# Complexity Score: {candidate.complexity_score}\n"
            f"# Reference Index: {ref_idx}\n"
            f"# Source: sibling\n\n"
            f"{candidate.content}"
        )
        filepath.write_text(content, encoding="utf-8")

    def save_verified_apis(self, verified: VerifiedAPIs, ref_idx: int):
        """Save verified APIs from knowledge graph for a reference."""
        data = {
            "classes": verified.get_verified_class_names(),
            "methods": verified.get_verified_method_specs(),
            "functions": verified.get_verified_function_names(),
        }

        filepath = (
            self.base_dir / "retrieved_nodes" / f"verified_apis_ref{ref_idx}.json"
        )
        filepath.write_text(json.dumps(data, indent=2))

    def save_expanded_structure(self, structure_data: Dict[str, Any], ref_idx: int):
        """Save expanded structure nodes (from Phase 3 expansion)."""
        filepath = (
            self.base_dir / "retrieved_nodes" / f"expanded_structure_ref{ref_idx}.json"
        )
        filepath.write_text(json.dumps(structure_data, indent=2))

    # ==========================================================================
    # Metrics
    # ==========================================================================

    def save_metrics(
        self, metrics: MetricsResult, iteration: int, is_final: bool = False
    ):
        """Save computed metrics for an iteration."""
        # Defensive check for metrics attributes
        if not hasattr(metrics, "extra_methods"):
            logger.error(f"[METRICS] MetricsResult missing 'extra_methods' attribute!")
            logger.error(f"[METRICS] Available attributes: {dir(metrics)}")
            logger.error(f"[METRICS] Type: {type(metrics)}")

        data = {
            "iteration": iteration,
            "timestamp": datetime.now().isoformat(),
            "similarity_scores": {
                "char_similarity": metrics.char_similarity,
                "ast_similarity": metrics.ast_similarity,
                "line_match_ratio": metrics.line_match_ratio,
                "framework_score": metrics.framework_score,
            },
            "api_analysis": {
                "apis_used": metrics.apis_used,
                "hallucinated_apis": metrics.hallucinated_apis,
                "valid_apis": metrics.valid_apis,
            },
            "structural_metrics": {
                "num_classes": metrics.num_classes,
                "num_methods": metrics.num_methods,
                "num_attributes": metrics.num_attributes,
                "lines_of_code": metrics.lines_of_code,
            },
            "ground_truth_comparison": {
                "missing_methods": getattr(metrics, "missing_methods", []),
                "extra_methods": getattr(metrics, "extra_methods", []),
                "complexity_ratio": getattr(metrics, "complexity_ratio", 0.0),
            },
        }

        # Include enhanced metrics if available
        if hasattr(metrics, "retrieval_metrics") and metrics.retrieval_metrics:
            data["retrieval_metrics"] = metrics.retrieval_metrics

        if hasattr(metrics, "reasoning_metrics") and metrics.reasoning_metrics:
            data["reasoning_metrics"] = metrics.reasoning_metrics

        if hasattr(metrics, "method_level_metrics") and metrics.method_level_metrics:
            data["method_level_metrics"] = metrics.method_level_metrics

        if is_final:
            filename = "final_metrics.json"
        else:
            filename = f"iteration_{iteration}_metrics.json"

        filepath = self.base_dir / "metrics" / filename
        filepath.write_text(json.dumps(data, indent=2))

    # ==========================================================================
    # Decisions (Reflection Results)
    # ==========================================================================

    def save_reflection(
        self, reflection: ReflectionResult, ref_idx: int, iteration: int
    ):
        """Save LLM reflection decision."""
        data = {
            "reference_idx": ref_idx,
            "iteration": iteration,
            "timestamp": datetime.now().isoformat(),
            "decision": reflection.decision,
            "reasoning": reflection.reasoning,
            "similarity_score": reflection.sibling_similarity,
            "complexity_justified": reflection.complexity_justified,
            "api_violations": reflection.api_violations,
            "plan_deviations": reflection.plan_deviations,
            "apis_used": reflection.apis_used,
        }

        filepath = (
            self.base_dir
            / "decisions"
            / f"reflection_ref{ref_idx}_iter{iteration}.json"
        )
        filepath.write_text(json.dumps(data, indent=2))

    def save_escalation_log(self, log_entries: List[Dict[str, Any]]):
        """Save log of all escalations."""
        filepath = self.base_dir / "decisions" / "escalation_log.json"
        filepath.write_text(json.dumps(log_entries, indent=2))

    # ==========================================================================
    # Pattern Analysis & Plans
    # ==========================================================================

    def save_pattern_analysis(self, pattern: PatternAnalysis, ref_idx: int):
        """Save pattern analysis results."""
        # PatternAnalysis is a dict, so just save it
        filepath = (
            self.base_dir / "retrieved_nodes" / f"pattern_analysis_ref{ref_idx}.json"
        )
        filepath.write_text(json.dumps(pattern, indent=2))

    def save_design_plan(self, plan: DesignPlan, ref_idx: int):
        """Save generation plan."""
        # DesignPlan is a dict, so just save it
        filepath = self.base_dir / "retrieved_nodes" / f"design_plan_ref{ref_idx}.json"
        filepath.write_text(json.dumps(plan, indent=2))

    # ==========================================================================
    # Blueprint
    # ==========================================================================

    def save_blueprint_full(self, blueprint: Any):
        """
        Save comprehensive blueprint data including resolved content.

        Explicitly validates blueprint structure and reports issues.

        Args:
            blueprint: ADStructuralBlueprint instance

        Raises:
            ValueError: If blueprint structure is invalid
        """
        # Explicit validation
        if blueprint is None:
            raise ValueError("Blueprint is None - cannot save")

        if not hasattr(blueprint, "outer_class_name"):
            raise AttributeError("Blueprint missing 'outer_class_name' attribute")

        if not hasattr(blueprint, "required_methods"):
            raise AttributeError("Blueprint missing 'required_methods' attribute")

        # Build metadata with explicit checks
        metadata = {
            "outer_class_name": blueprint.outer_class_name,
            "outer_class_id": getattr(blueprint, "outer_class_id", None),
            "has_resolved_content": hasattr(blueprint, "_resolved_content")
            and blueprint._resolved_content is not None,
            "num_resolved_nodes": len(getattr(blueprint, "_all_nodes", {})),
            "required_methods": (
                blueprint.required_methods
                if hasattr(blueprint, "required_methods")
                else []
            ),
            "validation_status": "VALID",
        }

        # Try to get inner class ID with explicit error handling
        if hasattr(blueprint, "get_inner_class_id"):
            try:
                metadata["inner_class_id"] = blueprint.get_inner_class_id()
            except Exception as e:
                logger.warning(f"Failed to get inner_class_id: {e}")
                metadata["inner_class_id"] = None
                metadata["inner_class_id_error"] = str(e)
        else:
            metadata["inner_class_id"] = None
            metadata["missing_method"] = "get_inner_class_id"

        # Save method details with explicit error reporting
        method_details = {}
        required_methods = getattr(blueprint, "required_methods", [])

        for method_name in required_methods:
            method_info = {"name": method_name}

            # Get method ID
            if hasattr(blueprint, "get_method_id"):
                try:
                    method_info["id"] = blueprint.get_method_id(method_name)
                except Exception as e:
                    logger.warning(f"Failed to get ID for method '{method_name}': {e}")
                    method_info["id_error"] = str(e)
            else:
                method_info["id_error"] = "Blueprint missing get_method_id method"

            # Get method placement
            if hasattr(blueprint, "get_method_placement"):
                try:
                    placement = blueprint.get_method_placement(method_name)
                    method_info["placement"] = (
                        placement.value
                        if hasattr(placement, "value")
                        else str(placement)
                    )
                except Exception as e:
                    logger.warning(
                        f"Failed to get placement for method '{method_name}': {e}"
                    )
                    method_info["placement_error"] = str(e)
            else:
                method_info["placement_error"] = (
                    "Blueprint missing get_method_placement method"
                )

            method_details[method_name] = method_info

        metadata["method_details"] = method_details

        # Save JSON metadata
        filepath = self.base_dir / "blueprints" / "blueprint.json"
        filepath.write_text(json.dumps(metadata, indent=2))

        # Save raw content if available
        raw_content = getattr(blueprint, "outer_class_content_raw", None)
        if raw_content:
            raw_filepath = self.base_dir / "blueprints" / "blueprint_raw.py"
            raw_filepath.write_text(raw_content)
        else:
            logger.warning("Blueprint has no outer_class_content_raw")

        # Save resolved content if available
        resolved_content = getattr(blueprint, "_resolved_content", None)
        if resolved_content:
            resolved_filepath = self.base_dir / "blueprints" / "blueprint_resolved.py"
            resolved_filepath.write_text(resolved_content)

            # Also save skeleton version (structure without implementations)
            skeleton = extract_skeleton_from_blueprint(
                resolved_content,
                target_action_name=None,  # Keep original name for reference
            )
            skeleton_filepath = self.base_dir / "blueprints" / "blueprint_skeleton.py"
            skeleton_filepath.write_text(skeleton)
        else:
            logger.warning("Blueprint has no _resolved_content")

        # Save inner class content if available
        if hasattr(blueprint, "get_inner_class_content"):
            try:
                inner_content = blueprint.get_inner_class_content()
                if inner_content:
                    inner_filepath = self.base_dir / "blueprints" / "inner_class.py"
                    inner_filepath.write_text(inner_content)
                else:
                    logger.warning("Blueprint.get_inner_class_content() returned None")
            except Exception as e:
                logger.error(f"Failed to get inner class content: {e}")
                # Save error info
                error_filepath = self.base_dir / "blueprints" / "inner_class_error.txt"
                error_filepath.write_text(f"Error: {str(e)}")
        else:
            logger.warning("Blueprint missing get_inner_class_content method")

        # Save blueprint process summary (similar to S0-S2)
        process_summary = (
            f"Reference Blueprint: {blueprint.outer_class_name}\n"
            f"Retrieval Method: BlueprintRetriever.get_ad_structure()\n"
            f"Expansion Status: {'Expanded' if metadata['has_resolved_content'] else 'Not Expanded'}\n"
            f"Total Nodes: {metadata['num_resolved_nodes']}\n"
            f"Required Methods: {', '.join(metadata['required_methods'])}\n"
            f"\n"
            f"Generated Files:\n"
            f"  - blueprint.json: Structure metadata (method names, placements, IDs)\n"
            f"  - blueprint_raw.py: Raw content with placeholders (e.g., {{:METHOD:...}})\n"
            f"  - blueprint_resolved.py: Fully resolved/expanded code WITH method implementations (REFERENCE)\n"
            f"  - blueprint_skeleton.py: Structure skeleton WITHOUT implementations (REFERENCE)\n"
            f"  - target_skeleton.py: Target action skeleton derived from reference (TARGET)\n"
            f"  - inner_class.py: Inner Action class WITH placeholders (structure only, no method bodies)\n"
            f"  - blueprint_structure_for_llm.txt: Formatted requirements text SENT TO LLM\n"
            f"  - references/: Sibling reference blueprints\n"
            f"\n"
            f"IMPORTANT: The LLM receives 'target_skeleton.py' as the expected structure,\n"
            f"NOT 'blueprint_resolved.py' (full reference code). The target skeleton is dynamically\n"
            f"derived from the reference's structure without hardcoding.\n"
        )
        process_filepath = self.base_dir / "blueprints" / "blueprint_process.txt"
        process_filepath.write_text(process_summary)

    def save_target_skeleton_from_reference(
        self, ref_blueprint, target_action_name: str, ref_idx: int
    ):
        """
        Generate and save target action skeleton derived from reference blueprint structure.

        This creates a skeleton for the TARGET action by:
        1. Taking the reference blueprint's structure
        2. Stripping method implementations to '...'
        3. Replacing the class name with target action name
        4. Saving to blueprints/target_skeleton.py

        This is the KEY file for S3: shows the expected structure WITHOUT hardcoding it.

        Args:
            ref_blueprint: Reference sibling's ADStructuralBlueprint
            target_action_name: Name of target action (e.g., "CuttingAction")
            ref_idx: Reference index (for tracking which reference was used)
        """
        if not ref_blueprint:
            logger.error("Cannot create target skeleton: ref_blueprint is None")
            return

        # Get resolved content from reference
        resolved_content = getattr(ref_blueprint, "_resolved_content", None)
        if not resolved_content:
            logger.warning(
                "Reference blueprint has no _resolved_content, using raw content"
            )
            resolved_content = getattr(ref_blueprint, "outer_class_content_raw", "")

        if not resolved_content:
            logger.error("No content available from reference blueprint")
            return

        # Extract skeleton and substitute target name
        target_skeleton = extract_skeleton_from_blueprint(
            resolved_content, target_action_name=target_action_name
        )

        # Add header comment
        header = (
            f"# Generated skeleton for {target_action_name}\n"
            f"# Method: Blueprint-based (no LLM)\n"
            f"# Derived from: {ref_blueprint.outer_class_name} (ref_idx={ref_idx})\n"
            f"# Structure preserved, implementations stripped to '...'\n\n"
        )

        final_content = header + target_skeleton

        # Save to blueprints/target_skeleton.py
        filepath = self.base_dir / "blueprints" / "target_skeleton.py"
        filepath.write_text(final_content)

        logger.info(
            f"Saved target skeleton for {target_action_name} "
            f"(derived from {ref_blueprint.outer_class_name})"
        )

    # ==========================================================================
    # Ground Truth
    # ==========================================================================

    def save_ground_truth(self, ground_truth_code: str):
        """Save ground truth code for comparison."""
        filepath = self.base_dir / "ground_truth.py"
        filepath.write_text(ground_truth_code)

    # ==========================================================================
    # Summary
    # ==========================================================================

    def save_summary(
        self, state: IterState, final_metrics: Optional[MetricsResult] = None
    ):
        """Save run summary with all key statistics."""
        data = {
            "action_name": self.action_name,
            "target_action": state.target_action,  # Already a string
            "timestamp": datetime.now().isoformat(),
            "status": "completed" if state.current_draft else "failed",
            "total_iterations": len(state.iteration_history),
            "escalation_count": state.escalation_count,
            "final_reference": {
                "class_name": (
                    state.current_reference.class_name
                    if state.current_reference
                    else None
                ),
                "complexity_score": (
                    state.current_reference.complexity_score
                    if state.current_reference
                    else 0
                ),
                "reference_idx": state.current_reference_idx,
            },
            "references_tried": state.current_reference_idx + 1,
            "total_references": len(state.reference_candidates),
        }

        # Add final metrics if available
        if final_metrics:
            data["final_metrics"] = {
                "char_similarity": final_metrics.char_similarity,
                "ast_similarity": final_metrics.ast_similarity,
                "framework_score": final_metrics.framework_score,
                "lines_of_code": final_metrics.lines_of_code,
                "hallucinated_apis_count": len(final_metrics.hallucinated_apis),
                "missing_methods": final_metrics.missing_methods,
                "complexity_ratio": final_metrics.complexity_ratio,
            }

        filepath = self.base_dir / "summary.json"
        filepath.write_text(json.dumps(data, indent=2))

    # ==========================================================================
    # Convenience: Save Iteration Package
    # ==========================================================================

    def save_iteration_package(
        self,
        iteration: int,
        ref_idx: int,
        code: str,
        prompt: str,
        reflection: Optional[ReflectionResult] = None,
        metrics: Optional[MetricsResult] = None,
    ):
        """
        Save all data for a single iteration in one call.

        Args:
            iteration: Iteration number
            ref_idx: Reference index
            code: Generated code
            prompt: Generation prompt used
            reflection: Reflection result (if available)
            metrics: Computed metrics (if available)
        """
        self.save_generated_code(code, iteration, is_final=False)
        self.save_prompt(prompt, "generation", ref_idx, iteration)

        if reflection:
            self.save_reflection(reflection, ref_idx, iteration)

        if metrics:
            self.save_metrics(metrics, iteration, is_final=False)

    def save_blueprint(
        self, blueprint_data: Dict[str, Any], ref_idx: Optional[int] = None
    ):
        """
        Save blueprint data.

        Args:
            blueprint_data: Blueprint data to save
            ref_idx: Optional reference index. If provided, saves to blueprint_ref{ref_idx}.json,
                     otherwise saves to blueprint.json (for initial blueprint before reference loop)
        """
        # Ensure we have valid data
        if not blueprint_data:
            blueprint_data = {"error": "No blueprint data available"}

        if ref_idx is not None:
            filepath = self.base_dir / "blueprints" / f"blueprint_ref{ref_idx}.json"
        else:
            filepath = self.base_dir / "blueprints" / "blueprint.json"
        filepath.write_text(json.dumps(blueprint_data, indent=2))


# ==============================================================================
# Helper: Create Persistence from Config
# ==============================================================================


def create_persistence(action_name: str, run_id: str = None) -> S3DataPersistence:
    """
    Create S3DataPersistence with default paths.

    Args:
        action_name: Target action designator name
        run_id: Run identifier (default: current timestamp)

    Returns:
        S3DataPersistence instance
    """
    from src._global.constants.paths import Paths

    if run_id is None:
        run_id = datetime.now().strftime("%Y%m%d_%H%M%S")

    return S3DataPersistence(
        base_output_dir=Paths.OUTPUT.into(),
        run_id=run_id,
        action_name=action_name,
    )
