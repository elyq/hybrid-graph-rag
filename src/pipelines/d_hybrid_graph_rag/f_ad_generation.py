"""
Step F: ActionDesignator Generation Pipeline (Simplified)

Generates ActionDesignator code using:
- S0: Single random exemplar for context
- S1: All sibling ADs for context (leave-one-out)

Both strategies:
1. Retrieve blueprint structure from exemplar(s)
2. Generate each method using sibling method(s) as context
3. Track which nodes were used and their similarity scores
"""

__author__ = ["Janne Elias Gorsolke"]

import ast
import json
import random
import textwrap
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from neo4j import Driver

from src.pipelines.d_hybrid_graph_rag.ad_generation.utils import (
    analyze_framework_utilization,
    analyze_structural_completeness,
    validate_py_syntax,
)
from src._global.llm.service import LLMService
from src._global.constants.pipeline_types import PipelineType
from src.pipelines.d_hybrid_graph_rag.ad_generation._config import GenerationConfig
from src.pipelines.d_hybrid_graph_rag.ad_generation._constants import (
    GenerationComponent,
)
from src.pipelines.d_hybrid_graph_rag.ad_generation.code_validation import (
    check_field_consistency,
    validate_ad_structure,
)
from src.pipelines.d_hybrid_graph_rag.ad_generation.metrics import (
    FrameworkUtilizationMetrics,
)
from src.pipelines.d_hybrid_graph_rag.ad_generation.retrievers import BlueprintRetriever
from src.pipelines.d_hybrid_graph_rag.ad_generation.retrievers import (
    DesignatorContextRetriever,
)
from src.pipelines.d_hybrid_graph_rag.ad_generation.retrievers import SiblingRetriever

# Import step e's retriever for correct blueprint expansion
from src.pipelines.d_hybrid_graph_rag.ad_retrieval.retriever import (
    ActionDesigntorRetriever,
)
from src.pipelines.d_hybrid_graph_rag.ad_retrieval._constants import RetrievalExpType
from src.metrics.code_similarity import (
    CodeSimilarityMetrics,
)
from src.pipelines.d_hybrid_graph_rag.ad_generation.metrics import (
    StructuralCompletenessMetrics,
)

from src.pipelines.d_hybrid_graph_rag.ad_retrieval._constants import (
    AD_INPUT_DIR,
    DEFAULT_LLM_MODEL,
)
from src.pipelines.d_hybrid_graph_rag.ad_generation.graph_reasoning.data_structures import (
    S3Config,
)
from src.pipelines.d_hybrid_graph_rag.ad_generation.graph_reasoning.pipeline import (
    GraphReasoningPipeline,
)

# S4: Iterative Reasoning Pipeline (DEPRECATED - not included in thesis, excluded from experiments)
# from src.pipelines.d_hybrid_graph_rag.ad_generation.iterative_reasoning.data_structures import S4Config
# from src.pipelines.d_hybrid_graph_rag.ad_generation.iterative_reasoning.pipeline import IterativeReasoningPipeline

from src._global.constants.action_designators import ActionDesignatorType
from src.pipelines.d_hybrid_graph_rag.constants import RetrievalSourceType
from src._global.constants.prompt_templates import (
    ACTION_ATTRIBUTES_MULTI_PROMPT,
    ACTION_ATTRIBUTES_PROMPT,
    FRAMEWORK_NOTES,
    MERGE_PROMPT,
    METHOD_MULTI_PROMPT,
    METHOD_PROMPT,
    S2_CATEGORIZED_METHOD_PROMPT,
    SKELETON_MULTI_PROMPT,
    SKELETON_PROMPT,
)

from src._global.constants.models import ADGenerationModel
from src.metrics.code_similarity import (
    compute_code_similarity,
    compute_method_level_metrics,
)
from src.tools.pretty_print import banner
from .ad_generation._constants import GenerationExperiment

from sentence_transformers import SentenceTransformer
from src._global.constants.models import EmbeddingModel

from src.pipelines.d_hybrid_graph_rag.ad_generation.code_validation import (
    CodeValidator,
)
from src.pipelines.d_hybrid_graph_rag.ad_generation.pycram_api_provider import (
    PyCRMA_API_Provider,
)
from src.pipelines.d_hybrid_graph_rag.ad_generation.generation_objects import (
    ComponentContext,
    ComponentGenerationResult,
    GenerationExperimentResult,
    GenerationResult,
    RetrievedNode,
)


@dataclass
class GenerationRetrievalRecord:
    """Records which nodes were used as context for a generation."""

    component: GenerationComponent
    nodes_used: List[RetrievedNode] = field(default_factory=list)  # type: ignore
    retrieval_time_ms: float = 0.0
    nodes_by_concept: Dict[str, List[RetrievedNode]] = field(default_factory=dict)  # type: ignore
    strategy_metadata: Dict[str, any] = field(default_factory=dict)  # type: ignore

    def add_node(
        self,
        node_id: str,
        name: str,
        score: float,
        action_type: ActionDesignatorType,
        method_name: str,
        content: str,
        source_type: RetrievalSourceType = RetrievalSourceType.SIBLING,
    ) -> None:
        self.nodes_used.append(
            RetrievedNode(
                node_id=node_id,
                name=name,
                score=score,
                action_type=action_type,
                method_name=method_name,
                content=content,
                source_type=source_type,
            )
        )

    def set_strategy_metadata(self, **kwargs) -> None:
        """Set strategy-specific retrieval metadata (e.g., S2, S3)."""
        self.strategy_metadata.update(kwargs)

    def add_concept_nodes(self, concept: str, nodes: List[RetrievedNode]) -> None:  # type: ignore
        """Add nodes retrieved for a specific concept (S2 per-concept retrieval)."""
        self.nodes_by_concept[concept] = nodes
        # Also add to flat nodes_used list for backward compatibility
        self.nodes_used.extend(nodes)

    def to_component_context(self) -> ComponentContext:
        """Convert retrieval record to ComponentContext with full metadata."""
        from src.pipelines.d_hybrid_graph_rag.base_classes.query_result import (
            QueryMatch,
        )

        context = ComponentContext(component=self.component)
        context.retrieval_time_ms = self.retrieval_time_ms
        context.total_nodes_retrieved = len(self.nodes_used)

        # Convert RetrievedNodes to QueryMatch objects for code_snippets
        for node in self.nodes_used:
            # Extract actual source class from node name
            # For sibling nodes: action_type.class_name() is correct
            # For framework nodes (S2): use first part of node.name (e.g., "PickUpMotion.perform" -> "PickUpMotion")
            if node.source_type == RetrievalSourceType.FRAMEWORK:
                # Framework node: extract class from name
                source_class = (
                    node.name.split(".")[0] if "." in node.name else node.name
                )
            else:
                # Sibling node: use action_type
                source_class = (
                    node.action_type.class_name()
                )  # Build similarity breakdown with hybrid components
            similarity_breakdown = {}
            if node.source_type == RetrievalSourceType.SIBLING:
                similarity_breakdown["exemplar_score"] = node.score
            else:  # framework
                if (
                    node.semantic_score is None
                    and node.fulltext_score is None
                    and node.keyword_score is None
                ):
                    raise ValueError(
                        f" BREAKDOWN MISSING for framework node {node.name}! "
                        f"All component scores are None. "
                        f"Node: {node.node_id}, Score: {node.score}"
                    )

                # Include all component scores
                similarity_breakdown["semantic_score"] = node.semantic_score
                similarity_breakdown["fulltext_score"] = node.fulltext_score
                similarity_breakdown["keyword_score"] = node.keyword_score

            match = QueryMatch(
                node_id=node.node_id,
                score=node.score,
                node_type="CODE",
                modality="code",
                content=node.content,
                name=node.name,
                description=f"From {source_class}.{node.method_name}",
                similarity_breakdown=similarity_breakdown,  # Enhanced breakdown
                retrieval_metadata={
                    "action_type": node.action_type.value,
                    "method_name": node.method_name,
                    "source_class": source_class,
                    "source_type": node.source_type,  # NEW
                },
            )
            context.code_snippets.append(match)

        return context

    def to_dict(self) -> Dict:
        result = {
            "component": self.component.value,
            "nodes_count": len(self.nodes_used),
            "retrieval_time_ms": self.retrieval_time_ms,
            "avg_score": (
                sum(n.score for n in self.nodes_used) / len(self.nodes_used)
                if self.nodes_used
                else 0.0
            ),
            "nodes": [
                {
                    "node_id": n.node_id,
                    "name": n.name,
                    "score": n.score,
                    "action_type": n.action_type.value,
                    "method_name": n.method_name,
                    "source_type": n.source_type,
                    # Include hybrid score breakdown if available
                    # (Include if at least one component score is not None)
                    **(
                        {
                            "breakdown": {
                                "semantic_score": n.semantic_score,
                                "fulltext_score": n.fulltext_score,
                                "keyword_score": n.keyword_score,
                            }
                        }
                        if (
                            n.source_type == RetrievalSourceType.FRAMEWORK
                            and any(
                                [
                                    n.semantic_score is not None,
                                    n.fulltext_score is not None,
                                    n.keyword_score is not None,
                                ]
                            )
                        )
                        else {}
                    ),
                }
                for n in self.nodes_used
            ],
        }

        # Add strategy-specific metadata if present
        if self.strategy_metadata:
            result["strategy_metadata"] = self.strategy_metadata

        return result


# ==============================================================================
# Main Generator Class


class ActionDesignatorGenerator:
    """
    Simplified generator for ActionDesignators.

    S0: Uses 1 random exemplar for context
    S1: Uses ALL other ADs for context (leave-one-out)
    S2: Augments S1 with designator framework components (Motion/Object/Location)

    Uses structural blueprints from knowledge graph for correct nesting context.
    """

    def __init__(
        self,
        driver: Driver,
        database: str = "neo4j",
        llm_model: ADGenerationModel = DEFAULT_LLM_MODEL,
    ):
        # Client setup
        self.driver = driver
        self.database = database
        self.llm_model = llm_model  # Store for potential model switching
        self.llm = LLMService.from_model(llm_model)
        self.api_enumerator = PyCRMA_API_Provider(driver, database)

        # Use cached model to avoid reloading
        from src._global.embedding.service import get_cached_model

        self.sentence_model = get_cached_model(EmbeddingModel.SENTENCE_MPNET.value)

        self.code_validator = CodeValidator()

        # Retriever Classes
        self.sibling_retriever = SiblingRetriever(driver, database)
        self.blueprint_retriever = BlueprintRetriever(driver, database)
        self.designator_ctx_retriever = DesignatorContextRetriever(driver, database)

        # Step e's retriever for properly expanded blueprints
        self.ad_retriever = ActionDesigntorRetriever(
            driver=driver,
            run_id="generation",  # Placeholder run ID
            output_base_dir=Path("/tmp"),  # Won't be used for file output
            neo4j_database=database,
        )

        # S4 pipeline (DEPRECATED - not included in thesis)
        # self._s4_pipeline = None
        # self._s4_pipeline_model = None

        # Cached S3 pipeline (for consistency, though it has less memory impact)
        self._s3_pipeline: Optional[GraphReasoningPipeline] = None
        self._s3_pipeline_model: Optional[ADGenerationModel] = None

    def set_llm_model(self, model: ADGenerationModel) -> None:
        """Switch LLM model for multi-model experiments."""
        if model != self.llm_model:
            self.llm_model = model
            self.llm = LLMService.from_model(model)
            print(f"Switched to LLM model: {model.value}")

    def _get_expanded_blueprint(
        self, action_type: ActionDesignatorType
    ) -> Tuple[Optional[str], Optional[str]]:
        """
        Get properly expanded blueprint code using step e's retriever.

        Returns:
            Tuple of (expanded_code, raw_content_with_placeholders) or (None, None) if not found
        """
        import time

        blueprint = self.ad_retriever.retrieve_with_strategy(
            target_action=action_type,
            strategy=RetrievalExpType.STRUCTURE_INHERITANCE,
        )

        if not blueprint or not blueprint.root_class:
            return None, None

        # Get the expanded code (with placeholders resolved)
        t1 = time.time()
        expanded_code = blueprint.get_expanded_code()
        # print(f"  [TIMING] get_expanded_code took {(time.time()-t1)*1000:.1f}ms")

        # Get the raw content (with placeholders)
        raw_content = blueprint.root_class.content

        # print(
        #   f"  [TIMING] Total _get_expanded_blueprint in {(time.time()-t0)*1000:.1f}ms"
        # )
        return expanded_code, raw_content

    def generate(self, config: GenerationConfig) -> GenerationResult:
        """
        Run generation pipeline.

        For S0 and S1:
        1. Get exemplar(s) based on strategy
        2. Generate skeleton from exemplar structure
        3. For each method, use sibling method(s) as context
            a. If S0: single exemplar method
            b. If S1: all sibling methods
        4. Merge into final code
        5. Compute metrics

        ---

        If S2, _additionally_ ..
        1. add per-component retrieval of designator framework nodes
        2. rank retrieval by add hybrid-score (semantic + keyword)
        3. differentiate between exemplars and framework context in *prompts*

        ---

        If S3, _additionally_ ..
        1. use gradually increasing complexity with API verification
        2. escalate on failure, refine prompts and context
        3. select reference actions for guidance
        4. choose best output based on validation
        """

        start_time = time.time()

        target = config.target_action
        strategy = config.strategy

        if config.random_seed is not None:
            random.seed(config.random_seed)

        result = GenerationResult(
            target_action=target,
            exemplar_used=None,
            generated_code="",
            ground_truth_code=self._load_ground_truth(target),
            config=config,
        )

        banner(f"Generating: {target.class_name()}\nStrategy: {strategy.value}")

        # If S2: validate API enumerator correctness
        if strategy == GenerationExperiment.S2_DESIGNATOR_CONTEXT:
            print("\n[Validation] Checking API enumerator queries...")
            if not self.api_enumerator.ensure_non_empty_queries():
                raise RuntimeError(
                    "API enumerator validation failed! Check graph structure."
                )

        # Get exemplar(s) based on strategy
        available_ads = [ad for ad in ActionDesignatorType if ad != target]

        match strategy:
            case GenerationExperiment.S0_ONE_SHOT:
                exemplar = random.choice(available_ads)
                exemplars = [exemplar]
                result.exemplar_used = exemplar
                print(f"S0: Exemplar: {exemplar.class_name()}")
            case GenerationExperiment.S1_N_SHOT:
                exemplars = available_ads
                print(f"S1: Using {len(exemplars)} sibling ADs as context")
            case GenerationExperiment.S2_DESIGNATOR_CONTEXT:
                k = 5
                exemplars = self.select_diverse_siblings(
                    target_action=target, all_siblings=available_ads, k=k
                )
                print(
                    f"S2: Selected {len(exemplars)}/12 most similar siblings + framework context"
                )
            case GenerationExperiment.S3_GRAPH_REASONING:
                # S3: Use graph reasoning pipeline (implemented separately)
                return self._generate_s3(target, config)
            case _:
                raise ValueError(f"Unknown exemplar strategy: {strategy}")

        # Track all retrieval records
        all_records: List[GenerationRetrievalRecord] = []

        # Step 1: Generate skeleton
        print("\n[1/4] Generating skeleton...")
        skeleton_result, skeleton_record = self._generate_skeleton(
            target, exemplars, strategy
        )
        result.components.append(skeleton_result)
        all_records.append(skeleton_record)

        # Step 2: Generate inner Action class attributes (dataclass fields)
        print("\n[2/4] Generating inner Action class attributes...")
        attrs_result, attrs_record = self._generate_action_attributes(
            target, exemplars, strategy
        )
        result.components.append(attrs_result)
        all_records.append(attrs_record)

        # Step 3: Generate each method
        print("\n[3/4] Generating methods...")
        methods = [
            GenerationComponent.INIT,  # Outer class __init__
            GenerationComponent.GROUND,  # Outer class ground()
            GenerationComponent.PERFORM,  # Inner Action class perform()
            GenerationComponent.TO_SQL,  # Inner Action class to_sql()
            GenerationComponent.INSERT,  # Inner Action class insert()
        ]

        for component in methods:
            method_name = (
                "__init__" if component == GenerationComponent.INIT else component.value
            )
            print(f"  - {method_name}")

            method_result, method_record = self._generate_method(
                target, component, method_name, exemplars, strategy
            )
            result.components.append(method_result)
            all_records.append(method_record)

        # Step 4: Merge
        print("\n[4/4] Merging components...")
        # Pass first exemplar as structural reference (or None for S3)
        reference_exemplar = exemplars[0] if exemplars else None
        merged = self._merge_components(
            target.value, result.components, reference_exemplar
        )
        result.generated_code = merged

        # Compute metrics
        result.syntax_valid, syntax_errors = validate_py_syntax(merged)
        result.validation_errors = syntax_errors.copy()

        # Add structural validation
        structural_errors = validate_ad_structure(merged, target.value)
        if structural_errors:
            result.validation_errors.extend(
                [f"[Structural] {e}" for e in structural_errors]
            )

        # Add field consistency check
        field_warnings = check_field_consistency(merged, target.value)
        if field_warnings:
            result.validation_errors.extend([f"[Field] {w}" for w in field_warnings])

        result.framework_metrics = analyze_framework_utilization(
            merged, result.ground_truth_code
        )
        result.structural_metrics = analyze_structural_completeness(
            merged, target.value
        )

        if result.ground_truth_code:
            result.similarity_metrics = compute_code_similarity(
                result.ground_truth_code,
                merged,
                compute_codebert=True,
            )
            result.method_level_metrics = compute_method_level_metrics(
                merged, result.ground_truth_code
            )

        # Aggregate retrieval info
        total_nodes = sum(len(r.nodes_used) for r in all_records)
        all_scores = [n.score for r in all_records for n in r.nodes_used if n.score > 0]
        result.aggregate_retrieval_metrics = {
            "total_nodes_retrieved": total_nodes,
            "total_nodes_used": total_nodes,
            "avg_similarity_score": (
                sum(all_scores) / len(all_scores) if all_scores else 0.0
            ),
            "by_component": [r.to_dict() for r in all_records],
        }

        result.total_time_ms = (time.time() - start_time) * 1000
        self._print_summary(result)

        return result

    def _generate_skeleton(
        self,
        target: ActionDesignatorType,
        exemplars: List[ActionDesignatorType],
        strategy: GenerationExperiment,
    ) -> Tuple[ComponentGenerationResult, GenerationRetrievalRecord]:
        """Generate class skeleton from exemplar blueprint(s).

        Uses the blueprint's resolved structure directly as the skeleton,
        ensuring correct class hierarchy is preserved.
        """

        record = GenerationRetrievalRecord(component=GenerationComponent.SKELETON)
        start = time.time()

        match strategy:
            case GenerationExperiment.S0_ONE_SHOT:
                # Single exemplar - use properly expanded blueprint from step e's retriever
                # Falls back to other ADs if the exemplar's blueprint has syntax errors
                exemplar = exemplars[0]
                skeleton = None

                # Build candidate list: primary exemplar first, then all others
                available_ads = [ad for ad in ActionDesignatorType if ad != target]
                candidates = [exemplar] + [ad for ad in available_ads if ad != exemplar]

                for candidate in candidates:
                    expanded_code, raw_content = self._get_expanded_blueprint(candidate)

                    if not expanded_code:
                        continue

                    skeleton_structure = self._extract_structural_skeleton(
                        expanded_code
                    )

                    if skeleton_structure.startswith("# Could not parse"):
                        print(
                            f"  (!)  Blueprint for {candidate.class_name()} has "
                            f"syntax errors, trying next candidate"
                        )
                        continue

                    # Valid skeleton found
                    if candidate != exemplar:
                        print(
                            f"  (i)  Using fallback blueprint from "
                            f"{candidate.class_name()} (primary {exemplar.class_name()} "
                            f"had parse errors)"
                        )

                    template = expanded_code
                    node_id = f"{candidate.class_name()}_blueprint"

                    record.set_strategy_metadata(
                        blueprint_source="step_e_retriever",
                        exemplar_class_name=candidate.class_name(),
                        raw_content_with_placeholders=raw_content,
                        expanded_code=expanded_code,
                        fallback_used=candidate != exemplar,
                    )

                    record.add_node(
                        node_id=node_id,
                        name=candidate.class_name(),
                        score=1.0,
                        action_type=candidate,
                        method_name="class",
                        content=template,
                    )

                    skeleton = skeleton_structure.replace(
                        candidate.class_name(), target.class_name()
                    )
                    break

                if skeleton is None:
                    raise ValueError(
                        f"No parseable blueprint found for skeleton generation "
                        f"(tried {len(candidates)} candidates)"
                    )

            case (
                GenerationExperiment.S1_N_SHOT
                | GenerationExperiment.S2_DESIGNATOR_CONTEXT
            ):
                # Multiple exemplars - use first valid expanded blueprint
                # S2 adds framework context only in _generate_method(), not skeleton
                blueprint_found = False
                exemplar_used = None
                skeleton = None

                for exemplar in exemplars:
                    expanded_code, raw_content = self._get_expanded_blueprint(exemplar)

                    if not expanded_code:
                        print(f"  (!)  No blueprint found for {exemplar.class_name()}")
                        continue

                    # Extract STRUCTURE ONLY (strip method implementations)
                    skeleton_structure = self._extract_structural_skeleton(
                        expanded_code
                    )

                    if skeleton_structure.startswith("# Could not parse"):
                        print(
                            f"  (!)  Blueprint for {exemplar.class_name()} has "
                            f"syntax errors, trying next exemplar"
                        )
                        continue

                    # Use first valid blueprint
                    blueprint_found = True
                    exemplar_used = exemplar

                    skeleton = skeleton_structure.replace(
                        exemplar.class_name(), target.class_name()
                    )

                    node_id = f"{exemplar.class_name()}_blueprint"
                    record.add_node(
                        node_id=node_id,
                        name=exemplar.class_name(),
                        score=1.0,
                        action_type=exemplar,
                        method_name="class",
                        content=expanded_code,
                    )

                    # Break after finding first valid blueprint (we only need one for skeleton)
                    break

                if not blueprint_found:
                    raise ValueError(
                        f"No valid blueprints found for skeleton generation!"
                    )

            case _:
                raise ValueError(f"Unsupported strategy: {strategy}")

        # Validate the skeleton syntax
        valid, errors = validate_py_syntax(skeleton)

        # No LLM call - we use the blueprint directly
        record.retrieval_time_ms = (time.time() - start) * 1000

        # Create documentation of the blueprint-based generation
        retrieved_info_parts = []
        for node in record.nodes_used:
            has_placeholders = "{:" in node.content
            placeholder_info = (
                " [contains placeholders]" if has_placeholders else " [fully expanded]"
            )
            retrieved_info_parts.append(
                f"Node: {node.name} (ID: {node.node_id})\n"
                f"Score: {node.score}{placeholder_info}\n"
                f"Content Preview (first 500 chars):\n{node.content[:500]}"
            )

        retrieved_info = "\n\n".join(retrieved_info_parts)

        # Add blueprint metadata with expansion info
        metadata_info = ""
        if record.strategy_metadata:
            metadata_info = "\n=== Blueprint Expansion Details ===\n"
            for key, value in record.strategy_metadata.items():
                if key in ["raw_content_with_placeholders", "expanded_code"]:
                    # Don't include full code in prompt, just indicate presence
                    metadata_info += f"{key}: <see blueprints/ folder>\n"
                else:
                    metadata_info += f"{key}: {value}\n"

        prompt_doc = (
            f"=== BLUEPRINT-BASED SKELETON GENERATION ===\n"
            f"Target Action: {target.class_name()}\n"
            f"Strategy: {strategy.value}\n"
            f"Exemplar(s): {', '.join(e.class_name() for e in exemplars)}\n"
            f"{metadata_info}\n"
            f"=== Retrieved Blueprints ===\n{retrieved_info}\n\n"
            f"=== Process ===\n"
            f"1. Retrieved ActionDesignator blueprint from Neo4j graph\n"
            f"2. Expanded all nested placeholders ({{:METHOD:...}}, {{:CLASS:...}}, etc.)\n"
            f"3. Applied name substitution: '{exemplars[0].class_name()}' → '{target.class_name()}'\n"
            f"4. Validated Python syntax\n"
            f"5. No LLM call required - direct structural template reuse\n\n"
            f"Note: Full raw (with placeholders) and expanded blueprints saved in blueprints/ folder."
        )

        response_doc = skeleton

        comp_result = ComponentGenerationResult(
            component=GenerationComponent.SKELETON,
            generated_code=skeleton,
            retrieval_context=record.to_component_context(),
            llm_prompt=prompt_doc,
            llm_response=response_doc,
            generation_time_ms=(time.time() - start) * 1000,
            llm_time_ms=0,  # No LLM time
            syntax_valid=valid,
            validation_errors=errors,
        )

        return comp_result, record

    def _generate_action_attributes(
        self,
        target: ActionDesignatorType,
        exemplars: List[ActionDesignatorType],
        strategy: GenerationExperiment,
    ) -> Tuple[ComponentGenerationResult, GenerationRetrievalRecord]:
        """Generate inner Action class dataclass attributes from blueprints."""

        record = GenerationRetrievalRecord(
            component=GenerationComponent.ACTION_ATTRIBUTES
        )
        start = time.time()

        match strategy:

            case GenerationExperiment.S0_ONE_SHOT:
                # Single exemplar - use blueprint, with fallback to other ADs
                exemplar = exemplars[0]
                available_ads = [ad for ad in ActionDesignatorType if ad != target]
                candidates = [exemplar] + [ad for ad in available_ads if ad != exemplar]

                attrs = None
                node_id = None
                used_exemplar = None

                for candidate in candidates:
                    blueprint = self.blueprint_retriever.get_ad_structure(candidate)
                    if blueprint and blueprint.inner_class_content:
                        attrs = self.sibling_retriever._extract_dataclass_attributes(
                            blueprint.inner_class_content
                        )
                        if attrs and attrs != "# No reference available":
                            node_id = (
                                blueprint.inner_class_id
                                or f"{candidate.class_name()}.Action"
                            )
                            used_exemplar = candidate
                            if candidate != exemplar:
                                print(
                                    f"  (i)  Falling back to {candidate.class_name()} "
                                    f"for action attributes (primary had no inner class)"
                                )
                            break

                if attrs is None or attrs == "# No reference available":
                    raise RuntimeError(
                        "S0 Action attributes generation: no candidate has inner class content"
                    )

                record.add_node(
                    node_id=node_id,
                    name=f"{used_exemplar.class_name()}.Action",
                    score=1.0,
                    action_type=used_exemplar,
                    method_name="attributes",
                    content=attrs,
                )
                prompt = ACTION_ATTRIBUTES_PROMPT.format(
                    ACTION=target.value,
                    EXEMPLAR_ATTRIBUTES=attrs,
                )
            case (
                GenerationExperiment.S1_N_SHOT
                | GenerationExperiment.S2_DESIGNATOR_CONTEXT
            ):
                # All siblings (S1 and S2) - use blueprints
                # S2 adds framework context only in _generate_method(), not attributes
                sections = []
                for exemplar in exemplars:
                    blueprint = self.blueprint_retriever.get_ad_structure(exemplar)

                    if blueprint and blueprint.inner_class_content:
                        attrs = self.sibling_retriever._extract_dataclass_attributes(
                            blueprint.inner_class_content
                        )
                        node_id = (
                            blueprint.inner_class_id
                            or f"{exemplar.class_name()}.Action"
                        )
                    else:
                        raise RuntimeError(
                            f"{strategy.value} Action attributes generation requires blueprints with inner class content"
                        )

                    if attrs and attrs != "# No reference available":
                        sections.append(
                            f"### {exemplar.class_name()}.Action\n```python\n{attrs}\n```"
                        )
                        record.add_node(
                            node_id=node_id,
                            name=f"{exemplar.class_name()}.Action",
                            score=1.0,
                            action_type=exemplar,
                            method_name="attributes",
                            content=attrs,
                        )

                prompt = ACTION_ATTRIBUTES_MULTI_PROMPT.format(
                    ACTION=target.value,
                    ALL_ATTRIBUTES=(
                        "\n\n".join(sections)
                        if sections
                        else "# No references available"
                    ),
                )
            case _:
                raise ValueError(f"Unsupported strategy: {strategy}")

        # END: match statement - prompt construction ---------------------------

        response, llm_time = self.llm.generate(prompt, FRAMEWORK_NOTES)
        code = self.llm.extract_code(response)

        # Normalize indentation:
        # LLM may return docstrings with extra indentation relative to the attribute definition.
        # -> Strip all leading whitespace per line and re-align to no base indentation.
        code = self._normalize_attribute_indentation(code)

        # Validate by wrapping in a dataclass
        test_code = f"import dataclasses\nfrom typing import Optional\n@dataclasses.dataclass\nclass TestAction:\n"
        test_code += "\n".join("    " + line for line in code.splitlines())
        valid, errors = validate_py_syntax(test_code)

        # end: time tracking
        record.retrieval_time_ms = (time.time() - start) * 1000 - llm_time

        comp_result = ComponentGenerationResult(
            component=GenerationComponent.ACTION_ATTRIBUTES,
            generated_code=code,
            retrieval_context=record.to_component_context(),
            llm_prompt=prompt,
            llm_response=response,
            generation_time_ms=(time.time() - start) * 1000,
            llm_time_ms=llm_time,
            syntax_valid=valid,
            validation_errors=errors,
        )

        return comp_result, record

    def _generate_method(
        self,
        target: ActionDesignatorType,
        component: GenerationComponent,
        method_name: str,
        exemplars: List[ActionDesignatorType],
        strategy: GenerationExperiment,
    ) -> Tuple[ComponentGenerationResult, GenerationRetrievalRecord]:
        """Generate a single method using sibling method(s) from blueprints."""

        record = GenerationRetrievalRecord(component=component)
        start = time.time()

        match strategy:

            case GenerationExperiment.S0_ONE_SHOT:
                # Single exemplar - try blueprint first, then fall back
                exemplar = exemplars[0]
                blueprint = self.blueprint_retriever.get_ad_structure(exemplar)

                code = None
                node_id = None

                if blueprint:
                    # Get from blueprint using helper method
                    code = blueprint.get_method_content(method_name)
                    node_id = blueprint.get_method_id(method_name)

                if not code:
                    # Fallback to direct retrieval
                    sibling_methods = self.sibling_retriever.get_equiv_ad_methods(
                        exclude_action=target,
                        method_name=method_name,
                    )
                    filtered = [
                        (ad, nid, c, score)
                        for ad, nid, c, score in sibling_methods
                        if ad == exemplar
                    ]
                    if filtered:
                        _, node_id, code, _ = filtered[0]

                if code:
                    record.add_node(
                        node_id=node_id or f"{exemplar.class_name()}.{method_name}",
                        name=f"{exemplar.class_name()}.{method_name}",
                        score=1.0,
                        action_type=exemplar,
                        method_name=method_name,
                        content=code,
                    )
                    prompt = METHOD_PROMPT.format(
                        METHOD=method_name,
                        ACTION=target.value,
                        EXEMPLAR_METHOD=code,
                    )
                else:
                    # No method found
                    prompt = METHOD_PROMPT.format(
                        METHOD=method_name,
                        ACTION=target.value,
                        EXEMPLAR_METHOD="# No reference available",
                    )
            case GenerationExperiment.S1_N_SHOT:
                sections = []

                for exemplar in exemplars:
                    blueprint = self.blueprint_retriever.get_ad_structure(exemplar)

                    code = None
                    node_id = None

                    if blueprint:
                        code = blueprint.get_method_content(method_name)
                        node_id = blueprint.get_method_id(method_name)

                    if not code:
                        # Fallback to direct retrieval for this exemplar
                        sibling_methods = self.sibling_retriever.get_equiv_ad_methods(
                            exclude_action=target,
                            method_name=method_name,
                        )
                        filtered = [
                            (ad, nid, c, score)
                            for ad, nid, c, score in sibling_methods
                            if ad == exemplar
                        ]
                        if filtered:
                            _, node_id, code, _ = filtered[0]

                    if code:
                        sections.append(
                            f"### {exemplar.class_name()}.{method_name}\n```python\n{code}\n```"
                        )
                        record.add_node(
                            node_id=node_id or f"{exemplar.class_name()}.{method_name}",
                            name=f"{exemplar.class_name()}.{method_name}",
                            score=1.0,
                            action_type=exemplar,
                            method_name=method_name,
                            content=code,
                        )

                prompt = METHOD_MULTI_PROMPT.format(
                    METHOD=method_name,
                    ACTION=target.value,
                    ALL_METHODS=(
                        "\n\n".join(sections)
                        if sections
                        else "# No references available"
                    ),
                )

            case GenerationExperiment.S2_DESIGNATOR_CONTEXT:
                # S2: Select 4 similar siblings + framework context,
                # BUT extract keywords from ALL 12 siblings for comprehensive retrieval

                sections = []
                sibling_node_ids = []
                all_sibling_node_ids = []

                # First, collect node IDs from ALL siblings (for keyword extraction)
                all_available_ads = [ad for ad in ActionDesignatorType if ad != target]
                for other_ad in all_available_ads:
                    blueprint = self.blueprint_retriever.get_ad_structure(other_ad)
                    if blueprint:
                        node_id = blueprint.get_method_id(method_name)
                        if node_id:
                            all_sibling_node_ids.append(node_id)

                # k most similar exemplars:
                for exemplar in exemplars:
                    blueprint = self.blueprint_retriever.get_ad_structure(exemplar)

                    code = None
                    node_id = None

                    if blueprint:
                        code = blueprint.get_method_content(method_name)
                        node_id = blueprint.get_method_id(method_name)

                    if not code:
                        # Fallback to direct retrieval for this exemplar
                        sibling_methods = self.sibling_retriever.get_equiv_ad_methods(
                            exclude_action=target,
                            method_name=method_name,
                        )
                        filtered = [
                            (ad, nid, c, score)
                            for ad, nid, c, score in sibling_methods
                            if ad == exemplar
                        ]
                        if filtered:
                            _, node_id, code, _ = filtered[0]

                    if code:
                        sections.append(
                            f"### {exemplar.class_name()}.{method_name}\n```python\n{code}\n```"
                        )
                        record.add_node(
                            node_id=node_id or f"{exemplar.class_name()}.{method_name}",
                            name=f"{exemplar.class_name()}.{method_name}",
                            score=1.0,
                            action_type=exemplar,
                            method_name=method_name,
                            content=code,
                        )
                        if node_id:
                            sibling_node_ids.append(node_id)

                # Extract keywords from ALL siblings (not just selected 4)
                sibling_keywords = (
                    self.designator_ctx_retriever.extract_keywords_from_sibling_nodes(
                        all_sibling_node_ids
                        if all_sibling_node_ids
                        else sibling_node_ids
                    )
                )

                if not sibling_keywords:
                    print(
                        f"  (!)  WARNING: No keywords extracted from siblings for {component.value}!"
                    )

                # Build query for designator context retrieval
                # Use simple description without LLM hallucination
                query_text = f"Implement {component.value} for {target.value} action using PyCRAM framework"

                # Track sibling count before adding framework nodes
                sibling_count = len(record.nodes_used)

                # LIMIT: Maximum 20 framework nodes (balanced between context & bloat)
                MAX_FRAMEWORK_NODES = 20

                if sibling_keywords:
                    nodes_by_concept, aggregated_nodes = (
                        self.designator_ctx_retriever.retrieve_for_concepts(
                            target_action=target,
                            component=component,
                            sibling_keywords=sibling_keywords,  # Use existing keywords
                            query_text=query_text,
                            top_k_per_concept=3,  # 3 nodes per concept for diversity
                            final_top_k=MAX_FRAMEWORK_NODES,  # 20 total after deduplication
                        )
                    )
                else:
                    print(f"  (!)  Skipping per-concept retrieval (no keywords)")
                    nodes_by_concept = {}
                    aggregated_nodes = []

                # Track in record (concept-aware)
                for concept, nodes in nodes_by_concept.items():
                    record.add_concept_nodes(concept, nodes)

                # Set S2-specific metadata
                record.set_strategy_metadata(
                    query_text=query_text,
                    extracted_keywords=sibling_keywords,
                    sibling_count=sibling_count,
                    framework_count=len(aggregated_nodes),
                    total_keywords=len(sibling_keywords),
                )

                # Format prompt using ONLY aggregated_nodes (top-k after deduplication)
                # Group aggregated nodes by their original concept for organization
                grouped_aggregated = {}
                for node in aggregated_nodes:
                    concept = node.concept or "Other"
                    if concept not in grouped_aggregated:
                        grouped_aggregated[concept] = []
                    grouped_aggregated[concept].append(node)

                concept_sections = []
                for concept, nodes in grouped_aggregated.items():
                    concept_sections.append(f"## {concept} ({len(nodes)} nodes)")
                    for node in nodes:
                        concept_sections.append(
                            f"### {node.name} (score: {node.score:.3f})\n"
                            f"```python\n{node.content}\n```"
                        )

                # Use categorized prompt
                prompt = S2_CATEGORIZED_METHOD_PROMPT.format(
                    METHOD=method_name,
                    ACTION=target.value,
                    SIBLING_METHODS=(
                        "\n\n".join(sections)
                        if sections
                        else "# No sibling methods available"
                    ),
                    CONCEPT_SECTIONS=(
                        "\n\n".join(concept_sections)
                        if concept_sections
                        else "# No framework context found"
                    ),
                )
            case _:
                raise ValueError(f"Unsupported strategy: {strategy}")

        # END: matched prompt construction -------------------------------------

        response, llm_time = self.llm.generate(prompt, FRAMEWORK_NOTES)
        code = self.llm.extract_code(response)

        # If S2: check for hallucinations wrt. framework context ---------------

        validation_errors_list = []
        if strategy == GenerationExperiment.S2_DESIGNATOR_CONTEXT:
            validation_issues = self.code_validator.validate_against_context(
                generated_code=code,
                retrieved_nodes=record.nodes_used,
                allowed_motion_classes=self.api_enumerator.list_motion_classes(),
                allowed_orm_classes=self.api_enumerator.list_orm_classes(),
            )

            # Filter to errors only
            validation_errors = [
                issue for issue in validation_issues if issue.severity == "error"
            ]

            if validation_errors:
                print(f"  (!)  Validation issues detected:")
                for err in validation_errors:
                    print(f"    - {err.message}")
                validation_errors_list = [err.message for err in validation_errors]
                print(f"     {self.code_validator.format_issues(validation_errors)}")

                for error in validation_errors:
                    validation_errors_list.append(f"[Hallucination] {error.message}")

        # END S2 hallucination check -------------------------------------------

        # Validate method syntax by wrapping in a class with proper indentation
        indented_code = "\n".join("    " + line for line in code.splitlines())
        valid, syntax_errors = validate_py_syntax(f"class Temp:\n{indented_code}")

        # Combine syntax and validation errors
        all_errors = syntax_errors + validation_errors_list

        # Record retrieval timing
        record.retrieval_time_ms = (time.time() - start) * 1000 - llm_time

        comp_result = ComponentGenerationResult(
            component=component,
            generated_code=code,
            retrieval_context=record.to_component_context(),
            llm_prompt=prompt,
            llm_response=response,
            generation_time_ms=(time.time() - start) * 1000,
            llm_time_ms=llm_time,
            syntax_valid=valid,
            validation_errors=all_errors,
        )

        return comp_result, record

    def _merge_components(
        self,
        action_name: str,
        components: List[ComponentGenerationResult],
        exemplar: Optional[ActionDesignatorType] = None,
    ) -> str:
        """Merge all components into final code with structural validation."""
        # Filter out empty/failed components for the merge
        valid_components = [c for c in components if c.generated_code.strip()]

        if not valid_components:
            return f"# Failed to generate any valid components for {action_name}"

        # REORDER: Inner Action class comes BEFORE outer methods
        # Correct order: SKELETON -> ACTION_ATTRIBUTES -> PERFORM -> TO_SQL -> INSERT -> INIT -> GROUND
        component_order = {
            GenerationComponent.SKELETON: 0,
            GenerationComponent.ACTION_ATTRIBUTES: 1,
            GenerationComponent.PERFORM: 2,
            GenerationComponent.TO_SQL: 3,
            GenerationComponent.INSERT: 4,
            GenerationComponent.INIT: 5,
            GenerationComponent.GROUND: 6,
        }

        valid_components.sort(key=lambda c: component_order.get(c.component, 999))

        sections = [
            f"### {c.component.value}\n```python\n{c.generated_code}\n```"
            for c in valid_components
        ]

        # Get structural reference from blueprint (use any sibling as reference)
        structural_reference = self._get_structural_reference(exemplar, components)

        prompt = MERGE_PROMPT.format(
            ACTION=action_name,
            COMPONENTS="\n\n".join(sections),
            STRUCTURAL_REFERENCE=structural_reference,
        )
        response, _ = self.llm.generate(prompt, FRAMEWORK_NOTES)
        merged_code = self.llm.extract_code(response)

        # Run structural validation
        structural_errors = validate_ad_structure(merged_code, action_name)
        if structural_errors:
            print(f"  Structural warnings: {structural_errors}")

        # Run field consistency check
        field_warnings = check_field_consistency(merged_code, action_name)
        if field_warnings:
            print(f"  Field consistency warnings: {field_warnings}")

        return merged_code

    def _get_structural_reference(
        self,
        exemplar: Optional[ActionDesignatorType],
        components: List[ComponentGenerationResult],
    ) -> str:
        """
        Get structural reference from blueprint to guide merging by example.

        Uses actual sibling structure as template rather than hardcoded rules.
        Falls back to other available ADs if the primary exemplar's blueprint
        has syntax errors (e.g., from placeholder expansion issues).
        """
        # Build ordered list of candidate reference ADs to try
        candidates: List[ActionDesignatorType] = []

        if exemplar:
            candidates.append(exemplar)

        # Extract additional candidates from component retrieval context
        for comp in components:
            if comp.retrieval_context.code_snippets:
                for snippet in comp.retrieval_context.code_snippets:
                    if "action_type" in snippet.retrieval_metadata:
                        try:
                            action_value = snippet.retrieval_metadata["action_type"]
                            ad = ActionDesignatorType(action_value)
                            if ad not in candidates:
                                candidates.append(ad)
                        except (KeyError, ValueError):
                            pass

        if not candidates:
            # Last resort: try all ADs except the target being generated
            candidates = list(ActionDesignatorType)

        # Try each candidate until one produces a valid skeleton
        last_error = None
        for reference_ad in candidates:
            blueprint = self.blueprint_retriever.get_ad_structure(reference_ad)

            if not blueprint:
                last_error = f"No blueprint for {reference_ad.class_name()}"
                continue

            if not blueprint._resolved_content:
                last_error = f"No resolved content for {reference_ad.class_name()}"
                continue

            structure_template = self._extract_structural_skeleton(
                blueprint._resolved_content
            )

            if not structure_template or structure_template.startswith(
                "# Could not parse"
            ):
                last_error = (
                    f"Blueprint for {reference_ad.class_name()} has syntax errors, "
                    f"skipping"
                )
                print(f"  (!)  {last_error}")
                continue

            # Found a valid structural reference
            if reference_ad != exemplar:
                print(
                    f"  (i)  Using fallback structural reference: "
                    f"{reference_ad.class_name()} (primary had issues)"
                )

            reference = [
                "=== EXPECTED RESULT PATTERN ===",
                f"Your output MUST match this exact layout (derived from {reference_ad.class_name()}).",
                "Reproduce the same member ordering, nesting depth, and indentation — only adapt names and logic.",
                "",
                "```python",
                structure_template,
                "```",
            ]

            return "\n".join(reference)

        raise RuntimeError(
            f"No valid structural reference found after trying {len(candidates)} "
            f"candidates. Last error: {last_error}"
        )

    def _extract_structural_skeleton(self, code: str) -> str:
        """
        Extract structural skeleton from code (remove implementation details).

        Keeps class/method definitions WITH PROPER NESTING, removes bodies.

        CRITICAL: Preserves class hierarchy (outer class containing inner class).
        """
        try:
            tree = ast.parse(code)
        except SyntaxError as e:
            print(f"  [ERROR] Failed to parse code for skeleton extraction:")
            print(f"    {e}")
            print(f"    Line {e.lineno}: {e.text}")
            # Try to show context
            if code:
                lines = code.split("\n")
                start = max(0, (e.lineno or 1) - 3)
                end = min(len(lines), (e.lineno or 1) + 2)
                print(f"    Context (lines {start+1}-{end+1}):")
                for i in range(start, end):
                    marker = ">>> " if i == (e.lineno or 1) - 1 else "    "
                    print(f"    {marker}{i+1}: {lines[i]}")
            return "# Could not parse structural reference"

        # Build skeleton maintaining hierarchy
        skeleton_lines = []

        # Walk top-level nodes only (preserves nesting)
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                skeleton_lines.extend(self._extract_class_skeleton(node, indent=0))

        return "\n".join(skeleton_lines)

    def _extract_class_skeleton(self, node: ast.ClassDef, indent: int = 0) -> list:
        """
        Recursively extract class skeleton with proper nesting.

        Returns list of lines with correct indentation.
        Preserves: decorators, class def, dataclass fields WITH docstrings,
        method signatures, nested classes.

        CRITICAL: Iterates node.body in SOURCE ORDER (single pass) to preserve
        the original layout (e.g., inner Action class before outer __init__).
        """
        lines = []
        prefix = "    " * indent

        # Decorators
        for decorator in node.decorator_list:
            lines.append(f"{prefix}@{ast.unparse(decorator)}")

        # Class definition
        bases = [ast.unparse(b) for b in node.bases]
        bases_str = f"({', '.join(bases)})" if bases else ""
        lines.append(f"{prefix}class {node.name}{bases_str}:")

        # Class docstring (first string after class def)
        if node.body and isinstance(node.body[0], ast.Expr):
            if isinstance(node.body[0].value, ast.Constant) and isinstance(
                node.body[0].value.value, str
            ):
                docstring = node.body[0].value.value
                lines.append(f'{prefix}    """')
                lines.append(f"{prefix}    {docstring}")
                lines.append(f'{prefix}    """')

        is_dataclass = any(
            "dataclass" in ast.unparse(d).lower() for d in node.decorator_list
        )

        # Single pass over body items in SOURCE ORDER to preserve layout
        i = 0
        while i < len(node.body):
            item = node.body[i]

            # Skip docstrings (already handled above)
            if i == 0 and isinstance(item, ast.Expr):
                if isinstance(item.value, ast.Constant) and isinstance(
                    item.value.value, str
                ):
                    i += 1
                    continue

            # Dataclass field annotations
            if isinstance(item, ast.AnnAssign) and is_dataclass:
                field_line = f"{prefix}    {ast.unparse(item)}"
                lines.append(field_line)

                # Check if next item is a docstring for this field
                if i + 1 < len(node.body):
                    next_item = node.body[i + 1]
                    if isinstance(next_item, ast.Expr) and isinstance(
                        next_item.value, ast.Constant
                    ):
                        if isinstance(next_item.value.value, str):
                            docstring = next_item.value.value
                            lines.append(f'{prefix}    """')
                            lines.append(f"{prefix}    {docstring}")
                            lines.append(f'{prefix}    """')
                            i += 1  # Skip the docstring in next iteration

            # Method definitions
            elif isinstance(item, ast.FunctionDef):
                for decorator in item.decorator_list:
                    lines.append(f"{prefix}    @{ast.unparse(decorator)}")

                args = ast.unparse(item.args)
                returns = f" -> {ast.unparse(item.returns)}" if item.returns else ""
                lines.append(f"{prefix}    def {item.name}({args}){returns}:")

                # Method docstring (if exists)
                if item.body and isinstance(item.body[0], ast.Expr):
                    if isinstance(item.body[0].value, ast.Constant) and isinstance(
                        item.body[0].value.value, str
                    ):
                        docstring = item.body[0].value.value
                        lines.append(f'{prefix}        """')
                        for line in docstring.split("\n"):
                            lines.append(f"{prefix}        {line}")
                        lines.append(f'{prefix}        """')

                lines.append(f"{prefix}        ...")

            # Nested classes (e.g., inner Action class) — recurse
            elif isinstance(item, ast.ClassDef):
                lines.extend(self._extract_class_skeleton(item, indent=indent + 1))

            i += 1

        lines.append("")  # Blank line after class
        return lines

    def _load_ground_truth(self, ad_type: ActionDesignatorType) -> Optional[str]:
        """Load ground truth source code."""
        for pattern in [f"{ad_type.value.lower()}.py", f"{ad_type.value}.py"]:
            filepath = AD_INPUT_DIR / pattern
            if filepath.exists():
                return filepath.read_text(encoding="utf-8")
        return None

    def _normalize_attribute_indentation(self, code: str) -> str:
        """
        Normalize indentation for dataclass attribute definitions.

        LLM sometimes returns docstrings with extra indentation relative to
        the attribute definition. This strips all common leading whitespace
        and ensures attributes and their docstrings are at the same level.
        """
        # First, try textwrap.dedent
        code = textwrap.dedent(code).strip()

        # If still has inconsistent indentation (docstrings indented more than attrs),
        # normalize by stripping leading whitespace from each line
        lines = code.splitlines()
        if not lines:
            return code

        # Check for the specific pattern: attr line with no indent, docstring with indent
        normalized = []
        for line in lines:
            stripped = line.lstrip()
            # Preserve empty lines
            if not stripped:
                normalized.append("")
            else:
                normalized.append(stripped)

        return "\n".join(normalized)

    def _print_summary(self, result: GenerationResult, state=None) -> None:
        """Print generation summary with optional S3-specific details."""
        print(f"\n{'='*60}")
        print(f"Generation Complete: {result.target_action.class_name()}")
        print(f"{'='*60}")

        # S3-specific metrics (if state provided)
        if state is not None:
            print(f"Escalations: {state.escalation_count}")
            print(f"Total iterations: {len(state.iteration_history)}")
            print(f"Best iteration: #{state.best_iteration}")
            print(
                f"Final reference: {state.current_reference.class_name if state.current_reference else 'None'}"
            )
            print(f"Reference candidates: {len(state.reference_candidates)}")
            print()

        # Standard metrics
        print(f"Metrics{' (BEST iteration)' if state else ''}:")
        print(f"  Syntax valid: {result.syntax_valid}")
        if result.similarity_metrics:
            print(f"  Char similarity: {result.similarity_metrics.char_similarity:.3f}")
            print(f"  AST similarity: {result.similarity_metrics.ast_similarity:.3f}")
            if result.similarity_metrics.embedding_similarity is not None:
                print(
                    f"  CodeBERT similarity: {result.similarity_metrics.embedding_similarity:.3f}"
                )
        if result.framework_metrics:
            # Handle both object and dict representations
            if isinstance(result.framework_metrics, dict):
                fw_score = result.framework_metrics.get("framework_score", 0.0)
            else:
                fw_score = result.framework_metrics.framework_score
            print(f"  Framework score: {fw_score:.3f}")
        if result.aggregate_retrieval_metrics:
            print(
                f"  Nodes used: {result.aggregate_retrieval_metrics['total_nodes_used']}"
            )
        print(f"  Generation time: {result.total_time_ms:.2f}ms")
        print(f"{'='*60}\n")

    def select_similar_siblings(
        self,
        target_action: ActionDesignatorType,
        all_siblings: List[ActionDesignatorType],
        k: int = 4,
    ) -> List[ActionDesignatorType]:
        """
        Select k most semantically similar siblings by description embedding.

        Uses description embeddings from knowledge graph to compute cosine similarity
        between target action and all other actions.

        Args:
            target_action: The action being generated
            all_siblings: All available sibling ActionDesignators
            k: Number of siblings to select (default 4)

        Returns: k siblings most similar to target_action by description
        """
        from sklearn.metrics.pairwise import cosine_similarity

        # Get target description and embed
        target_description = target_action.simple_user_prompt()
        target_embedding = self.sentence_model.encode(target_description)

        # Compute similarity to each sibling
        similarities = []
        for sibling in all_siblings:
            sibling_description = sibling.simple_user_prompt()
            sibling_embedding = self.sentence_model.encode(sibling_description)

            # Compute cosine similarity
            similarity = cosine_similarity(
                target_embedding.reshape(1, -1), sibling_embedding.reshape(1, -1)
            )[0][0]

            similarities.append((sibling, similarity))

        # Sort by similarity descending, take top-k
        similarities.sort(key=lambda x: x[1], reverse=True)
        selected = [sibling for sibling, _ in similarities[:k]]

        print(f"  -> Selected {len(selected)} most similar siblings by description")
        for sibling, sim in similarities[:k]:
            print(f"    - {sibling.class_name()}: {sim:.3f}")

        return selected

    def select_diverse_siblings(
        self,
        target_action: ActionDesignatorType,
        all_siblings: List[ActionDesignatorType],
        k: int = 4,
        diversity_weight: float = 0.3,
    ) -> List[ActionDesignatorType]:
        """
        Select k siblings balancing semantic similarity AND code diversity.

        Uses pairwise code similarity to ensure diverse structural patterns.
        This prevents selecting only simple or only complex implementations.

        Strategy:
        1. Rank siblings by semantic similarity to target
        2. Greedily select k siblings maximizing diversity (min pairwise similarity)
        3. Balance semantic relevance (70%) and diversity (30%)

        Args:
            target_action: The action being generated
            all_siblings: All available sibling ActionDesignators
            k: Number of siblings to select
            diversity_weight: Weight for diversity vs. similarity (default: 0.3)

        Returns: k diverse siblings
        """
        from sklearn.metrics.pairwise import cosine_similarity
        import numpy as np

        # Step 1: Get all code samples for pairwise comparison
        sibling_codes = {}
        for sibling in all_siblings:
            blueprint = self.blueprint_retriever.get_ad_structure(sibling)
            if blueprint:
                # Use perform method as representative code
                code = blueprint.get_method_content("perform")
                if code:
                    sibling_codes[sibling] = code

        # FALLBACK: If not enough code samples, use semantic similarity only
        if len(sibling_codes) < k:
            print(
                f"  (!)  Only {len(sibling_codes)} siblings have code, falling back to semantic selection"
            )
            return self.select_similar_siblings(target_action, all_siblings, k)

        # Step 2: Compute semantic similarity to target
        target_description = target_action.simple_user_prompt()
        target_embedding = self.sentence_model.encode(target_description)

        semantic_scores = {}
        for sibling in sibling_codes.keys():
            sibling_description = sibling.simple_user_prompt()
            sibling_embedding = self.sentence_model.encode(sibling_description)

            similarity = cosine_similarity(
                target_embedding.reshape(1, -1), sibling_embedding.reshape(1, -1)
            )[0][0]

            semantic_scores[sibling] = similarity

        # Step 3: Compute pairwise code similarity matrix
        siblings_list = list(sibling_codes.keys())
        n = len(siblings_list)

        # Embed code samples
        code_embeddings = []
        for sibling in siblings_list:
            code = sibling_codes[sibling]
            embedding = self.sentence_model.encode(code)
            code_embeddings.append(embedding)

        code_embeddings = np.array(code_embeddings)

        # OneShot similarity matrix
        code_similarity_matrix = cosine_similarity(code_embeddings)

        # Step 4: Greedy selection maximizing diversity
        selected = []
        remaining = list(range(n))

        # Start with most semantically similar
        first_idx = max(remaining, key=lambda i: semantic_scores[siblings_list[i]])
        selected.append(first_idx)
        remaining.remove(first_idx)

        # Greedily add k-1 more
        while len(selected) < k and remaining:
            best_idx = None
            best_score = -float("inf")

            for idx in remaining:
                # Semantic score (normalized 0-1)
                sem_score = semantic_scores[siblings_list[idx]]

                # Diversity score: average dissimilarity to already-selected
                diversity_score = 0.0
                for sel_idx in selected:
                    # Dissimilarity = 1 - similarity
                    diversity_score += 1.0 - code_similarity_matrix[idx, sel_idx]
                diversity_score /= len(selected)

                # Combined score
                combined = (
                    1 - diversity_weight
                ) * sem_score + diversity_weight * diversity_score

                if combined > best_score:
                    best_score = combined
                    best_idx = idx

            if best_idx is not None:
                selected.append(best_idx)
                remaining.remove(best_idx)

        selected_siblings = [siblings_list[i] for i in selected]

        # Print selection
        print(f"  -> Selected {len(selected_siblings)} diverse siblings:")
        for idx in selected:
            sibling = siblings_list[idx]
            sem_sim = semantic_scores[sibling]

            # Compute avg diversity to selected
            avg_diversity = sum(
                1.0 - code_similarity_matrix[idx, sel_idx]
                for sel_idx in selected
                if sel_idx != idx
            ) / max(len(selected) - 1, 1)

            print(
                f"    - {sibling.class_name()}: "
                f"semantic_sim={sem_sim:.3f}, "
                f"avg_diversity={avg_diversity:.3f}"
            )

        return selected_siblings

    def _generate_s3(
        self,
        target: ActionDesignatorType,
        config: GenerationConfig,
    ) -> GenerationResult:
        """
        S3: Graph Reasoning escalation with API verification.

        Uses GradualComplexityPipeline with:
        - Iterative refinement with reflection
        - API verification at each step
        - Reference ActionDesignator selection
        - Escalation on failure
        """

        start_time = time.time()

        # S3 configuration
        llm_model = config.llm_model

        print(f"\nS3: Graph Reasoning escalation")
        print(f"  Model: {llm_model.value}")

        # Reuse cached S3 pipeline if model matches, else create new one
        if self._s3_pipeline is None or self._s3_pipeline_model != llm_model:
            print("  Initializing S3 pipeline (first time or model changed)...")
            self._s3_pipeline = GraphReasoningPipeline(
                driver=self.driver,
                llm_model=llm_model,
                config=S3Config(),
                run_id=config.run_id,
                output_base_dir=config.output_base_dir,
                ad_limit=config.ad_limit if hasattr(config, "ad_limit") else None,
            )
            self._s3_pipeline_model = llm_model
        else:
            print("  Reusing cached S3 pipeline")

        # Generate full class structure
        component_result, state = self._s3_pipeline.generate_component(
            target=target,
            component=GenerationComponent.FULL_CLASS,
        )

        # Convert ComponentGenerationResult to GenerationResult
        result = GenerationResult(
            target_action=target,
            exemplar_used=None,  # S3 doesn't use fixed exemplars
            generated_code=component_result.generated_code,
            ground_truth_code=self._load_ground_truth(target),
            config=config,
            components=[component_result],
            syntax_valid=component_result.syntax_valid,
            validation_errors=component_result.validation_errors,
        )

        # Extract metrics from S3 result (MetricsResult has flat structure)
        if component_result.metrics:

            s3_metrics = component_result.metrics

            # Convert to standard similarity metrics (provide all required fields)
            result.similarity_metrics = CodeSimilarityMetrics(
                exact_match=False,  # S3 doesn't track exact matches
                char_similarity=s3_metrics.char_similarity,
                ast_similarity=s3_metrics.ast_similarity,
                ast_parseable_original=True,  # S3 assumes ground truth is valid
                ast_parseable_reconstructed=True,  # S3 AST analysis requires parseable code
                line_match_ratio=s3_metrics.line_match_ratio,
                added_lines=0,  # S3 doesn't track line-level diffs
                removed_lines=0,  # S3 doesn't track line-level diffs
                embedding_similarity=s3_metrics.codebert_similarity,
                codebert_similarity=s3_metrics.codebert_similarity,
            )

            # Convert to framework metrics
            result.framework_metrics = FrameworkUtilizationMetrics()
            result.framework_metrics.framework_score = s3_metrics.framework_score

            # Convert to structural metrics
            result.structural_metrics = StructuralCompletenessMetrics()
            result.structural_metrics.total_methods = s3_metrics.num_methods
            result.structural_metrics.has_outer_class = s3_metrics.num_classes >= 1
            result.structural_metrics.has_inner_action_class = (
                s3_metrics.num_classes >= 2
            )
            result.structural_metrics.required_completeness = (
                1.0 if result.syntax_valid else 0.0
            )
            result.structural_metrics.overall_completeness = (
                1.0 if result.syntax_valid else 0.0
            )

            # Extract method-level metrics from S3
            if s3_metrics.method_level_metrics:
                from src.metrics.code_similarity import (
                    MethodLevelMetrics,
                    MethodComparisonResult,
                )

                method_results = {}
                for method_name, method_data in s3_metrics.method_level_metrics.items():
                    print(
                        f"""-> Method '{method_name}': char={method_data.get('char_similarity', 0.0):.3f}
                        ast={method_data.get('ast_similarity', 0.0):.3f}
                        line={method_data.get('line_match_ratio', 0.0):.3f}
                        stub={method_data.get('is_stub', False)}"""
                    )
                    method_results[method_name] = MethodComparisonResult(
                        method_name=method_name,
                        char_similarity=method_data.get("char_similarity", 0.0),
                        ast_similarity=method_data.get("ast_similarity", 0.0),
                        line_match_ratio=method_data.get("line_match_ratio", 0.0),
                        included_in_evaluation=not method_data.get("is_stub", False),
                    )

                result.method_level_metrics = MethodLevelMetrics(
                    method_results=method_results
                )
                # Must call compute_aggregates() to populate avg_* fields
                result.method_level_metrics.compute_aggregates()

            # Extract retrieval metrics from S3
            if s3_metrics.retrieval_metrics:
                rm = s3_metrics.retrieval_metrics
                result.aggregate_retrieval_metrics = {
                    "total_nodes_retrieved": rm.get("total_nodes_retrieved", 0),
                    "total_nodes_used": rm.get(
                        "total_nodes_retrieved", 0
                    ),  # S3 uses all retrieved
                    "avg_similarity_score": rm.get(
                        "retrieval_precision", 0.0
                    ),  # Use precision as quality metric
                    "node_types_distribution": {},  # S3 doesn't track node types separately
                    "discovery_method_distribution": {},  # S3 uses reference-based approach
                }

        result.total_time_ms = (time.time() - start_time) * 1000

        self._print_summary(result, state)

        return result

    # _generate_s4 DEPRECATED - S4 Iterative Reasoning not included in thesis.
    # Module kept at: src/pipelines/d_hybrid_graph_rag/ad_generation/iterative_reasoning/
    # Removed from active experiment pipeline due to high token cost and
    # exclusion from thesis evaluation.


# ==============================================================================
# Experiment Runner


class GenerationExperimentRunner:
    """Runs generation experiments for all ADs."""

    def __init__(
        self,
        driver: Driver,
        run_id: str,
        output_base_dir: Path,
        database: str = "neo4j",
        output_dir: Optional[Path] = None,
    ):
        self.driver = driver
        self.run_id = run_id
        self.output_base_dir = output_base_dir
        self.database = database
        self.output_dir = output_dir
        self.generator = ActionDesignatorGenerator(driver, database)

    def run(
        self,
        actions: Optional[List[ActionDesignatorType]] = None,
        strategy: GenerationExperiment = GenerationExperiment.S0_ONE_SHOT,
        ad_limit: Optional[int] = None,
        llm_models: Optional[
            List[ADGenerationModel]
        ] = None,  # Multi-model ablation support
    ) -> Dict[str, GenerationExperimentResult]:
        """Run generation for all specified ActionDesignators.

        Args:
            actions: List of action designators to generate (default: all)
            strategy: Generation strategy to use
            ad_limit: Limit number of actions to process
            llm_models: List of models for ablation studies (default: single model)

        Returns:
            Dictionary mapping model names to GenerationExperimentResult.
            For single-model runs, returns {"model_name": result}.
        """

        if actions is None:
            actions = list(ActionDesignatorType)

        # Apply AD limit if provided (works for all strategies)
        if ad_limit:
            actions = actions[:ad_limit]
            print(
                f"\n[{strategy.value}] Limited to {len(actions)} ActionDesignators for testing"
            )

        # Multi-model ablation study
        models_to_test = llm_models if llm_models else [DEFAULT_LLM_MODEL]
        is_multi_model = len(models_to_test) > 1

        if is_multi_model:
            print(f"\nMulti-model ablation study: {[m.value for m in models_to_test]}")

        # Store results per model
        results_by_model: Dict[str, GenerationExperimentResult] = {}
        base_output_dir = self.output_dir

        for model_idx, model in enumerate(models_to_test, 1):
            if is_multi_model:
                print(f"\n{'='*80}")
                print(
                    f"MODEL ABLATION [{model_idx}/{len(models_to_test)}]: {model.value}"
                )
                print(f"{'='*80}")

                # Create model-specific output directory
                model_suffix = model.value.replace("-", "_").replace(".", "_")
                self.output_dir = base_output_dir / model_suffix
                self.output_dir.mkdir(parents=True, exist_ok=True)

            self.generator.set_llm_model(model)
            model_result = GenerationExperimentResult(exemplar_strategy=strategy)

            print(f"\nRunning experiments for {len(actions)} ActionDesignators")
            print(f"Strategy: {strategy.value}")
            print(f"Model: {model.value}")

            for i, action in enumerate(actions, 1):
                print(f"\n[{i}/{len(actions)}] {action.class_name()}")

                try:
                    config = GenerationConfig(
                        run_id=self.run_id,
                        output_base_dir=self.output_base_dir,
                        pipeline_type=PipelineType.HYBRID_GRAPH_RAG,
                        step_name="ad_generation",
                        target_action=action,
                        strategy=strategy,
                        llm_model=model,
                        llm_models=llm_models,
                    )
                    gen_result = self.generator.generate(config)
                    model_result.results.append(gen_result)
                    self._save_result(gen_result)

                except Exception as e:
                    import traceback

                    error_traceback = traceback.format_exc()
                    print(f"  Failed: {e}")
                    print(f"  Traceback:\n{error_traceback}")
                    failed = GenerationResult(
                        target_action=action,
                        exemplar_used=None,
                        generated_code="",
                        ground_truth_code=None,
                        validation_errors=[
                            f"{str(e)}\n\nTraceback:\n{error_traceback}"
                        ],
                        config=GenerationConfig(
                            run_id=self.run_id,
                            output_base_dir=self.output_base_dir,
                            pipeline_type=PipelineType.HYBRID_GRAPH_RAG,
                            step_name="ad_generation",
                            target_action=action,
                            strategy=strategy,
                            llm_model=model,
                            llm_models=llm_models,
                        ),
                    )
                    model_result.results.append(failed)

            model_result.compute_averages()
            self._save_summary(model_result, model_name=model.value)
            print("\n" + model_result.summary())

            results_by_model[model.value] = model_result

        # Restore base output directory
        self.output_dir = base_output_dir

        # Print comparison summary for multi-model runs
        if is_multi_model:
            self._print_model_comparison(results_by_model, strategy.value)

        return results_by_model

    def _save_result(self, result: GenerationResult) -> None:
        """Save individual result with blueprint artifacts."""
        action_dir = self.output_dir / result.target_action.value.lower()
        action_dir.mkdir(parents=True, exist_ok=True)

        header = "# pylint: skip-file\n# type: ignore\n\n"

        # Generated code
        (action_dir / "generated.py").write_text(
            f"{header}"
            f"# Generated: {result.target_action.class_name()}\n"
            f"# Exemplar: {result.exemplar_used.class_name() if result.exemplar_used else 'All'}\n"
            f"# Valid: {result.syntax_valid}\n\n"
            f"{result.generated_code}",
            encoding="utf-8",
        )

        # Ground truth for comparison
        if result.ground_truth_code:
            (action_dir / "ground_truth.py").write_text(
                result.ground_truth_code,
                encoding="utf-8",
            )

        # Metrics
        (action_dir / "metrics.json").write_text(
            json.dumps(result.to_dict(), indent=2, default=str),
            encoding="utf-8",
        )

        # Save prompts
        prompts_dir = action_dir / "prompts"
        prompts_dir.mkdir(exist_ok=True)

        for comp_result in result.components:
            component_name = comp_result.component.value

            # Save prompt
            prompt_file = prompts_dir / f"{component_name}_prompt.txt"
            prompt_file.write_text(comp_result.llm_prompt, encoding="utf-8")

            # Save response
            response_file = prompts_dir / f"{component_name}_response.txt"
            response_file.write_text(comp_result.llm_response, encoding="utf-8")

        # Save blueprint artifacts if available
        self._save_blueprint_artifacts(action_dir, result)

    def _save_blueprint_artifacts(
        self, action_dir: Path, result: GenerationResult
    ) -> None:
        """
        Save blueprint-related artifacts for each component.

        This includes:
        - Raw structural templates with placeholders
        - Resolved blueprints
        - Blueprint expansion metadata
        - Retrieved node information
        """
        blueprints_dir = action_dir / "blueprints"

        for comp_result in result.components:
            if not comp_result.retrieval_context:
                continue

            blueprints_dir.mkdir(exist_ok=True)
            component_name = comp_result.component.value
            comp_dir = blueprints_dir / component_name
            comp_dir.mkdir(exist_ok=True)

            # Save retrieved nodes information
            nodes_info = []
            for match in comp_result.retrieval_context.code_snippets:
                node_info = {
                    "node_id": match.node_id,
                    "name": match.name,
                    "score": match.score,
                    "source_type": match.retrieval_metadata.get(
                        "source_type", "unknown"
                    ),
                    "action_type": match.retrieval_metadata.get("action_type"),
                    "method_name": match.retrieval_metadata.get("method_name"),
                    "has_placeholders": "{:" in match.content,
                }
                nodes_info.append(node_info)

                # Save individual node content
                node_file = comp_dir / f"{match.node_id}.py"
                node_file.write_text(
                    f"# Node: {match.name}\n"
                    f"# ID: {match.node_id}\n"
                    f"# Score: {match.score}\n"
                    f"# Source: {match.retrieval_metadata.get('source_type')}\n\n"
                    f"{match.content}",
                    encoding="utf-8",
                )

            # Save nodes summary
            (comp_dir / "nodes_summary.json").write_text(
                json.dumps(nodes_info, indent=2), encoding="utf-8"
            )

            # For blueprint-based components, document the process
            if comp_result.llm_time_ms == 0:
                # This was blueprint-based generation
                blueprint_doc = (
                    f"=== BLUEPRINT-BASED GENERATION ===\n"
                    f"Component: {component_name}\n"
                    f"Target: {result.target_action.class_name()}\n"
                    f"Exemplar: {result.exemplar_used.class_name() if result.exemplar_used else 'Multiple'}\n"
                    f"Generation Time: {comp_result.generation_time_ms:.2f}ms\n"
                    f"Retrieval Time: {comp_result.retrieval_context.retrieval_time_ms:.2f}ms\n\n"
                    f"=== PROCESS ===\n"
                    f"1. Retrieved structural blueprint from graph\n"
                    f"2. Expanded placeholders recursively\n"
                    f"3. Applied name substitution\n"
                    f"4. No LLM call required\n\n"
                    f"=== RETRIEVED NODES ===\n"
                    f"Total nodes: {len(nodes_info)}\n"
                    f"Nodes with placeholders: {sum(1 for n in nodes_info if n['has_placeholders'])}\n"
                )

                (comp_dir / "blueprint_process.txt").write_text(
                    blueprint_doc, encoding="utf-8"
                )

                # Save the final generated code for this component
                (comp_dir / "generated_output.py").write_text(
                    f"# Generated {component_name} for {result.target_action.class_name()}\n"
                    f"# Method: Blueprint-based (no LLM)\n\n"
                    f"{comp_result.generated_code}",
                    encoding="utf-8",
                )

    def _save_summary(
        self, result: GenerationExperimentResult, model_name: Optional[str] = None
    ) -> None:
        """Save experiment summary."""
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Include model name in summary dict if provided
        summary_dict = result.to_dict()
        if model_name:
            summary_dict["model"] = model_name

        (self.output_dir / "summary.json").write_text(
            json.dumps(summary_dict, indent=2, default=str),
            encoding="utf-8",
        )
        (self.output_dir / "summary.txt").write_text(result.summary(), encoding="utf-8")
        print(f"\nSaved to: {self.output_dir}")

    def _print_model_comparison(
        self, results: Dict[str, GenerationExperimentResult], strategy_name: str
    ) -> None:
        """Print comparison summary across models for ablation study."""
        print(f"\n{'='*80}")
        print(f"MODEL ABLATION SUMMARY: Hybrid Graph RAG - {strategy_name}")
        print(f"{'='*80}")

        for model_name, result in results.items():
            print(f"\n{model_name}:")
            print(f"  Total actions: {result.total_actions}")
            print(f"  Successful: {result.successful_count}")
            print(f"  Syntax valid: {result.syntax_valid_count}")

            if result.avg_char_similarity:
                print(f"  Avg char similarity: {result.avg_char_similarity:.4f}")
            if result.avg_ast_similarity:
                print(f"  Avg AST similarity: {result.avg_ast_similarity:.4f}")
            if result.avg_framework_score:
                print(f"  Avg framework score: {result.avg_framework_score:.4f}")
            if result.avg_generation_time_ms:
                print(f"  Avg generation time: {result.avg_generation_time_ms:.2f}ms")

        # Save combined comparison
        comparison_file = self.output_dir / "model_comparison.json"
        comparison_data = {
            "strategy": strategy_name,
            "models": {
                name: {
                    "total_actions": r.total_actions,
                    "successful_count": r.successful_count,
                    "syntax_valid_count": r.syntax_valid_count,
                    "avg_char_similarity": r.avg_char_similarity,
                    "avg_ast_similarity": r.avg_ast_similarity,
                    "avg_framework_score": r.avg_framework_score,
                    "avg_generation_time_ms": r.avg_generation_time_ms,
                }
                for name, r in results.items()
            },
        }
        comparison_file.write_text(
            json.dumps(comparison_data, indent=2, default=str), encoding="utf-8"
        )
        print(f"\nModel comparison saved to: {comparison_file}")
