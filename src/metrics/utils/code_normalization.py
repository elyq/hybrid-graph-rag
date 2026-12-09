"""
Code Normalization Utilities for better code comparison.
- Strip import statements - too complex for AST
- Remove docstrings - not needed for structural comparison
- Strip comments - keep code clean
"""

import ast
import re
from typing import List


def strip_imports(code: str) -> str:
    """
    Remove import statements from code.

    Strips lines starting with 'import ' or 'from '.
    """
    lines = code.splitlines()
    filtered = [
        line for line in lines if not line.strip().startswith(("import ", "from "))
    ]
    return "\n".join(filtered)


def _remove_docstrings_from_ast(tree: ast.AST) -> ast.AST:
    """Remove docstring nodes from an AST tree."""

    class DocstringRemover(ast.NodeTransformer):
        def _remove_docstring(self, body: List[ast.stmt]) -> List[ast.stmt]:
            """Remove docstring from a body if present."""
            if not body:
                return body
            first = body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                if isinstance(first.value.value, str):
                    return body[1:]
            return body

        def visit_Module(self, node: ast.Module) -> ast.Module:
            node.body = self._remove_docstring(node.body)
            self.generic_visit(node)
            return node

        def visit_ClassDef(self, node: ast.ClassDef) -> ast.ClassDef:
            node.body = self._remove_docstring(node.body)
            self.generic_visit(node)
            return node

        def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.FunctionDef:
            node.body = self._remove_docstring(node.body)
            self.generic_visit(node)
            return node

        def visit_AsyncFunctionDef(
            self, node: ast.AsyncFunctionDef
        ) -> ast.AsyncFunctionDef:
            node.body = self._remove_docstring(node.body)
            self.generic_visit(node)
            return node

    return DocstringRemover().visit(tree)


def _strip_docstrings_regex(code: str) -> str:
    """Fallback regex-based docstring removal for unparseable code."""
    # Triple double-quoted strings
    code = re.sub(r'"""[\s\S]*?"""', '""""""', code)
    # Triple single-quoted strings
    code = re.sub(r"'''[\s\S]*?'''", "''''''", code)
    return code


def _strip_comments(code: str) -> str:
    """Remove # comments from code, preserving strings."""
    lines = code.splitlines()
    result = []
    for line in lines:
        # Simple approach: remove everything after # that's not in a string
        # This is a simplification - doesn't handle all edge cases
        in_string = False
        string_char = None
        clean_line = []
        i = 0
        while i < len(line):
            char = line[i]
            if not in_string:
                if char in ('"', "'"):
                    # Check for triple quotes
                    if line[i : i + 3] in ('"""', "'''"):
                        clean_line.append(line[i : i + 3])
                        i += 3
                        continue
                    in_string = True
                    string_char = char
                    clean_line.append(char)
                elif char == "#":
                    # Found comment, stop here
                    break
                else:
                    clean_line.append(char)
            else:
                clean_line.append(char)
                if char == string_char and (i == 0 or line[i - 1] != "\\"):
                    in_string = False
            i += 1
        result.append("".join(clean_line).rstrip())
    return "\n".join(result)


def normalize_code_for_comparison(
    code: str,
    strip_imports_flag: bool = True,
    strip_docstrings_flag: bool = True,
    strip_comments_flag: bool = True,
) -> str:
    """
    Normalize code for fair comparison by stripping non-essential elements.

    Args:
        code: Source code to normalize
        strip_imports_flag: Remove import statements
        strip_docstrings_flag: Remove docstrings
        strip_comments_flag: Remove comments

    Returns:
        Normalized code string
    """
    result = code

    if strip_imports_flag:
        result = strip_imports(result)

    if strip_docstrings_flag or strip_comments_flag:
        # Combined removal is more efficient via AST
        if strip_docstrings_flag:
            try:
                tree = ast.parse(result)
                tree = _remove_docstrings_from_ast(tree)
                result = ast.unparse(tree)
            except SyntaxError:
                result = _strip_docstrings_regex(result)

        if strip_comments_flag:
            result = _strip_comments(result)

    return result.strip()
