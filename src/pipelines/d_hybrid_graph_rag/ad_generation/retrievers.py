from src._global.constants.action_designators import ActionDesignatorType
from src.pipelines.d_hybrid_graph_rag.constants import RetrievalSourceType
from src.pipelines.d_hybrid_graph_rag.ad_generation._constants import (
    GenerationComponent,
)
from src.pipelines.d_hybrid_graph_rag.ad_generation.generation_objects import (
    ADStructuralBlueprint,
    RetrievedNode,
)
from src.pipelines.d_hybrid_graph_rag.graph_store import Neo4jConfig, Neo4jGraphStore
from src.pipelines.d_hybrid_graph_rag.graph_store.queries import (
    BlueprintCypherQueries,
    DesignatorContextQueries,
)


from neo4j import Driver


from typing import Dict, List, Optional, Tuple


class BlueprintRetriever:
    """
    Retrieves structural blueprints from the knowledge graph.

    Uses placeholder expansion strategy - retrieves outer class with placeholder
    content, then expands structure recursively to discover method placement.
    """

    def __init__(self, driver: Driver, database: str = "neo4j"):
        self.driver = driver
        self.database = database
        # Initialize graph store for placeholder expansion

        self.graph_store = Neo4jGraphStore(Neo4jConfig(database=database))
        self.graph_store.connect()

    def get_ad_structure(
        self, action_type: ActionDesignatorType
    ) -> Optional[ADStructuralBlueprint]:  # type: ignore
        """
        Retrieve the complete structural blueprint for an ActionDesignator.

        Uses simplified query to get outer class with placeholders,
        then expands structure recursively.
        """
        cypher = BlueprintCypherQueries.get_outer_skeleton(action_type.value)

        with self.driver.session(database=self.database) as session:
            result = session.run(cypher)
            record = result.single()

            if not record:
                return None

            blueprint = ADStructuralBlueprint.from_graph_record(dict(record))
            # Expand placeholder structure
            blueprint.expand_structure(self.graph_store)
            return blueprint

    def get_all_ad_structures(
        self, exclude_action: Optional[ActionDesignatorType] = None
    ) -> List[ADStructuralBlueprint]:
        """
        Retrieve structural blueprints for all ActionDesignators.

        Used for S1 leave-one-out to get all sibling structures.
        """
        cypher = BlueprintCypherQueries.list_all_outer_skeletons()

        with self.driver.session(database=self.database) as session:
            result = session.run(cypher)

            blueprints = []
            for record in result:
                blueprint = ADStructuralBlueprint.from_graph_record(dict(record))

                # Exclude the target action if specified
                if (
                    exclude_action
                    and exclude_action.value in blueprint.outer_class_name
                ):
                    continue

                # Expand structure for each blueprint
                blueprint.expand_structure(self.graph_store)
                blueprints.append(blueprint)

            return blueprints


class DesignatorContextRetriever:
    """
    Retrieves designator-related framework components with hybrid ranking.

    Used in S2 experiment to augment generation with Motion/Object/Location
    designators and framework utilities.

    Implements per-component retrieval with keyword-based filtering and
    hybrid scoring (semantic similarity + keyword overlap).
    """

    def __init__(self, driver: Driver, database: str = "neo4j"):
        self.driver = driver
        self.database = database

        # Use cached model to avoid reloading
        from src._global.embedding.service import get_cached_model
        from src._global.constants.models import EmbeddingModel

        self.sentence_model = get_cached_model(EmbeddingModel.SENTENCE_MPNET.value)

    def retrieve_for_component(
        self,
        target_action: ActionDesignatorType,
        component: GenerationComponent,
        sibling_keywords: List[str],
        query_text: str,
        query_embedding: Optional[List[float]] = None,
        top_k: int = 20,  # Top 20 framework components
        score_threshold: float = 0.60,
        semantic_weight: float = 0.5,
        fulltext_weight: float = 0.3,
        keyword_weight: float = 0.2,
    ) -> List[RetrievedNode]:
        """
        Retrieve framework components for S2 using hybrid search.

        Simplified hybrid ranking (semantic + fulltext + keyword):
        1. Vector search for semantic similarity (description embeddings)
        2. Fulltext search for term matching (Lucene TF-IDF)
        3. Keyword overlap from siblings + action name
        4. Filter by node type and exclusion (no complex path traversal)

        Includes:
        - Motion/Object/Location designator classes and methods
        - ORM classes (orm/action_designator.py, etc.)
        - Parent ActionDesignatorDescription.Action methods
        - Framework utilities (poses, quaternions, transforms)

        Args:
            target_action: ActionDesignatorType to exclude
            component: Which component is being generated
            sibling_keywords: Keywords extracted from sibling methods
            query_text: Query for semantic/fulltext search (action description + method)
            query_embedding: Pre-computed embedding for query_text
            top_k: Number of results to return (default 20)
            score_threshold: Minimum hybrid score to include (default 0.60)
            semantic_weight: Weight for semantic similarity (default 0.5)
            fulltext_weight: Weight for fulltext matching (default 0.3)
            keyword_weight: Weight for keyword overlap (default 0.2)

        Returns:
            List of RetrievedNode objects ranked by hybrid score
        """
        import time

        start_time = time.time()

        # Augment keywords with action name (e.g., "PickUp", "Cutting")
        # This helps retrieve relevant ORM classes and method signatures
        action_name = target_action.value  # e.g., "pickup" -> use in query
        augmented_keywords = list(set(sibling_keywords + [action_name]))

        exclude_class_name = target_action.class_name()  # e.g., "PickUpAction"

        # Get query embedding if not provided
        if query_embedding is None and query_text:
            query_embedding = self.sentence_model.encode(query_text).tolist()

        # Use new hybrid method with fulltext search
        cypher = DesignatorContextQueries.get_framework_components_hybrid(
            top_k=top_k * 2,  # Retrieve more, filter by threshold
            semantic_weight=semantic_weight,
            fulltext_weight=fulltext_weight,
            keyword_weight=keyword_weight,
        )

        params = {
            "exclude_action_class": exclude_class_name,
            "query_embedding": query_embedding,
            "query_text": query_text,  # Used for fulltext search
            "keywords": augmented_keywords,  # Includes action name
            "top_k": top_k * 2,
        }

        with self.driver.session(database=self.database) as session:
            result = session.run(cypher, **params)

            nodes = []
            for record in result:
                hybrid_score = record.get("hybrid_score", 0.0)

                # Apply score threshold
                if hybrid_score < score_threshold:
                    continue

                # Extract component scores from hybrid query
                semantic_score = record.get("semantic_score")
                fulltext_score = record.get("fulltext_score")
                keyword_score = record.get("keyword_score")

                node = RetrievedNode(
                    node_id=record["node_id"],
                    name=record["name"],
                    score=hybrid_score,
                    action_type=target_action,  # Placeholder for type system
                    method_name=component.value,  # Component being generated
                    content=record["content"],
                    source_type=RetrievalSourceType.FRAMEWORK,
                    semantic_score=semantic_score,
                    fulltext_score=fulltext_score,
                    keyword_score=keyword_score,
                )
                nodes.append(node)

                # Stop at top_k after filtering
                if len(nodes) >= top_k:
                    break

        retrieval_time = (time.time() - start_time) * 1000  # Convert to ms

        print(
            f"  -> S2 Retrieved {len(nodes)} framework components for {component.value} "
            f"(threshold ≥{score_threshold:.2f}, keywords: {len(augmented_keywords)}, "
            f"query: '{query_text[:40]}...') in {retrieval_time:.2f}ms"
        )

        return nodes

    def retrieve_for_concepts(
        self,
        target_action: ActionDesignatorType,
        component: GenerationComponent,
        sibling_keywords: List[str],
        query_text: str,
        top_k_per_concept: int = 3,  # 3 nodes per concept for diversity
        final_top_k: int = 20,  # Top 20 after aggregation & deduplication
        semantic_weight: float = 0.5,
        fulltext_weight: float = 0.3,
        keyword_weight: float = 0.2,
    ) -> Tuple[Dict[str, List[RetrievedNode]], List[RetrievedNode]]:
        """
        Retrieve framework components per concept/keyword instead of bulk query.

        For each extracted keyword (e.g., "ObjectDesignatorDescription", "Arms"),
        perform a separate hybrid query to get diverse nodes.

        This prevents one dominant concept from overwhelming retrieval results.

        Args:
            target_action: ActionDesignatorType to exclude
            component: Which component is being generated
            sibling_keywords: Keywords already extracted from sibling methods
            query_text: Base query for semantic/fulltext search
            top_k_per_concept: Nodes to retrieve per keyword (default 3)
            final_top_k: Total nodes after aggregation (default 20)
            semantic_weight: Weight for semantic similarity (default 0.5)
            fulltext_weight: Weight for fulltext matching (default 0.3)
            keyword_weight: Weight for keyword overlap (default 0.2)

        Returns:
            Tuple of (nodes_by_concept dict, aggregated_nodes list)
        """
        import time

        nodes_by_concept = {}

        print(
            f"  -> Performing per-concept retrieval for {len(sibling_keywords)} concepts"
        )

        for concept in sibling_keywords:
            # Query focused on this specific concept
            concept_query = f"{query_text} {concept}"

            nodes = self._retrieve_for_single_concept(
                target_action=target_action,
                component=component,
                concept=concept,
                query_text=concept_query,
                top_k=top_k_per_concept,
                semantic_weight=semantic_weight,
                fulltext_weight=fulltext_weight,
                keyword_weight=keyword_weight,
            )

            if nodes:
                nodes_by_concept[concept] = nodes
                print(f"    - {concept}: {len(nodes)} nodes")

        # Aggregate and deduplicate across concepts
        aggregated_nodes = self._aggregate_and_rank(
            nodes_by_concept,
            final_top_k=final_top_k,
        )

        return nodes_by_concept, aggregated_nodes

    def _retrieve_for_single_concept(
        self,
        target_action: ActionDesignatorType,
        component: GenerationComponent,
        concept: str,
        query_text: str,
        top_k: int = 5,
        semantic_weight: float = 0.35,
        fulltext_weight: float = 0.3,
        keyword_weight: float = 0.35,
        score_threshold: float = 0.65,
    ) -> List[RetrievedNode]:
        """
        Retrieve nodes for a single concept/keyword.

        Identical to retrieve_for_component() but focused on one concept.
        """
        import time

        start_time = time.time()

        exclude_class_name = target_action.class_name()

        # Get query embedding
        query_embedding = self.sentence_model.encode(query_text).tolist()

        # Same hybrid query as before
        cypher = DesignatorContextQueries.get_framework_components_hybrid(
            top_k=top_k * 2,
            semantic_weight=semantic_weight,
            fulltext_weight=fulltext_weight,
            keyword_weight=keyword_weight,
        )

        params = {
            "exclude_action_class": exclude_class_name,
            "query_embedding": query_embedding,
            "query_text": query_text,
            "keywords": [concept],  # Single concept only!
            "top_k": top_k * 2,
        }

        with self.driver.session(database=self.database) as session:
            result = session.run(cypher, **params)

            nodes = []
            for record in result:
                hybrid_score = record.get("hybrid_score", 0.0)

                if hybrid_score < score_threshold:
                    continue

                node = RetrievedNode(
                    node_id=record["node_id"],
                    name=record["name"],
                    score=hybrid_score,
                    action_type=target_action,
                    method_name=component.value,
                    content=record["content"],
                    source_type=RetrievalSourceType.FRAMEWORK,
                    semantic_score=record.get("semantic_score"),
                    fulltext_score=record.get("fulltext_score"),
                    keyword_score=record.get("keyword_score"),
                    concept=concept,  # NEW: Track which concept this came from
                )
                nodes.append(node)

                if len(nodes) >= top_k:
                    break

        return nodes

    def _aggregate_and_rank(
        self,
        nodes_by_concept: Dict[str, List[RetrievedNode]],
        final_top_k: int = 15,
    ) -> List[RetrievedNode]:
        """
        Aggregate nodes from all concepts, deduplicate, and rank by score.

        Deduplication: If same node appears in multiple concepts, keep highest score.
        """
        node_dict = {}  # node_id -> RetrievedNode

        for concept, nodes in nodes_by_concept.items():
            for node in nodes:
                if node.node_id not in node_dict:
                    node_dict[node.node_id] = node
                else:
                    # Keep node with higher score
                    if node.score > node_dict[node.node_id].score:
                        node_dict[node.node_id] = node

        # Sort by score and take top-k
        aggregated = sorted(node_dict.values(), key=lambda n: n.score, reverse=True)

        total_retrieved = sum(len(nodes) for nodes in nodes_by_concept.values())
        print(
            f"  -> Aggregated {len(aggregated)} unique nodes (from {total_retrieved} total)"
        )

        return aggregated[:final_top_k]

    def extract_keywords_from_sibling_nodes(self, node_ids: List[str]) -> List[str]:
        """
        Extract unique keywords from sibling node IDs.

        Filters out ActionDesignator class names to focus on framework components.

        Args:
            node_ids: List of node IDs from sibling retrieval

        Returns:
            List of unique framework-relevant keywords (excluding AD class names)
        """
        if not node_ids:
            return []

        cypher = DesignatorContextQueries.extract_keywords_from_nodes(node_ids)

        with self.driver.session(database=self.database) as session:
            result = session.run(cypher, node_ids=node_ids)

            all_keywords = set()
            for record in result:
                keywords_str = record["keywords"]
                if keywords_str:
                    # Keywords are stored as JSON string list in graph
                    import json

                    try:
                        keywords = json.loads(keywords_str)
                        all_keywords.update(keywords)
                    except json.JSONDecodeError:
                        # Fallback: split by common delimiters
                        keywords = (
                            keywords_str.replace("[", "")
                            .replace("]", "")
                            .replace('"', "")
                            .split(",")
                        )
                        all_keywords.update(k.strip() for k in keywords if k.strip())

        # Filter out ActionDesignator class names
        ad_class_names = {ad.class_name() for ad in ActionDesignatorType}
        filtered_keywords = [
            kw
            for kw in all_keywords
            if kw not in ad_class_names and not kw.endswith("Action")
        ]

        return filtered_keywords


class SiblingRetriever:
    """Retrieves sibling AD methods from the knowledge graph."""

    def __init__(self, driver: Driver, database: str = "neo4j"):
        self.driver = driver
        self.database = database

    def get_equiv_ad_methods(
        self,
        exclude_action: ActionDesignatorType,
        method_name: str,
    ) -> List[Tuple[ActionDesignatorType, str, str, float]]:
        """
        Retrieve all other implementations of `method_name` from sibling ADs,
        **except** from `exclude_action`.

        Constrains to classes inheriting from ActionDesignatorDescription to avoid
        picking up methods from wrong class hierarchies (e.g., ORM Action classes).

        * other ways to retrieve the AD classes **do exist**, but this is simple and
          effective for our use case.

        Returns: List of (ActionDesignatorType, node_id, method_code, score=1.0)
        """
        exclude_name = exclude_action.value

        cypher = """
        MATCH (parent:CLASS)<-[:INHERITS_FROM]-(cls:CLASS)-[:DEFINES*..]->(m:METHOD)
        WHERE m.name CONTAINS $method_name
        AND parent.name = 'ActionDesignatorDescription'
        AND NOT cls.name CONTAINS $exclude_name
        AND m.content IS NOT NULL
        AND NOT m.content CONTAINS 'raise NotImplementedError'
        RETURN cls.name AS class_name, m.id AS node_id, m.content AS method_code
        ORDER BY cls.name
        """

        with self.driver.session(database=self.database) as session:
            result = session.run(
                cypher, method_name=method_name, exclude_name=exclude_name
            )

            siblings = []
            seen_classes = set()

            for record in result:
                class_name = record["class_name"]
                if class_name in seen_classes:
                    continue
                seen_classes.add(class_name)

                ad_type = ActionDesignatorType.from_class_name(class_name)

                if ad_type:
                    siblings.append(
                        (
                            ad_type,
                            record["node_id"] or f"{class_name}.{method_name}",
                            record["method_code"],
                            1.0,  # generic Graph retrieval score ~ 1.0 for now
                        )
                    )

            return siblings

    def _extract_dataclass_attributes(self, class_code: str) -> str:
        """
        Extract dataclass attribute definitions from a class.

        Looks for lines between the class declaration and first method definition
        that contain type annotations.
        """
        lines = class_code.split("\n")
        attribute_lines = []
        in_class_body = False
        in_docstring = False
        docstring_char = None

        for line in lines:
            stripped = line.strip()

            # Skip class declaration line
            if stripped.startswith("class ") and ":" in stripped:
                in_class_body = True
                continue

            if not in_class_body:
                continue

            # Track docstrings
            if not in_docstring:
                if stripped.startswith('"""') or stripped.startswith("'''"):
                    docstring_char = stripped[:3]
                    in_docstring = (
                        not stripped.endswith(docstring_char) or len(stripped) == 3
                    )
                    attribute_lines.append(line)
                    continue
            else:
                attribute_lines.append(line)
                if stripped.endswith(docstring_char):
                    in_docstring = False
                continue

            # Stop at first method definition
            if stripped.startswith("def ") or stripped.startswith("@"):
                break

            # Include type annotations and field definitions
            if ":" in stripped or stripped.startswith("#"):
                attribute_lines.append(line)

        return "\n".join(attribute_lines).strip()


class MethodImplementationRetriever:
    """
    Retrieves method implementations from similar ActionDesignators.

    Used to provide concrete examples of how methods like __init__, ground,
    __iter__, perform, etc. are implemented in existing action designators.

    This prevents stub implementations by showing actual working code.
    """

    def __init__(self, driver: Driver, database: str = "neo4j"):
        self.driver = driver
        self.database = database

    def get_method_implementations(
        self,
        method_names: List[str],
        exclude_action: Optional[str] = None,
        examples_per_method: int = 3,
    ) -> Dict[str, List[Dict]]:
        """
        Retrieve implementation examples for specific methods.

        Args:
            method_names: List of method names to retrieve (e.g., ['__init__', 'ground'])
            exclude_action: ActionDesignator class name to exclude (target action)
            examples_per_method: Max examples per method (default 3)

        Returns:
            Dict mapping method_name -> List[{class_name, code, description}]
        """
        results = {}

        for method_name in method_names:
            results[method_name] = self._retrieve_method_examples(
                method_name, exclude_action, examples_per_method
            )

        return results

    def _retrieve_method_examples(
        self, method_name: str, exclude_action: Optional[str], limit: int
    ) -> List[Dict]:
        """
        Retrieve examples for a single method.

        Query strategy:
        1. Find METHOD nodes matching method_name
        2. Traverse to parent CLASS (ActionDesignator)
        3. Exclude target action
        4. Return method code + parent class name
        """
        # Handle nested method names (e.g., "Action.perform" -> just "perform")
        base_method_name = method_name.split(".")[-1]

        # Query to find method implementations in ActionDesignators
        cypher = """
        MATCH (c:CLASS)-[:DEFINES]->(m:METHOD)
        WHERE m.name ENDS WITH $method_name
          AND c.name CONTAINS 'Action'
          AND c.type = 'class'
          AND m.content IS NOT NULL
          AND NOT m.content CONTAINS 'raise NotImplementedError'
          AND ($exclude_action IS NULL OR NOT c.name CONTAINS $exclude_action)
        RETURN
            c.name AS class_name,
            m.name AS method_full_name,
            m.content AS method_code,
            m.description AS method_description,
            c.description AS class_description
        LIMIT $limit
        """

        params = {
            "method_name": base_method_name,
            "exclude_action": exclude_action,
            "limit": limit,
        }

        examples = []
        with self.driver.session(database=self.database) as session:
            result = session.run(cypher, **params)

            for record in result:
                examples.append(
                    {
                        "class_name": record.get("class_name", "Unknown"),
                        "method_full_name": record.get("method_full_name", ""),
                        "code": record.get("method_code", ""),
                        "description": record.get(
                            "method_description", record.get("class_description", "")
                        ),
                    }
                )

        return examples
