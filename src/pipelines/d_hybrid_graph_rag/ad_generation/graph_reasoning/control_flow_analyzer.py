"""
Control Flow Pattern Analysis

Extract and match control flow patterns (if/try/for/with statements)
from reference implementations to guide generation.

This addresses the gap between structural correctness (classes/methods present)
and implementation correctness (logic flow).
"""

__author__ = ["Janne Elias Gorsolke"]

import ast
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
import logging

logger = logging.getLogger(__name__)


@dataclass
class ControlFlowPattern:
    """Represents control flow structure in a method."""

    method_name: str
    has_try_except: bool = False
    has_with_statement: bool = False
    has_for_loop: bool = False
    has_if_statement: bool = False
    conditional_count: int = 0
    loop_count: int = 0
    context_managers: List[str] = field(default_factory=list)  # with statements
    exception_types: List[str] = field(default_factory=list)
    call_chain_depth: int = 0  # e.g., obj.method().method2() = 2
    return_pattern: str = "simple"  # simple, conditional, expression

    def to_dict(self) -> Dict:
        return {
            "method_name": self.method_name,
            "has_try_except": self.has_try_except,
            "has_with_statement": self.has_with_statement,
            "has_for_loop": self.has_for_loop,
            "has_if_statement": self.has_if_statement,
            "conditional_count": self.conditional_count,
            "loop_count": self.loop_count,
            "context_managers": self.context_managers,
            "exception_types": self.exception_types,
            "call_chain_depth": self.call_chain_depth,
            "return_pattern": self.return_pattern,
        }

    def similarity_score(self, other: "ControlFlowPattern") -> float:
        """Compute similarity between two control flow patterns."""
        score = 0.0
        total_weight = 0.0

        # Boolean features (weight: 1.0 each)
        bool_features = [
            ("has_try_except", 1.0),
            ("has_with_statement", 1.0),
            ("has_for_loop", 1.0),
            ("has_if_statement", 1.0),
        ]

        for feature, weight in bool_features:
            if getattr(self, feature) == getattr(other, feature):
                score += weight
            total_weight += weight

        # Numeric features (normalized difference)
        if self.conditional_count + other.conditional_count > 0:
            cond_sim = 1.0 - abs(
                self.conditional_count - other.conditional_count
            ) / max(self.conditional_count, other.conditional_count, 1)
            score += cond_sim * 0.5
            total_weight += 0.5

        if self.loop_count + other.loop_count > 0:
            loop_sim = 1.0 - abs(self.loop_count - other.loop_count) / max(
                self.loop_count, other.loop_count, 1
            )
            score += loop_sim * 0.5
            total_weight += 0.5

        # Return pattern match
        if self.return_pattern == other.return_pattern:
            score += 1.0
        total_weight += 1.0

        return score / total_weight if total_weight > 0 else 0.0


class ControlFlowAnalyzer:
    """Extract control flow patterns from Python code."""

    def analyze_method(
        self, code: str, method_name: str
    ) -> Optional[ControlFlowPattern]:
        """
        Analyze control flow patterns in a specific method.

        Args:
            code: Python code containing the method
            method_name: Name of method to analyze

        Returns:
            ControlFlowPattern or None if method not found
        """
        try:
            tree = ast.parse(code)
        except SyntaxError as e:
            logger.warning(f"Syntax error analyzing control flow: {e}")
            return None

        # Find the method
        method_node = self._find_method(tree, method_name)
        if not method_node:
            return None

        pattern = ControlFlowPattern(method_name=method_name)

        # Analyze control flow structures
        for node in ast.walk(method_node):
            if isinstance(node, ast.Try):
                pattern.has_try_except = True
                # Extract exception types
                for handler in node.handlers:
                    if handler.type:
                        if isinstance(handler.type, ast.Name):
                            pattern.exception_types.append(handler.type.id)
                        elif isinstance(handler.type, ast.Tuple):
                            for exc in handler.type.elts:
                                if isinstance(exc, ast.Name):
                                    pattern.exception_types.append(exc.id)

            elif isinstance(node, ast.With):
                pattern.has_with_statement = True
                # Extract context manager names
                for item in node.items:
                    if isinstance(item.context_expr, ast.Call):
                        if isinstance(item.context_expr.func, ast.Name):
                            pattern.context_managers.append(item.context_expr.func.id)

            elif isinstance(node, ast.For):
                pattern.has_for_loop = True
                pattern.loop_count += 1

            elif isinstance(node, ast.While):
                pattern.loop_count += 1

            elif isinstance(node, ast.If):
                pattern.has_if_statement = True
                pattern.conditional_count += 1

        # Analyze call chain depth
        pattern.call_chain_depth = self._analyze_call_chain_depth(method_node)

        # Analyze return pattern
        pattern.return_pattern = self._analyze_return_pattern(method_node)

        return pattern

    def analyze_class(self, code: str) -> Dict[str, ControlFlowPattern]:
        """
        Analyze all methods in a class.

        Returns:
            Dict mapping method names to their control flow patterns
        """
        try:
            tree = ast.parse(code)
        except SyntaxError:
            return {}

        patterns = {}

        # Find all classes
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                # Analyze each method in the class
                for item in node.body:
                    if isinstance(item, ast.FunctionDef):
                        pattern = self.analyze_method(code, item.name)
                        if pattern:
                            patterns[item.name] = pattern

        return patterns

    def compare_implementations(
        self, reference_code: str, generated_code: str, method_name: str
    ) -> Tuple[float, Dict]:
        """
        Compare control flow patterns between reference and generated code.

        Returns:
            (similarity_score, detailed_comparison)
        """
        ref_pattern = self.analyze_method(reference_code, method_name)
        gen_pattern = self.analyze_method(generated_code, method_name)

        if not ref_pattern or not gen_pattern:
            return 0.0, {"error": "Could not analyze one or both methods"}

        similarity = ref_pattern.similarity_score(gen_pattern)

        comparison = {
            "similarity": similarity,
            "reference": ref_pattern.to_dict(),
            "generated": gen_pattern.to_dict(),
            "differences": self._identify_differences(ref_pattern, gen_pattern),
        }

        return similarity, comparison

    def _find_method(
        self, tree: ast.AST, method_name: str
    ) -> Optional[ast.FunctionDef]:
        """Find a method node in the AST."""
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == method_name:
                return node
        return None

    def _analyze_call_chain_depth(self, method_node: ast.FunctionDef) -> int:
        """
        Analyze maximum call chain depth in method.

        Example: obj.method1().method2().method3() has depth 3
        """
        max_depth = 0

        for node in ast.walk(method_node):
            if isinstance(node, ast.Call):
                depth = self._get_chain_depth(node)
                max_depth = max(max_depth, depth)

        return max_depth

    def _get_chain_depth(self, node: ast.Call, depth: int = 1) -> int:
        """Recursively compute call chain depth."""
        if isinstance(node.func, ast.Attribute):
            if isinstance(node.func.value, ast.Call):
                return self._get_chain_depth(node.func.value, depth + 1)
        return depth

    def _analyze_return_pattern(self, method_node: ast.FunctionDef) -> str:
        """
        Classify return statement pattern.

        Returns:
            - "simple": return value
            - "conditional": if/else return
            - "expression": return with computation
            - "none": no return or return None
        """
        returns = [
            node for node in ast.walk(method_node) if isinstance(node, ast.Return)
        ]

        if not returns:
            return "none"

        # Check if any return is inside an if statement
        for ret in returns:
            for parent in ast.walk(method_node):
                if isinstance(parent, ast.If):
                    if ret in ast.walk(parent):
                        return "conditional"

        # Check if return has complex expression
        for ret in returns:
            if ret.value and not isinstance(ret.value, (ast.Name, ast.Constant)):
                return "expression"

        return "simple"

    def _identify_differences(
        self, ref: ControlFlowPattern, gen: ControlFlowPattern
    ) -> List[str]:
        """Identify specific control flow differences."""
        differences = []

        if ref.has_try_except and not gen.has_try_except:
            differences.append("Missing try-except block")
        elif not ref.has_try_except and gen.has_try_except:
            differences.append("Unnecessary try-except block")

        if ref.has_with_statement and not gen.has_with_statement:
            differences.append(
                f"Missing with statement (context managers: {ref.context_managers})"
            )

        if ref.has_for_loop and not gen.has_for_loop:
            differences.append("Missing for loop")

        if ref.conditional_count != gen.conditional_count:
            differences.append(
                f"Conditional count mismatch (ref: {ref.conditional_count}, gen: {gen.conditional_count})"
            )

        if ref.return_pattern != gen.return_pattern:
            differences.append(
                f"Return pattern mismatch (ref: {ref.return_pattern}, gen: {gen.return_pattern})"
            )

        return differences


def format_control_flow_guidance(patterns: Dict[str, ControlFlowPattern]) -> str:
    """
    Format control flow patterns for inclusion in LLM prompt.

    Args:
        patterns: Dict mapping method names to their control flow patterns

    Returns:
        Formatted string describing expected control flow
    """
    lines = []
    lines.append("=" * 70)
    lines.append("CONTROL FLOW PATTERNS (Follow these structures)")
    lines.append("=" * 70)

    for method_name, pattern in patterns.items():
        lines.append(f"\nMethod: {method_name}")
        lines.append("-" * 50)

        if pattern.has_try_except:
            exceptions = (
                ", ".join(pattern.exception_types)
                if pattern.exception_types
                else "Exception"
            )
            lines.append(f"  ✓ Uses try-except (handles: {exceptions})")

        if pattern.has_with_statement:
            managers = (
                ", ".join(pattern.context_managers)
                if pattern.context_managers
                else "context manager"
            )
            lines.append(f"  ✓ Uses with statement ({managers})")

        if pattern.has_for_loop:
            lines.append(f"  ✓ Contains for loop (count: {pattern.loop_count})")

        if pattern.has_if_statement:
            lines.append(
                f"  ✓ Contains conditionals (count: {pattern.conditional_count})"
            )

        if pattern.call_chain_depth > 1:
            lines.append(
                f"  ✓ Uses method chaining (depth: {pattern.call_chain_depth})"
            )
            lines.append(f"    Example: obj.method1().method2()...")

        lines.append(f"  • Return pattern: {pattern.return_pattern}")

        # Generate structure template
        lines.append("\n  Structure template:")
        lines.append(f"  ```python")
        lines.append(f"  def {method_name}(self, ...):")

        if pattern.has_try_except:
            lines.append(f"      try:")
            lines.append(f"          # Your implementation")
            if pattern.exception_types:
                exc_list = ", ".join(pattern.exception_types)
                lines.append(f"      except ({exc_list}) as e:")
            else:
                lines.append(f"      except Exception as e:")
            lines.append(f"          # Error handling")

        if pattern.has_with_statement:
            mgr = (
                pattern.context_managers[0]
                if pattern.context_managers
                else "context_manager"
            )
            lines.append(f"      with {mgr}(...) as var:")
            lines.append(f"          # Use resource")

        if pattern.has_for_loop:
            lines.append(f"      for item in collection:")
            lines.append(f"          # Process item")

        if pattern.has_if_statement:
            lines.append(f"      if condition:")
            lines.append(f"          # Conditional logic")

        if pattern.return_pattern == "conditional":
            lines.append(f"      if condition:")
            lines.append(f"          return value1")
            lines.append(f"      else:")
            lines.append(f"          return value2")
        elif pattern.return_pattern != "none":
            lines.append(f"      return result")

        lines.append(f"  ```")

    lines.append("\n" + "=" * 70)
    return "\n".join(lines)
