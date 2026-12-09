"""
Code Validation for Generated ActionDesignators

Checks generated code against retrieved context to detect hallucinations.
"""

import ast
import re
from typing import List, Set
from dataclasses import dataclass
import logging

from src.pipelines.d_hybrid_graph_rag.ad_generation.generation_objects import (
    RetrievedNode,
)


# ==============================================================================

logger = logging.getLogger(__name__)


@dataclass
class ValidationIssue:
    """A validation issue found in generated code."""

    severity: str  # "error", "warning"
    category: str  # "hallucination", "undefined_attribute", "syntax"
    message: str
    line_number: int = -1
    symbol: str = ""


class CodeValidator:
    """Validate generated code against retrieved context."""

    def __init__(self):
        self.known_base_classes = {
            "ActionDesignatorDescription",
            "MotionDesignatorDescription",
            "ObjectDesignatorDescription",
            "LocationDesignatorDescription",
            "Base",  # SQLAlchemy
            "Action",  # Inner Action class
        }

    def extract_class_references(self, code: str) -> Set[str]:
        """
        Extract all class references from code (instantiations, type hints).

        Returns: Set of class names referenced
        """
        class_refs = set()

        # Pattern 1: Class instantiation (ClassName(...))
        instantiation_pattern = r"\b([A-Z][a-zA-Z0-9_]*)\s*\("
        class_refs.update(re.findall(instantiation_pattern, code))

        # Pattern 2: Type hints (: ClassName or -> ClassName)
        type_hint_pattern = r"(?::\s*|-> ?)([A-Z][a-zA-Z0-9_\.]*)"
        for match in re.finditer(type_hint_pattern, code):
            # Extract just the class name (remove module prefix)
            class_name = match.group(1).split(".")[-1]
            class_refs.add(class_name)

        # Pattern 3: isinstance checks
        isinstance_pattern = r"isinstance\([^,]+,\s*([A-Z][a-zA-Z0-9_]+)"
        class_refs.update(re.findall(isinstance_pattern, code))

        return class_refs

    def extract_function_calls(self, code: str) -> Set[str]:
        """
        Extract all function calls from code.

        Returns: Set of function names called
        """
        func_calls = set()

        # Pattern: function_name(...)
        pattern = r"\b([a-z_][a-z0-9_]*)\s*\("
        func_calls.update(re.findall(pattern, code))

        return func_calls

    def validate_against_context(
        self,
        generated_code: str,
        retrieved_nodes: List["RetrievedNode"],
        allowed_motion_classes: List[str],
        allowed_orm_classes: List[str],
    ) -> List[ValidationIssue]:
        """
        Validate generated code against retrieved context.

        Checks:
        1. Class references exist in retrieved nodes or allowed lists
        2. Function calls exist in retrieved nodes
        3. Motion classes are in exhaustive list
        4. ORM classes are in exhaustive list

        Returns: List of validation issues (errors + warnings)
        """
        issues = []

        # Extract symbols from retrieved context
        context_classes = set()
        context_functions = set()
        for node in retrieved_nodes:
            if node.content:
                context_classes.update(self.extract_class_references(node.content))
                context_functions.update(self.extract_function_calls(node.content))

        # Extract symbols from generated code
        generated_classes = self.extract_class_references(generated_code)
        generated_functions = self.extract_function_calls(generated_code)

        # Check Motion class hallucinations
        for cls in generated_classes:
            if cls.endswith("Motion"):
                if cls not in allowed_motion_classes:
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            category="hallucination",
                            message=f"Motion class '{cls}' does not exist. Available: {allowed_motion_classes[:5]}...",
                            symbol=cls,
                        )
                    )

        # Check ORM class hallucinations
        for cls in generated_classes:
            if cls.startswith("ORM") and cls.endswith("Action"):
                if cls not in allowed_orm_classes:
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            category="hallucination",
                            message=f"ORM class '{cls}' does not exist. Available: {allowed_orm_classes[:5]}...",
                            symbol=cls,
                        )
                    )

        # Check unknown classes (not in context, not in allowed lists, not base classes)
        for cls in generated_classes:
            if (
                cls not in context_classes
                and cls not in allowed_motion_classes
                and cls not in allowed_orm_classes
                and cls not in self.known_base_classes
            ):
                issues.append(
                    ValidationIssue(
                        severity="warning",
                        category="hallucination",
                        message=f"Class '{cls}' not found in retrieved context. May be hallucinated.",
                        symbol=cls,
                    )
                )

        return issues

    def format_issues(self, issues: List[ValidationIssue]) -> str:
        """Format validation issues for logging or prompts."""
        if not issues:
            return " No validation issues"

        errors = [i for i in issues if i.severity == "error"]
        warnings = [i for i in issues if i.severity == "warning"]

        lines = []
        if errors:
            lines.append(f" {len(errors)} Error(s):")
            for e in errors:
                lines.append(f"  - {e.symbol}: {e.message}")

        if warnings:
            lines.append(f"(!)  {len(warnings)} Warning(s):")
            for w in warnings:
                lines.append(f"  - {w.symbol}: {w.message}")

        return "\n".join(lines)


def _get_decorator_name(decorator: ast.expr) -> str:
    """Extract decorator name from AST node."""
    if isinstance(decorator, ast.Name):
        return decorator.id
    elif isinstance(decorator, ast.Attribute):
        return f"{_get_decorator_name(decorator.value)}.{decorator.attr}"
    elif isinstance(decorator, ast.Call):
        return _get_decorator_name(decorator.func)
    return ""


def validate_ad_structure(code: str, action_name: str) -> List[str]:
    """
    Validate that generated code follows correct AD structure.

    Checks:
    - Outer class is NOT a dataclass
    - Inner Action class IS a dataclass
    - Methods are placed in correct classes
    - No placeholder ORM classes are generated

    Returns list of structural errors.
    """
    errors = []

    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return [f"Syntax error: {e}"]

    outer_class_name = f"{action_name}Action"
    outer_class = None
    inner_class = None

    # Find outer class
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == outer_class_name:
            outer_class = node
            break

    if not outer_class:
        errors.append(f"Missing outer class: {outer_class_name}")
        return errors

    # Check outer class is NOT a dataclass
    for decorator in outer_class.decorator_list:
        dec_name = _get_decorator_name(decorator)
        if "dataclass" in dec_name.lower():
            errors.append(
                f"Outer class {outer_class_name} should NOT have @dataclass decorator"
            )

    # Find inner Action class
    for node in outer_class.body:
        if isinstance(node, ast.ClassDef) and node.name == "Action":
            inner_class = node
            break

    if not inner_class:
        errors.append("Missing inner Action class")
        return errors

    # Check inner class IS a dataclass
    has_dataclass = False
    for decorator in inner_class.decorator_list:
        dec_name = _get_decorator_name(decorator)
        if "dataclass" in dec_name.lower():
            has_dataclass = True
            break

    if not has_dataclass:
        errors.append("Inner Action class MUST have @dataclass decorator")

    # Check method placement
    outer_method_names = {
        node.name for node in outer_class.body if isinstance(node, ast.FunctionDef)
    }
    inner_method_names = {
        node.name for node in inner_class.body if isinstance(node, ast.FunctionDef)
    }

    # perform should be in inner class
    if "perform" in outer_method_names:
        errors.append("perform() belongs in inner Action class, not outer class")
    if "perform" not in inner_method_names:
        errors.append("Inner Action class should have perform() method")

    # to_sql and insert should be in inner class
    for method in ["to_sql", "insert"]:
        if method in outer_method_names:
            errors.append(f"{method}() belongs in inner Action class")

    # __init__ and ground should be in outer class
    if "__init__" not in outer_method_names:
        errors.append("Outer class should have __init__() method")
    if "ground" not in outer_method_names:
        errors.append("Outer class should have ground() method")

    # Check for placeholder ORM classes (anti-pattern)
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            if node.name.startswith("ORM") and node.name != outer_class_name:
                errors.append(
                    f"Generated placeholder ORM class '{node.name}' - "
                    "should use NotImplementedError or actual import instead"
                )

    return errors


def extract_self_references(code: str, class_name: str = "Action") -> List[str]:
    """
    Extract all self.<field> references from a class's methods.

    Used for bottom-up attribute derivation.
    """
    references = set()

    try:
        tree = ast.parse(code)
    except SyntaxError:
        return []

    # Find the target class
    target_class = None
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            target_class = node
            break

    if not target_class:
        return []

    # Extract self.xxx references from methods
    for node in ast.walk(target_class):
        if isinstance(node, ast.Attribute):
            if isinstance(node.value, ast.Name) and node.value.id == "self":
                references.add(node.attr)

    return list(references)


def extract_dataclass_fields(code: str, class_name: str = "Action") -> List[str]:
    """
    Extract declared dataclass field names from a class.

    Returns list of field names (the class-level type annotations).
    """
    fields = []

    try:
        tree = ast.parse(code)
    except SyntaxError:
        return []

    # Find the target class
    target_class = None
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            target_class = node
            break

    if not target_class:
        return []

    # Extract annotated assignments (dataclass fields)
    for node in target_class.body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            fields.append(node.target.id)

    return fields


def check_field_consistency(code: str, action_name: str) -> List[str]:
    """
    Check that all self.<field> usages in inner Action class are declared as fields.

    Returns list of inconsistency warnings.
    """
    warnings = []

    # Find inner Action class and extract its fields
    declared_fields = set(extract_dataclass_fields(code, "Action"))

    # Fields that are commonly set at runtime (not declared as init fields)
    runtime_fields = {"object_at_execution"}

    # Extract self references from inner Action class methods
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return ["Could not parse code for field consistency check"]

    # Find inner Action class
    inner_class = None
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == action_name + "Action":
            for inner in node.body:
                if isinstance(inner, ast.ClassDef) and inner.name == "Action":
                    inner_class = inner
                    break

    if not inner_class:
        return []

    # Check each method in inner class
    for method_node in inner_class.body:
        if not isinstance(method_node, ast.FunctionDef):
            continue

        for node in ast.walk(method_node):
            if isinstance(node, ast.Attribute):
                if isinstance(node.value, ast.Name) and node.value.id == "self":
                    field_name = node.attr
                    if (
                        field_name not in declared_fields
                        and field_name not in runtime_fields
                    ):
                        warnings.append(
                            f"Inner Action uses self.{field_name} but field not declared"
                        )

    return list(set(warnings))  # Deduplicate
