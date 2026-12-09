"""
Python Code Parser for PyCRAM
Preprocesses Python files to extract code expressions, dependencies, and documentation
for embedding using CodeBERT (code) and other models (docs).
"""

import ast

from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple, Union
from dataclasses import dataclass
from collections import defaultdict

from src.preprocessing.graph_construction.rag_objects.codeexpr import (
    CodeExpr,
    CodeExprType,
)
from src.preprocessing.graph_construction.processing.name_translation import (
    generate_node_id,
    generate_method_name,
    generate_inner_class_name,
    extract_module_path,
)


@dataclass
class ParsedFunction:
    """Represents a parsed function with its metadata."""

    name: str
    code: str
    docstring: Optional[str]
    line_range: Tuple[int, int]
    args: List[str]
    returns: Optional[str]
    decorators: List[str]
    calls: List[str]  # Function calls made within this function
    dependencies: List[str]  # Imports/modules used
    class_name: Optional[str] = None  # Parent class name (for methods)


@dataclass
class ParsedClass:
    """Represents a parsed class with its metadata."""

    name: str
    code: str
    docstring: Optional[str]
    line_range: Tuple[int, int]
    methods: List[ParsedFunction]
    attributes: List[str]
    inheritance: List[str]
    decorators: List[str]
    inner_classes: List["ParsedClass"]
    parent_class: Optional[str] = None  # Parent class name (for nested classes)
    defines: List[str] = (
        None  # List of node IDs this class defines (methods, nested classes)
    )

    def __post_init__(self):
        if self.defines is None:
            self.defines = []


@dataclass
class PythonModule:
    """Represents a parsed Python module."""

    file_path: str
    lines: int
    imports: List[str]
    functions: List[ParsedFunction]
    classes: List[ParsedClass]
    global_variables: List[str]
    module_docstring: Optional[str]
    dependencies: Set[str]  # All external dependencies
    defines: List[str] = (
        None  # List of node IDs this module defines (classes, functions)
    )

    def __post_init__(self):
        if self.defines is None:
            self.defines = []


# pylint: disable=invalid-name
class PythonASTVisitor(ast.NodeVisitor):
    """AST visitor to extract code structures and dependencies."""

    def __init__(self, source_code: str, file_path: str):
        self.source_code = source_code
        self.file_path = file_path
        self.source_lines = source_code.splitlines()

        # Storage for parsed elements
        self.imports = []
        self.functions = []
        self.classes = []
        self.global_variables = []
        self.module_docstring = None
        self.dependencies = set()

        # Track context during traversal
        self.current_class = None
        self.function_calls = defaultdict(list)
        self.current_function = None

    def get_source_segment(self, node: ast.AST) -> str:
        """
        Extract source code for an AST node, including decorators.

        For functions and classes, this includes their decorators.
        """
        if hasattr(node, "lineno") and hasattr(node, "end_lineno"):
            start_line = node.lineno - 1

            # For functions and classes, check if there are decorators
            if (
                isinstance(node, (ast.FunctionDef, ast.ClassDef))
                and node.decorator_list
            ):
                # Use the line number of the first decorator
                first_decorator_line = min(dec.lineno for dec in node.decorator_list)
                start_line = first_decorator_line - 1

            end_line = node.end_lineno
            return "\n".join(self.source_lines[start_line:end_line])
        return ""

    def get_line_range(self, node: ast.AST) -> Tuple[int, int]:
        """Get line range for an AST node."""
        start = getattr(node, "lineno", 0)
        end = getattr(node, "end_lineno", start)
        return (start, end)

    def extract_docstring(
        self, node: Union[ast.FunctionDef, ast.ClassDef, ast.Module]
    ) -> Optional[str]:
        """Extract docstring from a node."""
        if (
            node.body
            and isinstance(node.body[0], ast.Expr)
            and isinstance(node.body[0].value, ast.Constant)
            and isinstance(node.body[0].value.value, str)
        ):
            return node.body[0].value.value
        return None

    def get_code_without_docstring(
        self, node: Union[ast.FunctionDef, ast.ClassDef]
    ) -> str:
        """
        Extract source code for a node with the docstring removed.

        This prevents duplication since docstrings are stored separately
        in the description field.
        """
        full_code = self.get_source_segment(node)
        docstring = self.extract_docstring(node)

        if not docstring:
            return full_code

        # Find and remove the docstring from the code
        lines = full_code.split("\n")

        # Docstring is typically on line 2 (after def/class line)
        # Look for the docstring pattern
        in_docstring = False
        docstring_start = -1
        docstring_end = -1
        quote_style = None  # Track if using """ or '''

        for i, line in enumerate(lines):
            stripped = line.strip()

            # Check for docstring start
            if not in_docstring:
                if '"""' in stripped:
                    quote_style = '"""'
                    docstring_start = i
                    in_docstring = True
                    # Check if it's a one-liner
                    if stripped.count('"""') >= 2:
                        docstring_end = i
                        break
                elif "'''" in stripped:
                    quote_style = "'''"
                    docstring_start = i
                    in_docstring = True
                    # Check if it's a one-liner
                    if stripped.count("'''") >= 2:
                        docstring_end = i
                        break
            else:
                # Look for docstring end
                if quote_style in stripped:
                    docstring_end = i
                    break

        # Remove docstring lines if found
        if docstring_start >= 0 and docstring_end >= 0:
            # Keep lines before and after docstring
            new_lines = lines[:docstring_start] + lines[docstring_end + 1 :]
            return "\n".join(new_lines)

        return full_code

    def visit_Module(self, node: ast.Module):
        """Visit module node to extract module-level docstring."""
        self.module_docstring = self.extract_docstring(node)
        self.generic_visit(node)

    def visit_Import(self, node: ast.Import):
        """Visit import statements."""
        for alias in node.names:
            import_name = alias.name
            self.imports.append(import_name)
            self.dependencies.add(import_name.split(".")[0])

    def visit_ImportFrom(self, node: ast.ImportFrom):
        """Visit from-import statements."""
        module = node.module or ""
        for alias in node.names:
            import_stmt = f"from {module} import {alias.name}"
            self.imports.append(import_stmt)
            if module:
                self.dependencies.add(module.split(".")[0])

    def visit_FunctionDef(self, node: ast.FunctionDef):
        """Visit function definitions."""
        func_name = node.name
        func_code = self.get_code_without_docstring(
            node
        )  # Remove docstring from content
        func_docstring = self.extract_docstring(node)
        line_range = self.get_line_range(node)

        # Store original full code for replacement in parent class
        original_full_code = self.get_source_segment(node)

        # Extract arguments
        args = []
        for arg in node.args.args:
            args.append(arg.arg)

        returns = None
        if node.returns:
            returns = (
                ast.unparse(node.returns)
                if hasattr(ast, "unparse")
                else str(node.returns)
            )

        # Extract decorators
        decorators = []
        for decorator in node.decorator_list:
            if hasattr(ast, "unparse"):
                decorators.append(ast.unparse(decorator))
            else:
                decorators.append(str(decorator))

        # Track current function for call analysis
        old_function = self.current_function
        self.current_function = func_name

        # Visit function body to find calls
        function_calls = []
        for child in ast.walk(node):
            if isinstance(child, ast.Call) and hasattr(child.func, "id"):
                function_calls.append(child.func.id)
            elif isinstance(child, ast.Call) and hasattr(child.func, "attr"):
                if hasattr(child.func, "value") and hasattr(child.func.value, "id"):
                    function_calls.append(f"{child.func.value.id}.{child.func.attr}")
                else:
                    function_calls.append(child.func.attr)

        # Create parsed function
        parsed_func = ParsedFunction(
            name=func_name,
            code=func_code,
            docstring=func_docstring,
            line_range=line_range,
            args=args,
            returns=returns,
            decorators=decorators,
            calls=list(set(function_calls)),  # Remove duplicates
            dependencies=list(self.dependencies),
            class_name=self.current_class.name if self.current_class else None,
        )

        # Store original full code for later replacement
        parsed_func._original_full_code = original_full_code

        # Add to appropriate container
        if self.current_class:
            self.current_class.methods.append(parsed_func)
        else:
            self.functions.append(parsed_func)

        self.current_function = old_function
        self.generic_visit(node)

    def visit_ClassDef(self, node: ast.ClassDef):
        """Visit class definitions."""
        class_name = node.name
        class_code = self.get_code_without_docstring(
            node
        )  # Remove docstring from content
        class_docstring = self.extract_docstring(node)
        line_range = self.get_line_range(node)

        # Store original full code for replacement in parent class
        original_full_code = self.get_source_segment(node)

        # Extract base classes
        inheritance = []
        for base in node.bases:
            if hasattr(base, "id"):
                inheritance.append(base.id)
            elif hasattr(ast, "unparse"):
                inheritance.append(ast.unparse(base))

        # Extract decorators
        decorators = []
        for decorator in node.decorator_list:
            if hasattr(ast, "unparse"):
                decorators.append(ast.unparse(decorator))
            else:
                decorators.append(str(decorator))

        # Create parsed class (with original code, we'll replace later)
        parsed_class = ParsedClass(
            name=class_name,
            code=class_code,
            docstring=class_docstring,
            line_range=line_range,
            methods=[],
            attributes=[],
            inheritance=inheritance,
            decorators=decorators,
            inner_classes=[],
            parent_class=self.current_class.name if self.current_class else None,
        )

        # Store original code as an attribute for later replacement
        parsed_class._original_full_code = original_full_code

        # Track current class and visit children
        old_class = self.current_class
        self.current_class = parsed_class

        # Extract class attributes
        for child in node.body:
            if isinstance(child, ast.AnnAssign) and hasattr(child.target, "id"):
                parsed_class.attributes.append(child.target.id)
            elif isinstance(child, ast.Assign):
                for target in child.targets:
                    if hasattr(target, "id"):
                        parsed_class.attributes.append(target.id)

        self.generic_visit(node)

        # Add to parent or module-level classes
        if old_class:
            old_class.inner_classes.append(parsed_class)
        else:
            self.classes.append(parsed_class)

        self.current_class = old_class

    def visit_Assign(self, node: ast.Assign):
        """Visit assignments for global variables."""
        if not self.current_class and not self.current_function:
            for target in node.targets:
                if isinstance(target, ast.Name):
                    self.global_variables.append(target.id)
        self.generic_visit(node)


class PythonCodeParser:
    """
    Main parser class for preprocessing Python files for embedding.
    This parser analyzes Python source code to extract structured information
    including classes, functions, imports, and dependencies. It creates a
    taxonomy of PyCRAM-specific components and prepares code expressions
    for embedding in RAG systems.
    """

    def __init__(self):
        pass

    def _get_full_class_name(self, cls: ParsedClass) -> str:
        """
        Build the full qualified class name including all parent classes.

        For a nested class like ParkArmsAction.Action, this returns "ParkArmsAction.Action"
        instead of just "Action".

        Args:
            cls: ParsedClass to get full name for

        Returns:
            Full qualified class name (e.g., "OuterClass.InnerClass")
        """
        if cls.parent_class:
            return f"{cls.parent_class}.{cls.name}"
        return cls.name

    def _replace_methods_with_placeholders(
        self, cls: ParsedClass, class_code: str, filepath: str
    ) -> str:
        """
        Replace entire method definitions with placeholders pointing to method nodes.
        Example placeholder: {:METHOD:method_node_id}

        The method node will contain the full method (decorators + signature + body).
        """
        if not cls.methods:
            return class_code

        modified_code = class_code

        # Sort methods by line number (descending) to replace from bottom to top
        # This prevents line number shifts from affecting subsequent replacements
        sorted_methods = sorted(
            cls.methods, key=lambda m: m.line_range[0], reverse=True
        )

        # Get full qualified class name (e.g., "ParkArmsAction.Action" instead of just "Action")
        full_class_name = self._get_full_class_name(cls)

        for method in sorted_methods:
            # Use original full code for matching (before any processing)
            original_method_code = getattr(method, "_original_full_code", method.code)

            # Generate node ID using centralized generator with FULL class name
            method_name_str = generate_method_name(full_class_name, method.name)
            method_node_id = generate_node_id(method_name_str, filepath)

            # Create placeholder - just the placeholder, no signature
            # Indentation matches the method's indentation level
            indent = "    "  # Standard class method indentation
            placeholder = f"{indent}{{:METHOD:{method_node_id}}}"

            # Replace entire method with just the placeholder
            if original_method_code in modified_code:
                modified_code = modified_code.replace(
                    original_method_code, placeholder, 1
                )

        return modified_code

    def _replace_inner_classes_with_placeholders(
        self, cls: ParsedClass, class_code: str, file_path: str
    ) -> str:
        """
        Replace entire inner class definitions with placeholders pointing to inner class nodes.

        The inner class node will contain the full class definition.
        """
        if not cls.inner_classes:
            return class_code

        modified_code = class_code

        # Sort inner classes by line number (descending)
        sorted_inner = sorted(
            cls.inner_classes, key=lambda ic: ic.line_range[0], reverse=True
        )

        # Get full qualified class name (e.g., "ParkArmsAction.Action" instead of just "Action")
        full_class_name = self._get_full_class_name(cls)

        for inner_class in sorted_inner:
            # Use original full code for matching (before any processing)
            original_inner_code = getattr(
                inner_class, "_original_full_code", inner_class.code
            )

            # Generate node ID using centralized generator with FULL class name
            inner_name_str = generate_inner_class_name(
                full_class_name, inner_class.name
            )
            inner_node_id = generate_node_id(inner_name_str, filepath=file_path)

            # Create placeholder - just the placeholder, no signature
            # Indentation matches the inner class's indentation level
            indent = "    "  # Standard nested class indentation
            placeholder = f"{indent}{{:CLASS:{inner_node_id}}}"

            # Replace entire inner class with just the placeholder
            if original_inner_code in modified_code:
                modified_code = modified_code.replace(
                    original_inner_code, placeholder, 1
                )

        return modified_code

    def _apply_placeholders_recursively(self, cls: ParsedClass, filepath: str) -> None:
        """
        Recursively apply placeholders to a class and all its inner classes.

        This modifies the class code in-place to replace method and inner class
        bodies with node ID placeholders, preventing content duplication.
        Also populates the 'defines' list with node IDs of methods and nested classes.

        Args:
            cls: Parsed class to process
        """
        # First, recursively process all inner classes
        for inner_class in cls.inner_classes:
            self._apply_placeholders_recursively(inner_class, filepath)

        # Get full qualified class name (e.g., "ParkArmsAction.Action" instead of just "Action")
        full_class_name = self._get_full_class_name(cls)

        # Populate defines list with method node IDs using FULL class name
        for method in cls.methods:
            method_name_str = generate_method_name(full_class_name, method.name)
            method_node_id = generate_node_id(method_name_str, filepath)
            cls.defines.append(method_node_id)

        # Populate defines list with nested class node IDs using FULL class name
        for inner_class in cls.inner_classes:
            inner_name_str = generate_inner_class_name(
                full_class_name, inner_class.name
            )
            inner_node_id = generate_node_id(inner_name_str, filepath)
            cls.defines.append(inner_node_id)

        # Then replace inner content with placeholders in this class
        modified_code = cls.code

        # Replace methods with placeholders
        modified_code = self._replace_methods_with_placeholders(
            cls, modified_code, filepath
        )

        # Replace inner classes with placeholders
        modified_code = self._replace_inner_classes_with_placeholders(
            cls, modified_code, filepath
        )

        # Update the class code
        cls.code = modified_code

    def parse_file(self, file_path: Union[str, Path]) -> PythonModule:
        """
        Parse a single Python file and return structured representation.

        Analyzes a Python source file using AST to extract classes, functions,
        imports, docstrings, and other structural elements. Handles syntax
        errors gracefully and provides detailed metadata for each component.
        """

        file_path = Path(file_path)

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                source_code = f.read()
        except ValueError as e:
            print(f"Could not read {file_path}: {e}")
            return

        try:
            tree = ast.parse(source_code)
        except SyntaxError as e:
            print(f"Syntax error in {file_path}: {e}")
            return

        # Visit AST and extract information
        visitor = PythonASTVisitor(source_code, str(file_path))
        visitor.visit(tree)

        # Post-process classes to replace inner content with placeholders
        for cls in visitor.classes:
            self._apply_placeholders_recursively(cls, filepath=str(file_path))

        # Create module with defines list
        module = PythonModule(
            file_path=str(file_path),
            lines=len(visitor.source_lines),
            imports=visitor.imports,
            functions=visitor.functions,
            classes=visitor.classes,
            global_variables=visitor.global_variables,
            module_docstring=visitor.module_docstring,
            dependencies=visitor.dependencies,
        )

        # Populate module's defines list with top-level classes and functions
        for cls in visitor.classes:
            class_node_id = generate_node_id(cls.name, str(file_path))
            module.defines.append(class_node_id)

        for func in visitor.functions:
            func_node_id = generate_node_id(func.name, str(file_path))
            module.defines.append(func_node_id)

        return module

    def parse_directory(self, directory_path: Path) -> Dict[str, PythonModule]:
        """Parse all Python files in a directory recursively."""

        parsed_modules = {}

        for py_file in directory_path.rglob("*.py"):
            try:
                parsed_module = self.parse_file(py_file)
                parsed_modules[str(py_file)] = parsed_module
            except ValueError as e:
                print(f"Warning: Could not parse {py_file}: {e}")

        return parsed_modules

    def _extract_class_expressions(
        self,
        cls: ParsedClass,
        parent_name: str = "",
        module_path: str = "",
        python_module_path: str = "",
    ) -> List[CodeExpr]:
        """
        Recursively extract code expressions from a class and its inner classes.

        Args:
            cls: Parsed class to extract
            parent_name: Parent class name (for nested classes)
            module_path: File path to source file
            python_module_path: Python module notation (e.g., 'src.designators.action_designator')
        """
        code_expressions = []

        # Build fully qualified class name
        full_class_name = f"{parent_name}.{cls.name}" if parent_name else cls.name

        # Add class expression
        description = cls.docstring or ""
        if cls.inheritance:
            description += f"\nInherits from: {', '.join(cls.inheritance)}"
        if cls.methods:
            description += f"\nMethods: {', '.join([m.name for m in cls.methods])}"
        if cls.inner_classes:
            description += (
                f"\nInner classes: {', '.join([ic.name for ic in cls.inner_classes])}"
            )

        # Use original full code (with decorators intact), fallback to cls.code
        class_body = getattr(cls, "_original_full_code", cls.code)

        class_expr = CodeExpr(
            name=full_class_name,
            expr_type=CodeExprType.CLASS,
            description=description,
            body=class_body,
            file_path=module_path,
            line_scope=cls.line_range,
            ctype=[CodeExprType.CLASS],
            module_path=python_module_path,
        )
        code_expressions.append(class_expr)

        # Add method expressions
        for method in cls.methods:
            method_description = method.docstring or ""
            if method.args:
                method_description += f"\nArgs: {', '.join(method.args)}"
            if method.returns:
                method_description += f"\nReturns: {method.returns}"

            # Use original full code (with decorators and signature intact)
            method_body = getattr(method, "_original_full_code", method.code)

            method_expr = CodeExpr(
                name=f"{full_class_name}.{method.name}",
                expr_type=CodeExprType.METHOD,
                description=method_description,
                body=method_body,
                file_path=module_path,
                line_scope=method.line_range,
                ctype=[CodeExprType.METHOD],
                module_path=python_module_path,
            )
            code_expressions.append(method_expr)

        # Recursively process inner classes
        for inner_class in cls.inner_classes:
            inner_expressions = self._extract_class_expressions(
                inner_class, full_class_name, module_path, python_module_path
            )
            code_expressions.extend(inner_expressions)

        return code_expressions

    def create_code_expressions(self, module: PythonModule) -> List:
        """
        Create CodeExpr objects from a parsed Python module.
        """

        code_expressions = []
        module_path = module.file_path

        # Extract Python module path (e.g., 'src.designators.action_designator')
        python_module_path = extract_module_path(module_path)

        # Extract function expressions
        for func in module.functions:
            description = func.docstring or ""
            if func.args:
                description += f"\nArgs: {', '.join(func.args)}"
            if func.returns:
                description += f"\nReturns: {func.returns}"

            code_expr = CodeExpr(
                name=func.name,
                expr_type=CodeExprType.FUNCTION,
                description=description,
                body=func.code,
                file_path=module_path,
                line_scope=func.line_range,
                ctype=[CodeExprType.FUNCTION],
                module_path=python_module_path,
            )
            code_expressions.append(code_expr)

        # Extract class and method expressions (including nested classes)
        for cls in module.classes:
            class_expressions = self._extract_class_expressions(
                cls, "", module_path, python_module_path
            )
            code_expressions.extend(class_expressions)

        return code_expressions
