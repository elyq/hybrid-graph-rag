"""
Simplified Code Expression Types for PyCRAM RAG System.

`NodeType` 'inherits' these variants to define code-related node types.

"""

from enum import Enum, auto
from typing import List, Tuple, Optional


class CodeExprType(Enum):
    """Simplified enum for code expression types used during parsing"""

    CLASS = auto()
    METHOD = auto()
    FUNCTION = auto()


class CodeExpr:
    """A simplified representation of a code expression used by the Python parser."""

    def __init__(
        self,
        name: str,
        expr_type: CodeExprType,
        description: str = "",
        body: str = "",
        file_path: str = "",
        line_scope: Optional[Tuple[int, int]] = None,
        ctype: Optional[List[CodeExprType]] = None,
        module_path: Optional[str] = None,
    ):
        self.name = name
        self.expr_type = expr_type
        self.description = description
        self.body = body  # The actual code
        self.file_path = file_path  # Source _file_ path
        self.module_path = module_path  # Python module path (e.g., 'src.designators.action_designator')
        self.line_scope = line_scope or (0, 0)  # (start_line, end_line)
        self.ctype = ctype or [expr_type]  # List of types for compatibility

    def __repr__(self):
        return f"CodeExpr(name={self.name}, type={self.expr_type}, module={self.module_path}, lines={self.line_scope})"
