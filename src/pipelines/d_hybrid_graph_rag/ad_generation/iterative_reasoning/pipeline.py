"""
S4 Iterative Reasoning Pipeline

Main orchestration loop for the iterative reasoning approach.
Implements the Question → Plan → Cypher → Context pattern per component.

Pipeline Steps:
1. Retrieve reference sibling ActionDesignator
2. For each component:
   a. Collect impressions
   b. Formulate questions
   c. Create retrieval plans
   d. Generate Cypher queries
   e. Execute queries and gather context
   f. Generate component implementation
3. Merge all components
4. Perform grounding check against siblings
5. Apply corrections if needed
"""

__author__ = ["Janne Elias Gorsolke"]

import json
import logging
import re
import time
from typing import List, Optional, Tuple, Dict, Any

from neo4j import Driver

from src._global.llm.service import LLMService
from src._global.constants.models import ADGenerationModel
from src._global.constants.action_designators import ActionDesignatorType
from src._global.constants.paths import Paths

from src.pipelines.d_hybrid_graph_rag.ad_generation._constants import (
    GenerationComponent,
)
from src.pipelines.d_hybrid_graph_rag.ad_generation.generation_objects import (
    GenerationResult,
    ComponentGenerationResult,
)
from src.pipelines.d_hybrid_graph_rag.ad_generation.utils import (
    validate_py_syntax,
    analyze_framework_utilization,
    analyze_structural_completeness,
)
from src.metrics.code_similarity import (
    compute_code_similarity,
    compute_method_level_metrics,
)

# Import step e's retriever for consistent blueprint expansion (like S1/S2)
from src.pipelines.d_hybrid_graph_rag.ad_retrieval.retriever import (
    ActionDesigntorRetriever,
)
from src.pipelines.d_hybrid_graph_rag.ad_retrieval._constants import RetrievalExpType

from .data_structures import (
    S4Config,
    S4IterState,
    SkeletonWithThoughts,
    ComponentThoughts,
    Thought,
    ThoughtStatus,
    ComponentStatus,
    GroundingResult,
    # Dynamic Discovery structures
    DynamicDiscoveryResult,
    TargetDiscoveryResult,
    InheritanceContext,
    APIDiscoveryResult,
    APISignature,
)
from .prompts import (
    IMPRESSIONS_PROMPT,
    QUESTION_PROMPT,
    PLAN_PROMPT,
    CYPHER_PROMPT,
    CYPHER_RETRY_PROMPT,
    IMPLEMENTATION_PROMPT,
    MERGE_PROMPT,
    GROUNDING_PROMPT,
    FINAL_REVIEW_PROMPT,
    format_context_summary,
    format_thoughts_summary,
    format_components_summary,
    format_sibling_samples,
    format_discovery_context,
    format_dynamic_discovery,
    get_graph_knowledge,
)
from .persistence import S4DataPersistence

# Logger setup
logger = logging.getLogger("s4_pipeline")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    )
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


class IterativeReasoningPipeline:
    """
    S4 Pipeline: Iterative Reasoning with explicit thought tracking.

    Main Loop per Component:
    1. IMPRESSIONS: Analyze component from reference
    2. QUESTIONS: Formulate specific questions
    3. PLAN: Create retrieval plan per question
    4. CYPHER: Generate query per plan
    5. RETRIEVE: Execute queries, gather context
    6. IMPLEMENT: Generate component code
    7. (repeat for all components)

    Final Steps:
    8. MERGE: Combine all components
    9. GROUND: Verify against siblings
    10. FIX: Apply corrections if needed
    """

    def __init__(
        self,
        driver: Driver,
        llm_model: ADGenerationModel,
        database: str = "neo4j",
        config: Optional[S4Config] = None,
        run_id: Optional[str] = None,
        output_base_dir: Optional[str] = None,
    ):
        self.driver = driver
        self.database = database
        self.config = config or S4Config()
        self.llm = LLMService.from_model(llm_model, temperature=self.config.temperature)

        # Run ID for persistence (can be overridden per-generation)
        self.run_id = run_id or "default"

        # Persistence handler (initialized per-generation)
        self.persistence: Optional[S4DataPersistence] = None

        # Output base dir for retriever
        output_base = output_base_dir
        if not output_base:
            output_base = Paths.OUTPUT.into() / "hybrid_graph_rag" / self.run_id

        self._output_base_dir = output_base

        # Step e's retriever for consistent blueprint expansion (like S1/S2)
        self.ad_retriever = ActionDesigntorRetriever(
            driver=driver,
            run_id=self.run_id,
            output_base_dir=output_base,
            neo4j_database=database,
        )

    def _run_discovery_phase(
        self, target: ActionDesignatorType, state: S4IterState
    ) -> Dict[str, Any]:
        """
        Run discovery phase to gather general framework knowledge.

        This phase retrieves structural information about the framework
        that helps with:
        1. Module disambiguation (avoiding ORM vs ActionDesignator confusion)
        2. Understanding available classes/methods in the framework
        3. Providing grounding context for generation

        Returns:
            Dict with discovery results keyed by category
        """
        discovery_queries = [
            # All designator-related modules
            (
                "designator_modules",
                """
                MATCH (m:MODULE)
                WHERE m.name CONTAINS 'designator'
                RETURN m.name AS name, m.content AS module_path
                LIMIT 10
            """,
            ),
            # All ActionDesignator subclasses (only from designators module)
            (
                "action_designators",
                """
                MATCH (m:MODULE)-[:DEFINES]->(c:CLASS)
                WHERE m.content = "src.designators.action_designator"
                  AND NOT c.name CONTAINS '.'
                RETURN DISTINCT c.name AS name
                LIMIT 20
            """,
            ),
            # Key methods containing important patterns
            (
                "key_methods",
                """
                MATCH (m:METHOD)
                WHERE m.name CONTAINS 'ground'
                   OR m.name CONTAINS 'perform'
                   OR m.name CONTAINS 'Motion'
                   OR m.name CONTAINS 'resolve'
                RETURN DISTINCT m.name AS name
                LIMIT 30
            """,
            ),
            # ORM-related classes (to know what to avoid)
            (
                "orm_classes",
                """
                MATCH (c:CLASS)
                WHERE c.file_path CONTAINS '/orm/'
                RETURN DISTINCT c.name AS name
                LIMIT 20
            """,
            ),
            # Motion designator classes (often referenced)
            # Use explicit list to ensure important motion designators are included
            (
                "motion_designators",
                """
                MATCH (c:CLASS)
                WHERE c.file_path CONTAINS '/designators/'
                  AND c.name IN [
                    'ClosingMotion', 'OpeningMotion', 'MoveTCPMotion',
                    'PickUpMotion', 'PlaceMotion', 'LookingMotion',
                    'MovingMotion', 'DetectingMotion', 'WorldStateDetectingMotion',
                    'NavigatingMotion', 'MoveArmJointsMotion', 'MoveGripperMotion',
                    'TalkingMotion', 'MoveJointsMotion', 'MoveMotion',
                    'MovingAndOpeningMotion', 'MovingAndClosingMotion'
                  ]
                RETURN DISTINCT c.name AS name, c.description AS description
            """,
            ),
        ]

        discovery_results: Dict[str, Any] = {}

        for category, query in discovery_queries:
            try:
                results, error = self._execute_cypher(
                    query, exclude_target=target.class_name()
                )
                if error:
                    logger.warning(f"Discovery query '{category}' failed: {error}")
                    discovery_results[category] = []
                else:
                    # Extract simple content for discovery (no deduplication needed)
                    simple_results = []
                    for result in results:
                        if isinstance(result, dict):
                            # Use name or content for discovery context
                            name = result.get("name", "")
                            content = result.get("content", "")
                            if name:
                                simple_results.append(name)
                            elif content:
                                simple_results.append(
                                    content[:200]
                                )  # Truncate for discovery
                        else:
                            simple_results.append(str(result))
                    discovery_results[category] = simple_results
                    state.total_cypher_queries += 1
            except Exception as e:
                logger.warning(f"Discovery query '{category}' exception: {e}")
                discovery_results[category] = []

        # Save discovery results to persistence
        if self.persistence:
            self.persistence.save_discovery_results(discovery_results)

        return discovery_results

    # ==========================================================================
    # Dynamic Discovery Phase (Generalizable)
    # ==========================================================================

    def _extract_keywords_from_target(self, target_name: str) -> List[str]:
        """
        Extract semantic keywords from target action name.

        This is a generalizable approach that doesn't hardcode framework knowledge.

        Examples:
            MoveTorsoAction -> ["move", "torso"]
            SetGripperAction -> ["set", "gripper"]
            PickUpAction -> ["pick", "up", "pickup"]
        """
        # Remove 'Action' suffix if present
        name = target_name.replace("Action", "")

        # Split CamelCase into words
        words = re.findall(r"[A-Z][a-z]+|[a-z]+", name)

        # Filter common non-discriminative words
        stop_words = {"designator", "description"}
        keywords = [w.lower() for w in words if w.lower() not in stop_words]

        # Add compound forms for multi-word targets
        if len(keywords) >= 2:
            keywords.append("".join(keywords))  # e.g., "movetorso"

        return keywords

    def _run_dynamic_discovery_phase(
        self, target: ActionDesignatorType, state: S4IterState
    ) -> DynamicDiscoveryResult:
        """
        Run dynamic context discovery that doesn't hardcode framework knowledge.

        Flow:
        1. Extract keywords from target name
        2. Query for target-specific nodes (concepts, classes, methods)
        3. Query inheritance chain for base class understanding
        4. From discovered context, find related Motion/ORM classes
        5. Extract signatures from discovered classes

        This approach discovers framework APIs dynamically rather than
        assuming knowledge of specific classes like MoveJointsMotion.

        Args:
            target: The ActionDesignator type to generate
            state: Current pipeline state

        Returns:
            DynamicDiscoveryResult with all discovered context
        """
        start_time = time.time()
        result = DynamicDiscoveryResult(target_name=target.class_name())

        # Phase 1: Extract keywords from target name
        keywords = self._extract_keywords_from_target(target.class_name())
        result.search_keywords = keywords
        result.discovery_log.append(f"Extracted keywords: {keywords}")
        logger.info(f"  Dynamic discovery keywords: {keywords}")

        # Phase 1a: Target-specific discovery - find nodes mentioning target keywords
        result.target_discovery = self._discover_target_specific_nodes(
            keywords, target.class_name(), state, result
        )

        # Phase 2: Inheritance chain discovery
        result.inheritance_context = self._discover_inheritance_chain(state, result)

        # Phase 3 & 4: Discover related APIs (Motion, ORM) and their signatures
        # Use both original keywords AND newly discovered keywords
        all_keywords = list(set(keywords + result.target_discovery.extracted_keywords))
        result.discovery_log.append(
            f"Extended keywords for API discovery: {all_keywords}"
        )

        result.api_discovery = self._discover_related_apis(
            all_keywords, target.class_name(), state, result
        )

        # Finalize timing
        result.total_time_ms = (time.time() - start_time) * 1000
        result.discovery_log.append(
            f"Total discovery time: {result.total_time_ms:.2f}ms"
        )

        logger.info(
            f"  Discovery complete: {result.total_queries_executed} queries, {result.total_time_ms:.2f}ms"
        )

        # Save to persistence
        if self.persistence:
            self.persistence.save_discovery_results(result.to_dict())

        return result

    def _discover_target_specific_nodes(
        self,
        keywords: List[str],
        target_name: str,
        state: S4IterState,
        result: DynamicDiscoveryResult,
    ) -> TargetDiscoveryResult:
        """
        Phase 1: Discover nodes that directly relate to the target action.

        Searches for concepts, classes, and methods whose name/content
        contains any of the target keywords.
        """
        target_result = TargetDiscoveryResult()

        for keyword in keywords:
            # 1a. Find concepts related to keyword
            concept_query = f"""
                MATCH (c:CONCEPT)
                WHERE toLower(c.name) CONTAINS '{keyword}'
                   OR toLower(c.description) CONTAINS '{keyword}'
                RETURN c.name AS name, c.description AS description, c.id AS node_id
                LIMIT 5
            """

            results, error = self._execute_cypher(
                concept_query, exclude_target=target_name
            )
            result.total_queries_executed += 1
            state.total_cypher_queries += 1

            if not error and results:
                for r in results:
                    target_result.related_concepts.append(
                        {
                            "name": r.get("name", ""),
                            "description": (
                                r.get("description", "")[:200]
                                if r.get("description")
                                else ""
                            ),
                        }
                    )
                    target_result.raw_results.append(r)
                    # Extract new keywords from concept descriptions
                    self._extract_additional_keywords(r, target_result)

            # 1b. Find classes related to keyword (not the target itself)
            class_query = f"""
                MATCH (c:CLASS)
                WHERE (toLower(c.name) CONTAINS '{keyword}'
                       OR toLower(c.description) CONTAINS '{keyword}')
                  AND NOT c.name = '{target_name}'
                  AND NOT c.name STARTS WITH '{target_name}.'
                RETURN c.name AS name, c.description AS description,
                       c.content AS content, c.id AS node_id, c.file_path AS file_path
                LIMIT 5
            """

            results, error = self._execute_cypher(
                class_query, exclude_target=target_name
            )
            result.total_queries_executed += 1
            state.total_cypher_queries += 1

            if not error and results:
                for r in results:
                    target_result.related_classes.append(
                        {
                            "name": r.get("name", ""),
                            "description": (
                                r.get("description", "")[:200]
                                if r.get("description")
                                else ""
                            ),
                            "file_path": r.get("file_path", ""),
                        }
                    )
                    target_result.raw_results.append(r)
                    self._extract_additional_keywords(r, target_result)

            # 1c. Find methods/attributes related to keyword
            method_query = f"""
                MATCH (m:METHOD)
                WHERE toLower(m.name) CONTAINS '{keyword}'
                   OR toLower(m.content) CONTAINS '{keyword}'
                RETURN m.name AS name, m.content AS content, m.id AS node_id
                LIMIT 5
            """

            results, error = self._execute_cypher(
                method_query, exclude_target=target_name
            )
            result.total_queries_executed += 1
            state.total_cypher_queries += 1

            if not error and results:
                for r in results:
                    target_result.related_methods.append(
                        {
                            "name": r.get("name", ""),
                            "content": (
                                r.get("content", "")[:300] if r.get("content") else ""
                            ),
                        }
                    )
                    target_result.raw_results.append(r)

        result.discovery_log.append(
            f"Phase 1: Found {len(target_result.related_concepts)} concepts, "
            f"{len(target_result.related_classes)} classes, "
            f"{len(target_result.related_methods)} methods"
        )

        return target_result

    def _extract_additional_keywords(
        self, node_result: Dict[str, Any], target_result: TargetDiscoveryResult
    ) -> None:
        """
        Extract additional keywords from discovered node content.

        Looks for patterns like:
        - Class names (CamelCase)
        - Attribute references (e.g., robot_description.torso_joint)
        - Motion designator names
        """
        content = str(node_result.get("content", "")) + str(
            node_result.get("description", "")
        )

        # Extract CamelCase class names that might be APIs
        camel_case = re.findall(r"\b([A-Z][a-z]+(?:[A-Z][a-z]+)+)\b", content)
        for cc in camel_case:
            # Skip common non-API patterns
            if cc not in ["ActionDesignator", "MotionDesignator", "ObjectDesignator"]:
                if cc.endswith("Motion") or cc.endswith("Action"):
                    kw = cc.lower().replace("motion", "").replace("action", "")
                    if kw and kw not in target_result.extracted_keywords:
                        target_result.extracted_keywords.append(kw)

        # Extract attribute references like robot_description.something
        attr_refs = re.findall(r"(\w+_description\.\w+)", content)
        for ref in attr_refs:
            if ref not in target_result.extracted_keywords:
                target_result.extracted_keywords.append(ref)

        # Also add the attribute name itself (e.g., "torso_joint" from "robot_description.torso_joint")
        for ref in attr_refs:
            parts = ref.split(".")
            if len(parts) > 1:
                attr_name = parts[-1]
                # Split snake_case into words
                words = attr_name.split("_")
                for w in words:
                    if len(w) > 2 and w not in target_result.extracted_keywords:
                        target_result.extracted_keywords.append(w)

    def _discover_inheritance_chain(
        self, state: S4IterState, result: DynamicDiscoveryResult
    ) -> InheritanceContext:
        """
        Phase 2: Discover the inheritance chain for ActionDesignatorDescription.

        This helps understand what methods/attributes the base class provides.
        """
        inheritance = InheritanceContext()

        # Get ActionDesignatorDescription class and its defined methods
        base_query = """
            MATCH (base:CLASS)
            WHERE base.name = 'ActionDesignatorDescription'
            OPTIONAL MATCH (base)-[:DEFINES]->(m:METHOD)
            OPTIONAL MATCH (base)-[:DEFINES]->(inner:CLASS)
            RETURN base.name AS base_name, base.content AS base_content,
                   COLLECT(DISTINCT m.name) AS methods,
                   COLLECT(DISTINCT inner.name) AS inner_classes
        """

        results, error = self._execute_cypher(base_query)
        result.total_queries_executed += 1
        state.total_cypher_queries += 1

        if not error and results:
            for r in results:
                inheritance.base_class_name = r.get(
                    "base_name", "ActionDesignatorDescription"
                )
                inheritance.base_class_content = (
                    r.get("base_content", "")[:500] if r.get("base_content") else ""
                )
                inheritance.base_class_methods = r.get("methods", []) or []
                inheritance.base_class_inner_classes = r.get("inner_classes", []) or []

        # Get parent chain
        parent_query = """
            MATCH (base:CLASS {name: 'ActionDesignatorDescription'})-[:INHERITS_FROM*1..3]->(parent:CLASS)
            OPTIONAL MATCH (parent)-[:DEFINES]->(m:METHOD)
            RETURN parent.name AS parent_name,
                   COLLECT(DISTINCT m.name) AS inherited_methods
        """

        results, error = self._execute_cypher(parent_query)
        result.total_queries_executed += 1
        state.total_cypher_queries += 1

        if not error and results:
            for r in results:
                parent_name = r.get("parent_name", "")
                if parent_name:
                    inheritance.parent_chain.append(parent_name)
                    inheritance.inherited_methods[parent_name] = (
                        r.get("inherited_methods", []) or []
                    )

        result.discovery_log.append(
            f"Phase 2: Base class has {len(inheritance.base_class_methods)} methods, "
            f"{len(inheritance.parent_chain)} parent classes"
        )

        return inheritance

    def _discover_related_apis(
        self,
        keywords: List[str],
        target_name: str,
        state: S4IterState,
        result: DynamicDiscoveryResult,
    ) -> APIDiscoveryResult:
        """
        Phase 3 & 4: Discover related Motion and ORM classes and extract their signatures.

        Uses discovered keywords to find relevant API classes.
        """
        api_result = APIDiscoveryResult()

        # Phase 3a: Find Motion classes related to keywords
        for keyword in keywords[:5]:  # Limit to avoid too many queries
            motion_query = f"""
                MATCH (m:CLASS)
                WHERE m.file_path CONTAINS '/motion_designator'
                  AND (toLower(m.name) CONTAINS '{keyword}'
                       OR toLower(m.description) CONTAINS '{keyword}')
                RETURN m.name AS name, m.content AS content,
                       m.description AS description, m.id AS node_id
                LIMIT 3
            """

            results, error = self._execute_cypher(
                motion_query, exclude_target=target_name
            )
            result.total_queries_executed += 1
            state.total_cypher_queries += 1

            if not error and results:
                for r in results:
                    motion_name = r.get("name", "")
                    if motion_name and motion_name not in api_result.motion_classes:
                        api_result.motion_classes[motion_name] = APISignature(
                            class_name=motion_name,
                            class_content=(
                                r.get("content", "")[:500] if r.get("content") else ""
                            ),
                            description=(
                                r.get("description", "")[:200]
                                if r.get("description")
                                else ""
                            ),
                        )

        # Phase 3b: Find ORM classes related to keywords
        for keyword in keywords[:5]:
            orm_query = f"""
                MATCH (o:CLASS)
                WHERE o.file_path CONTAINS '/orm/'
                  AND (toLower(o.name) CONTAINS '{keyword}'
                       OR toLower(o.name) CONTAINS 'action')
                RETURN o.name AS name, o.content AS content, o.id AS node_id
                LIMIT 3
            """

            results, error = self._execute_cypher(orm_query, exclude_target=target_name)
            result.total_queries_executed += 1
            state.total_cypher_queries += 1

            if not error and results:
                for r in results:
                    orm_name = r.get("name", "")
                    if orm_name and orm_name not in api_result.orm_classes:
                        api_result.orm_classes[orm_name] = APISignature(
                            class_name=orm_name,
                            class_content=(
                                r.get("content", "")[:500] if r.get("content") else ""
                            ),
                        )

        # Phase 3c: Find framework attributes used in related contexts
        for keyword in keywords[:3]:
            attr_query = f"""
                MATCH (m:METHOD)
                WHERE m.content CONTAINS 'robot_description'
                  AND toLower(m.content) CONTAINS '{keyword}'
                RETURN m.content AS content, m.name AS name
                LIMIT 3
            """

            results, error = self._execute_cypher(
                attr_query, exclude_target=target_name
            )
            result.total_queries_executed += 1
            state.total_cypher_queries += 1

            if not error and results:
                for r in results:
                    content = r.get("content", "")
                    # Extract robot_description.* patterns
                    attrs = re.findall(r"(robot_description\.\w+)", content)
                    for attr in attrs:
                        if attr not in api_result.framework_attributes:
                            api_result.framework_attributes.append(attr)

        # Phase 4: Extract __init__ signatures from discovered classes
        for motion_name, sig in list(api_result.motion_classes.items()):
            init_query = f"""
                MATCH (c:CLASS {{name: '{motion_name}'}})-[:DEFINES]->(m:METHOD)
                WHERE m.name CONTAINS '__init__'
                RETURN m.content AS init_content
            """

            results, error = self._execute_cypher(init_query)
            result.total_queries_executed += 1
            state.total_cypher_queries += 1

            if not error and results and results[0].get("init_content"):
                sig.init_content = results[0].get("init_content", "")[:500]
                sig.init_params = self._extract_init_params(sig.init_content)

        for orm_name, sig in list(api_result.orm_classes.items()):
            init_query = f"""
                MATCH (c:CLASS {{name: '{orm_name}'}})-[:DEFINES]->(m:METHOD)
                WHERE m.name CONTAINS '__init__'
                RETURN m.content AS init_content
            """

            results, error = self._execute_cypher(init_query)
            result.total_queries_executed += 1
            state.total_cypher_queries += 1

            if not error and results and results[0].get("init_content"):
                sig.init_content = results[0].get("init_content", "")[:500]
                sig.init_params = self._extract_init_params(sig.init_content)

        # Phase 3d: Find actions that use similar Motion classes (for reference)
        for motion_name in list(api_result.motion_classes.keys())[:2]:
            action_query = f"""
                MATCH (c:CLASS)-[:DEFINES]->(m:METHOD)
                WHERE c.file_path CONTAINS '/action_designator'
                  AND m.content CONTAINS '{motion_name}'
                  AND NOT c.name CONTAINS '.'
                RETURN c.name AS action_name, m.content AS method_content
                LIMIT 2
            """

            results, error = self._execute_cypher(
                action_query, exclude_target=target_name
            )
            result.total_queries_executed += 1
            state.total_cypher_queries += 1

            if not error and results:
                for r in results:
                    action_name = r.get("action_name", "")
                    if action_name and action_name not in api_result.related_actions:
                        api_result.related_actions[action_name] = r.get(
                            "method_content", ""
                        )[:300]

        result.discovery_log.append(
            f"Phase 3&4: Found {len(api_result.motion_classes)} motion classes, "
            f"{len(api_result.orm_classes)} ORM classes, "
            f"{len(api_result.framework_attributes)} framework attributes, "
            f"{len(api_result.related_actions)} related actions"
        )

        return api_result

    def _extract_init_params(self, init_content: str) -> List[str]:
        """
        Extract parameter names and types from __init__ method content.

        Example input:
            def __init__(self, joints: List[str], positions: List[float]):

        Returns:
            ["joints: List[str]", "positions: List[float]"]
        """
        # Match the def __init__ line
        match = re.search(r"def __init__\s*\(\s*self\s*,?\s*([^)]*)\)", init_content)
        if not match:
            return []

        params_str = match.group(1).strip()
        if not params_str:
            return []

        # Split by comma but handle nested brackets
        params = []
        depth = 0
        current = ""
        for char in params_str:
            if char in "([{":
                depth += 1
            elif char in ")]}":
                depth -= 1
            elif char == "," and depth == 0:
                if current.strip():
                    params.append(current.strip())
                current = ""
                continue
            current += char

        if current.strip():
            params.append(current.strip())

        # Filter out 'self' and default values for cleaner display
        clean_params = []
        for p in params:
            p = p.strip()
            if p and p != "self" and not p.startswith("*"):
                # Remove default values for cleaner display
                if "=" in p:
                    p = p.split("=")[0].strip()
                clean_params.append(p)

        return clean_params

    def generate(
        self,
        target: ActionDesignatorType,
        reference: Optional[ActionDesignatorType] = None,
    ) -> GenerationResult:
        """
        Generate an ActionDesignator using iterative reasoning.

        Args:
            target: The ActionDesignator to generate
            reference: Optional specific reference to use (otherwise selects automatically)

        Returns:
            GenerationResult with generated code and metrics
        """
        start_time = time.time()

        logger.info(f"\n{'='*70}")
        logger.info(f"[S4] Iterative Reasoning: Generating {target.class_name()}")
        logger.info(f"{'='*70}")

        # Initialize persistence
        # Output path: _output/{pipeline}/{run_id}/generation_experiments/iterative_reasoning/{action}/
        base_output = self._output_base_dir
        if not base_output:
            base_output = Paths.OUTPUT.into() / "hybrid_graph_rag" / self.run_id

        self.persistence = S4DataPersistence(
            base_output_dir=base_output,
            run_id="generation_experiments/iterative_reasoning",
            action_name=target.value,  # Use .value for consistent folder naming (e.g., "movetorso")
        )

        # Initialize state
        state = S4IterState(
            target_action=target.class_name(),
            config=self.config,
            start_time_ms=start_time * 1000,
        )

        # Step 1: Get reference sibling
        reference_ad = reference or self._select_reference(target)
        reference_code = self._load_reference_code(reference_ad)

        logger.info(f"Using reference: {reference_ad.class_name()}")

        # Save reference to persistence
        self.persistence.save_reference(reference_ad.class_name(), reference_code)

        # Save ground truth if available
        ground_truth = self._load_ground_truth(target)
        if ground_truth:
            self.persistence.save_ground_truth(ground_truth)

        # Step 1.5: Run discovery phase to gather framework context
        logger.info(f"\n{'-'*50}")
        logger.info("Running discovery phase...")
        logger.info(f"{'-'*50}")

        discovery_start = time.time()

        # Run BOTH discovery phases:
        # 1. Legacy discovery for backward compatibility
        discovery_results = self._run_discovery_phase(target, state)
        state.discovery_context = discovery_results

        # 2. NEW: Dynamic discovery for target-specific context
        logger.info(f"\n  Running dynamic target-specific discovery...")
        dynamic_discovery = self._run_dynamic_discovery_phase(target, state)
        state.dynamic_discovery = dynamic_discovery  # Store for use in prompts

        self.persistence.save_timing_record(
            "discovery_phase", (time.time() - discovery_start) * 1000
        )

        logger.info(
            f"  Found {len(discovery_results.get('designator_modules', []))} designator modules"
        )
        logger.info(
            f"  Found {len(discovery_results.get('action_designators', []))} ActionDesignator classes"
        )
        logger.info(
            f"  Found {len(discovery_results.get('key_methods', []))} key methods"
        )

        # Log dynamic discovery results
        logger.info(f"\n  Dynamic Discovery Results:")
        logger.info(f"    Keywords: {dynamic_discovery.search_keywords}")
        logger.info(
            f"    Motion classes: {list(dynamic_discovery.api_discovery.motion_classes.keys())}"
        )
        logger.info(
            f"    ORM classes: {list(dynamic_discovery.api_discovery.orm_classes.keys())}"
        )
        logger.info(
            f"    Framework attrs: {dynamic_discovery.api_discovery.framework_attributes}"
        )

        # Initialize skeleton with thoughts
        state.skeleton = SkeletonWithThoughts(
            target_action=target.class_name(),
            reference_exemplar=reference_ad.class_name(),
            reference_code=reference_code,
        )

        # Step 2: Process each component
        components_order = [
            ("outer_class", state.skeleton.outer_class, None),
            ("inner_class_attributes", state.skeleton.inner_class_attributes, None),
            ("__init__", state.skeleton.init_method, "def __init__(self, ...):"),
            ("ground", state.skeleton.ground_method, "def ground(self) -> Action:"),
            ("__iter__", state.skeleton.iter_method, "def __iter__(self):"),
            ("perform", state.skeleton.perform_method, "def perform(self) -> None:"),
            ("to_sql", state.skeleton.to_sql_method, "def to_sql(self) -> ORM...:"),
            ("insert", state.skeleton.insert_method, "def insert(self, session, ...):"),
        ]

        generated_components: Dict[str, str] = {}
        component_idx = 0

        for comp_name, comp_thoughts, signature in components_order:
            component_idx += 1
            logger.info(f"\n{'-'*50}")
            logger.info(
                f"Processing component [{component_idx}/{len(components_order)}]: {comp_name}"
            )
            logger.info(f"{'-'*50}")

            comp_start_time = time.time()

            if signature:
                comp_thoughts.component_signature = signature

            # Extract reference code for this component
            ref_component_code = self._extract_component_from_reference(
                reference_code, comp_name
            )

            # Process component through thought loop
            self._process_component(
                comp_thoughts,
                target.class_name(),
                ref_component_code,
                state,
            )

            # Track component timing
            comp_time_ms = (time.time() - comp_start_time) * 1000
            comp_thoughts.generation_time_ms = comp_time_ms
            self.persistence.save_timing_record(
                step="component_generation",
                duration_ms=comp_time_ms,
                component=comp_name,
            )

            # Save component to persistence
            self.persistence.save_component_thoughts(comp_thoughts)

            if comp_thoughts.generated_code:
                generated_components[comp_name] = comp_thoughts.generated_code

            # Save iteration snapshot
            state.total_time_ms = (time.time() - start_time) * 1000
            self.persistence.save_iteration_snapshot(component_idx, state)

        # Step 3: Merge components
        logger.info(f"\n{'='*50}")
        logger.info("Merging components...")
        logger.info(f"{'='*50}")

        merge_start = time.time()
        merged_code = self._merge_components(
            target.class_name(),
            generated_components,
            reference_code,
            state,
        )
        self.persistence.save_timing_record("merge", (time.time() - merge_start) * 1000)

        # Save intermediate merged code
        self.persistence.save_generated_code(merged_code, iteration=0)

        # Step 4: Grounding check
        logger.info(f"\n{'='*50}")
        logger.info("Performing grounding check...")
        logger.info(f"{'='*50}")

        grounding_start = time.time()
        grounding_result = self._grounding_check(
            target,
            merged_code,
            state,
        )
        self.persistence.save_timing_record(
            "grounding_check", (time.time() - grounding_start) * 1000
        )

        # Step 5: Apply fixes if needed
        fix_iteration = 0
        if (
            not grounding_result.passed
            and state.grounding_attempts < self.config.max_grounding_retries
        ):
            logger.info("Grounding failed, applying fixes...")
            fix_iteration += 1
            code_before = merged_code
            merged_code = self._apply_grounding_fixes(
                target.class_name(),
                merged_code,
                grounding_result,
                state,
            )
            # Save fix iteration
            self.persistence.save_generated_code(merged_code, iteration=fix_iteration)

        # Finalize state
        state.final_code = merged_code
        state.final_valid, errors = validate_py_syntax(merged_code)
        state.final_errors = errors
        state.total_time_ms = (time.time() - start_time) * 1000

        # Load ground truth for metrics
        ground_truth_code = self._load_ground_truth(target)

        # Compute quality metrics
        logger.info(f"\n{'='*50}")
        logger.info("Computing quality metrics...")
        logger.info(f"{'='*50}")

        code_similarity_metrics = None
        framework_metrics = None
        structural_metrics = None
        method_level_metrics = None

        if ground_truth_code:
            # Code similarity metrics (char, AST, line match)
            try:
                code_similarity_metrics = compute_code_similarity(
                    merged_code, ground_truth_code
                )
                if hasattr(code_similarity_metrics, "to_dict"):
                    code_similarity_metrics = code_similarity_metrics.to_dict()
                elif hasattr(code_similarity_metrics, "__dict__"):
                    code_similarity_metrics = vars(code_similarity_metrics)
            except Exception as e:
                logger.warning(f"Failed to compute code similarity: {e}")
                code_similarity_metrics = {"error": str(e)}

            # Method-level metrics
            try:
                method_level_metrics = compute_method_level_metrics(
                    merged_code, ground_truth_code
                )
                if hasattr(method_level_metrics, "to_dict"):
                    method_level_metrics = method_level_metrics.to_dict()
            except Exception as e:
                logger.warning(f"Failed to compute method-level metrics: {e}")
                method_level_metrics = {"error": str(e)}

        # Framework utilization metrics
        try:
            framework_metrics = analyze_framework_utilization(
                merged_code, ground_truth_code
            )
            if hasattr(framework_metrics, "to_dict"):
                framework_metrics = framework_metrics.to_dict()
            elif hasattr(framework_metrics, "__dict__"):
                framework_metrics = vars(framework_metrics)
        except Exception as e:
            logger.warning(f"Failed to compute framework metrics: {e}")
            framework_metrics = {"error": str(e)}

        # Structural completeness metrics
        try:
            structural_metrics = analyze_structural_completeness(
                merged_code,
                target.value,  # Use .value (e.g., "MoveTorso") to match pattern correctly
            )
            if hasattr(structural_metrics, "to_dict"):
                structural_metrics = structural_metrics.to_dict()
            elif hasattr(structural_metrics, "__dict__"):
                structural_metrics = vars(structural_metrics)
        except Exception as e:
            logger.warning(f"Failed to compute structural metrics: {e}")
            structural_metrics = {"error": str(e)}

        # Create result
        result = GenerationResult(
            target_action=target,
            exemplar_used=reference_ad,
            generated_code=merged_code,
            ground_truth_code=ground_truth_code,
            syntax_valid=state.final_valid,
            validation_errors=state.final_errors,
        )

        # Attach metrics to result if possible
        if hasattr(result, "similarity_metrics"):
            result.similarity_metrics = code_similarity_metrics
        if hasattr(result, "framework_metrics"):
            result.framework_metrics = framework_metrics
        if hasattr(result, "structural_metrics"):
            result.structural_metrics = structural_metrics
        if hasattr(result, "method_level_metrics"):
            result.method_level_metrics = method_level_metrics

        # Set timing
        result.total_time_ms = state.total_time_ms

        # Save all persistence data
        self.persistence.save_all(state)

        # Save comprehensive metrics (matching format of other experiments)
        self.persistence.save_comprehensive_metrics(
            state=state,
            generated_code=merged_code,
            ground_truth_code=ground_truth_code,
            code_similarity_metrics=code_similarity_metrics,
            framework_metrics=framework_metrics,
            structural_metrics=structural_metrics,
            method_level_metrics=method_level_metrics,
        )

        # Log summary
        self._log_summary(state, result)

        return result

    def _extract_json_from_response(self, response: str) -> Optional[Dict[str, Any]]:
        """
        Extract JSON from LLM response, handling markdown wrapping.

        Handles cases like:
        - Raw JSON: {"key": "value"}
        - Markdown block: ```json\n{"key": "value"}\n```
        - Mixed text with JSON: "Here is the result:\n```json\n{...}\n```"
        """
        # Try 1: Extract from ```json ... ``` block
        json_block_match = re.search(r"```json\s*([\s\S]*?)\s*```", response)
        if json_block_match:
            try:
                return json.loads(json_block_match.group(1))
            except json.JSONDecodeError:
                pass

        # Try 2: Extract from generic ``` ... ``` block
        code_block_match = re.search(r"```\s*([\s\S]*?)\s*```", response)
        if code_block_match:
            try:
                return json.loads(code_block_match.group(1))
            except json.JSONDecodeError:
                pass

        # Try 3: Find first complete JSON object with balanced braces
        brace_start = response.find("{")
        if brace_start != -1:
            depth = 0
            for i, char in enumerate(response[brace_start:]):
                if char == "{":
                    depth += 1
                elif char == "}":
                    depth -= 1
                    if depth == 0:
                        try:
                            return json.loads(
                                response[brace_start : brace_start + i + 1]
                            )
                        except json.JSONDecodeError:
                            break

        return None

    def _extract_python_code(self, response: str) -> str:
        """
        Extract Python code from LLM response, handling various formats.

        Handles cases like:
        - Raw Python code
        - Markdown block: ```python\ncode\n``` or ```\ncode\n```
        - Text before/after code: "Here's the implementation:\n```python\n...\n```\nExplanation..."

        Returns cleaned Python code only, stripping markdown and explanatory text.
        """
        # Try 1: Extract from ```python ... ``` block
        python_block_match = re.search(r"```python\s*([\s\S]*?)\s*```", response)
        if python_block_match:
            return python_block_match.group(1).strip()

        # Try 2: Extract from generic ``` ... ``` block
        code_block_match = re.search(r"```\s*([\s\S]*?)\s*```", response)
        if code_block_match:
            code = code_block_match.group(1).strip()
            # Validate it looks like Python (starts with class, def, import, from, @, or #)
            first_line = code.split("\n")[0].strip() if code else ""
            if any(
                first_line.startswith(kw)
                for kw in ["class ", "def ", "import ", "from ", "@", "#"]
            ):
                return code

        # Try 3: Find Python code by looking for class definition
        # This handles raw code without markdown
        class_match = re.search(
            r"((?:@\w+.*\n)*class\s+\w+.*?(?=\nclass\s|\Z))", response, re.DOTALL
        )
        if class_match:
            return class_match.group(1).strip()

        # Fallback: return original with basic cleanup
        code = response.strip()
        # Remove leading explanatory text before first Python keyword
        for kw in ["class ", "def ", "import ", "from ", "@dataclass"]:
            idx = code.find(kw)
            if idx > 0:
                code = code[idx:]
                break

        return code.strip()

    def _clean_generated_code(self, code: str, target_class: str) -> str:
        """
        Clean generated code to remove pollution (imports, main blocks, comments).

        Ensures output contains ONLY the ActionDesignator class definition,
        matching the ground truth structure (like close.py, setgripper.py).

        Removes:
        - Import statements
        - Comments outside docstrings
        - if __name__ == "__main__": blocks
        - Example usage code
        - Leading/trailing whitespace
        """
        lines = code.split("\n")
        cleaned_lines = []
        in_main_block = False
        class_started = False
        class_indent = 0

        for line in lines:
            stripped = line.strip()

            # Skip import statements
            if stripped.startswith(("import ", "from ")) and not class_started:
                continue

            # Skip standalone comments (not docstrings)
            if stripped.startswith("#") and not class_started:
                continue

            # Detect main block start
            if stripped.startswith("if __name__"):
                in_main_block = True
                continue

            # Skip everything in main block
            if in_main_block:
                continue

            # Detect class start
            if stripped.startswith(f"class {target_class}"):
                class_started = True
                class_indent = len(line) - len(line.lstrip())
                cleaned_lines.append(line)
                continue

            # Once class started, include all content until we exit class scope
            if class_started:
                # Check if we've exited the class (non-empty line at class level or less)
                current_indent = (
                    len(line) - len(line.lstrip()) if stripped else class_indent + 1
                )
                if (
                    stripped
                    and current_indent <= class_indent
                    and not stripped.startswith("class ")
                ):
                    # We've exited the class scope
                    break
                cleaned_lines.append(line)

        result = "\n".join(cleaned_lines).strip()

        # If cleaning failed (no class found), return original with basic cleanup
        if not result or f"class {target_class}" not in result:
            # Try to find class anywhere in code
            class_pattern = rf"(class {target_class}\(.*?(?=\nclass\s|\Z))"
            match = re.search(class_pattern, code, re.DOTALL)
            if match:
                return match.group(1).strip()
            return code.strip()

        return result

    def _select_reference(self, target: ActionDesignatorType) -> ActionDesignatorType:
        """
        Select a reference sibling ActionDesignator based on semantic similarity.

        Uses embeddings to find the most semantically similar sibling based on:
        1. Class name similarity
        2. Docstring/description similarity (if available from graph)

        Falls back to first available sibling if embeddings fail.
        """
        available = [ad for ad in ActionDesignatorType if ad != target]

        if not available:
            return target

        if len(available) == 1:
            return available[0]

        # Try semantic similarity-based selection
        try:
            # Get target description from graph
            target_description = self._get_action_description(target)
            if not target_description:
                # Fallback: use class name as description
                target_description = (
                    f"ActionDesignator for {target.class_name()} action"
                )

            # Get descriptions for all available siblings
            sibling_descriptions = []
            for ad in available:
                desc = self._get_action_description(ad)
                if not desc:
                    desc = f"ActionDesignator for {ad.class_name()} action"
                sibling_descriptions.append(desc)

            # Compute embeddings
            all_texts = [target_description] + sibling_descriptions
            embeddings = self.llm.embed(all_texts)

            target_embedding = embeddings[0]
            sibling_embeddings = embeddings[1:]

            # Compute cosine similarities
            similarities = []
            for i, sibling_emb in enumerate(sibling_embeddings):
                sim = self._cosine_similarity(target_embedding, sibling_emb)
                similarities.append((available[i], sim))

            # Sort by similarity (descending) and select best match
            similarities.sort(key=lambda x: x[1], reverse=True)
            best_match = similarities[0][0]

            logger.info(f"  Reference selection by similarity:")
            for ad, sim in similarities[:3]:
                logger.info(f"    {ad.class_name()}: {sim:.3f}")

            return best_match

        except Exception as e:
            logger.warning(
                f"Semantic reference selection failed: {e}, using first available"
            )
            return available[0]

    def _get_action_description(self, ad_type: ActionDesignatorType) -> Optional[str]:
        """Get the description of an ActionDesignator from the graph."""
        query = """
        MATCH (c:CLASS)
        WHERE c.name = $class_name AND c.file_path CONTAINS '/designators/'
        RETURN c.description AS description
        LIMIT 1
        """
        try:
            with self.driver.session(database=self.database) as session:
                result = session.run(query, class_name=ad_type.class_name())
                record = result.single()
                if record and record["description"]:
                    return record["description"]
        except Exception:
            pass
        return None

    def _cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """Compute cosine similarity between two vectors."""
        import math

        dot_product = sum(a * b for a, b in zip(vec1, vec2))
        norm1 = math.sqrt(sum(a * a for a in vec1))
        norm2 = math.sqrt(sum(b * b for b in vec2))

        if norm1 == 0 or norm2 == 0:
            return 0.0

        return dot_product / (norm1 * norm2)

    def _load_reference_code(self, ad_type: ActionDesignatorType) -> str:
        """Load the code for a reference ActionDesignator.

        Uses the same approach as S1/S2:
        1. Primary: Ground truth files (cleanest, no imports/comments)
        2. Secondary: Step e's retriever with blueprint expansion
        3. Fallback: Direct graph query (filtered by /designators/)

        This ensures we get the correct ActionDesignator class structure,
        NOT the ORM class which has __tablename__, sqlalchemy columns, etc.
        """
        # Primary: Load from ground truth files (cleanest source)
        ground_truth = self._load_ground_truth(ad_type)
        if ground_truth:
            logger.debug(f"Loaded reference from ground truth: {ad_type.value}")
            return ground_truth

        # Secondary: Use step e's retriever (like S1/S2) for proper blueprint expansion
        try:
            # Use STRUCTURE_INHERITANCE for fast retrieval (no path traversal)
            blueprint = self.ad_retriever.retrieve_with_strategy(
                target_action=ad_type,
                strategy=RetrievalExpType.STRUCTURE_INHERITANCE,
            )
            if blueprint and blueprint.root_class:
                expanded_code = blueprint.get_expanded_code()
                if expanded_code:
                    logger.debug(
                        f"Loaded reference from step_e retriever: {ad_type.class_name()}"
                    )
                    return expanded_code
        except Exception as e:
            logger.warning(f"Step e retriever failed for {ad_type.class_name()}: {e}")

        # Fallback: Direct graph query (filtered by /designators/ to avoid ORM)
        query = """
        MATCH (c:CLASS)
        WHERE c.name = $class_name AND c.file_path CONTAINS '/designators/'
        RETURN c.content as content
        LIMIT 1
        """
        with self.driver.session(database=self.database) as session:
            result = session.run(query, class_name=ad_type.class_name())
            record = result.single()
            if record and record["content"]:
                logger.debug(f"Loaded reference from graph: {ad_type.class_name()}")
                return record["content"]

        logger.warning(f"No reference found for {ad_type.class_name()}")
        return ""

    def _load_ground_truth(self, ad_type: ActionDesignatorType) -> Optional[str]:
        """Load ground truth code for an ActionDesignator."""
        base_dir = Paths.INPUT_QUERY.into() / "action_designators"
        # Try lowercase first (file naming convention), then PascalCase
        for pattern in [f"{ad_type.value.lower()}.py", f"{ad_type.value}.py"]:
            input_path = base_dir / pattern
            if input_path.exists():
                return input_path.read_text(encoding="utf-8")
        return None

    def _extract_component_from_reference(
        self, reference_code: str, component_name: str
    ) -> str:
        """Extract a specific component from reference code."""
        # Simple extraction based on method name patterns

        if component_name == "outer_class":
            # Return the class header and docstring
            lines = reference_code.split("\n")
            header_lines = []
            for line in lines:
                if line.strip().startswith("@dataclasses"):
                    break
                header_lines.append(line)
            return "\n".join(header_lines[:10])  # First 10 lines max

        if component_name == "inner_class_attributes":
            # Extract dataclass fields from Action class
            match = re.search(
                r"class Action.*?:\s*\n((?:\s+\w+:.*\n)+)",
                reference_code,
                re.DOTALL,
            )
            if match:
                return match.group(1)
            return ""

        # For methods, find the method definition
        method_pattern = rf"def {component_name}\s*\([^)]*\)[^:]*:\s*\n((?:\s+.*\n)*?)(?=\n\s*def |\n\s*class |\Z)"
        match = re.search(method_pattern, reference_code, re.MULTILINE)
        if match:
            return f"def {component_name}(...):\n{match.group(1)}"

        return ""

    def _process_component(
        self,
        comp: ComponentThoughts,
        target_action: str,
        reference_code: str,
        state: S4IterState,
    ) -> None:
        """
        Process a single component through the thought loop.

        Steps:
        1. Collect impressions
        2. Formulate questions
        3. For each question: plan → cypher → retrieve
        4. Generate implementation
        """
        comp.status = ComponentStatus.IN_PROGRESS
        comp_name = comp.component_name

        # Step 1: Impressions
        logger.info(f"  [1/4] Collecting impressions...")

        # Format discovery context for prompt (legacy + dynamic)
        discovery_ctx = format_discovery_context(state.discovery_context)
        dynamic_ctx = format_dynamic_discovery(state.dynamic_discovery)
        if dynamic_ctx:
            discovery_ctx = discovery_ctx + "\n\n" + dynamic_ctx

        impressions_prompt = IMPRESSIONS_PROMPT.format(
            graph_system_knowledge=get_graph_knowledge(),
            target_action=target_action,
            component_name=comp_name,
            component_signature=comp.component_signature or f"# {comp_name}",
            discovery_context=discovery_ctx,
            reference_code=reference_code[:1500],
        )
        self.persistence.save_prompt(impressions_prompt, "impressions", comp_name)

        response, llm_time = self.llm.generate(impressions_prompt, max_tokens=500)
        comp.impressions = response.strip()
        state.total_llm_calls += 1

        self.persistence.save_response(
            response, "impressions", comp_name, llm_time_ms=llm_time
        )

        # Step 2: Questions
        logger.info(f"  [2/4] Formulating questions...")
        questions_prompt = QUESTION_PROMPT.format(
            graph_system_knowledge=get_graph_knowledge(),
            target_action=target_action,
            component_name=comp_name,
            component_signature=comp.component_signature or f"# {comp_name}",
            discovery_context=discovery_ctx,  # Now includes dynamic discovery
            impressions=comp.impressions,
            reference_code=reference_code[:1500],
        )
        self.persistence.save_prompt(questions_prompt, "questions", comp_name)

        questions_response, llm_time = self.llm.generate(
            questions_prompt, max_tokens=800
        )
        state.total_llm_calls += 1

        self.persistence.save_response(
            questions_response, "questions", comp_name, llm_time_ms=llm_time
        )

        # Parse questions
        questions = self._parse_questions_response(questions_response)
        for q in questions:
            comp.add_thought(question=q.get("question", ""))

        # Step 3: Plans and Cypher for each question
        logger.info(f"  [3/4] Planning and retrieving context...")
        for thought_idx, thought in enumerate(comp.thoughts, 1):
            # Generate plan (include discovery context for better planning)
            plan_prompt = PLAN_PROMPT.format(
                graph_system_knowledge=get_graph_knowledge(),
                target_action=target_action,
                component_name=comp_name,
                question=thought.question,
                discovery_context=discovery_ctx,  # Now includes dynamic discovery
            )
            self.persistence.save_prompt(
                plan_prompt, "plan", comp_name, question_idx=thought_idx
            )

            plan_response, llm_time = self.llm.generate(plan_prompt, max_tokens=400)
            thought.plan = plan_response.strip()
            thought.status = ThoughtStatus.PLAN_PENDING
            state.total_llm_calls += 1

            self.persistence.save_response(
                plan_response,
                "plan",
                comp_name,
                question_idx=thought_idx,
                llm_time_ms=llm_time,
            )

            # Generate and execute Cypher with retry loop
            query_attempt = 0
            previous_query = ""
            error_message = ""

            while query_attempt < self.config.max_cypher_retries:
                query_attempt += 1

                # Generate Cypher (with error feedback if retrying)
                if previous_query and error_message:
                    cypher_prompt = CYPHER_RETRY_PROMPT.format(
                        graph_system_knowledge=get_graph_knowledge(),
                        target_action=target_action,
                        component_name=comp_name,
                        question=thought.question,
                        plan=thought.plan,
                        previous_query=previous_query,
                        error_message=error_message,
                    )
                else:
                    cypher_prompt = CYPHER_PROMPT.format(
                        graph_system_knowledge=get_graph_knowledge(),
                        target_action=target_action,
                        component_name=comp_name,
                        question=thought.question,
                        plan=thought.plan,
                        discovery_context=discovery_ctx,  # Now includes dynamic discovery
                    )

                self.persistence.save_prompt(
                    cypher_prompt,
                    "cypher",
                    comp_name,
                    question_idx=thought_idx,
                    attempt=query_attempt,
                )

                cypher_response, llm_time = self.llm.generate(
                    cypher_prompt, max_tokens=500
                )
                thought.cypher_query = (
                    self._extract_cypher_from_response(cypher_response)
                    or cypher_response.strip()
                )
                thought.status = ThoughtStatus.CYPHER_PENDING
                state.total_llm_calls += 1

                self.persistence.save_response(
                    cypher_response,
                    "cypher",
                    comp_name,
                    question_idx=thought_idx,
                    attempt=query_attempt,
                    llm_time_ms=llm_time,
                )

                # Execute query with deduplication
                start_query = time.time()
                logger.info(f"    [Cypher Query]:\n{thought.cypher_query}")

                # Get already retrieved node IDs for this component (deduplication)
                already_retrieved = comp.all_retrieved_node_ids()

                results, error = self._execute_cypher(
                    thought.cypher_query,
                    exclude_target=target_action,
                    exclude_node_ids=already_retrieved,
                )
                query_time_ms = (time.time() - start_query) * 1000
                thought.query_execution_time_ms = query_time_ms
                state.total_cypher_queries += 1

                # Extract content strings and node IDs from structured results
                context_strings = []
                node_ids = []
                for result in results:
                    if isinstance(result, dict):
                        content = result.get("content", "")
                        node_id = result.get("node_id")
                        name = result.get("name")
                        if content:
                            # Prepend name for context clarity
                            if name:
                                context_strings.append(f"# {name}\n{content}")
                            else:
                                context_strings.append(content)
                        if node_id:
                            node_ids.append(node_id)
                    else:
                        # Fallback for legacy string results
                        context_strings.append(str(result))

                # Build result metadata for persistence tracking
                result_metadata = [
                    {
                        "node_id": r.get("node_id"),
                        "label": r.get("label"),
                        "file_path": r.get("file_path"),
                        "name": r.get("name"),
                    }
                    for r in results
                    if isinstance(r, dict)
                ]

                # Save query execution to persistence
                self.persistence.save_cypher_query(
                    query=thought.cypher_query,
                    component=comp_name,
                    question=thought.question,
                    plan=thought.plan,
                    results=context_strings,
                    execution_time_ms=query_time_ms,
                    error=error,
                    attempt=query_attempt,
                    result_metadata=result_metadata,
                )

                if error:
                    logger.warning(
                        f"    Query attempt {query_attempt} failed: {error[:100]}..."
                    )
                    previous_query = thought.cypher_query
                    error_message = error
                    continue

                # Success - store context and node IDs
                thought.context = context_strings
                thought.retrieved_node_ids = node_ids
                thought.nodes_retrieved = len(context_strings)
                thought.status = ThoughtStatus.COMPLETE
                break
            else:
                # All retries exhausted
                logger.warning(
                    f"    All {self.config.max_cypher_retries} query attempts failed for question"
                )
                thought.context = []
                thought.nodes_retrieved = 0
                thought.status = ThoughtStatus.COMPLETE

            logger.info(
                f"    Q: {thought.question[:50]}... -> {thought.nodes_retrieved} results"
            )

        comp.status = ComponentStatus.CONTEXT_GATHERED
        comp.total_context_items = len(comp.all_context())

        # Step 4: Generate implementation
        logger.info(f"  [4/4] Generating implementation...")

        # Format thoughts for prompt
        thoughts_data = [t.to_dict() for t in comp.thoughts]
        context_summary = format_context_summary(thoughts_data)
        thoughts_summary = format_thoughts_summary(thoughts_data)
        discovery_ctx = format_discovery_context(state.discovery_context)

        # Add dynamic discovery context (target-specific APIs)
        dynamic_ctx = format_dynamic_discovery(state.dynamic_discovery)
        if dynamic_ctx:
            discovery_ctx = discovery_ctx + "\n\n" + dynamic_ctx

        impl_prompt = IMPLEMENTATION_PROMPT.format(
            target_action=target_action,
            component_name=comp_name,
            component_signature=comp.component_signature or f"# {comp_name}",
            discovery_context=discovery_ctx,
            reference_code=reference_code[:1500],
            context_summary=context_summary,
            thoughts_summary=thoughts_summary,
        )
        self.persistence.save_prompt(impl_prompt, "implementation", comp_name)

        impl_response, llm_time = self.llm.generate(impl_prompt, max_tokens=1000)
        state.total_llm_calls += 1

        self.persistence.save_response(
            impl_response, "implementation", comp_name, llm_time_ms=llm_time
        )

        # Extract clean Python code from response
        comp.generated_code = self._extract_python_code(impl_response)

        # Validate
        valid, errors = validate_py_syntax(f"def _():\n    {comp.generated_code}")
        comp.validation_errors = errors
        comp.status = ComponentStatus.IMPLEMENTED

        logger.info(f"  Component complete. Syntax valid: {valid}")

    def _parse_questions_response(self, response: str) -> List[Dict[str, str]]:
        """Parse questions JSON from LLM response."""
        try:
            json_match = re.search(r"\{[\s\S]*\}", response)
            if json_match:
                data = json.loads(json_match.group())
                return data.get("questions", [])
        except json.JSONDecodeError:
            logger.warning(f"Failed to parse questions JSON: {response[:200]}")

        # Fallback: create generic questions
        return [
            {
                "question": "What is the standard pattern for this component?",
                "priority": "high",
            },
            {"question": "What APIs are typically used?", "priority": "medium"},
        ]

    def _generate_impressions(
        self,
        target_action: str,
        component_name: str,
        component_signature: str,
        reference_code: str,
        discovery_context: str = "",
    ) -> str:
        """Generate initial impressions about a component."""
        prompt = IMPRESSIONS_PROMPT.format(
            graph_system_knowledge=get_graph_knowledge(),
            target_action=target_action,
            component_name=component_name,
            component_signature=component_signature or f"# {component_name}",
            discovery_context=discovery_context,
            reference_code=reference_code[:1500],  # Truncate
        )

        response, _ = self.llm.generate(prompt, max_tokens=500)
        return response.strip()

    def _generate_questions(
        self,
        target_action: str,
        component_name: str,
        component_signature: str,
        impressions: str,
        reference_code: str,
        discovery_context: str = "",
    ) -> List[Dict[str, str]]:
        """Generate questions about a component."""
        prompt = QUESTION_PROMPT.format(
            graph_system_knowledge=get_graph_knowledge(),
            target_action=target_action,
            component_name=component_name,
            component_signature=component_signature or f"# {component_name}",
            discovery_context=discovery_context,
            impressions=impressions,
            reference_code=reference_code[:1500],
        )

        response, _ = self.llm.generate(prompt, max_tokens=800)

        # Parse JSON from response
        try:
            # Find JSON block
            json_match = re.search(r"\{[\s\S]*\}", response)
            if json_match:
                data = json.loads(json_match.group())
                return data.get("questions", [])
        except json.JSONDecodeError:
            logger.warning(f"Failed to parse questions JSON: {response[:200]}")

        # Fallback: create generic questions
        return [
            {
                "question": f"What is the standard pattern for {component_name}?",
                "priority": "high",
            },
            {
                "question": f"What APIs are typically used in {component_name}?",
                "priority": "medium",
            },
        ]

    def _generate_plan(
        self,
        target_action: str,
        component_name: str,
        question: str,
        discovery_context: str = "",
    ) -> str:
        """Generate a retrieval plan for a question."""
        prompt = PLAN_PROMPT.format(
            graph_system_knowledge=get_graph_knowledge(),
            target_action=target_action,
            component_name=component_name,
            question=question,
            discovery_context=discovery_context,
        )

        response, _ = self.llm.generate(prompt, max_tokens=400)
        return response.strip()

    def _generate_cypher(
        self,
        target_action: str,
        component_name: str,
        question: str,
        plan: str,
        previous_query: str = "",
        error_message: str = "",
        discovery_context: str = "",
    ) -> str:
        """Generate a Cypher query based on the plan, with error feedback if retrying."""
        # Build prompt - include error feedback if retrying
        if previous_query and error_message:
            prompt = CYPHER_RETRY_PROMPT.format(
                graph_system_knowledge=get_graph_knowledge(),
                target_action=target_action,
                component_name=component_name,
                question=question,
                plan=plan,
                previous_query=previous_query,
                error_message=error_message,
            )
        else:
            prompt = CYPHER_PROMPT.format(
                graph_system_knowledge=get_graph_knowledge(),
                target_action=target_action,
                component_name=component_name,
                question=question,
                plan=plan,
                discovery_context=discovery_context,
            )

        response, _ = self.llm.generate(prompt, max_tokens=500)

        # Extract Cypher query from response
        query = self._extract_cypher_from_response(response)

        if not query:
            logger.warning("Could not extract valid Cypher from response")
            # Return raw response - caller will handle retry
            return response.strip()

        return query

    def _extract_cypher_from_response(self, response: str) -> Optional[str]:
        """Extract and validate Cypher query from LLM response."""
        # Try to find cypher code block
        cypher_match = re.search(r"```cypher\s*([\s\S]*?)```", response)
        if cypher_match:
            query = cypher_match.group(1).strip()
            if self._validate_cypher_syntax(query):
                return query

        # Try plain code block
        code_match = re.search(r"```\s*([\s\S]*?)```", response)
        if code_match:
            query = code_match.group(1).strip()
            if self._validate_cypher_syntax(query):
                return query

        # Use response directly if it looks like Cypher
        if "MATCH" in response.upper():
            lines = [l for l in response.split("\n") if not l.strip().startswith("#")]
            query = "\n".join(lines).strip()
            if self._validate_cypher_syntax(query):
                return query

        return None

    def _validate_cypher_syntax(self, query: str) -> bool:
        """Basic validation of Cypher query syntax."""
        query_upper = query.upper()
        # Must have MATCH and RETURN
        if "MATCH" not in query_upper or "RETURN" not in query_upper:
            return False
        # Check for common issues: unbalanced parentheses
        if query.count("(") != query.count(")"):
            return False
        if query.count("[") != query.count("]"):
            return False
        # Validate UNION ALL column consistency
        if not self._validate_union_columns(query):
            return False
        return True

    def _validate_union_columns(self, query: str) -> bool:
        """Validate that UNION ALL queries have matching column names."""
        import re

        query_upper = query.upper()
        if "UNION" not in query_upper:
            return True  # No UNION, nothing to validate

        # Split by UNION ALL or UNION (case-insensitive)
        parts = re.split(r"\bUNION\s+ALL\b|\bUNION\b", query, flags=re.IGNORECASE)
        if len(parts) <= 1:
            return True  # No actual UNION found

        def extract_return_columns(query_part: str) -> List[str]:
            """Extract column aliases from RETURN clause."""
            # Find RETURN clause
            match = re.search(
                r"\bRETURN\b\s+(.+?)(?:\bLIMIT\b|\bORDER\b|$)",
                query_part,
                re.IGNORECASE | re.DOTALL,
            )
            if not match:
                return []
            return_clause = match.group(1).strip()

            # Extract column names/aliases
            columns = []
            for col in return_clause.split(","):
                col = col.strip()
                # Look for "AS alias" pattern
                as_match = re.search(r"\bAS\s+(\w+)\s*$", col, re.IGNORECASE)
                if as_match:
                    columns.append(as_match.group(1).lower())
                else:
                    # Use the full expression if no alias
                    columns.append(col.lower())
            return columns

        # Extract columns from each part
        column_sets = [extract_return_columns(part) for part in parts]

        # Check if all parts have the same columns
        if not column_sets or not column_sets[0]:
            return True  # Can't validate, let Neo4j handle it

        first_columns = column_sets[0]
        for i, cols in enumerate(column_sets[1:], 1):
            if cols and cols != first_columns:
                logger.warning(
                    f"UNION column mismatch detected: part 0 has {first_columns}, "
                    f"part {i} has {cols}"
                )
                return False

        return True

    def _disambiguate_results(
        self, results: List[str], query: str
    ) -> Tuple[List[str], List[str]]:
        """
        Detect and disambiguate potentially ambiguous results.

        Checks if results contain classes from different modules (e.g., ORM vs designators)
        and filters or annotates them appropriately.

        Args:
            results: Raw query results
            query: The Cypher query that produced these results

        Returns:
            Tuple of (filtered_results, disambiguation_notes)
        """
        disambiguation_notes = []
        filtered_results = []

        # Detect if query might return ambiguous results (no module filtering)
        has_module_filter = (
            "file_path CONTAINS" in query
            or "m.content =" in query
            or "MODULE" in query.upper()
        )

        if has_module_filter:
            # Query already has disambiguation, return as-is
            return results, []

        # Check for potential ORM vs Designator confusion
        orm_results = []
        designator_results = []
        other_results = []

        for result in results:
            result_lower = result.lower()

            # Check for ORM indicators in content
            if any(
                indicator in result_lower
                for indicator in [
                    "/orm/",
                    "sqlalchemy",
                    "polymorphic_identity",
                    "mapped_column",
                    "orm.action_designator",
                    "__tablename__",
                ]
            ):
                orm_results.append(result)
            # Check for designator indicators
            elif any(
                indicator in result_lower
                for indicator in [
                    "/designators/",
                    "actiondesignatordescription",
                    "designators.action_designator",
                    "@with_tree",
                ]
            ):
                designator_results.append(result)
            else:
                other_results.append(result)

        # If we have both ORM and designator results, prioritize designators
        if orm_results and designator_results:
            disambiguation_notes.append(
                f"Filtered out {len(orm_results)} ORM-related results, keeping {len(designator_results)} ActionDesignator results"
            )
            filtered_results = designator_results + other_results
            logger.info(
                f"    [Disambiguation: filtered {len(orm_results)} ORM results]"
            )
        elif orm_results and not designator_results:
            # Only ORM results - warn but include them
            disambiguation_notes.append(
                f"Warning: Only ORM-related results found ({len(orm_results)}). "
                "Consider adding module filter for ActionDesignator classes."
            )
            filtered_results = orm_results + other_results
            logger.warning(
                f"    [Disambiguation: only ORM results found, no designator classes]"
            )
        else:
            filtered_results = results

        return filtered_results, disambiguation_notes

    def _get_node_by_id(self, node_id: str) -> Optional[Dict[str, Any]]:
        """
        Fetch a node by its ID with content and description.

        Args:
            node_id: Node ID to fetch (can be suffix or full id)

        Returns:
            Dict with node_id, name, type, content, description or None
        """
        query = """
        MATCH (n)
        WHERE n.id = $node_id OR n.id ENDS WITH $node_id
        RETURN n.id AS node_id, n.name AS name, n.type AS type,
               n.content AS content, n.description AS description
        LIMIT 1
        """
        try:
            with self.driver.session(database=self.database) as session:
                result = session.run(query, {"node_id": node_id})
                record = result.single()
                if record:
                    return dict(record)
        except Exception as e:
            logger.debug(f"Failed to fetch node {node_id}: {e}")
        return None

    def _expand_placeholders(
        self, content: str, exclude_target: Optional[str] = None, depth: int = 0
    ) -> str:
        """
        Recursively expand placeholders in content.

        Placeholders follow the pattern: {:TYPE:name_hash}
        e.g., {:CLASS:MoveTorsoAction.Action_d78b36ce}

        Args:
            content: Content string potentially containing placeholders
            exclude_target: Target AD to exclude from expansion
            depth: Current recursion depth (safety limit)

        Returns:
            Content with all placeholders expanded
        """
        if depth > 5:  # Prevent infinite recursion
            return content

        if "{:" not in content:
            return content

        # Find all placeholders
        placeholder_pattern = r"\{:([A-Z]+):([^}]+)\}"
        matches = re.findall(placeholder_pattern, content)

        if not matches:
            return content

        for node_type, node_ref in matches:
            placeholder = f"{{:{node_type}:{node_ref}}}"

            # Extract the node ID (last part after underscore is the hash)
            match = re.match(r"(.+)_([a-f0-9]+)$", node_ref)
            if not match:
                continue

            name_part, node_id_suffix = match.groups()

            # Check if this is a target AD node (data leakage prevention)
            if exclude_target and name_part.startswith(exclude_target):
                # Replace with comment indicating filtered content
                content = content.replace(placeholder, f"# [Filtered: {name_part}]")
                continue

            # Try to fetch the node content
            node_data = self._get_node_by_id(f"{name_part}_{node_id_suffix}")
            if not node_data:
                node_data = self._get_node_by_id(node_id_suffix)

            if node_data and node_data.get("content"):
                # Recursively expand any nested placeholders
                expanded_content = self._expand_placeholders(
                    node_data["content"], exclude_target, depth + 1
                )
                content = content.replace(placeholder, expanded_content)
            else:
                # Keep placeholder if resolution failed
                logger.debug(f"Could not resolve placeholder: {placeholder}")

        return content

    def _execute_cypher(
        self,
        query: str,
        exclude_target: Optional[str] = None,
        exclude_node_ids: Optional[set] = None,
    ) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        """
        Execute a Cypher query and return structured results with node IDs.

        Args:
            query: The Cypher query to execute
            exclude_target: Target ActionDesignator name to exclude from results
                           (e.g., "PickUpAction" excludes nodes with that in name/content)
                           This prevents data leakage during generation.
            exclude_node_ids: Set of node IDs already retrieved in this component
                             (for deduplication across thoughts)

        Returns:
            Tuple of (results list with dicts containing 'content', 'node_id', 'name', error message or None)
        """
        results = []
        filtered_count = 0
        dedup_count = 0
        exclude_node_ids = exclude_node_ids or set()

        try:
            logger.info(f"    [Executing query against database: {self.database}]")
            with self.driver.session(database=self.database) as session:
                records = list(session.run(query))

                if records:
                    logger.info(f"    [Query returned {len(records)} records]")
                    logger.info(f"    [Record keys: {list(records[0].keys())}]")
                else:
                    logger.warning(f"    [Query returned 0 records]")
                    logger.warning(f"    [Query was: {query[:200]}...]")

                for record in records:
                    record_keys = record.keys()

                    # Try to get node ID for deduplication
                    node_id = None
                    id_keys = ["node_id", "id", "n.id", "m.id", "c.id"]
                    for key in id_keys:
                        if key in record_keys:
                            node_id = record[key]
                            break

                    # Also try to get name for context
                    name = None
                    name_keys = [
                        "name",
                        "n.name",
                        "m.name",
                        "c.name",
                        "class_name",
                        "method_name",
                    ]
                    for key in name_keys:
                        if key in record_keys:
                            val = record[key]
                            if val:
                                name = str(val)
                                break

                    # ISSUE 1: Data leakage prevention - filter by name
                    if exclude_target and name:
                        # Check if the node name is the target AD or a nested component of it
                        if name == exclude_target or name.startswith(
                            f"{exclude_target}."
                        ):
                            filtered_count += 1
                            logger.debug(f"    [Filtered target node: {name}]")
                            continue

                    # ISSUE 2: Deduplication - filter previously retrieved nodes
                    if node_id and node_id in exclude_node_ids:
                        dedup_count += 1
                        logger.debug(f"    [Skipped duplicate node: {node_id}]")
                        continue

                    # Try to get content from various field names
                    content = None
                    content_keys = [
                        "content",
                        "code",
                        "text",
                        "class_content",
                        "method_content",
                        "code_example",
                        "n.content",
                        "m.content",
                        "c.content",
                        "description",
                        "class_description",
                        "n.description",
                        "m.description",
                    ]

                    for key in content_keys:
                        if key in record_keys:
                            val = record[key]
                            if val:
                                content = str(val)
                                break

                    # Try to get label (node type)
                    label = None
                    label_keys = ["label", "labels", "type", "n.type", "node_type"]
                    for key in label_keys:
                        if key in record_keys:
                            val = record[key]
                            if val:
                                # Handle list of labels (Neo4j returns labels as list)
                                if isinstance(val, list):
                                    label = val[0] if val else None
                                else:
                                    label = str(val)
                                break

                    # Try to get file path / module path
                    file_path = None
                    path_keys = [
                        "file_path",
                        "module_path",
                        "path",
                        "n.file_path",
                        "m.file_path",
                        "c.file_path",
                    ]
                    for key in path_keys:
                        if key in record_keys:
                            val = record[key]
                            if val:
                                file_path = str(val)
                                break

                    # Fallback: try first string-like value
                    if not content:
                        for key in record_keys:
                            val = record[key]
                            if isinstance(val, str) and len(val) > 20:
                                content = val
                                break

                    if content:
                        # ISSUE 1 (continued): Also check content for target AD references
                        if exclude_target and exclude_target in content:
                            # Check if this content IS the target (not just references it)
                            # Pattern: "class MoveTorsoAction" at the start indicates it's the target
                            if re.search(
                                rf"^\s*class\s+{exclude_target}\s*[\(:]",
                                content,
                                re.MULTILINE,
                            ):
                                filtered_count += 1
                                logger.debug(f"    [Filtered target class content]")
                                continue

                        # ISSUE 3: Expand placeholders in content
                        expanded_content = self._expand_placeholders(
                            content, exclude_target
                        )

                        result_entry = {
                            "content": expanded_content,
                            "node_id": node_id,
                            "name": name,
                            "label": label,
                            "file_path": file_path,
                        }
                        results.append(result_entry)

                if filtered_count > 0:
                    logger.info(
                        f"    [Filtered {filtered_count} results matching target '{exclude_target}']"
                    )
                if dedup_count > 0:
                    logger.info(
                        f"    [Deduplicated {dedup_count} previously retrieved nodes]"
                    )

            # Apply disambiguation to filter ORM vs Designator confusion
            if results:
                # Convert to simple content list for disambiguation
                content_list = [r["content"] for r in results]
                filtered_content, notes = self._disambiguate_results(
                    content_list, query
                )

                # Filter results to match disambiguated content
                if len(filtered_content) < len(content_list):
                    filtered_content_set = set(filtered_content)
                    results = [
                        r for r in results if r["content"] in filtered_content_set
                    ]

                for note in notes:
                    logger.info(f"    [Disambiguation] {note}")

            return results, None

        except Exception as e:
            error_msg = str(e)
            logger.warning(f"Cypher query failed: {error_msg}")
            logger.debug(f"Query was: {query}")
            return [], error_msg

    def _generate_implementation(
        self,
        target_action: str,
        component_name: str,
        component_signature: str,
        reference_code: str,
        thoughts: List[Thought],
        discovery_context: Optional[Dict[str, Any]] = None,
        dynamic_discovery: Optional[Any] = None,
    ) -> str:
        """Generate component implementation from gathered context."""
        # Format thoughts for prompt
        thoughts_data = [t.to_dict() for t in thoughts]
        context_summary = format_context_summary(thoughts_data)
        thoughts_summary = format_thoughts_summary(thoughts_data)

        # Combine legacy and dynamic discovery context
        discovery_ctx = format_discovery_context(discovery_context or {})
        dynamic_ctx = format_dynamic_discovery(dynamic_discovery)
        if dynamic_ctx:
            discovery_ctx = discovery_ctx + "\n\n" + dynamic_ctx

        prompt = IMPLEMENTATION_PROMPT.format(
            target_action=target_action,
            component_name=component_name,
            component_signature=component_signature or f"# {component_name}",
            discovery_context=discovery_ctx,
            reference_code=reference_code[:1500],
            context_summary=context_summary,
            thoughts_summary=thoughts_summary,
        )

        response, _ = self.llm.generate(prompt, max_tokens=1000)

        # Clean up response (remove markdown code blocks if present)
        code = response.strip()
        if code.startswith("```python"):
            code = code[9:]
        if code.startswith("```"):
            code = code[3:]
        if code.endswith("```"):
            code = code[:-3]

        return code.strip()

    def _merge_components(
        self,
        target_action: str,
        components: Dict[str, str],
        reference_code: str,
        state: S4IterState,
    ) -> str:
        """Merge all components into a complete class."""
        prompt = MERGE_PROMPT.format(
            target_action=target_action,
            components_summary=format_components_summary(components),
            reference_structure=reference_code[:2000],
        )

        # Save merge prompt
        self.persistence.save_prompt(prompt, "merge")

        response, llm_time = self.llm.generate(prompt, max_tokens=2500)
        state.total_llm_calls += 1

        # Save merge response
        self.persistence.save_response(response, "merge", llm_time_ms=llm_time)

        # Extract clean Python code from response
        code = self._extract_python_code(response)

        # Clean up pollution (imports, main blocks, comments)
        code = self._clean_generated_code(code, target_action)

        return code

    def _grounding_check(
        self,
        target: ActionDesignatorType,
        generated_code: str,
        state: S4IterState,
    ) -> GroundingResult:
        """Perform grounding check against sibling implementations."""
        state.grounding_attempts += 1

        # Get sibling code samples
        siblings = self._get_sibling_samples(target, limit=3)

        # Save sibling comparisons
        self.persistence.save_sibling_comparisons(siblings)

        prompt = GROUNDING_PROMPT.format(
            target_action=target.class_name(),
            generated_code=generated_code,
            sibling_code_samples=format_sibling_samples(siblings),
        )

        # Save grounding prompt
        self.persistence.save_prompt(prompt, "grounding")

        response, llm_time = self.llm.generate(prompt, max_tokens=1000)
        state.total_llm_calls += 1

        # Save grounding response
        self.persistence.save_response(response, "grounding", llm_time_ms=llm_time)

        # Parse response using robust JSON extraction
        result = None
        data = self._extract_json_from_response(response)
        if data:
            result = GroundingResult(
                passed=data.get("passed", False),
                similarity_score=data.get("similarity_score", 0.0),
                has_required_methods=data.get("structural_check", {}).get(
                    "has_required_methods", True
                ),
                has_consistent_fields=data.get("field_check", {}).get(
                    "fields_consistent", True
                ),
                field_mismatches=data.get("field_check", {}).get("mismatches", []),
                suggestions=data.get("suggestions", []),
            )

            state.grounding_passed = result.passed
            state.grounding_feedback = data.get("issues", [])
        else:
            logger.warning(f"Failed to parse grounding JSON: {response[:200]}")

        # Fallback: assume passed if syntax is valid
        if result is None:
            valid, _ = validate_py_syntax(generated_code)
            result = GroundingResult(passed=valid, similarity_score=0.5)

        # Save grounding result
        self.persistence.save_grounding_result(result, prompt=prompt, response=response)

        return result

    def _get_sibling_samples(
        self, target: ActionDesignatorType, limit: int = 3
    ) -> List[Dict[str, str]]:
        """Get sibling ActionDesignator code samples."""
        siblings = []
        for ad_type in ActionDesignatorType:
            if ad_type != target and len(siblings) < limit:
                code = self._load_reference_code(ad_type)
                if code:
                    siblings.append({"name": ad_type.class_name(), "code": code})
        return siblings

    def _apply_grounding_fixes(
        self,
        target_action: str,
        generated_code: str,
        grounding_result: GroundingResult,
        state: S4IterState,
    ) -> str:
        """Apply fixes based on grounding feedback."""
        feedback = "\n".join(
            [f"- {s}" for s in grounding_result.suggestions]
            + [f"- Field issue: {m}" for m in grounding_result.field_mismatches]
        )

        prompt = FINAL_REVIEW_PROMPT.format(
            target_action=target_action,
            generated_code=generated_code,
            grounding_feedback=feedback or "No specific feedback",
        )

        # Save final review prompt
        self.persistence.save_prompt(
            prompt, "final_review", attempt=state.grounding_attempts
        )

        response, llm_time = self.llm.generate(prompt, max_tokens=2500)
        state.total_llm_calls += 1

        # Save final review response
        self.persistence.save_response(
            response,
            "final_review",
            attempt=state.grounding_attempts,
            llm_time_ms=llm_time,
        )

        # Extract clean Python code from response
        fixed_code = self._extract_python_code(response)

        # Clean up pollution (imports, main blocks, comments)
        fixed_code = self._clean_generated_code(fixed_code, target_action)

        # Save grounding fix
        self.persistence.save_grounding_fix(
            attempt=state.grounding_attempts,
            prompt=prompt,
            response=response,
            code_before=generated_code,
            code_after=fixed_code,
        )

        return fixed_code

    def _log_summary(self, state: S4IterState, result: GenerationResult) -> None:
        """Log generation summary."""
        logger.info(f"\n{'='*70}")
        logger.info(f"[S4] Generation Summary: {state.target_action}")
        logger.info(f"{'='*70}")
        logger.info(f"  Total time: {state.total_time_ms:.0f}ms")
        logger.info(f"  LLM calls: {state.total_llm_calls}")
        logger.info(f"  Cypher queries: {state.total_cypher_queries}")
        logger.info(f"  Grounding attempts: {state.grounding_attempts}")
        logger.info(f"  Grounding passed: {state.grounding_passed}")
        logger.info(f"  Syntax valid: {state.final_valid}")
        logger.info(
            f"  Output directory: {self.persistence.base_dir if self.persistence else 'N/A'}"
        )

        if state.skeleton:
            logger.info(f"  Total thoughts: {state.skeleton.total_thoughts()}")
            logger.info(
                f"  Total context items: {state.skeleton.total_context_items()}"
            )

        if state.final_errors:
            logger.warning(f"  Errors: {state.final_errors[:3]}")
