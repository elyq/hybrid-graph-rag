"""
S3 Data Structures

Core data classes for graph reasoning escalation pipeline.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Literal, Any


# ==============================================================================
# Configuration


@dataclass
class S3Config:
    """Configuration for S3 graph reasoning pipeline."""

    max_iterations: int = (
        4  # Max iterations per reference (increased for better convergence)
    )
    max_escalations: int = 3  # Max reference complexity escalations
    max_references: int = 10  # Max sibling references to retrieve

    # Retrieval configuration
    top_k_per_concept: int = 3  # Nodes per concept
    final_top_k: int = 20  # Total nodes after aggregation

    # Scoring weights
    semantic_weight: float = 0.5
    fulltext_weight: float = 0.3
    keyword_weight: float = 0.2

    # Thresholds
    score_threshold: float = 0.60
    similarity_threshold: float = 0.70  # For COMMIT decision
    max_hallucinated_apis: int = (
        5  # Auto-reject if more hallucinations (increased to reduce false positives)
    )

    # Convergence detection
    convergence_window: int = 3  # Check last N iterations for stagnation
    convergence_threshold: float = 0.01  # Max total delta to consider converged
    min_iterations_before_convergence: int = 2  # Don't abort too early

    # NEW: Objective escalation thresholds (metrics-based, not LLM self-assessment)
    escalation_ast_threshold: float = 0.15  # Escalate if AST similarity below this
    escalation_complexity_ratio_min: float = 0.5  # Escalate if complexity ratio too low
    escalation_missing_methods_max: int = 1  # Escalate if more than N methods missing
    min_iterations_before_escalation: int = (
        2  # Try at least N iterations before escalating
    )

    def to_dict(self) -> Dict:
        return {
            "max_iterations": self.max_iterations,
            "max_escalations": self.max_escalations,
            "max_references": self.max_references,
            "top_k_per_concept": self.top_k_per_concept,
            "final_top_k": self.final_top_k,
            "semantic_weight": self.semantic_weight,
            "fulltext_weight": self.fulltext_weight,
            "keyword_weight": self.keyword_weight,
            "score_threshold": self.score_threshold,
            "similarity_threshold": self.similarity_threshold,
            "max_hallucinated_apis": self.max_hallucinated_apis,
            "convergence_window": self.convergence_window,
            "convergence_threshold": self.convergence_threshold,
            "min_iterations_before_convergence": self.min_iterations_before_convergence,
            "escalation_ast_threshold": self.escalation_ast_threshold,
            "escalation_complexity_ratio_min": self.escalation_complexity_ratio_min,
            "escalation_missing_methods_max": self.escalation_missing_methods_max,
            "min_iterations_before_escalation": self.min_iterations_before_escalation,
        }


# ==============================================================================
# Reference Candidate


@dataclass
class ReferenceCandidate:
    """
    Sibling ActionDesignator ranked by complexity.

    Complexity is measured by (NEW enhanced scoring):
    - Code length (normalized log scale)
    - Method count
    - Attribute count
    - Control flow complexity (loops, conditionals)
    - API diversity (unique class references)
    - Nesting depth

    Also includes semantic similarity to target action.
    """

    node_id: str
    class_name: str
    complexity_score: int  # Enhanced complexity score (0-100)
    code_length: int  # Size of expanded content
    content: str  # Full class code (expanded placeholders)
    perform_content: str  # Just perform() method (expanded)
    num_methods: int = 0  # Number of methods in class
    num_attributes: int = 0  # Number of attributes in Action inner class
    complexity_breakdown: Dict[str, float] = field(
        default_factory=dict
    )  # Detailed scoring
    semantic_similarity: float = 0.0  # Similarity to target action (0.0-1.0)

    @property
    def complexity_label(self) -> str:
        """Human-readable complexity classification based on 0-100 score."""
        if self.complexity_score < 25:
            return "simple"
        elif self.complexity_score < 50:
            return "moderate"
        elif self.complexity_score < 75:
            return "complex"
        else:
            return "very_complex"

    @property
    def combined_score(self) -> float:
        """
        Combined score for ranking: balances complexity match with semantic similarity.

        Higher semantic similarity = better reference for learning patterns.
        Moderate complexity = not too simple, not overwhelming.

        Formula: semantic_sim * 0.6 + (1 - abs(complexity - 50) / 50) * 0.4
        """
        # Ideal complexity is around 50 (moderate)
        complexity_fit = 1.0 - abs(self.complexity_score - 50) / 50.0
        return self.semantic_similarity * 0.6 + complexity_fit * 0.4

    def to_dict(self) -> Dict:
        return {
            "node_id": self.node_id,
            "class_name": self.class_name,
            "complexity_score": self.complexity_score,
            "code_length": self.code_length,
            "complexity_label": self.complexity_label,
            "num_methods": self.num_methods,
            "num_attributes": self.num_attributes,
            "complexity_breakdown": self.complexity_breakdown,
            "semantic_similarity": self.semantic_similarity,
            "combined_score": self.combined_score,
        }


# ==============================================================================
# Pattern Analysis


@dataclass
class PatternAnalysis:
    """
    Analysis of reference ActionDesignator complexity patterns.

    Extracted by LLM from reference code to understand:
    - Structural complexity (fields, methods, nesting)
    - API categories (designators, motions, utilities)
    - Control flow patterns (loops, conditions, error handling)
    - Implementation idioms (common patterns in framework)
    """

    structural_complexity: Dict[str, Any]
    # e.g., {"num_fields": 3, "num_methods": 5, "nesting_depth": 2}

    api_categories: Dict[str, List[str]]
    # e.g., {"designators": ["ObjectDesignator"], "motions": ["MoveTCPMotion"]}

    control_flow: Dict[str, Any]
    # e.g., {"has_loops": True, "has_conditionals": True, "has_error_handling": False}

    implementation_idioms: List[str]
    # e.g., ["motion_wrapper", "pose_transformation", "gripper_control"]

    pattern_type: str
    # "wrapper" | "sequence" | "low_level" | "composition"

    estimated_complexity: str
    # "simple" | "moderate" | "complex"

    @classmethod
    def from_json(cls, data: Dict) -> "PatternAnalysis":
        """Parse from LLM JSON output."""
        return cls(
            structural_complexity=data.get("structural_complexity", {}),
            api_categories=data.get("api_categories", {}),
            control_flow=data.get("control_flow", {}),
            implementation_idioms=data.get("implementation_idioms", []),
            pattern_type=data.get("pattern_type", "unknown"),
            estimated_complexity=data.get("estimated_complexity", "moderate"),
        )

    def to_dict(self) -> Dict:
        return {
            "structural_complexity": self.structural_complexity,
            "api_categories": self.api_categories,
            "control_flow": self.control_flow,
            "implementation_idioms": self.implementation_idioms,
            "pattern_type": self.pattern_type,
            "estimated_complexity": self.estimated_complexity,
        }


# ==============================================================================
# Verified APIs


@dataclass
class VerifiedAPIs:
    """
    APIs that have been verified to exist in knowledge graph.

    Used to constrain LLM generation to only use existing framework APIs.
    """

    classes: Dict[str, Optional[Dict]]
    # class_name -> node_info (or None if not found)

    methods: Dict[str, Optional[Dict]]
    # "class.method" -> node_info (or None if not found)

    functions: Dict[str, Optional[Dict]]
    # function_name -> node_info (or None if not found)

    def get_verified_class_names(self) -> List[str]:
        """Get list of verified class names (excluding None)."""
        return [name for name, info in self.classes.items() if info is not None]

    def get_verified_method_specs(self) -> List[str]:
        """Get list of verified method specs (excluding None)."""
        return [spec for spec, info in self.methods.items() if info is not None]

    def get_verified_function_names(self) -> List[str]:
        """Get list of verified function names (excluding None)."""
        return [name for name, info in self.functions.items() if info is not None]

    def has_missing_apis(self) -> bool:
        """Check if any required APIs are missing."""
        return (
            any(info is None for info in self.classes.values())
            or any(info is None for info in self.methods.values())
            or any(info is None for info in self.functions.values())
        )

    def to_dict(self) -> Dict:
        return {
            "verified_classes": self.get_verified_class_names(),
            "verified_methods": self.get_verified_method_specs(),
            "verified_functions": self.get_verified_function_names(),
            "has_missing": self.has_missing_apis(),
        }


# ==============================================================================
# Design Plan


@dataclass
class DesignPlan:
    """
    Structured plan for target ActionDesignator.

    Created by LLM after analyzing reference pattern.
    """

    attributes: List[Dict[str, Any]]
    # e.g., [{"name": "object_designator", "type": "ObjectDesignatorDescription.Object", "reason": "..."}]

    perform_steps: List[Dict[str, Any]]
    # e.g., [{"step": "Get grasp orientation", "apis": ["robot_description.grasps.get_orientation_for_grasp"]}]

    required_apis: Dict[str, List[str]]
    # e.g., {"must_exist_classes": ["MoveTCPMotion"], "must_exist_functions": ["multiply_quaternions"]}

    assumptions: List[str]
    # e.g., ["Assumes BulletWorld.robot is available", "Assumes object has pose"]

    @classmethod
    def from_json(cls, data: Dict) -> "DesignPlan":
        """Parse from LLM JSON output."""
        return cls(
            attributes=data.get("attributes", []),
            perform_steps=data.get("perform_steps", []),
            required_apis=data.get("required_apis", {}),
            assumptions=data.get("assumptions", []),
        )

    def to_dict(self) -> Dict:
        return {
            "attributes": self.attributes,
            "perform_steps": self.perform_steps,
            "required_apis": self.required_apis,
            "assumptions": self.assumptions,
        }


# ==============================================================================
# Reflection Result


@dataclass
class ReflectionResult:
    """
    LLM self-reflection on generated draft.

    Determines next action: COMMIT, REFINE, or RE_PLAN.
    """

    apis_used: List[str]  # Extracted from draft code
    api_violations: List[str]  # APIs not in verified list
    plan_deviations: List[str]  # Missing or extra steps
    sibling_similarity: float  # 0.0-1.0
    complexity_justified: bool
    decision: Literal["COMMIT", "REFINE", "RE_PLAN"]
    reasoning: str
    refinement_needed: Optional[List[str]] = None
    missing_apis: Optional[List[str]] = None

    @classmethod
    def from_json(cls, data: Dict) -> "ReflectionResult":
        """Parse from LLM JSON output."""
        return cls(
            apis_used=data.get("apis_used", []),
            api_violations=data.get("api_violations", []),
            plan_deviations=data.get("plan_deviations", []),
            sibling_similarity=data.get("sibling_similarity", 0.0),
            complexity_justified=data.get("complexity_justified", False),
            decision=data.get("decision", "COMMIT"),
            reasoning=data.get("reasoning", ""),
            refinement_needed=data.get("refinement_needed"),
            missing_apis=data.get("missing_apis"),
        )

    def to_dict(self) -> Dict:
        return {
            "apis_used": self.apis_used,
            "api_violations": self.api_violations,
            "plan_deviations": self.plan_deviations,
            "sibling_similarity": self.sibling_similarity,
            "complexity_justified": self.complexity_justified,
            "decision": self.decision,
            "reasoning": self.reasoning,
            "refinement_needed": self.refinement_needed,
            "missing_apis": self.missing_apis,
        }


# ==============================================================================
# Iteration-State


@dataclass
class IterState:
    """
    Tracks recursion state progress across iterations and escalations.

    Maintains state for:
    - Current reference selection
    - Iteration count
    - Escalation count
    - Plan and draft
    - Metrics tracking and deltas
    - Chat history
    """

    target_action: str
    component: str

    # Grounding (set once)
    semantic_goal: str
    grounding_context: Optional[Any] = None  # MultiSourceContext or similar
    blueprint: Optional[Any] = None  # ADStructuralBlueprint from graph
    method_examples: Dict[str, List[Dict]] = field(
        default_factory=dict
    )  # Method implementation examples from similar actions

    # References (set once, sorted by complexity)
    reference_candidates: List[ReferenceCandidate] = field(default_factory=list)
    current_reference_idx: int = 0

    # Ground truth (for metrics)
    ground_truth: str = ""

    # Iteration state (changes per reference/iteration)
    current_pattern: Optional["PatternAnalysis"] = None
    current_plan: Optional[DesignPlan] = None
    current_draft: Optional[str] = None
    verified_apis: Dict[str, Any] = field(default_factory=dict)

    # Metrics tracking (new for iteration improvement tracking)
    previous_metrics: Optional[Any] = None  # MetricsResult from previous iteration
    previous_draft: Optional[str] = None  # Code from previous iteration
    previous_validation_errors: List[str] = field(
        default_factory=list
    )  # Validation errors from previous iteration

    # Best iteration tracking (NEW)
    best_metrics: Optional[Any] = None  # Best MetricsResult across all iterations
    best_draft: Optional[str] = None  # Best code corresponding to best_metrics
    best_iteration: int = 0  # Iteration number of best result

    # Counters
    iteration: int = 0  # Within current reference
    escalation_count: int = 0  # Number of reference changes

    # History
    iteration_history: List[Dict] = field(default_factory=list)

    @property
    def current_reference(self) -> Optional[ReferenceCandidate]:
        """Get current reference candidate."""
        if 0 <= self.current_reference_idx < len(self.reference_candidates):
            return self.reference_candidates[self.current_reference_idx]
        return None

    def escalate(self):
        """Move to next more complex reference."""
        self.current_reference_idx += 1
        self.escalation_count += 1
        self.iteration = 0
        self.current_plan = None
        self.current_draft = None

    def add_iteration(self, reflection: ReflectionResult):
        """Add iteration to history."""
        self.iteration_history.append(
            {
                "iteration": self.iteration,
                "escalation": self.escalation_count,
                "reference": (
                    self.current_reference.class_name
                    if self.current_reference
                    else None
                ),
                "decision": reflection.decision,
                "reasoning": reflection.reasoning,
                "api_violations": len(reflection.api_violations),
            }
        )

    def to_dict(self) -> Dict:
        return {
            "target_action": self.target_action,
            "component": self.component,
            "semantic_goal": self.semantic_goal,
            "total_references": len(self.reference_candidates),
            "current_reference_idx": self.current_reference_idx,
            "current_reference": (
                self.current_reference.class_name if self.current_reference else None
            ),
            "iteration": self.iteration,
            "escalation_count": self.escalation_count,
            "total_iterations": len(self.iteration_history),
            "history": self.iteration_history,
        }


# ==============================================================================
# Enhanced Metrics (NEW)
# ==============================================================================


@dataclass
class RetrievalMetrics:
    """Metrics for graph RAG retrieval quality assessment."""

    # Basic counts
    total_nodes_retrieved: int = 0
    nodes_by_type: Dict[str, int] = field(default_factory=dict)  # CLASS, METHOD, etc.

    # Precision/Recall
    retrieval_precision: float = 0.0  # % retrieved nodes used in final code
    retrieval_recall: float = 0.0  # % ground truth APIs found in retrieval
    api_coverage: float = 0.0  # % planned APIs verified in graph

    # Relevance
    avg_semantic_similarity: float = 0.0  # Avg similarity of retrieved nodes to query
    avg_keyword_overlap: float = 0.0  # Avg keyword match

    # Reference quality
    reference_complexity_score: int = 0
    reference_class_name: str = ""
    reference_similarity_to_target: float = 0.0
    optimal_reference_rank: int = 0  # Was best reference chosen first?

    # Timing
    retrieval_time_ms: float = 0.0
    verification_time_ms: float = 0.0

    def to_dict(self) -> Dict:
        return {
            "total_nodes_retrieved": self.total_nodes_retrieved,
            "nodes_by_type": self.nodes_by_type,
            "retrieval_precision": self.retrieval_precision,
            "retrieval_recall": self.retrieval_recall,
            "api_coverage": self.api_coverage,
            "avg_semantic_similarity": self.avg_semantic_similarity,
            "avg_keyword_overlap": self.avg_keyword_overlap,
            "reference_complexity_score": self.reference_complexity_score,
            "reference_class_name": self.reference_class_name,
            "reference_similarity_to_target": self.reference_similarity_to_target,
            "optimal_reference_rank": self.optimal_reference_rank,
            "retrieval_time_ms": self.retrieval_time_ms,
            "verification_time_ms": self.verification_time_ms,
        }


@dataclass
class ReasoningMetrics:
    """Metrics for S3 reasoning process quality and efficiency."""

    # Iteration efficiency
    total_iterations: int = 0
    iterations_to_best: int = 0  # When best code was generated
    converged: bool = False
    convergence_iteration: Optional[int] = None

    # Escalation tracking
    escalation_count: int = 0
    escalation_improved: bool = False  # Did escalation actually help?
    final_reference_rank: int = 0  # 0=simplest, N=most complex
    references_tried: int = 0

    # Decision distribution
    accept_count: int = 0
    refine_count: int = 0
    escalate_count: int = 0
    decisions: List[str] = field(default_factory=list)  # Ordered list of decisions

    # Improvement tracking
    best_iteration: int = 0
    improvement_per_iteration: List[float] = field(
        default_factory=list
    )  # Delta per iteration
    stagnation_detected: bool = False
    avg_improvement_rate: float = 0.0

    def to_dict(self) -> Dict:
        return {
            "total_iterations": self.total_iterations,
            "iterations_to_best": self.iterations_to_best,
            "converged": self.converged,
            "convergence_iteration": self.convergence_iteration,
            "escalation_count": self.escalation_count,
            "escalation_improved": self.escalation_improved,
            "final_reference_rank": self.final_reference_rank,
            "references_tried": self.references_tried,
            "decision_distribution": {
                "accept": self.accept_count,
                "refine": self.refine_count,
                "escalate": self.escalate_count,
            },
            "decisions": self.decisions,
            "best_iteration": self.best_iteration,
            "improvement_per_iteration": self.improvement_per_iteration,
            "stagnation_detected": self.stagnation_detected,
            "avg_improvement_rate": self.avg_improvement_rate,
        }
