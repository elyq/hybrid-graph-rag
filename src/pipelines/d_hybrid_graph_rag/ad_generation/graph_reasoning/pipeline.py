"""
S3 graph reasoning Pipeline

Main orchestration loop for reference-based generation with API verification
and progressive complexity escalation.

Key Features:
- Start with simplest sibling reference
- Verify all APIs exist in knowledge graph before generation
- Self-reflection to decide: commit, refine, or escalate
- Progressive complexity until match found
"""

__author__ = ["Janne Elias Gorsolke"]

import logging
from typing import List, Optional, Tuple, Dict
from neo4j import Driver

from src.pipelines.d_hybrid_graph_rag.ad_generation.utils import validate_py_syntax
from src._global.llm.service import LLMService
from src.pipelines.d_hybrid_graph_rag.ad_generation._constants import (
    GenerationComponent,
)

from .data_structures import (
    IterState,
    ReferenceCandidate,
    ReflectionResult,
    S3Config,
    PatternAnalysis,
    VerifiedAPIs,
    DesignPlan,
)
from .retrievers import (
    StructuralRetriever,
)
from src.pipelines.d_hybrid_graph_rag.ad_generation.retrievers import (
    BlueprintRetriever,
)
from .metrics import (
    compute_all_metrics,
    load_ground_truth,
    MetricsResult,
    IterationDelta,
    compute_iteration_delta,
)
from .persistence import S3DataPersistence
from src._global.constants.action_designators import ActionDesignatorType
from src._global.constants.models import ADGenerationModel
from src._global.constants.paths import Paths

# Setup logger
logger = logging.getLogger("s3_pipeline")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG)

from src.pipelines.d_hybrid_graph_rag.ad_generation.generation_objects import (
    ComponentGenerationResult,
)


from .prompts import (
    REFLECTION_PROMPT,
    SYSTEM_PROMPT,
    PATTERN_ANALYSIS_PROMPT,
    PLANNING_PROMPT,
    SKELETON_GENERATION_PROMPT,
    METHOD_GENERATION_PROMPT,
    ACTION_ATTRIBUTES_GENERATION_PROMPT,
    FULL_CLASS_GENERATION_PROMPT,
    FULL_CLASS_GENERATION_WITH_FEEDBACK_PROMPT,
    format_available_apis,
    format_pattern_analysis,
    format_generation_plan,
    format_method_plan,
    format_field_plan,
    format_refinement_feedback,
    format_blueprint_structure,
)


class GraphReasoningPipeline:
    """
    S3 Pipeline: Graph Reasoning escalation with API verification.

    Loop:
    1. SELECT: Start with simplest sibling reference
    2. ANALYZE: Extract patterns and complexity
    3. PLAN: Create generation plan with API requirements
    4. VERIFY: Query graph to confirm APIs exist
    5. GENERATE: Create code using only verified APIs
    6. REFLECT: Evaluate quality and decide next action
    7. DECISION:
       - ACCEPT -> Return result
       - REFINE -> Improve draft (iteration++)
       - ESCALATE -> Try more complex reference
    """

    def __init__(
        self,
        driver: Driver,
        llm_model: ADGenerationModel,
        database: str = "neo4j",
        config: Optional[S3Config] = None,
        run_id: str = "",
        output_base_dir: Optional[str] = None,
        ad_limit: Optional[int] = None,
    ):
        self.driver = driver
        self.database = database
        self.config = config or S3Config()

        self.llm = LLMService.from_model(llm_model, temperature=0.0)
        self.retriever = StructuralRetriever(driver, database)

        # Use BlueprintRetriever for structural blueprints (same as S0-S2)
        self.blueprint_retriever = BlueprintRetriever(driver, database)

        self.run_id = run_id
        self.output_base_dir = output_base_dir
        self.ad_limit = ad_limit

        self.persistence = None  # Will be initialized per action

    def generate_component(
        self,
        target: ActionDesignatorType,
        component: GenerationComponent,
    ) -> Tuple[ComponentGenerationResult, IterState]:
        """
        Generate a single component with graph reasoning escalation.

        Returns:
            (final_component_result, loop_state_with_history)
        """
        logger.info(f"\n{'='*60}")
        logger.info(f"[S3] Generating {component.value} for {target.class_name()}")
        logger.info(f"{'='*60}")

        base_output = self.output_base_dir

        if not base_output:
            # Fallback: construct from Paths constant
            base_output = Paths.OUTPUT.into() / "hybrid_graph_rag" / self.run_id

        # Initialize persistence with correct path structure
        # Result: _output/{pipeline}/{run_id}/generation_experiments/graph_reasoning/{action_name}/
        self.persistence = S3DataPersistence(
            base_output_dir=base_output,
            run_id="generation_experiments/graph_reasoning",  # Component-specific subfolder
            action_name=target.lower(),  # Use lowercase to match other experiments
        )

        # Load ground truth
        ground_truth_code = load_ground_truth(
            target.class_name(), Paths.INPUT_QUERY.into()
        )

        if ground_truth_code:
            logger.info(f" Loaded ground truth ({len(ground_truth_code)} chars)")
            self.persistence.save_ground_truth(ground_truth_code)
        else:
            logger.warning(f" No ground truth found for {target.class_name()}")
            ground_truth_code = ""  # Empty fallback

        # Initialize loop state
        state = self._initialize_loop_state(target, component)
        state.ground_truth = ground_truth_code  # Store in state

        # Retrieve complexity-ranked references (apply ad_limit if set)
        reference_limit = self.ad_limit if self.ad_limit else self.config.max_references

        if self.ad_limit:
            logger.info(f"Applying AD limit: {self.ad_limit} references")

        state.reference_candidates = self.retriever.retrieve_siblings_by_complexity(
            target.class_name(), limit=reference_limit
        )

        if not state.reference_candidates:
            # Try to get more info about what's in the graph
            logger.warning(f"No sibling references found for {target.class_name()}")
            logger.warning("This could mean:")
            logger.warning("  1. No other ActionDesignators in the graph")
            logger.warning("  2. Query filters too restrictive")
            logger.warning("  3. Graph structure doesn't match expected pattern")

            # For now, create a minimal result and return
            logger.warning(
                "Returning empty result (cannot generate without references)"
            )
            error_code = f"# ERROR: No sibling references found for {target.class_name()}\n# Cannot generate without examples"
            return (
                ComponentGenerationResult(
                    component=component,
                    generated_code=error_code,
                    llm_prompt=f"Error: No sibling references for {target.class_name()}",
                    llm_response=error_code,
                    generation_time_ms=0.0,
                    llm_time_ms=0.0,
                    syntax_valid=False,
                    validation_errors=["No sibling references available"],
                    retrieval_context=None,
                ),
                state,
            )

        logger.info(
            f"Retrieved {len(state.reference_candidates)} references "
            f"(simple->complex)"
        )

        # Save reference candidates
        self.persistence.save_reference_candidates(state.reference_candidates)

        # Main loop: Try references from simple -> complex
        while state.current_reference_idx < len(state.reference_candidates):
            ref = state.current_reference
            logger.info(f"\n{'-'*60}")
            logger.info(
                f"[Reference {state.current_reference_idx + 1}/"
                f"{len(state.reference_candidates)}] "
                f"{ref.class_name} (complexity={ref.complexity_score})"
            )
            logger.info(f"{'-'*60}")

            # Retrieve blueprint from current reference (like S0-S2 use exemplar blueprint)
            logger.info(f" Retrieving blueprint from reference: {ref.class_name}")
            from src._global.constants.action_designators import ActionDesignatorType

            # Convert reference class name to ActionDesignatorType
            ref_action_type = None
            for ad_type in ActionDesignatorType:
                if ad_type.class_name() == ref.class_name:
                    ref_action_type = ad_type
                    break

            if ref_action_type:
                ref_blueprint = self.blueprint_retriever.get_ad_structure(
                    ref_action_type
                )
                if ref_blueprint:
                    logger.info(
                        f"  Retrieved blueprint: {len(ref_blueprint.required_methods)} methods"
                    )
                    # Update state with reference blueprint
                    state.blueprint = ref_blueprint

                    # Save reference blueprint to output
                    self.persistence.save_blueprint_full(ref_blueprint)

                    # Save target skeleton derived from reference structure
                    self.persistence.save_target_skeleton_from_reference(
                        ref_blueprint,
                        target_action_name=target.class_name(),
                        ref_idx=state.current_reference_idx,
                    )
                else:
                    logger.warning(
                        f"  Failed to retrieve blueprint for {ref.class_name}"
                    )
                    state.blueprint = None
            else:
                logger.warning(
                    f"  Could not map {ref.class_name} to ActionDesignatorType"
                )
                state.blueprint = None

            # Save reference blueprint code (similar to S0-S2)
            self.persistence.save_reference_blueprint(ref, state.current_reference_idx)

            # Step 1: Analyze reference pattern
            pattern = self._analyze_pattern(state, ref)
            state.current_pattern = pattern
            logger.info(
                f"Pattern: {pattern.pattern_type} | "
                f"Complexity: {pattern.estimated_complexity}"
            )

            # Save pattern analysis
            self.persistence.save_pattern_analysis(
                pattern.to_dict(), state.current_reference_idx
            )

            # Step 2: Create generation plan
            plan = self._create_plan(state, pattern, ref)
            state.current_plan = plan
            logger.info(
                f"Plan: {len(plan.attributes)} attributes, "
                f"{len(plan.perform_steps)} steps | "
                f"{len(plan.required_apis.get('required_classes', []))} required classes"
            )

            # Save design plan
            self.persistence.save_design_plan(
                plan.to_dict(), state.current_reference_idx
            )

            # Step 2.5: Retrieve APIs from reference ActionDesignator (Issue #1 FIX)
            logger.info(f"Retrieving APIs from reference: {ref.class_name}")
            reference_apis = self.retriever.retrieve_reference_apis(ref.class_name)
            logger.info(
                f"Retrieved from reference: "
                f"{len(reference_apis.get('classes', []))} classes, "
                f"{len(reference_apis.get('methods', []))} methods, "
                f"{len(reference_apis.get('functions', []))} functions"
            )

            method_names = [
                "perform",
                "__init__",
                "ground",
                "__iter__",
                "to_sql",
                "insert",
            ]
            method_examples = (
                self.retriever.retrieve_method_implementations_from_similar_actions(
                    target_action=target.class_name(),
                    method_names=method_names,
                    limit=3,
                )
            )
            state.method_examples = method_examples

            # Log what we found
            total_examples = sum(len(examples) for examples in method_examples.values())
            logger.info(
                f"Retrieved {total_examples} method implementation examples "
                f"from similar actions"
            )
            for mname, examples in method_examples.items():
                if examples:
                    sources = [e["action_name"] for e in examples[:2]]
                    logger.debug(f"  {mname}: {len(examples)} examples from {sources}")

            # Step 3: Verify API availability (from both plan AND reference)
            verified, missing = self._verify_apis(plan, reference_apis)
            state.verified_apis = verified

            # Save verified APIs
            self.persistence.save_verified_apis(verified, state.current_reference_idx)

            if missing:
                logger.warning(
                    f"Missing APIs: {missing[:3]}..."
                    if len(missing) > 3
                    else f"Missing APIs: {missing}"
                )
                # Still try generation but with warning

            # Step 4-6: Generate + Refine loop
            decision = self._generation_refinement_loop(state, ref, verified)

            # Step 7: Handle decision
            if decision == "ACCEPT":
                logger.info(" Generation accepted")
                return self._finalize_result(state), state

            elif decision == "ESCALATE":
                if self._should_escalate(state):
                    state.escalate()
                    logger.info(
                        f" ^ Escalating to next reference (escalation {state.escalation_count}/{self.config.max_escalations})"
                    )
                    continue
                else:
                    logger.warning("Max escalations reached or no more references")
                    return self._finalize_result(state), state

            else:  # Unexpected decision
                logger.error(f"Unexpected decision: {decision}")
                return self._finalize_result(state), state

        # All references exhausted
        logger.warning("All references tried, returning current draft")
        return self._finalize_result(state), state

    # ==========================================================================
    # Loop Initialization
    # ==========================================================================

    def _validate_blueprint_structure(self, blueprint) -> bool:
        """
        Explicitly validate blueprint structure and log issues.

        Returns:
            True if blueprint has valid structure, False otherwise
        """
        if blueprint is None:
            logger.error("[VALIDATION] Blueprint is None")
            return False

        validation_issues = []

        # Check required attributes
        if not hasattr(blueprint, "outer_class_name"):
            validation_issues.append("Missing attribute: outer_class_name")

        if not hasattr(blueprint, "required_methods"):
            validation_issues.append("Missing attribute: required_methods")

        if not hasattr(blueprint, "get_method_placement"):
            validation_issues.append("Missing method: get_method_placement")

        if not hasattr(blueprint, "get_method_id"):
            validation_issues.append("Missing method: get_method_id")

        if not hasattr(blueprint, "get_inner_class_content"):
            validation_issues.append("Missing method: get_inner_class_content")

        # Log all issues
        if validation_issues:
            logger.error(f"[VALIDATION] Blueprint structure validation failed:")
            for issue in validation_issues:
                logger.error(f"  - {issue}")
            return False

        # Validate data integrity
        try:
            outer_name = blueprint.outer_class_name
            if not outer_name or outer_name == "UnknownAction":
                validation_issues.append(f"Invalid outer_class_name: {outer_name}")

            required_methods = blueprint.required_methods
            if not isinstance(required_methods, list):
                validation_issues.append(
                    f"required_methods is not a list: {type(required_methods)}"
                )

        except Exception as e:
            validation_issues.append(f"Error accessing blueprint data: {str(e)}")

        if validation_issues:
            logger.error(f"[VALIDATION] Blueprint data integrity failed:")
            for issue in validation_issues:
                logger.error(f"  - {issue}")
            return False

        logger.debug("[VALIDATION] Blueprint structure valid")
        return True

    def _initialize_loop_state(
        self, target: ActionDesignatorType, component: GenerationComponent
    ) -> IterState:
        """
        Initialize loop state.

        S3 does NOT retrieve target blueprint upfront - instead retrieves
        blueprint from current sibling reference during generation loop.
        This matches S0-S2 which use exemplar blueprints, not target.
        """
        logger.info(
            f"Initializing S3 loop state for {target.class_name()} (blueprint from references)"
        )

        # No upfront blueprint - will use reference blueprint in loop
        blueprint = None
        method_examples = {}

        logger.info(
            " Blueprint will be retrieved from sibling references during generation"
        )

        semantic_goal = f"Generate {component.value} for {target.class_name()}"

        return IterState(
            target_action=target.class_name(),
            component=component,
            semantic_goal=semantic_goal,
            reference_candidates=[],
            blueprint=blueprint,
            method_examples=method_examples,
        )

    # ==========================================================================
    # Pattern Analysis (Step 1)
    # ==========================================================================

    def _analyze_pattern(
        self, state: IterState, ref: ReferenceCandidate
    ) -> PatternAnalysis:
        """Step 1: Analyze reference to extract complexity patterns."""
        prompt = PATTERN_ANALYSIS_PROMPT.format(
            target_action=state.target_action,
            reference_action=ref.class_name,
            complexity_rank=state.current_reference_idx + 1,
            total_siblings=len(state.reference_candidates),
            reference_code=ref.content,
        )

        # Save prompt before LLM call
        full_prompt = f"SYSTEM:\n{SYSTEM_PROMPT}\n\nUSER:\n{prompt}"
        self.persistence.save_prompt(
            full_prompt, "pattern_analysis", state.current_reference_idx
        )

        response, elapsed = self.llm.generate(prompt, system_prompt=SYSTEM_PROMPT)
        logger.debug(f"Pattern analysis: {elapsed:.0f}ms")

        # Log raw response for debugging
        # logger.debug(f"Raw LLM response (first 500 chars):\n{response[:500]}")

        # Parse JSON response
        pattern_json = self.llm.extract_json(response)

        if not pattern_json:
            logger.warning("Failed to extract JSON from pattern analysis")
            logger.warning(f"Full response:\n{response}")
            # Return minimal pattern
            return PatternAnalysis(
                structural_complexity={},
                api_categories={},
                control_flow={},
                implementation_idioms=[],
                pattern_type="unknown",
                estimated_complexity="moderate",
            )

        # Map LLM response keys to dataclass fields
        # LLM returns 'complexity_level' but dataclass expects 'estimated_complexity'
        if "complexity_level" in pattern_json:
            pattern_json["estimated_complexity"] = pattern_json.pop("complexity_level")

        # Map structural_metrics to structural_complexity
        if "structural_metrics" in pattern_json:
            pattern_json["structural_complexity"] = pattern_json.pop(
                "structural_metrics"
            )

        # Map control_patterns to control_flow
        if "control_patterns" in pattern_json:
            pattern_json["control_flow"] = {
                "patterns": pattern_json.pop("control_patterns")
            }

        # Map implementation_patterns to implementation_idioms
        if "implementation_patterns" in pattern_json:
            pattern_json["implementation_idioms"] = pattern_json.pop(
                "implementation_patterns"
            )

        # Filter to only include fields that PatternAnalysis expects
        valid_fields = {
            "structural_complexity",
            "api_categories",
            "control_flow",
            "implementation_idioms",
            "pattern_type",
            "estimated_complexity",
        }
        filtered_json = {k: v for k, v in pattern_json.items() if k in valid_fields}

        # Fill missing fields with defaults
        filtered_json.setdefault("structural_complexity", {})
        filtered_json.setdefault("api_categories", {})
        filtered_json.setdefault("control_flow", {})
        filtered_json.setdefault("implementation_idioms", [])
        filtered_json.setdefault("pattern_type", "unknown")
        filtered_json.setdefault("estimated_complexity", "moderate")

        # Convert to PatternAnalysis
        return PatternAnalysis(**filtered_json)

    # ==========================================================================
    # Planning (Step 2)
    # ==========================================================================

    def _create_plan(
        self, state: IterState, pattern: PatternAnalysis, ref: ReferenceCandidate
    ) -> DesignPlan:
        """Step 2: Create generation plan based on pattern analysis."""
        # Create target description from semantic goal
        target_description = state.semantic_goal

        # Format available APIs (initially empty, will be verified later)
        available_apis_text = "APIs will be verified after plan creation."

        prompt = PLANNING_PROMPT.format(
            target_action=state.target_action,
            target_description=target_description,
            reference_action=ref.class_name,
            pattern_analysis=format_pattern_analysis(pattern.to_dict()),
            available_apis=available_apis_text,
        )

        # Save prompt before LLM call
        full_prompt = f"SYSTEM:\n{SYSTEM_PROMPT}\n\nUSER:\n{prompt}"
        self.persistence.save_prompt(
            full_prompt, "planning", state.current_reference_idx
        )

        response, elapsed = self.llm.generate(prompt, system_prompt=SYSTEM_PROMPT)
        logger.debug(f"Planning: {elapsed:.0f}ms")

        # Log raw response for debugging
        # logger.debug(f"Raw LLM response (first 500 chars):\n{response[:500]}")

        # Parse JSON response
        plan_json = self.llm.extract_json(response)

        if not plan_json:
            logger.warning("Failed to extract JSON from planning")
            logger.warning(f"Full response:\n{response}")
            # Return minimal plan
            return DesignPlan(
                attributes=[],
                perform_steps=[],
                required_apis={"required_classes": [], "required_functions": []},
                assumptions=[],
            )

        # Map LLM response structure to DesignPlan structure
        # LLM returns: action_fields, method_plans, design_rationale, potential_issues
        # We need: attributes, perform_steps, required_apis, assumptions

        # Extract attributes from action_fields (with validation)
        raw_attributes = plan_json.get("action_fields", plan_json.get("attributes", []))
        attributes = []

        for attr in raw_attributes:
            # Ensure each attribute has required fields
            if isinstance(attr, dict):
                # Normalize: ensure 'name', 'type', and 'reason' exist
                normalized_attr = {
                    "name": attr.get("name", attr.get("field_name", "unknown_field")),
                    "type": attr.get("type", attr.get("field_type", "Any")),
                    "reason": attr.get("reason", attr.get("description", "")),
                }
                attributes.append(normalized_attr)
            else:
                logger.warning(f"Skipping non-dict attribute: {attr}")

        logger.debug(f"Parsed {len(attributes)} attributes from LLM response")

        # Extract perform_steps from method_plans["perform"]["logic_steps"]
        perform_steps = []
        method_plans = plan_json.get("method_plans", {})
        if "perform" in method_plans:
            perform_logic = method_plans["perform"].get("logic_steps", [])
            perform_apis = method_plans["perform"].get("apis_used", [])
            perform_steps = [
                {"step": step, "apis": perform_apis} for step in perform_logic
            ]

        # Collect all required APIs from all methods
        required_classes = set()
        required_methods = []
        required_functions = []

        logger.debug(f"Method plans to process: {list(method_plans.keys())}")

        for method_name, method_info in method_plans.items():
            apis = method_info.get("apis_used", [])
            logger.debug(f"Processing method '{method_name}': {len(apis)} APIs")

            for api in apis:
                # Parse API reference: "ClassName.method_name" or "ClassName" or "function_name"
                if "." in api:
                    parts = api.split(".")
                    if len(parts) == 2:
                        class_name, method_name_part = parts
                        required_classes.add(class_name)
                        required_methods.append(
                            {"class": class_name, "method": method_name_part}
                        )
                    else:
                        # Module path, extract class/function
                        required_classes.add(parts[-1])
                else:
                    # Simple class or function name
                    required_classes.add(api)

        logger.debug(
            f"Extracted APIs: {len(required_classes)} classes, {len(required_methods)} methods"
        )

        required_apis = {
            "required_classes": list(required_classes),
            "required_methods": required_methods,
            "required_functions": required_functions,
        }

        # Extract assumptions from potential_issues and design_rationale
        assumptions = plan_json.get("potential_issues", [])
        rationale = plan_json.get("design_rationale", {})
        if isinstance(rationale, dict):
            assumptions.extend([f"{k}: {v}" for k, v in rationale.items()])

        # Convert to DesignPlan
        return DesignPlan(
            attributes=attributes,
            perform_steps=perform_steps,
            required_apis=required_apis,
            assumptions=assumptions,
        )

    # ==========================================================================
    # API Verification (Step 3)
    # ==========================================================================

    def _verify_apis(
        self, plan: DesignPlan, reference_apis: Optional[Dict[str, List[Dict]]] = None
    ) -> Tuple[VerifiedAPIs, List[str]]:
        """
        Step 3: Verify all required APIs exist in knowledge graph.

        Merges APIs from two sources:
        1. Plan requirements (what LLM thinks it needs)
        2. Reference APIs (what reference actually uses)

        Args:
            plan: Generation plan with API requirements
            reference_apis: APIs retrieved from reference ActionDesignator

        Returns:
            (VerifiedAPIs, list of missing APIs)
        """
        api_reqs = plan.required_apis
        reference_apis = reference_apis or {}

        # Verify classes (from plan)
        verified_classes = {}
        if "required_classes" in api_reqs:
            verified_classes = self.retriever.verify_class_exists(
                api_reqs["required_classes"]
            )

        # Merge with reference classes (Issue #1 FIX: add reference APIs)
        for class_node in reference_apis.get("classes", []):
            class_name = class_node.get("name", "").split(".")[
                -1
            ]  # Get last part of name
            if class_name and class_name not in verified_classes:
                verified_classes[class_name] = class_node

        # Verify methods (from plan)
        verified_methods = {}
        if "required_methods" in api_reqs:
            method_specs = []
            for spec in api_reqs["required_methods"]:
                # Defensive: ensure spec has required keys
                if isinstance(spec, dict) and "class" in spec and "method" in spec:
                    method_specs.append(
                        {"class_name": spec["class"], "method_name": spec["method"]}
                    )
                else:
                    logger.warning(
                        f"Invalid method spec (missing 'class' or 'method' key): {spec}"
                    )

            if method_specs:
                verified_methods = self.retriever.verify_method_exists(method_specs)

        # Merge with reference methods (Issue #1 FIX: add reference methods)
        for method_node in reference_apis.get("methods", []):
            method_name = method_node.get("name", "")
            if method_name and method_name not in verified_methods:
                verified_methods[method_name] = method_node

        # Merge with reference functions
        verified_functions = {}
        for func_node in reference_apis.get("functions", []):
            func_name = func_node.get("name", "")
            if func_name and func_name not in verified_functions:
                verified_functions[func_name] = func_node

        # Identify missing (only from plan requirements, not reference)
        missing = []
        for cls in api_reqs.get("required_classes", []):
            if cls not in verified_classes or verified_classes[cls] is None:
                missing.append(f"Class:{cls}")

        for spec in api_reqs.get("required_methods", []):
            # Defensive: ensure spec has required keys
            if isinstance(spec, dict) and "class" in spec and "method" in spec:
                key = f"{spec['class']}.{spec['method']}"
                if key not in verified_methods or verified_methods[key] is None:
                    missing.append(f"Method:{key}")
            else:
                logger.warning(f"Skipping invalid method spec in missing check: {spec}")

        verified = VerifiedAPIs(
            classes=verified_classes,
            methods=verified_methods,
            functions=verified_functions,
        )

        return verified, missing

    # ==========================================================================
    # Generation + Refinement Loop (Steps 4-6)
    # ==========================================================================

    def _generation_refinement_loop(
        self, state: IterState, ref: ReferenceCandidate, verified: VerifiedAPIs
    ) -> str:
        """
        Steps 4-6: Generate, reflect, refine loop with feedback.

        Returns: Decision (ACCEPT, ESCALATE, REFINE)
        """
        state.iteration = 0
        iteration_deltas = []  # Track improvement across iterations

        while state.iteration < self.config.max_iterations:
            logger.info(
                f"  [Iteration {state.iteration + 1}/{self.config.max_iterations}]"
            )

            # Step 4: Generate draft (with feedback if not first iteration)
            draft = self._generate_draft(state, ref, verified)
            state.current_draft = draft

            # PR #1.5: Verify meta-commentary annotations preserved (if refinement iteration)
            if state.iteration > 0 and state.previous_draft:
                from .meta_commentary import verify_and_restore_annotations

                draft, preserved, violations = verify_and_restore_annotations(
                    original_code=state.previous_draft,
                    refined_code=draft,
                    blueprint=state.blueprint,
                )

                if not preserved:
                    logger.warning(
                        f"   Annotations lost during refinement ({len(violations)} violations)"
                    )
                    logger.warning(f"  Restored VERIFIED annotations")
                    for v in violations[:3]:  # Show first 3
                        logger.warning(f"    - {v}")

                    # Update draft with restored annotations
                    state.current_draft = draft

            # Validate syntax
            is_valid, validation_errors = validate_py_syntax(draft)
            if not is_valid:
                logger.warning(f"Syntax errors: {validation_errors[:100]}")

            # Validate structural requirements (inner class nesting)
            from .metrics import validate_inner_class_nesting

            is_nested, nesting_msg = validate_inner_class_nesting(
                draft, state.target_action, "Action"
            )
            if not is_nested:
                logger.error(f"  {nesting_msg}")
                validation_errors.append(nesting_msg)
                logger.debug(
                    f"[VALIDATION] Added structural error to validation_errors. Total: {len(validation_errors)}"
                )

            # Compute metrics against ground truth
            metrics = self._compute_metrics(draft, state.ground_truth, verified)

            # Track best iteration based on AST similarity (NEW)
            if (
                state.best_metrics is None
                or metrics.ast_similarity > state.best_metrics.ast_similarity
            ):
                state.best_metrics = metrics
                state.best_draft = draft
                state.best_iteration = state.iteration + 1
                logger.info(
                    f"  New best iteration! AST similarity: {metrics.ast_similarity:.2%}"
                )

            # Compute iteration delta (track improvement)
            delta = compute_iteration_delta(
                prev_metrics=state.previous_metrics,
                curr_metrics=metrics,
                iteration=state.iteration + 1,
            )
            iteration_deltas.append(delta)

            # Log metrics and delta
            logger.info(
                f"  Metrics: char_sim={metrics.char_similarity:.2%} "
                f"(Δ{delta.char_sim_delta:+.2%}), "
                f"ast_sim={metrics.ast_similarity:.2%} "
                f"(Δ{delta.ast_sim_delta:+.2%}), "
                f"codebert_sim={metrics.codebert_similarity:.2%}, "
                f"framework={metrics.framework_score:.2%} "
                f"(Δ{delta.framework_score_delta:+.2%}), "
                f"hallucinations={len(metrics.hallucinated_apis)}"
            )

            # Log iteration delta details
            if state.iteration > 0:
                if delta.hallucinations_removed:
                    logger.info(
                        f"   Removed hallucinations: {', '.join(delta.hallucinations_removed)}"
                    )
                if delta.hallucinations_added:
                    logger.warning(
                        f"  ✗ Added hallucinations: {', '.join(delta.hallucinations_added)}"
                    )
                if delta.methods_added:
                    logger.info(f"   Added methods: {', '.join(delta.methods_added)}")
                logger.info(f"  Convergence score: {delta.convergence_score:+.3f}")

            # Check for convergence (stagnation) after minimum iterations
            from .metrics import detect_convergence

            if state.iteration >= self.config.min_iterations_before_convergence:
                is_converged, conv_reason = detect_convergence(
                    recent_deltas=iteration_deltas,
                    window_size=self.config.convergence_window,
                    threshold=self.config.convergence_threshold,
                    min_iterations=self.config.min_iterations_before_convergence,
                )

                if is_converged:
                    logger.warning(f"  ️ {conv_reason}")
                    logger.warning(
                        "  Stopping early - no progress in recent iterations"
                    )
                    return "ACCEPT"

            # AUTO-REJECT: Check hallucination threshold
            if len(metrics.hallucinated_apis) > self.config.max_hallucinated_apis:
                logger.warning(
                    f"  AUTO-REJECT: {len(metrics.hallucinated_apis)} hallucinated APIs "
                    f"exceeds threshold of {self.config.max_hallucinated_apis}"
                )
                logger.warning(
                    f"  Hallucinated: {', '.join(metrics.hallucinated_apis[:5])}"
                )

                # Store metrics and draft for next iteration
                state.previous_metrics = metrics
                state.previous_draft = draft
                state.iteration += 1

                state.iteration_history.append(
                    {
                        "iteration": state.iteration,
                        "reference": ref.class_name,
                        "draft_length": len(draft),
                        "decision": "AUTO_REJECT_HALLUCINATION",
                        "reasoning": f"Too many hallucinated APIs: {len(metrics.hallucinated_apis)}",
                        "hallucinated_apis": metrics.hallucinated_apis,
                        "delta": delta.__dict__ if delta else None,
                    }
                )

                # Try one more iteration with explicit feedback instead of escalating immediately
                if state.iteration < self.config.max_iterations:
                    logger.info("  Trying refinement with explicit feedback...")
                    continue
                else:
                    return "ESCALATE"

            # Step 5: Reflect on draft
            reflection = self._reflect_on_draft(
                state, ref, verified, validation_errors, metrics
            )

            # Save iteration data (after reflection so we have decision)
            self.persistence.save_iteration_package(
                iteration=state.iteration + 1,
                ref_idx=state.current_reference_idx,
                code=draft,
                prompt="",
                reflection=reflection,
                metrics=metrics,
            )

            # Record iteration with delta
            state.iteration_history.append(
                {
                    "iteration": state.iteration,
                    "reference": ref.class_name,
                    "draft_length": len(draft),
                    "decision": reflection.decision,
                    "reasoning": reflection.reasoning,
                    "delta": delta.__dict__ if delta else None,
                }
            )

            # Store metrics and draft for next iteration
            state.previous_metrics = metrics
            state.previous_draft = draft
            state.previous_validation_errors = (
                validation_errors  # Store validation errors
            )
            logger.debug(
                f"[STATE] Stored {len(validation_errors)} validation errors for next iteration"
            )

            # ==================================================================
            # OBJECTIVE ESCALATION CHECK (NEW)
            # Uses metrics-based decision instead of relying on LLM self-assessment
            # This prevents the LLM from incorrectly accepting bad results
            # ==================================================================
            should_escalate_objective, escalate_reason = (
                self._check_objective_escalation(
                    metrics=metrics,
                    state=state,
                    ref=ref,
                )
            )

            if should_escalate_objective:
                logger.warning(f"  OBJECTIVE ESCALATION TRIGGERED: {escalate_reason}")

                # Override LLM decision if objective criteria say escalate
                if self._should_escalate(state):
                    logger.info(
                        f"  Escalating to next reference based on objective metrics"
                    )
                    return "ESCALATE"
                else:
                    logger.warning(
                        f"  Cannot escalate (max reached or no more refs), accepting current"
                    )

            # Step 6: Handle LLM reflection decision (only if objective check passed)
            if reflection.decision == "COMMIT":
                return "ACCEPT"

            elif reflection.decision == "REFINE":
                if state.iteration < self.config.max_iterations - 1:
                    # Apply refinements
                    state.iteration += 1
                    logger.info(f"  Refining (iteration {state.iteration + 1})")
                    # Next iteration will regenerate with feedback
                    continue
                else:
                    logger.warning("  Max iterations reached, accepting current draft")
                    return "ACCEPT"

            elif reflection.decision == "RE_PLAN":
                return "ESCALATE"

            else:
                logger.error(f"Unexpected reflection decision: {reflection.decision}")
                return "ACCEPT"

        # Max iterations reached
        logger.warning("Max iterations reached")
        return "ACCEPT"

    def _check_objective_escalation(
        self,
        metrics: MetricsResult,
        state: IterState,
        ref: ReferenceCandidate,
    ) -> Tuple[bool, str]:
        """
        Check if we should escalate based on OBJECTIVE metrics.

        This prevents the LLM from incorrectly accepting bad results by using
        hard metrics thresholds instead of subjective self-assessment.

        Returns:
            (should_escalate, reason_string)
        """
        reasons = []

        # Must have tried at least N iterations before escalating
        if state.iteration < self.config.min_iterations_before_escalation:
            return False, "Not enough iterations yet"

        # Check AST similarity (structural correctness proxy)
        # Note: We don't have ground truth during generation, but we can check
        # if the code structure matches the reference complexity
        complexity_ratio = getattr(metrics, "complexity_ratio", 1.0)
        if complexity_ratio < self.config.escalation_complexity_ratio_min:
            reasons.append(
                f"Complexity ratio too low ({complexity_ratio:.2f} < {self.config.escalation_complexity_ratio_min})"
            )

        # Check for missing critical methods
        missing_methods = getattr(metrics, "missing_methods", [])
        if len(missing_methods) > self.config.escalation_missing_methods_max:
            reasons.append(
                f"Too many missing methods ({len(missing_methods)} > {self.config.escalation_missing_methods_max}): {missing_methods}"
            )

        # Check if reference is too simple for the target
        # If reference has very low complexity but we're generating complex action, escalate
        if ref.complexity_score < 30 and ref.semantic_similarity < 0.5:
            reasons.append(
                f"Reference too simple (complexity={ref.complexity_score}) and not semantically similar (sim={ref.semantic_similarity:.2f})"
            )

        # Check for stagnation: if AST similarity is very low after multiple iterations
        ast_sim = getattr(metrics, "ast_similarity", 0.0)
        if ast_sim < self.config.escalation_ast_threshold and state.iteration >= 2:
            reasons.append(
                f"AST similarity still very low ({ast_sim:.2%} < {self.config.escalation_ast_threshold:.0%}) after {state.iteration + 1} iterations"
            )

        if reasons:
            return True, "; ".join(reasons)

        return False, ""

    def _generate_draft(
        self, state: IterState, ref: ReferenceCandidate, verified: VerifiedAPIs
    ) -> str:
        """Step 4: Generate code draft following plan with verified APIs."""
        # Format verified APIs for prompt
        verified_apis_text = format_available_apis(verified)

        # PR #1: Format blueprint structure from graph (replaces hardcoded template)
        from .prompts import format_blueprint_structure

        blueprint_structure = format_blueprint_structure(state.blueprint)

        # Check if this is a refinement iteration (not first iteration)
        is_refinement = state.iteration > 0 and state.previous_draft is not None

        # Build prompt based on component type with correct parameters
        if state.component == GenerationComponent.FULL_CLASS:
            if is_refinement:
                # Use feedback-based prompt for refinement iterations
                from src.pipelines.d_hybrid_graph_rag.ad_generation.graph_reasoning.prompts import (
                    format_method_implementations_guidance,
                )

                logger.debug(
                    f"[REFINEMENT] Using {len(state.previous_validation_errors)} validation errors from previous iteration"
                )

                feedback_text, fixes_text = format_refinement_feedback(
                    metrics=state.previous_metrics,
                    verified_apis=verified,
                    validation_errors=state.previous_validation_errors,  # Use stored validation errors
                    generated_code=state.previous_draft,  # Pass code for stub detection
                    blueprint=state.blueprint,  # Pass blueprint for structure reference
                )

                method_guidance = format_method_implementations_guidance(
                    state.blueprint, state.method_examples
                )

                prompt = FULL_CLASS_GENERATION_WITH_FEEDBACK_PROMPT.format(
                    target_action=state.target_action,
                    target_description=state.semantic_goal,
                    generation_plan=format_generation_plan(
                        state.current_plan.to_dict()
                    ),
                    verified_apis=verified_apis_text,
                    method_implementations_guidance=method_guidance,  # PR #2: Method RAG
                    reference_code=ref.content,
                    previous_code=state.previous_draft,
                    feedback=feedback_text,
                    required_fixes=fixes_text,
                )
            else:
                # First iteration: use standard generation prompt with blueprint
                from src.pipelines.d_hybrid_graph_rag.ad_generation.graph_reasoning.prompts import (
                    format_method_implementations_guidance,
                )

                method_guidance = format_method_implementations_guidance(
                    state.blueprint, state.method_examples
                )

                prompt = FULL_CLASS_GENERATION_PROMPT.format(
                    target_action=state.target_action,
                    target_description=state.semantic_goal,
                    generation_plan=format_generation_plan(
                        state.current_plan.to_dict()
                    ),
                    verified_apis=verified_apis_text,
                    blueprint_structure=blueprint_structure,  # PR #1: Data-driven structure
                    method_implementations_guidance=method_guidance,  # PR #2: Method RAG
                    reference_code=ref.content,
                )
        elif state.component == GenerationComponent.SKELETON:
            prompt = SKELETON_GENERATION_PROMPT.format(
                target_action=state.target_action,
                target_description=state.semantic_goal,
                generation_plan=format_generation_plan(state.current_plan.to_dict()),
                verified_apis=verified_apis_text,
                reference_skeleton=ref.content,
            )
        elif state.component == GenerationComponent.ACTION_ATTRIBUTES:
            prompt = ACTION_ATTRIBUTES_GENERATION_PROMPT.format(
                target_action=state.target_action,
                field_plan=format_field_plan(state.current_plan.to_dict()),
                verified_apis=verified_apis_text,
                reference_fields=ref.content,
            )
        else:  # Methods
            prompt = METHOD_GENERATION_PROMPT.format(
                target_action=state.target_action,
                method_name=state.component.value,
                method_plan=format_method_plan(
                    state.component.value, state.current_plan.to_dict()
                ),
                verified_apis=verified_apis_text,
                reference_method=ref.content,
            )

        # Save prompt before LLM call
        full_prompt = f"SYSTEM:\n{SYSTEM_PROMPT}\n\nUSER:\n{prompt}"
        self.persistence.save_prompt(
            full_prompt, "generation", state.current_reference_idx, state.iteration
        )

        response, elapsed = self.llm.generate(prompt, system_prompt=SYSTEM_PROMPT)
        logger.debug(f"Generation: {elapsed:.0f}ms")

        # Extract code
        code = self.llm.extract_code(response)
        logger.info(f"  Generated {len(code)} chars")

        # PR #1.5: Add meta-commentary annotations for iteration stability
        from .meta_commentary import add_meta_commentary

        if state.component == GenerationComponent.FULL_CLASS:
            # Only annotate full class generation (not component parts)
            code = add_meta_commentary(
                code=code, blueprint=state.blueprint, reference_code=ref.content
            )
            logger.debug("  Added meta-commentary annotations")

        return code

    def _reflect_on_draft(
        self,
        state: IterState,
        ref: ReferenceCandidate,
        verified: VerifiedAPIs,
        validation_errors: List[str],
        metrics: MetricsResult,
    ) -> ReflectionResult:
        """Step 5: Self-reflection on generated draft."""
        # Determine next reference info
        next_ref_idx = state.current_reference_idx + 1
        next_ref_name = (
            state.reference_candidates[next_ref_idx].class_name
            if next_ref_idx < len(state.reference_candidates)
            else "None"
        )

        # Format blueprint structure for display
        blueprint_structure = format_blueprint_structure(state.blueprint)

        # REMOVED: ground_truth parameter to prevent test set leakage
        # Ground truth is ONLY used for final metrics evaluation, NOT during generation
        prompt = REFLECTION_PROMPT.format(
            target_action=state.target_action,
            current_reference=ref.class_name,
            current_rank=state.current_reference_idx + 1,
            total_siblings=len(state.reference_candidates),
            next_reference=next_ref_name,
            next_rank=(
                next_ref_idx + 1
                if next_ref_idx < len(state.reference_candidates)
                else "N/A"
            ),
            generated_code=state.current_draft or "",
            syntax_valid="Yes" if not validation_errors else "No",
            syntax_errors="\n".join(validation_errors) if validation_errors else "None",
            structural_issues=f"Missing methods: {getattr(metrics, 'missing_methods', [])}, Extra methods: {getattr(metrics, 'extra_methods', [])}",
            api_verification=f"Hallucinated APIs: {getattr(metrics, 'hallucinated_apis', [])}\nValid APIs: {len(getattr(metrics, 'valid_apis', []))}",
            blueprint_structure=blueprint_structure,
        )

        # Save prompt before LLM call
        full_prompt = f"SYSTEM:\n{SYSTEM_PROMPT}\n\nUSER:\n{prompt}"
        self.persistence.save_prompt(
            full_prompt, "reflection", state.current_reference_idx, state.iteration
        )

        response, elapsed = self.llm.generate(prompt, system_prompt=SYSTEM_PROMPT)
        logger.debug(f"Reflection: {elapsed:.0f}ms")

        # Parse JSON response
        reflection_json = self.llm.extract_json(response)
        if not reflection_json:
            logger.warning("Failed to extract JSON from reflection")
            # Default to REFINE
            return ReflectionResult(
                apis_used=[],
                api_violations=[],
                plan_deviations=[],
                sibling_similarity=0.5,
                complexity_justified=False,
                decision="REFINE",
                reasoning="Failed to parse reflection response",
            )

        # Map LLM response to ReflectionResult format
        # LLM returns: decision, confidence, reasoning (dict), identified_issues, etc.
        # We need: apis_used, api_violations, plan_deviations, sibling_similarity, etc.

        llm_decision = reflection_json.get("decision", "accept").lower()
        # Map: accept->COMMIT, escalate->RE_PLAN, reject->REFINE
        if llm_decision == "accept":
            mapped_decision = "COMMIT"
        elif llm_decision == "escalate":
            mapped_decision = "RE_PLAN"
        else:  # reject or unknown
            mapped_decision = "REFINE"

        # Extract scores from reasoning dict
        reasoning_dict = reflection_json.get("reasoning", {})
        avg_score = (
            sum(
                [
                    reasoning_dict.get("correctness_score", 0.5),
                    reasoning_dict.get("completeness_score", 0.5),
                    reasoning_dict.get("complexity_match_score", 0.5),
                    reasoning_dict.get("api_usage_score", 0.5),
                ]
            )
            / 4
        )

        # Extract issues
        issues = reflection_json.get("identified_issues", [])
        api_issues = [
            issue["description"] for issue in issues if issue.get("type") == "api"
        ]

        return ReflectionResult(
            apis_used=metrics.apis_used,
            api_violations=metrics.hallucinated_apis,
            plan_deviations=[],
            sibling_similarity=avg_score,
            complexity_justified=llm_decision != "escalate",
            decision=mapped_decision,
            reasoning=reflection_json.get("escalation_justification", "")
            or str(reasoning_dict),
        )

    # ==========================================================================
    # Metrics Computation
    # ==========================================================================

    def _compute_metrics(
        self,
        generated_code: str,
        ground_truth_code: str,
        verified: VerifiedAPIs,
    ) -> MetricsResult:
        """Compute all metrics for generated code."""
        # Build set of valid APIs from verified
        valid_apis = set()
        valid_apis.update(verified.get_verified_class_names())
        valid_apis.update(verified.get_verified_method_specs())
        valid_apis.update(verified.get_verified_function_names())

        # Compute metrics with graph-based validation fallback
        return compute_all_metrics(
            generated_code=generated_code,
            ground_truth_code=ground_truth_code,
            valid_apis=valid_apis,
            driver=self.retriever.driver,  # Pass driver for graph validation
            database=self.retriever.database,
        )

    # ==========================================================================
    # Decision Logic
    # ==========================================================================

    def _should_escalate(self, state: IterState) -> bool:
        """Check if escalation is possible."""
        has_more_refs = (
            state.current_reference_idx < len(state.reference_candidates) - 1
        )
        within_limit = state.escalation_count < self.config.max_escalations
        return has_more_refs and within_limit

    # ==========================================================================
    # Finalization
    # ==========================================================================

    def _finalize_result(self, state: IterState) -> ComponentGenerationResult:
        """Package final result and save summary. Returns BEST iteration, not last."""

        # Use best iteration if available, otherwise fall back to current draft
        final_code = state.best_draft if state.best_draft else state.current_draft
        final_metrics = state.best_metrics  # Will be None if no iterations ran

        is_valid, validation_errors = validate_py_syntax(final_code or "")

        # Compute final metrics if not already available
        if final_code and state.ground_truth and final_metrics is None:
            # Build valid APIs set from verified_apis
            valid_apis = set()
            if isinstance(state.verified_apis, VerifiedAPIs):
                valid_apis.update(state.verified_apis.get_verified_class_names())
                valid_apis.update(state.verified_apis.get_verified_method_specs())
                valid_apis.update(state.verified_apis.get_verified_function_names())

            final_metrics = compute_all_metrics(
                generated_code=final_code,
                ground_truth_code=state.ground_truth,
                valid_apis=valid_apis,
                driver=self.retriever.driver,  # Pass driver for graph validation
                database=self.retriever.database,
            )

        # Compute enhanced metrics (retrieval, reasoning, method-level)
        if final_metrics and final_code and state.ground_truth:
            from .metrics import (
                compute_retrieval_precision,
                compute_retrieval_recall,
                compute_api_coverage,
                compute_method_level_similarity,
                aggregate_reasoning_metrics_from_state,
                extract_apis_used,
            )

            # Build API sets for retrieval metrics
            retrieved_apis = set()
            if isinstance(state.verified_apis, VerifiedAPIs):
                retrieved_apis.update(state.verified_apis.get_verified_class_names())
                retrieved_apis.update(
                    [
                        spec.split(".")[0]
                        for spec in state.verified_apis.get_verified_method_specs()
                    ]
                )

            used_apis = set(extract_apis_used(final_code))
            ground_truth_apis = set(extract_apis_used(state.ground_truth))

            planned_apis = set()
            if state.current_plan and state.current_plan.required_apis:
                planned_apis.update(
                    state.current_plan.required_apis.get("required_classes", [])
                )

            # Compute retrieval metrics
            retrieval_metrics = {
                "total_nodes_retrieved": len(retrieved_apis),
                "retrieval_precision": compute_retrieval_precision(
                    retrieved_apis, used_apis
                ),
                "retrieval_recall": compute_retrieval_recall(
                    ground_truth_apis, retrieved_apis
                ),
                "api_coverage": compute_api_coverage(planned_apis, retrieved_apis),
                "reference_complexity_score": (
                    state.current_reference.complexity_score
                    if state.current_reference
                    else 0
                ),
                "reference_class_name": (
                    state.current_reference.class_name
                    if state.current_reference
                    else ""
                ),
                "optimal_reference_rank": state.current_reference_idx,
            }

            # Compute reasoning metrics from state
            reasoning_metrics = aggregate_reasoning_metrics_from_state(state)

            # Compute method-level metrics
            method_level_metrics = compute_method_level_similarity(
                final_code, state.ground_truth
            )

            # Attach to final_metrics
            final_metrics.retrieval_metrics = retrieval_metrics
            final_metrics.reasoning_metrics = reasoning_metrics
            final_metrics.method_level_metrics = method_level_metrics

        # Save final metrics and code (BEST iteration)
        if final_metrics:
            self.persistence.save_metrics(final_metrics, iteration=0, is_final=True)
            self.persistence.save_generated_code(final_code, iteration=0, is_final=True)

            logger.info(f"\n{'='*60}")
            logger.info(
                f"[Final Metrics - BEST Iteration #{state.best_iteration}] {state.target_action}"
            )
            logger.info(f"{'='*60}")
            logger.info(f"  Character Similarity: {final_metrics.char_similarity:.2%}")
            logger.info(f"  AST Similarity: {final_metrics.ast_similarity:.2%}")
            logger.info(
                f"  CodeBERT Similarity: {final_metrics.codebert_similarity:.2%}"
            )
            logger.info(f"  Framework Score: {final_metrics.framework_score:.2%}")
            logger.info(
                f"  Lines of Code: {final_metrics.lines_of_code} (ratio: {final_metrics.complexity_ratio:.2f})"
            )
            logger.info(f"  Hallucinated APIs: {len(final_metrics.hallucinated_apis)}")
            if final_metrics.hallucinated_apis:
                logger.info(f"    - {', '.join(final_metrics.hallucinated_apis[:5])}")
            logger.info(f"  Missing Methods: {len(final_metrics.missing_methods)}")
            if final_metrics.missing_methods:
                logger.info(f"    - {', '.join(final_metrics.missing_methods[:5])}")

            # Log retrieval metrics if available
            if final_metrics.retrieval_metrics:
                rm = final_metrics.retrieval_metrics
                logger.info(f"\n[Retrieval Quality]")
                logger.info(f"  Precision: {rm.get('retrieval_precision', 0):.2%}")
                logger.info(f"  Recall: {rm.get('retrieval_recall', 0):.2%}")
                logger.info(f"  API Coverage: {rm.get('api_coverage', 0):.2%}")
                logger.info(f"  Nodes Retrieved: {rm.get('total_nodes_retrieved', 0)}")

            # Log reasoning metrics if available
            if final_metrics.reasoning_metrics:
                reasoning = final_metrics.reasoning_metrics
                logger.info(f"\n[Reasoning Process]")
                logger.info(
                    f"  Total Iterations: {reasoning.get('total_iterations', 0)}"
                )
                logger.info(
                    f"  Best at Iteration: {reasoning.get('iterations_to_best', 0)}"
                )
                logger.info(f"  Escalations: {reasoning.get('escalation_count', 0)}")
                decisions = reasoning.get("decision_distribution", {})
                logger.info(
                    f"  Decisions: Accept={decisions.get('accept', 0)}, "
                    f"Refine={decisions.get('refine', 0)}, "
                    f"Escalate={decisions.get('escalate', 0)}"
                )

        # Save run summary
        self.persistence.save_summary(state, final_metrics)

        # Build metadata summary in prompt field
        metadata_summary = (
            f"S3 Pipeline Result:\n"
            f"- Target: {state.target_action}\n"
            f"- Final Reference: {state.current_reference.class_name if state.current_reference else 'None'}\n"
            f"- Escalations: {state.escalation_count}\n"
            f"- Total Iterations: {len(state.iteration_history)}\n"
            f"- Best Iteration: #{state.best_iteration} (out of {len(state.iteration_history)})\n"
            f"- Complexity Score: {state.current_reference.complexity_score if state.current_reference else 0}\n"
        )

        if final_metrics:
            metadata_summary += (
                f"- Final Metrics (BEST iteration):\n"
                f"  - Character Similarity: {final_metrics.char_similarity:.2%}\n"
                f"  - AST Similarity: {final_metrics.ast_similarity:.2%}\n"
                f"  - CodeBERT Similarity: {final_metrics.codebert_similarity:.2%}\n"
                f"  - Framework Score: {final_metrics.framework_score:.2%}\n"
            )

        return ComponentGenerationResult(
            component=state.component,
            generated_code=final_code or "",
            llm_prompt=metadata_summary,  # Store metadata in prompt field
            llm_response=final_code or "",
            generation_time_ms=0.0,
            llm_time_ms=0.0,
            syntax_valid=is_valid,
            validation_errors=validation_errors,
            retrieval_context=None,  # S3 uses reference-based approach
            metrics=final_metrics,  # Include computed metrics
        )
