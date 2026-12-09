# """
# Graph Reasoning Tools: Structured Knowledge Retrieval

# Provides explicit query tools for the LLM to request specific knowledge
# from the graph database in a "tool calling" manner.

# Each tool maps a semantic intent to a concrete Cypher query.
# """

# __author__ = ["Janne Elias Gorsolke"]
# from typing import Dict, List, Optional, Any
# from dataclasses import dataclass
# from enum import Enum
# import logging

# from neo4j import Driver


# logger = logging.getLogger("reasoning_tools")


# class QueryIntent(Enum):
#     """Enumeration of available reasoning query intents."""

#     # Structural queries
#     SIBLINGS_OF_AD = "siblings_of_ad"
#     PARENT_CLASSES = "parent_classes"
#     CHILD_METHODS = "child_methods"

#     # API existence queries
#     AVAILABLE_MOTIONS = "available_motions"
#     AVAILABLE_DESIGNATORS = "available_designators"
#     API_SIGNATURE = "api_signature"
#     CLASS_DEFINITION = "class_definition"
#     METHOD_DEFINITION = "method_definition"

#     # Conceptual queries
#     FRAMEWORK_CONCEPT = "framework_concept"
#     USAGE_EXAMPLES = "usage_examples"
#     RELATED_CONCEPTS = "related_concepts"

#     # Implementation queries
#     METHOD_IMPLEMENTATIONS = "method_implementations"


# @dataclass
# class QueryResult:
#     """Result from a reasoning query."""

#     intent: QueryIntent
#     query_params: Dict[str, Any]
#     results: List[Dict[str, Any]]
#     success: bool
#     error: Optional[str] = None

#     def to_prompt_text(self) -> str:
#         """Format results for inclusion in LLM prompt."""
#         if not self.success:
#             return f"[ERROR] Query failed: {self.error}"

#         if not self.results:
#             return f"[EMPTY] No results for {self.intent.value}"

#         # Format based on intent type
#         if self.intent in [
#             QueryIntent.AVAILABLE_MOTIONS,
#             QueryIntent.AVAILABLE_DESIGNATORS,
#         ]:
#             return self._format_list_results()
#         elif self.intent == QueryIntent.API_SIGNATURE:
#             return self._format_signature_results()
#         elif self.intent == QueryIntent.CLASS_DEFINITION:
#             return self._format_class_definition_results()
#         elif self.intent == QueryIntent.METHOD_IMPLEMENTATIONS:
#             return self._format_method_implementation_results()
#         else:
#             return self._format_generic_results()

#     def _format_blueprint_results(self) -> str:
#         """Format blueprint pattern results."""
#         lines = ["**BLUEPRINT PATTERN RESULTS:**\n"]
#         for i, result in enumerate(self.results):
#             lines.append(f"\n{i+1}. {result.get('class_name', 'Unknown')}")
#             if "methods" in result:
#                 lines.append(f"   Methods: {', '.join(result['methods'])}")
#             if "pattern_type" in result:
#                 lines.append(f"   Pattern: {result['pattern_type']}")
#         return "\n".join(lines)

#     def _format_list_results(self) -> str:
#         """Format simple list results (motions, designators)."""
#         items = [r.get("name", str(r)) for r in self.results]
#         return f"**{self.intent.value.upper()}:**\n" + "\n".join(
#             f"- {item}" for item in items
#         )

#     def _format_signature_results(self) -> str:
#         """Format API signature results."""
#         lines = ["**API SIGNATURES:**\n"]
#         for result in self.results:
#             name = result.get("name", "Unknown")
#             params = result.get("parameters", [])
#             return_type = result.get("return_type", "Any")
#             lines.append(f"\n{name}({', '.join(params)}) -> {return_type}")
#             if "description" in result:
#                 lines.append(f"  {result['description']}")
#         return "\n".join(lines)

#     def _format_class_definition_results(self) -> str:
#         """Format class definition results."""
#         lines = ["**CLASS DEFINITIONS:**\n"]
#         for result in self.results:
#             lines.append(f"\nClass: {result.get('name', 'Unknown')}")
#             if "module" in result:
#                 lines.append(f"  Module: {result['module']}")
#             if "parent" in result:
#                 lines.append(f"  Inherits: {result['parent']}")
#             if "methods" in result:
#                 lines.append(f"  Methods: {', '.join(result['methods'])}")
#             if "description" in result:
#                 lines.append(f"  Description: {result['description']}")
#         return "\n".join(lines)

#     def _format_method_implementation_results(self) -> str:
#         """Format method implementation examples."""
#         lines = ["**METHOD IMPLEMENTATION EXAMPLES:**\n"]
#         for result in self.results:
#             lines.append(f"\nMethod: {result.get('method_name', 'Unknown')}")
#             lines.append(f"  From: {result.get('class_name', 'Unknown')}")
#             if "code" in result:
#                 lines.append(f"  Code:\n```python\n{result['code']}\n```")
#             if "complexity" in result:
#                 lines.append(f"  Complexity: {result['complexity']}")
#         return "\n".join(lines)

#     def _format_generic_results(self) -> str:
#         """Fallback generic formatting."""
#         lines = [f"**{self.intent.value.upper()} RESULTS:**\n"]
#         for i, result in enumerate(self.results):
#             lines.append(f"\n{i+1}. {result}")
#         return "\n".join(lines)


# class ReasoningQueryExecutor:
#     """
#     Executes structured reasoning queries against the knowledge graph.

#     Provides explicit "tool calling" interface for LLM to request
#     specific knowledge with semantic intent.
#     """

#     def __init__(self, driver: Driver, database: str = "neo4j"):
#         self.driver = driver
#         self.database = database

#     def execute_query(self, intent: QueryIntent, **params) -> QueryResult:
#         """
#         Execute a reasoning query with specified intent and parameters.

#         Args:
#             intent: The type of query to execute
#             **params: Query-specific parameters

#         Returns:
#             QueryResult with formatted results
#         """
#         try:
#             query_func = self._get_query_function(intent)
#             results = query_func(**params)
#             return QueryResult(
#                 intent=intent, query_params=params, results=results, success=True
#             )
#         except Exception as e:
#             logger.error(f"Query execution failed for {intent}: {e}")
#             return QueryResult(
#                 intent=intent,
#                 query_params=params,
#                 results=[],
#                 success=False,
#                 error=str(e),
#             )

#     def _get_query_function(self, intent: QueryIntent):
#         """Map intent to query implementation."""
#         mapping = {
#             QueryIntent.SIBLINGS_OF_AD: self._query_siblings,
#             QueryIntent.PARENT_CLASSES: self._query_parent_classes,
#             QueryIntent.CHILD_METHODS: self._query_child_methods,
#             QueryIntent.AVAILABLE_MOTIONS: self._query_available_motion_classes,
#             QueryIntent.AVAILABLE_DESIGNATORS: self._query_available_designators,
#             QueryIntent.API_SIGNATURE: self._query_api_signature,
#             QueryIntent.CLASS_DEFINITION: self._query_class_definition,
#             QueryIntent.METHOD_DEFINITION: self._query_method_definition,
#             QueryIntent.FRAMEWORK_CONCEPT: self._query_framework_concept,
#             QueryIntent.USAGE_EXAMPLES: self._query_usage_examples,
#             QueryIntent.RELATED_CONCEPTS: self._query_related_concepts,
#             QueryIntent.METHOD_IMPLEMENTATIONS: self._query_method_implementations,
#         }

#         if intent not in mapping:
#             raise ValueError(f"No query implementation for intent: {intent}")

#         return mapping[intent]

#     # ==========================================================================
#     # Query Implementations
#     # ==========================================================================

#     def _query_siblings(self, action_name: str, limit: int = 10) -> List[Dict]:
#         """Query: Get sibling ActionDesignators (only outer classes)."""
#         query = """
#         MATCH p=(m:CLASS)-[:INHERITS_FROM*1]->(base:CLASS)
#         WHERE base.name IN ['ActionDesignatorDescription']
#         RETURN DISTINCT m.name as name, m.description as description
#         LIMIT $limit
#         """

#         with self.driver.session(database=self.database) as session:
#             result = session.run(query, action_name=action_name, limit=limit)
#             return [dict(record) for record in result]

#     def _query_parent_classes(self, class_name: str) -> List[Dict]:
#         """Query: Get parent classes and their structure."""
#         query = """
#         MATCH (c:CLASS {name: $class_name})-[:INHERITS_FROM]->(parent:CLASS)
#         RETURN parent.name as name,
#                parent.description as description,
#                parent.content as content
#         """

#         with self.driver.session(database=self.database) as session:
#             result = session.run(query, class_name=class_name)
#             return [dict(record) for record in result]

#     def _query_child_methods(self, class_name: str) -> List[Dict]:
#         """Query: Get all methods defined by a class."""
#         query = """
#         MATCH (c:CLASS {name: $class_name})-[:DEFINES*..]->(m:METHOD|CLASS)
#         RETURN m.name as name,
#                m.description as description,
#                m.content as code
#         """

#         with self.driver.session(database=self.database) as session:
#             result = session.run(query, class_name=class_name)
#             return [dict(record) for record in result]

#     def _query_available_motion_classes(self) -> List[Dict]:
#         """Query: List all available Motion designator types."""
#         query = """
#         MATCH (c:CLASS)-[:INHERITS_FROM*]->(parent:CLASS {name: 'MotionDesignatorDescription'})
#         WHERE NOT c.content CONTAINS '__tablename__'
#         RETURN c.name as name, c.description as description
#         """

#         with self.driver.session(database=self.database) as session:
#             result = session.run(query)
#             return [dict(record) for record in result]

#     def _query_available_designators(self, designator_type: str) -> List[Dict]:
#         """Query: List available designators of specific type (Motion/Object/Location)."""
#         query = """
#         MATCH (c:CLASS)
#         WHERE c.name CONTAINS $designator_type
#             AND NOT c.name ENDS WITH 'Description'
#         RETURN c.name as name, c.description as description
#         """

#         with self.driver.session(database=self.database) as session:
#             result = session.run(query, designator_type=designator_type)
#             return [dict(record) for record in result]

#     def _query_api_signature(self, api_name: str) -> List[Dict]:
#         """Query: Get signature and documentation for an API."""
#         # Check CLASS, METHOD, or FUNCTION nodes
#         query = """
#         MATCH (n)
#         WHERE (n:CLASS OR n:METHOD OR n:FUNCTION)
#             AND n.name CONTAINS $api_name
#         RETURN n.name as name,
#                n.type as type,
#                n.description as description,
#                n.content as code
#         LIMIT 5
#         """

#         with self.driver.session(database=self.database) as session:
#             result = session.run(query, api_name=api_name)
#             return [dict(record) for record in result]

#     def _query_class_definition(self, class_name: str) -> List[Dict]:
#         """Query: Get full class definition with methods and parent."""
#         query = """
#         MATCH (c:CLASS {name: $class_name})
#         OPTIONAL MATCH (c)-[:INHERITS_FROM]->(parent:CLASS)
#         OPTIONAL MATCH (c)-[:DEFINES]->(m:METHOD)
#         OPTIONAL MATCH (c)-[:BELONGS_TO]->(mod:MODULE)
#         RETURN c.name as name,
#                c.description as description,
#                c.content as code,
#                parent.name as parent,
#                mod.content as module,
#                collect(DISTINCT m.name) as methods
#         """

#         with self.driver.session(database=self.database) as session:
#             result = session.run(query, class_name=class_name)
#             return [dict(record) for record in result]

#     def _query_method_definition(
#         self, method_name: str, class_context: Optional[str] = None
#     ) -> List[Dict]:
#         """Query: Get method definition with context."""
#         if class_context:
#             query = """
#             MATCH (c:CLASS {name: $class_context})-[:DEFINES]->(m:METHOD)
#             WHERE m.name CONTAINS $method_name
#             RETURN m.name as name,
#                    m.description as description,
#                    m.content as code,
#                    c.name as class_name
#             """
#             params = {"method_name": method_name, "class_context": class_context}
#         else:
#             query = """
#             MATCH (c:CLASS)-[:DEFINES]->(m:METHOD)
#             WHERE m.name CONTAINS $method_name
#             RETURN m.name as name,
#                    m.description as description,
#                    m.content as code,
#                    c.name as class_name
#             LIMIT 5
#             """
#             params = {"method_name": method_name}

#         with self.driver.session(database=self.database) as session:
#             result = session.run(query, **params)
#             return [dict(record) for record in result]

#     def _query_framework_concept(self, concept_name: str) -> List[Dict]:
#         """Query: Get framework concept explanation and relations."""
#         query = """
#         MATCH (con:CONCEPT)
#         WHERE con.name CONTAINS $concept_name
#         OPTIONAL MATCH (con)-[r:RELATES_TO]->(related:CONCEPT)
#         RETURN con.name as name,
#                con.description as description,
#                collect(DISTINCT related.name) as related_concepts
#         LIMIT 3
#         """

#         with self.driver.session(database=self.database) as session:
#             result = session.run(query, concept_name=concept_name)
#             return [dict(record) for record in result]

#     def _query_usage_examples(self, api_name: str) -> List[Dict]:
#         """Query: Get code examples demonstrating API usage."""
#         query = """
#         MATCH (api)
#         WHERE (api:CLASS OR api:METHOD OR api:FUNCTION)
#             AND api.name CONTAINS $api_name
#         MATCH (ex:CODEEXAMPLE)-[:DEMONSTRATES]->(api)
#         RETURN ex.description as description,
#                ex.content as code
#         LIMIT 5
#         """

#         with self.driver.session(database=self.database) as session:
#             result = session.run(query, api_name=api_name)
#             return [dict(record) for record in result]

#     def _query_related_concepts(self, concept_name: str, depth: int = 2) -> List[Dict]:
#         """Query: Get related concepts within depth."""
#         query = """
#         MATCH path = (start:CONCEPT)-[:RELATES_TO*1..$depth]-(related:CONCEPT)
#         WHERE start.name CONTAINS $concept_name
#         RETURN DISTINCT related.name as name,
#                related.description as description,
#                length(path) as distance
#         ORDER BY distance
#         LIMIT 10
#         """

#         with self.driver.session(database=self.database) as session:
#             result = session.run(query, concept_name=concept_name, depth=depth)
#             return [dict(record) for record in result]

#     def _query_method_implementations(
#         self, method_name: str, exclude_action: Optional[str] = None, limit: int = 5
#     ) -> List[Dict]:
#         """Query: Get implementations of specific method from different classes."""
#         query = """
#         MATCH (c:CLASS)-[:DEFINES]->(m:METHOD)
#         WHERE m.name CONTAINS $method_name
#             AND c.name CONTAINS 'Action'
#             AND ($exclude_action IS NULL OR c.name <> $exclude_action)
#         RETURN c.name as class_name,
#                m.name as method_name,
#                m.content as code,
#                m.description as description
#         LIMIT $limit
#         """

#         with self.driver.session(database=self.database) as session:
#             result = session.run(
#                 query,
#                 method_name=method_name,
#                 exclude_action=exclude_action,
#                 limit=limit,
#             )
#             return [dict(record) for record in result]


# # ==============================================================================
# # Convenience Functions for Common Query Patterns
# # ==============================================================================


# def get_framework_overview(executor: ReasoningQueryExecutor) -> Dict[str, QueryResult]:
#     """
#     Execute a set of overview queries to understand framework structure.

#     Returns dict mapping query name to QueryResult.
#     """
#     queries = {
#         "available_motions": (QueryIntent.AVAILABLE_MOTIONS, {}),
#         "available_object_designators": (
#             QueryIntent.AVAILABLE_DESIGNATORS,
#             {"designator_type": "Object"},
#         ),
#         "available_location_designators": (
#             QueryIntent.AVAILABLE_DESIGNATORS,
#             {"designator_type": "Location"},
#         ),
#     }

#     results = {}
#     for name, (intent, params) in queries.items():
#         results[name] = executor.execute_query(intent, **params)

#     return results


# def get_api_details(
#     executor: ReasoningQueryExecutor, api_names: List[str]
# ) -> Dict[str, QueryResult]:
#     """
#     Get detailed information for multiple APIs.

#     Returns dict mapping API name to QueryResult.
#     """
#     results = {}
#     for api_name in api_names:
#         # Try class definition first
#         class_result = executor.execute_query(
#             QueryIntent.CLASS_DEFINITION, class_name=api_name
#         )
#         if class_result.success and class_result.results:
#             results[api_name] = class_result
#         else:
#             # Fall back to signature query
#             sig_result = executor.execute_query(
#                 QueryIntent.API_SIGNATURE, api_name=api_name
#             )
#             results[api_name] = sig_result

#     return results


# def get_method_guidance(
#     executor: ReasoningQueryExecutor,
#     method_names: List[str],
#     exclude_action: Optional[str] = None,
# ) -> Dict[str, QueryResult]:
#     """
#     Get implementation examples for multiple methods.

#     Returns dict mapping method name to QueryResult.
#     """
#     results = {}
#     for method_name in method_names:
#         results[method_name] = executor.execute_query(
#             QueryIntent.METHOD_IMPLEMENTATIONS,
#             method_name=method_name,
#             exclude_action=exclude_action,
#             limit=3,
#         )

#     return results
