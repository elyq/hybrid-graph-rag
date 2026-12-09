"""
Dynamic API signature resolution from knowledge graph.

Retrieves exact signatures, imports, and usage patterns for framework classes
to eliminate hardcoded assumptions about API structure.

Key Features:
- Query graph for exact __init__ signatures
- Resolve parent class structure (ActionDesignatorDescription)
- Find correct ORM classes
- Extract usage patterns from code examples
- Build accurate import statements
"""

__author__ = ["Janne Elias Gorsolke"]

import logging
from typing import Dict, List, Optional, Tuple, Set
from dataclasses import dataclass, field
import re
import ast
from neo4j import Driver

logger = logging.getLogger(__name__)


@dataclass
class ParameterInfo:
    """Parameter information from method signature."""

    name: str
    type_hint: Optional[str] = None
    default: Optional[str] = None
    is_required: bool = True


@dataclass
class APISignature:
    """Resolved API signature with full context."""

    name: str
    type: str  # 'class', 'method', 'function'
    full_name: str  # e.g., 'PlaceMotion' or 'ActionDesignatorDescription.Action'
    import_path: str  # e.g., 'pycram.designators.motion_designator'
    description: str
    parameters: List[ParameterInfo] = field(default_factory=list)
    parent_class: Optional[str] = None
    code_snippet: Optional[str] = None
    usage_examples: List[str] = field(default_factory=list)
    related_apis: List[str] = field(default_factory=list)

    @property
    def signature_string(self) -> str:
        """Generate full signature string."""
        if not self.parameters:
            return f"{self.name}()"

        params = []
        for p in self.parameters:
            if p.name in ("self", "cls"):
                continue
            param_str = p.name
            if p.type_hint:
                param_str += f": {p.type_hint}"
            if p.default:
                param_str += f" = {p.default}"
            params.append(param_str)

        return f"{self.name}({', '.join(params)})"

    @property
    def import_statement(self) -> str:
        """Generate import statement."""
        if not self.import_path:
            return f"# UNKNOWN IMPORT: {self.name}"
        return f"from {self.import_path} import {self.name}"


@dataclass
class ResolvedAPIs:
    """Collection of resolved APIs with full context."""

    parent_class: Optional[APISignature] = None
    parent_action_class: Optional[APISignature] = None  # Inner Action class
    motion_designators: Dict[str, APISignature] = field(default_factory=dict)
    orm_classes: Dict[str, APISignature] = field(default_factory=dict)
    helper_classes: Dict[str, APISignature] = field(default_factory=dict)
    decorators: Dict[str, APISignature] = field(default_factory=dict)
    all_apis: Dict[str, APISignature] = field(default_factory=dict)

    @property
    def import_statements(self) -> List[str]:
        """Generate all import statements."""
        imports = set()

        for api in self.all_apis.values():
            if api.import_path:
                imports.add(api.import_statement)

        return sorted(imports)


class APIResolver:
    """Resolve API signatures from knowledge graph dynamically."""

    def __init__(self, driver: Driver, database: str = "neo4j"):
        self.driver = driver
        self.database = database
        self._cache: Dict[str, APISignature] = {}

    def resolve_apis_for_action(
        self,
        action_name: str,
        verified_apis: Dict[str, List[Dict]],
        pattern_analysis: Optional[Dict] = None,
    ) -> ResolvedAPIs:
        """
        Resolve all APIs needed for action generation with exact signatures.

        Args:
            action_name: Target action to generate
            verified_apis: Pre-verified API names from graph
            pattern_analysis: Optional pattern analysis from reference

        Returns:
            ResolvedAPIs with full signatures and import paths
        """
        logger.info(f"[API Resolver] Resolving signatures for {action_name}...")

        resolved = ResolvedAPIs()

        # 1. CRITICAL: Resolve parent class structure
        logger.info("  → Resolving ActionDesignatorDescription...")
        parent = self._resolve_parent_class()
        if parent:
            resolved.parent_class = parent
            resolved.all_apis[parent.name] = parent
            logger.info(f"    ✓ Parent: {parent.signature_string}")

        # 2. Resolve inner Action class
        logger.info("  → Resolving ActionDesignatorDescription.Action...")
        parent_action = self._resolve_parent_action_class()
        if parent_action:
            resolved.parent_action_class = parent_action
            resolved.all_apis[parent_action.full_name] = parent_action
            logger.info(f"    ✓ Inner Action: {parent_action.signature_string}")

        # 3. Resolve motion designators
        logger.info("  → Resolving motion designators...")
        classes_dict = verified_apis.get("classes", {})
        for cls_name, cls_info in classes_dict.items():
            if cls_info and "Motion" in cls_name:
                sig = self._resolve_class_signature(cls_name)
                if sig:
                    resolved.motion_designators[cls_name] = sig
                    resolved.all_apis[cls_name] = sig
                    logger.info(f"    ✓ {cls_name}: {sig.signature_string}")

        # 4. Resolve ORM classes
        logger.info("  → Resolving ORM classes...")
        orm_classes = self._resolve_orm_classes(action_name)
        for orm_name, orm_sig in orm_classes.items():
            resolved.orm_classes[orm_name] = orm_sig
            resolved.all_apis[orm_name] = orm_sig
            logger.info(f"    ✓ {orm_name}: {orm_sig.signature_string}")

        # 5. Resolve helper classes
        logger.info("  → Resolving helper classes...")
        for cls_name, cls_info in classes_dict.items():
            if (
                cls_info
                and cls_name not in resolved.all_apis
                and "Motion" not in cls_name
            ):
                sig = self._resolve_class_signature(cls_name)
                if sig:
                    resolved.helper_classes[cls_name] = sig
                    resolved.all_apis[cls_name] = sig
                    logger.info(f"    ✓ {cls_name}: {sig.signature_string}")

        # 6. Resolve decorators
        logger.info("  → Resolving decorators...")
        decorator_sig = self._resolve_decorator("with_tree")
        if decorator_sig:
            resolved.decorators["with_tree"] = decorator_sig
            resolved.all_apis["with_tree"] = decorator_sig
            logger.info(f"    ✓ @with_tree")

        logger.info(f"[API Resolver] Resolved {len(resolved.all_apis)} APIs")
        return resolved

    def ground_encountered_class(self, class_name: str) -> Optional[APISignature]:
        """
        Ground a class encountered during generation.
        Query graph for its signature if not already resolved.
        """
        if class_name in self._cache:
            return self._cache[class_name]

        logger.debug(f"  [Grounding] {class_name}...")
        sig = self._resolve_class_signature(class_name)
        if sig:
            self._cache[class_name] = sig
        return sig

    def _resolve_parent_class(self) -> Optional[APISignature]:
        """Resolve ActionDesignatorDescription with its structure."""
        query = """
        MATCH (c:CLASS)
        WHERE c.name = 'ActionDesignatorDescription'
          OR c.name ENDS WITH '.ActionDesignatorDescription'
        OPTIONAL MATCH (c)-[:DEFINES]->(m:METHOD)
        WHERE m.name CONTAINS '__init__'
        OPTIONAL MATCH (c)-[:BELONGS_TO]->(mod:MODULE)
        OPTIONAL MATCH (ex:CODEEXAMPLE)-[:DEMONSTRATES]->(c)
        RETURN c,
               collect(DISTINCT m.content)[0] as init_code,
               mod.content as module_path,
               collect(DISTINCT ex.content) as examples
        LIMIT 1
        """

        try:
            with self.driver.session(database=self.database) as session:
                result = session.run(query)
                record = result.single()

                if not record:
                    logger.warning("ActionDesignatorDescription not found in graph!")
                    return None

                # Debug: Log record type and keys
                logger.debug(
                    f"Record type: {type(record)}, keys: {list(record.keys()) if hasattr(record, 'keys') else 'N/A'}"
                )

                # Access Neo4j node properties correctly
                class_node = dict(record["c"]) if record["c"] else {}
                logger.debug(f"class_node type: {type(class_node)}")

                init_code = record.get("init_code")
                logger.debug(f"init_code type: {type(init_code)}")

                module_path = record.get("module_path")
                logger.debug(f"module_path type: {type(module_path)}")

                examples = record.get("examples", [])
                logger.debug(f"examples type: {type(examples)}, value: {examples}")

                # Ensure examples is a list
                if not isinstance(examples, list):
                    examples = [examples] if examples else []

                # Parse __init__ parameters
                parameters = []
                if init_code:
                    parameters = self._parse_method_signature(init_code)

                return APISignature(
                    name="ActionDesignatorDescription",
                    type="class",
                    full_name="ActionDesignatorDescription",
                    import_path=module_path or "pycram.designators.action_designator",
                    description=class_node.get("description", ""),
                    parameters=parameters,
                    code_snippet=class_node.get("content"),
                    usage_examples=examples[:3] if examples else [],
                )
        except Exception as e:
            logger.error(f"Error resolving parent class: {e}")
            logger.error(f"Error type: {type(e).__name__}")
            import traceback

            logger.error(f"Traceback:\n{traceback.format_exc()}")
            return None

    def _resolve_parent_action_class(self) -> Optional[APISignature]:
        """Resolve ActionDesignatorDescription.Action inner class."""
        query = """
        MATCH (c:CLASS)
        WHERE c.name ENDS WITH 'ActionDesignatorDescription.Action'
        OPTIONAL MATCH (c)-[:DEFINES]->(m:METHOD)
        WHERE m.name CONTAINS '__init__'
        OPTIONAL MATCH (parent:CLASS)-[:DEFINES]->(c)
        RETURN c,
               collect(DISTINCT m.content)[0] as init_code,
               parent.name as parent_name,
               c.content as class_code
        LIMIT 1
        """

        with self.driver.session(database=self.database) as session:
            result = session.run(query)
            record = result.single()

            if not record:
                logger.warning("ActionDesignatorDescription.Action not found!")
                return None

            # Access Neo4j node properties correctly
            class_node = dict(record["c"]) if record["c"] else {}
            init_code = record.get("init_code")
            class_code = record.get("class_code")

            # Parse structure from class code
            parameters = []
            if init_code:
                parameters = self._parse_method_signature(init_code)

            return APISignature(
                name="Action",
                type="class",
                full_name="ActionDesignatorDescription.Action",
                import_path="pycram.designators.action_designator",
                description=class_node.get("description", ""),
                parameters=parameters,
                parent_class="ActionDesignatorDescription",
                code_snippet=class_code,
            )

    def _resolve_class_signature(self, class_name: str) -> Optional[APISignature]:
        """Resolve exact signature for any class."""
        query = """
        MATCH (c:CLASS)
        WHERE c.name = $class_name
          OR c.name ENDS WITH $class_suffix
        OPTIONAL MATCH (c)-[:DEFINES]->(init:METHOD)
        WHERE init.name CONTAINS '__init__'
        OPTIONAL MATCH (c)-[:BELONGS_TO]->(mod:MODULE)
        OPTIONAL MATCH (ex:CODEEXAMPLE)-[:DEMONSTRATES]->(c)
        OPTIONAL MATCH (c)-[:INHERITS_FROM]->(parent:CLASS)
        RETURN c,
               init.content as init_code,
               mod.content as module_path,
               collect(DISTINCT ex.content) as examples,
               parent.name as parent_name
        LIMIT 1
        """

        with self.driver.session(database=self.database) as session:
            result = session.run(
                query, class_name=class_name, class_suffix=f".{class_name}"
            )
            record = result.single()

            if not record:
                logger.debug(f"    Class {class_name} not found in graph")
                return None

            # Access Neo4j node properties correctly
            class_node = dict(record["c"]) if record["c"] else {}
            init_code = record.get("init_code")
            module_path = record.get("module_path")
            examples = record.get("examples", [])
            parent_name = record.get("parent_name")

            # Ensure examples is a list
            if not isinstance(examples, list):
                examples = [examples] if examples else []

            # Parse __init__ signature
            parameters = []
            if init_code:
                parameters = self._parse_method_signature(init_code)

            # Infer module if missing
            if not module_path:
                module_path = self._infer_module_path(class_name)

            return APISignature(
                name=class_name,
                type="class",
                full_name=class_node.get("name", class_name),
                import_path=module_path,
                description=class_node.get("description", ""),
                parameters=parameters,
                parent_class=parent_name,
                code_snippet=class_node.get("content"),
                usage_examples=examples[:2] if examples else [],
            )

    def _resolve_orm_classes(self, action_name: str) -> Dict[str, APISignature]:
        """Find correct ORM class for action."""
        # Extract action prefix (e.g., "Close" from "CloseAction")
        action_prefix = action_name.replace("Action", "")

        query = """
        MATCH (c:CLASS)
        WHERE c.name CONTAINS 'ORM'
          AND (c.name CONTAINS $action_prefix OR c.name = 'ORMAction')
        OPTIONAL MATCH (c)-[:DEFINES]->(init:METHOD)
        WHERE init.name CONTAINS '__init__'
        OPTIONAL MATCH (c)-[:BELONGS_TO]->(mod:MODULE)
        RETURN c,
               init.content as init_code,
               mod.content as module_path
        ORDER BY
          CASE
            WHEN c.name CONTAINS $action_prefix THEN 0
            ELSE 1
          END
        LIMIT 2
        """

        orm_classes = {}
        with self.driver.session(database=self.database) as session:
            result = session.run(query, action_prefix=action_prefix)

            for record in result:
                # Access Neo4j node properties correctly
                class_node = dict(record["c"]) if record["c"] else {}
                init_code = record.get("init_code")
                module_path = record.get("module_path")

                parameters = []
                if init_code:
                    parameters = self._parse_method_signature(init_code)

                orm_name = class_node.get("name", "ORMAction")
                orm_classes[orm_name] = APISignature(
                    name=orm_name,
                    type="class",
                    full_name=orm_name,
                    import_path=module_path or "pycram.orm.action_designator",
                    description=class_node.get("description", ""),
                    parameters=parameters,
                    code_snippet=class_node.get("content"),
                )

        return orm_classes

    def _resolve_decorator(self, decorator_name: str) -> Optional[APISignature]:
        """Resolve decorator signature."""
        query = """
        MATCH (f:FUNCTION)
        WHERE f.name = $decorator_name
        OPTIONAL MATCH (f)-[:BELONGS_TO]->(mod:MODULE)
        RETURN f, mod.content as module_path
        LIMIT 1
        """

        with self.driver.session(database=self.database) as session:
            result = session.run(query, decorator_name=decorator_name)
            record = result.single()

            if not record:
                return None

            # Access Neo4j node properties correctly
            func_node = dict(record["f"]) if record["f"] else {}
            module_path = record.get("module_path")

            return APISignature(
                name=decorator_name,
                type="decorator",
                full_name=decorator_name,
                import_path=module_path or "pycram",
                description=func_node.get("description", ""),
                code_snippet=func_node.get("content"),
            )

    def _parse_method_signature(self, code: str) -> List[ParameterInfo]:
        """Parse method signature from code to extract parameters."""
        try:
            tree = ast.parse(code)
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    return self._extract_parameters_from_ast(node)
        except:
            # Fallback to regex parsing
            return self._parse_signature_regex(code)

        return []

    def _extract_parameters_from_ast(
        self, func_node: ast.FunctionDef
    ) -> List[ParameterInfo]:
        """Extract parameters from AST FunctionDef node."""
        parameters = []

        for arg in func_node.args.args:
            param_name = arg.arg

            # Get type hint
            type_hint = None
            if arg.annotation:
                type_hint = ast.unparse(arg.annotation)

            # Check defaults
            default = None
            default_offset = len(func_node.args.args) - len(func_node.args.defaults)
            arg_index = func_node.args.args.index(arg)
            if arg_index >= default_offset:
                default_index = arg_index - default_offset
                default = ast.unparse(func_node.args.defaults[default_index])

            is_required = default is None and param_name not in ("self", "cls")

            parameters.append(
                ParameterInfo(
                    name=param_name,
                    type_hint=type_hint,
                    default=default,
                    is_required=is_required,
                )
            )

        return parameters

    def _parse_signature_regex(self, code: str) -> List[ParameterInfo]:
        """Fallback regex-based signature parsing."""
        # Extract function signature
        match = re.search(r"def\s+\w+\s*\((.*?)\)", code, re.DOTALL)
        if not match:
            return []

        params_str = match.group(1)
        parameters = []

        # Split by comma (simple approach)
        for param in params_str.split(","):
            param = param.strip()
            if not param or param in ("self", "cls"):
                continue

            # Parse name, type, default
            name = param.split(":")[0].split("=")[0].strip()

            type_hint = None
            if ":" in param:
                type_part = param.split(":")[1].split("=")[0].strip()
                type_hint = type_part

            default = None
            if "=" in param:
                default = param.split("=")[1].strip()

            parameters.append(
                ParameterInfo(
                    name=name,
                    type_hint=type_hint,
                    default=default,
                    is_required=default is None,
                )
            )

        return parameters

    def _infer_module_path(self, class_name: str) -> str:
        """Infer module path from class name."""
        if "Motion" in class_name:
            return "pycram.designators.motion_designator"
        elif "ORM" in class_name:
            return "pycram.orm.action_designator"
        elif "Object" in class_name or "Designator" in class_name:
            return "pycram.designators.object_designator"
        else:
            return "pycram"
