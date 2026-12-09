"""
S4 Data Structures

Core data classes for the iterative reasoning pipeline with explicit thought tracking.
Implements the Question → Plan → Cypher → Context pattern per component.
"""

__author__ = ["Janne Elias Gorsolke"]

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any, Literal
from enum import Enum


# ==============================================================================
# Configuration
# ==============================================================================


@dataclass
class S4Config:
    """Configuration for S4 iterative reasoning pipeline."""

    # Iteration limits
    max_thoughts_per_component: int = 5  # Max Q→P→C→Ctx cycles per component
    max_grounding_retries: int = 3  # Max retries for final grounding check
    max_follow_up_queries: int = 3  # Max follow-up queries per thought
    max_cypher_retries: int = 3  # Max retries for failed Cypher queries

    # Retrieval configuration
    top_k_per_query: int = 5  # Nodes per Cypher query
    use_vector_search: bool = True  # Enable semantic search fallback
    enable_hyperlink_follow: bool = True  # Follow {:TYPE:id} hyperlinks

    # LLM configuration
    temperature: float = 0.1  # Lower for more deterministic reasoning
    prefer_concise_impressions: bool = True  # Keep impressions focused

    # Thresholds
    min_context_items: int = 2  # Minimum context items before implementation
    similarity_threshold: float = 0.70  # For grounding comparison

    def to_dict(self) -> Dict:
        return {
            "max_thoughts_per_component": self.max_thoughts_per_component,
            "max_grounding_retries": self.max_grounding_retries,
            "max_follow_up_queries": self.max_follow_up_queries,
            "max_cypher_retries": self.max_cypher_retries,
            "top_k_per_query": self.top_k_per_query,
            "use_vector_search": self.use_vector_search,
            "enable_hyperlink_follow": self.enable_hyperlink_follow,
            "temperature": self.temperature,
            "prefer_concise_impressions": self.prefer_concise_impressions,
            "min_context_items": self.min_context_items,
            "similarity_threshold": self.similarity_threshold,
        }


# ==============================================================================
# Component Status Tracking
# ==============================================================================


class ComponentStatus(Enum):
    """Status of a component in the generation process."""

    TODO = "todo"  # Not started
    IN_PROGRESS = "in_progress"  # Questions/plans being formulated
    CONTEXT_GATHERED = "context_gathered"  # All context retrieved
    IMPLEMENTED = "implemented"  # Code generated
    VERIFIED = "verified"  # Passed validation


class ThoughtStatus(Enum):
    """Status of a single thought (Q→P→C→Ctx cycle)."""

    QUESTION_PENDING = "question_pending"
    PLAN_PENDING = "plan_pending"
    CYPHER_PENDING = "cypher_pending"
    CONTEXT_PENDING = "context_pending"
    COMPLETE = "complete"
    FAILED = "failed"  # Query returned no results


# ==============================================================================
# Thought Data Structure
# ==============================================================================


@dataclass
class Thought:
    """
    A single reasoning unit in the Q→P→C→Ctx pattern.

    Each Thought represents one question about implementing a component,
    along with the plan to answer it, the Cypher query to execute,
    and the retrieved context.
    """

    thought_id: int  # Sequential ID within component (1, 2, 3...)
    question: str = ""  # The question to answer
    plan: str = ""  # How to retrieve the answer
    cypher_query: str = ""  # Neo4j Cypher query
    context: List[str] = field(default_factory=list)  # Retrieved content (expanded)
    status: ThoughtStatus = ThoughtStatus.QUESTION_PENDING

    # Node ID tracking for deduplication
    retrieved_node_ids: List[str] = field(
        default_factory=list
    )  # Node IDs retrieved by this thought

    # Follow-up tracking
    follow_up_queries: List[str] = field(default_factory=list)
    follow_up_contexts: List[List[str]] = field(default_factory=list)

    # Metadata
    query_execution_time_ms: float = 0.0
    nodes_retrieved: int = 0
    error_message: Optional[str] = None

    def is_complete(self) -> bool:
        """Check if this thought has completed its cycle."""
        return self.status == ThoughtStatus.COMPLETE

    def has_context(self) -> bool:
        """Check if context was successfully retrieved."""
        return len(self.context) > 0 or any(
            len(fc) > 0 for fc in self.follow_up_contexts
        )

    def all_context_items(self) -> List[str]:
        """Get all context items including follow-ups."""
        all_items = list(self.context)
        for fc in self.follow_up_contexts:
            all_items.extend(fc)
        return all_items

    def to_dict(self) -> Dict:
        return {
            "thought_id": self.thought_id,
            "question": self.question,
            "plan": self.plan,
            "cypher_query": self.cypher_query,
            "context": self.context,
            "status": self.status.value,
            "retrieved_node_ids": self.retrieved_node_ids,
            "follow_up_queries": self.follow_up_queries,
            "follow_up_contexts": self.follow_up_contexts,
            "query_execution_time_ms": self.query_execution_time_ms,
            "nodes_retrieved": self.nodes_retrieved,
            "error_message": self.error_message,
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "Thought":
        """Create Thought from dictionary."""
        thought = cls(
            thought_id=data.get("thought_id", 0),
            question=data.get("question", ""),
            plan=data.get("plan", ""),
            cypher_query=data.get("cypher_query", ""),
            context=data.get("context", []),
            status=ThoughtStatus(data.get("status", "question_pending")),
            retrieved_node_ids=data.get("retrieved_node_ids", []),
            follow_up_queries=data.get("follow_up_queries", []),
            follow_up_contexts=data.get("follow_up_contexts", []),
            query_execution_time_ms=data.get("query_execution_time_ms", 0.0),
            nodes_retrieved=data.get("nodes_retrieved", 0),
            error_message=data.get("error_message"),
        )
        return thought

    def format_for_prompt(self) -> str:
        """Format this thought for inclusion in a prompt."""
        lines = [f"# Question{self.thought_id}: {self.question}"]

        if self.plan:
            lines.append(f"# Plan{self.thought_id}: {self.plan}")

        if self.cypher_query:
            lines.append(
                f"# Cypher{self.thought_id}: ```cypher\n# {self.cypher_query}\n# ```"
            )

        if self.context:
            ctx_str = str(self.context[:3])  # Truncate for prompt
            lines.append(f"# Context{self.thought_id}: {ctx_str}")
        else:
            lines.append(f"# Context{self.thought_id}: (TODO)")

        return "\n".join(lines)


# ==============================================================================
# Component Thoughts
# ==============================================================================


@dataclass
class ComponentThoughts:
    """
    Thoughts for a single component (e.g., perform method, __init__, etc.)

    Contains:
    - Component signature/name
    - Initial impressions about the component
    - List of thoughts (Q→P→C→Ctx cycles)
    - Generated implementation (once complete)
    """

    component_name: str  # e.g., "perform", "__init__", "Action_attributes"
    component_signature: str = ""  # e.g., "def perform(self) -> None:"
    impressions: str = ""  # Initial observations about this component
    thoughts: List[Thought] = field(default_factory=list)
    status: ComponentStatus = ComponentStatus.TODO

    # Generated output
    generated_code: str = ""
    validation_errors: List[str] = field(default_factory=list)

    # Metadata
    generation_time_ms: float = 0.0
    total_context_items: int = 0

    def add_thought(self, question: str = "") -> Thought:
        """Add a new thought to this component."""
        thought_id = len(self.thoughts) + 1
        thought = Thought(thought_id=thought_id, question=question)
        self.thoughts.append(thought)
        return thought

    def get_pending_thoughts(self) -> List[Thought]:
        """Get thoughts that still need processing."""
        return [t for t in self.thoughts if not t.is_complete()]

    def all_context(self) -> List[str]:
        """Collect all context from all thoughts."""
        all_ctx = []
        for thought in self.thoughts:
            all_ctx.extend(thought.all_context_items())
        return all_ctx

    def all_retrieved_node_ids(self) -> set:
        """Collect all retrieved node IDs from all thoughts for deduplication."""
        all_ids = set()
        for thought in self.thoughts:
            all_ids.update(thought.retrieved_node_ids)
        return all_ids

    def is_ready_for_implementation(self, min_context: int = 2) -> bool:
        """Check if enough context gathered to implement."""
        return (
            self.status == ComponentStatus.CONTEXT_GATHERED
            and len(self.all_context()) >= min_context
        )

    def to_dict(self) -> Dict:
        return {
            "component_name": self.component_name,
            "component_signature": self.component_signature,
            "impressions": self.impressions,
            "thoughts": [t.to_dict() for t in self.thoughts],
            "status": self.status.value,
            "generated_code": self.generated_code,
            "validation_errors": self.validation_errors,
            "generation_time_ms": self.generation_time_ms,
            "total_context_items": self.total_context_items,
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "ComponentThoughts":
        """Create ComponentThoughts from dictionary."""
        comp = cls(
            component_name=data.get("component_name", ""),
            component_signature=data.get("component_signature", ""),
            impressions=data.get("impressions", ""),
            thoughts=[Thought.from_dict(t) for t in data.get("thoughts", [])],
            status=ComponentStatus(data.get("status", "todo")),
            generated_code=data.get("generated_code", ""),
            validation_errors=data.get("validation_errors", []),
            generation_time_ms=data.get("generation_time_ms", 0.0),
            total_context_items=data.get("total_context_items", 0),
        )
        return comp

    def format_for_prompt(self, include_implementation: bool = False) -> str:
        """Format this component for inclusion in a prompt."""
        lines = []

        # Header with signature
        if self.component_signature:
            lines.append(self.component_signature)
        else:
            lines.append(f"# {self.component_name}:")

        # Status
        status_str = (
            "(TODO)" if self.status != ComponentStatus.IMPLEMENTED else "(DONE)"
        )
        lines.append(f"# {self.component_name} {status_str}:")

        # Impressions
        if self.impressions:
            lines.append(f"# Impressions: {self.impressions}")

        # Thoughts
        for thought in self.thoughts:
            lines.append("# ---")
            lines.append(thought.format_for_prompt())

        # Implementation placeholder or actual code
        if include_implementation and self.generated_code:
            lines.append(self.generated_code)
        elif not include_implementation:
            lines.append("# IMPLEMENTATION HERE (TODO)")

        return "\n".join(lines)


# ==============================================================================
# Skeleton with Thoughts
# ==============================================================================


@dataclass
class SkeletonWithThoughts:
    """
    Full ActionDesignator skeleton with thought tracking per component.

    Represents the entire class structure with embedded reasoning for each part.
    """

    target_action: str  # e.g., "CloseAction"
    base_class: str = "ActionDesignatorDescription"

    # Components organized by location
    outer_class: ComponentThoughts = field(
        default_factory=lambda: ComponentThoughts("outer_class")
    )
    inner_class_attributes: ComponentThoughts = field(
        default_factory=lambda: ComponentThoughts("inner_class_attributes")
    )

    # Methods
    init_method: ComponentThoughts = field(
        default_factory=lambda: ComponentThoughts("__init__")
    )
    ground_method: ComponentThoughts = field(
        default_factory=lambda: ComponentThoughts("ground")
    )
    iter_method: ComponentThoughts = field(
        default_factory=lambda: ComponentThoughts("__iter__")
    )
    perform_method: ComponentThoughts = field(
        default_factory=lambda: ComponentThoughts("perform")
    )
    to_sql_method: ComponentThoughts = field(
        default_factory=lambda: ComponentThoughts("to_sql")
    )
    insert_method: ComponentThoughts = field(
        default_factory=lambda: ComponentThoughts("insert")
    )

    # Reference exemplar used
    reference_exemplar: Optional[str] = None
    reference_code: str = ""

    def all_components(self) -> List[ComponentThoughts]:
        """Get all components in generation order."""
        return [
            self.outer_class,
            self.inner_class_attributes,
            self.init_method,
            self.ground_method,
            self.iter_method,
            self.perform_method,
            self.to_sql_method,
            self.insert_method,
        ]

    def pending_components(self) -> List[ComponentThoughts]:
        """Get components that still need processing."""
        return [
            c for c in self.all_components() if c.status != ComponentStatus.IMPLEMENTED
        ]

    def is_complete(self) -> bool:
        """Check if all components are implemented."""
        return all(
            c.status == ComponentStatus.IMPLEMENTED for c in self.all_components()
        )

    def total_thoughts(self) -> int:
        """Count total thoughts across all components."""
        return sum(len(c.thoughts) for c in self.all_components())

    def total_context_items(self) -> int:
        """Count total context items retrieved."""
        return sum(len(c.all_context()) for c in self.all_components())

    def to_dict(self) -> Dict:
        return {
            "target_action": self.target_action,
            "base_class": self.base_class,
            "outer_class": self.outer_class.to_dict(),
            "inner_class_attributes": self.inner_class_attributes.to_dict(),
            "init_method": self.init_method.to_dict(),
            "ground_method": self.ground_method.to_dict(),
            "iter_method": self.iter_method.to_dict(),
            "perform_method": self.perform_method.to_dict(),
            "to_sql_method": self.to_sql_method.to_dict(),
            "insert_method": self.insert_method.to_dict(),
            "reference_exemplar": self.reference_exemplar,
            "reference_code": self.reference_code,
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "SkeletonWithThoughts":
        """Create SkeletonWithThoughts from dictionary."""
        skeleton = cls(
            target_action=data.get("target_action", ""),
            base_class=data.get("base_class", "ActionDesignatorDescription"),
            reference_exemplar=data.get("reference_exemplar"),
            reference_code=data.get("reference_code", ""),
        )
        skeleton.outer_class = ComponentThoughts.from_dict(data.get("outer_class", {}))
        skeleton.inner_class_attributes = ComponentThoughts.from_dict(
            data.get("inner_class_attributes", {})
        )
        skeleton.init_method = ComponentThoughts.from_dict(data.get("init_method", {}))
        skeleton.ground_method = ComponentThoughts.from_dict(
            data.get("ground_method", {})
        )
        skeleton.iter_method = ComponentThoughts.from_dict(data.get("iter_method", {}))
        skeleton.perform_method = ComponentThoughts.from_dict(
            data.get("perform_method", {})
        )
        skeleton.to_sql_method = ComponentThoughts.from_dict(
            data.get("to_sql_method", {})
        )
        skeleton.insert_method = ComponentThoughts.from_dict(
            data.get("insert_method", {})
        )
        return skeleton

    def format_skeleton_with_thoughts(self) -> str:
        """Format full skeleton with all thoughts for debugging/logging."""
        lines = [
            f"class {self.target_action}({self.base_class}):",
            self.outer_class.format_for_prompt(),
            "",
            "    @dataclasses.dataclass",
            f"    class Action({self.base_class}.Action):",
            "        "
            + self.inner_class_attributes.format_for_prompt().replace(
                "\n", "\n        "
            ),
            "",
            "        @with_tree",
            "        "
            + self.perform_method.format_for_prompt().replace("\n", "\n        "),
            "",
            "        "
            + self.to_sql_method.format_for_prompt().replace("\n", "\n        "),
            "",
            "        "
            + self.insert_method.format_for_prompt().replace("\n", "\n        "),
            "",
            "    " + self.init_method.format_for_prompt().replace("\n", "\n    "),
            "",
            "    " + self.ground_method.format_for_prompt().replace("\n", "\n    "),
            "",
            "    " + self.iter_method.format_for_prompt().replace("\n", "\n    "),
        ]
        return "\n".join(lines)


# ==============================================================================
# Pipeline State
# ==============================================================================


@dataclass
class S4IterState:
    """
    Full state for the S4 iterative reasoning pipeline.

    Tracks the entire generation process including:
    - Skeleton with thoughts
    - Iteration history
    - Grounding check results
    """

    target_action: str
    config: S4Config = field(default_factory=S4Config)

    # Main skeleton with embedded thoughts
    skeleton: Optional[SkeletonWithThoughts] = None

    # Iteration tracking
    current_component_idx: int = 0
    total_iterations: int = 0
    total_llm_calls: int = 0
    total_cypher_queries: int = 0

    # Reference tracking
    sibling_references: List[Dict[str, Any]] = field(default_factory=list)
    selected_reference_idx: int = 0

    # Discovery phase results (framework context)
    discovery_context: Dict[str, Any] = field(default_factory=dict)

    # Dynamic discovery results (target-specific)
    dynamic_discovery: Optional["DynamicDiscoveryResult"] = None

    # Grounding check
    grounding_passed: bool = False
    grounding_attempts: int = 0
    grounding_feedback: List[str] = field(default_factory=list)

    # Final output
    final_code: str = ""
    final_valid: bool = False
    final_errors: List[str] = field(default_factory=list)

    # Timing
    start_time_ms: float = 0.0
    total_time_ms: float = 0.0

    def to_dict(self) -> Dict:
        return {
            "target_action": self.target_action,
            "config": self.config.to_dict(),
            "skeleton": self.skeleton.to_dict() if self.skeleton else None,
            "current_component_idx": self.current_component_idx,
            "total_iterations": self.total_iterations,
            "total_llm_calls": self.total_llm_calls,
            "total_cypher_queries": self.total_cypher_queries,
            "sibling_references": self.sibling_references,
            "selected_reference_idx": self.selected_reference_idx,
            "discovery_context": self.discovery_context,
            "dynamic_discovery": (
                self.dynamic_discovery.to_dict() if self.dynamic_discovery else None
            ),
            "grounding_passed": self.grounding_passed,
            "grounding_attempts": self.grounding_attempts,
            "grounding_feedback": self.grounding_feedback,
            "final_code": self.final_code,
            "final_valid": self.final_valid,
            "final_errors": self.final_errors,
            "start_time_ms": self.start_time_ms,
            "total_time_ms": self.total_time_ms,
        }


# ==============================================================================
# Dynamic Discovery Data Structures
# ==============================================================================


@dataclass
class TargetDiscoveryResult:
    """
    Results from target-specific discovery (Phase 1).

    Finds nodes that directly relate to the target action via name/content matching.
    """

    related_concepts: List[Dict[str, str]] = field(default_factory=list)
    """Concepts whose name/description contains target keywords."""

    related_classes: List[Dict[str, str]] = field(default_factory=list)
    """Classes whose name/content contains target keywords."""

    related_methods: List[Dict[str, str]] = field(default_factory=list)
    """Methods whose name/content contains target keywords."""

    extracted_keywords: List[str] = field(default_factory=list)
    """Additional keywords extracted from discovered nodes for deeper search."""

    raw_results: List[Dict[str, Any]] = field(default_factory=list)
    """Full results from all Phase 1 queries."""

    def to_dict(self) -> Dict:
        return {
            "related_concepts": self.related_concepts,
            "related_classes": self.related_classes,
            "related_methods": self.related_methods,
            "extracted_keywords": self.extracted_keywords,
            "raw_results_count": len(self.raw_results),
        }


@dataclass
class InheritanceContext:
    """
    Context from inheritance chain discovery (Phase 2).

    Understands what the base class (ActionDesignatorDescription) provides.
    """

    base_class_name: str = "ActionDesignatorDescription"
    """The base class being analyzed."""

    base_class_methods: List[str] = field(default_factory=list)
    """Methods defined on the base class."""

    base_class_inner_classes: List[str] = field(default_factory=list)
    """Inner classes (e.g., Action) defined on the base."""

    parent_chain: List[str] = field(default_factory=list)
    """Full inheritance chain upward."""

    inherited_methods: Dict[str, List[str]] = field(default_factory=dict)
    """Methods inherited from each parent class."""

    base_class_content: str = ""
    """Full content of the base class for reference."""

    def to_dict(self) -> Dict:
        return {
            "base_class_name": self.base_class_name,
            "base_class_methods": self.base_class_methods,
            "base_class_inner_classes": self.base_class_inner_classes,
            "parent_chain": self.parent_chain,
            "inherited_methods": self.inherited_methods,
        }


@dataclass
class APISignature:
    """Signature information for a discovered class."""

    class_name: str
    """Name of the class."""

    init_params: List[str] = field(default_factory=list)
    """Parameters from __init__ method."""

    init_content: str = ""
    """Full __init__ method content."""

    class_content: str = ""
    """Full class content for additional context."""

    description: str = ""
    """Description/docstring of the class."""

    def to_dict(self) -> Dict:
        return {
            "class_name": self.class_name,
            "init_params": self.init_params,
            "init_content": self.init_content[:500] if self.init_content else "",
            "description": self.description,
        }


@dataclass
class APIDiscoveryResult:
    """
    Discovered API details (Phase 3 & 4).

    Contains Motion and ORM classes related to the target action,
    along with their signatures.
    """

    motion_classes: Dict[str, APISignature] = field(default_factory=dict)
    """Motion classes discovered, keyed by name, with their signatures."""

    orm_classes: Dict[str, APISignature] = field(default_factory=dict)
    """ORM classes discovered, keyed by name, with their signatures."""

    framework_attributes: List[str] = field(default_factory=list)
    """Framework attributes discovered (e.g., robot_description.torso_joint)."""

    related_actions: Dict[str, str] = field(default_factory=dict)
    """Other ActionDesignators that use similar APIs, with their relevant code."""

    def to_dict(self) -> Dict:
        return {
            "motion_classes": {k: v.to_dict() for k, v in self.motion_classes.items()},
            "orm_classes": {k: v.to_dict() for k, v in self.orm_classes.items()},
            "framework_attributes": self.framework_attributes,
            "related_actions": list(self.related_actions.keys()),
        }

    def get_motion_signatures_summary(self) -> str:
        """Format motion class signatures for prompt inclusion."""
        if not self.motion_classes:
            return "No motion classes discovered."

        lines = []
        for name, sig in self.motion_classes.items():
            if sig.init_params:
                params = ", ".join(sig.init_params)
                lines.append(f"- {name}({params})")
            else:
                lines.append(
                    f"- {name}: {sig.description[:100] if sig.description else 'No description'}"
                )
        return "\n".join(lines)

    def get_orm_signatures_summary(self) -> str:
        """Format ORM class signatures for prompt inclusion."""
        if not self.orm_classes:
            return "No ORM classes discovered."

        lines = []
        for name, sig in self.orm_classes.items():
            if sig.init_params:
                params = ", ".join(sig.init_params)
                lines.append(f"- {name}({params})")
            else:
                lines.append(f"- {name}")
        return "\n".join(lines)


@dataclass
class DynamicDiscoveryResult:
    """
    Complete dynamic discovery result.

    Combines all discovery phases into a single result that can be used
    to inform the generation process without hardcoding framework knowledge.
    """

    target_name: str
    """The target action name being generated."""

    search_keywords: List[str] = field(default_factory=list)
    """Keywords used for discovery searches."""

    target_discovery: TargetDiscoveryResult = field(
        default_factory=TargetDiscoveryResult
    )
    """Results from Phase 1: target-specific discovery."""

    inheritance_context: InheritanceContext = field(default_factory=InheritanceContext)
    """Results from Phase 2: inheritance chain discovery."""

    api_discovery: APIDiscoveryResult = field(default_factory=APIDiscoveryResult)
    """Results from Phase 3 & 4: related API discovery."""

    discovery_log: List[str] = field(default_factory=list)
    """Log of discovery steps for debugging/transparency."""

    total_queries_executed: int = 0
    """Number of Cypher queries executed during discovery."""

    total_time_ms: float = 0.0
    """Total time spent in discovery phase."""

    def to_dict(self) -> Dict:
        return {
            "target_name": self.target_name,
            "search_keywords": self.search_keywords,
            "target_discovery": self.target_discovery.to_dict(),
            "inheritance_context": self.inheritance_context.to_dict(),
            "api_discovery": self.api_discovery.to_dict(),
            "discovery_log": self.discovery_log,
            "total_queries_executed": self.total_queries_executed,
            "total_time_ms": self.total_time_ms,
        }

    def format_for_prompt(self) -> str:
        """
        Format discovery results for inclusion in generation prompts.

        Provides the LLM with discovered context without hardcoding.
        """
        sections = []

        # Target-specific discoveries
        if self.target_discovery.related_concepts:
            concepts = [
                c.get("name", "") for c in self.target_discovery.related_concepts
            ]
            sections.append(f"**Related Concepts**: {', '.join(concepts)}")

        if self.target_discovery.extracted_keywords:
            sections.append(
                f"**Discovered Keywords**: {', '.join(self.target_discovery.extracted_keywords)}"
            )

        # Inheritance context
        if self.inheritance_context.base_class_methods:
            sections.append(
                f"**Base Class Methods**: {', '.join(self.inheritance_context.base_class_methods)}"
            )

        # API discoveries (most important)
        if self.api_discovery.motion_classes:
            sections.append(
                f"**Available Motion Classes**:\n{self.api_discovery.get_motion_signatures_summary()}"
            )

        if self.api_discovery.orm_classes:
            sections.append(
                f"**Available ORM Classes**:\n{self.api_discovery.get_orm_signatures_summary()}"
            )

        if self.api_discovery.framework_attributes:
            sections.append(
                f"**Framework Attributes**: {', '.join(self.api_discovery.framework_attributes)}"
            )

        if not sections:
            return "No specific context discovered for this action."

        return "\n\n".join(sections)


# ==============================================================================
# Grounding Result
# ==============================================================================


@dataclass
class GroundingResult:
    """
    Result of the final grounding check against sibling ActionDesignators.

    Compares generated code against similar existing implementations
    to verify structural correctness.
    """

    passed: bool
    similarity_score: float  # 0.0-1.0

    # Structural checks
    has_required_methods: bool = True
    has_consistent_fields: bool = True
    follows_inheritance: bool = True

    # Discrepancies found
    missing_methods: List[str] = field(default_factory=list)
    extra_methods: List[str] = field(default_factory=list)
    field_mismatches: List[str] = field(default_factory=list)

    # Suggestions for fixing
    suggestions: List[str] = field(default_factory=list)

    # Reference used for grounding
    grounding_reference: str = ""
    grounding_reference_code: str = ""

    def to_dict(self) -> Dict:
        return {
            "passed": self.passed,
            "similarity_score": self.similarity_score,
            "has_required_methods": self.has_required_methods,
            "has_consistent_fields": self.has_consistent_fields,
            "follows_inheritance": self.follows_inheritance,
            "missing_methods": self.missing_methods,
            "extra_methods": self.extra_methods,
            "field_mismatches": self.field_mismatches,
            "suggestions": self.suggestions,
            "grounding_reference": self.grounding_reference,
        }
