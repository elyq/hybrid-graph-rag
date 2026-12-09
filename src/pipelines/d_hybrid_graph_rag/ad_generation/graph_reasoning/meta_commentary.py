"""
PR #1.5: Meta-Commentary System

Prevents structural collapse during iterative refinement by annotating code
with certainty markers that guide the LLM to preserve verified structures.

Key Concept:
-----------
The LLM loses context across iterations, causing it to break previously correct
structures (e.g., losing inheritance, removing verified methods). Meta-commentary
annotations act as "working memory" that persists across iterations.

Example:
--------
```python
class PickUpAction(ActionDesignatorDescription):  # VERIFIED: Blueprint inheritance
    \"\"\"Action for picking up objects.\"\"\"

    @dataclasses.dataclass  # HIGH: Framework pattern
    class Action(ActionDesignatorDescription.Action):  # VERIFIED: Blueprint structure
        object: ObjectDesignatorDescription.Object  # TODO: Verify designator type
        arm: str  # VERIFIED: Blueprint field

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:
            # Implementation here
            pass
```
"""

__author__ = ["Janne Elias Gorsolke"]

import ast
import re
from typing import List, Tuple, Optional
from dataclasses import dataclass
from enum import Enum


class CertaintyLevel(Enum):
    """Certainty levels for meta-commentary annotations."""

    VERIFIED = "VERIFIED"  # Blueprint-confirmed, never change
    HIGH = "HIGH"  # Framework pattern, preserve unless broken
    MEDIUM = "MEDIUM"  # Working implementation, can refine
    TODO = "TODO"  # Needs attention
    UNCERTAIN = "UNCERTAIN"  # May need revision


@dataclass
class Annotation:
    """Single meta-commentary annotation."""

    level: CertaintyLevel
    target: str  # What is annotated (e.g., "inheritance", "decorator", "method")
    reason: str  # Why this certainty level
    line_number: Optional[int] = None


class MetaCommentaryAnnotator:
    """
    Adds and manages meta-commentary annotations in generated code.

    Annotations are added as inline comments that guide the LLM during
    iterative refinement to preserve verified structures.
    """

    def __init__(self, blueprint=None):
        """
        Initialize annotator with optional blueprint.

        Args:
            blueprint: ADStructuralBlueprint from graph (used for VERIFIED annotations)
        """
        self.blueprint = blueprint

    def annotate_code(self, code: str, reference_code: Optional[str] = None) -> str:
        """
        Add meta-commentary annotations to code.

        Args:
            code: Generated code to annotate
            reference_code: Optional reference implementation for pattern matching

        Returns:
            Code with inline annotations
        """
        try:
            tree = ast.parse(code)
        except SyntaxError:
            # Can't parse, return as-is
            return code

        lines = code.split("\n")
        annotated_lines = []

        # Track what we've annotated to avoid duplicates
        annotations_added = set()

        for i, line in enumerate(lines):
            annotated_lines.append(line)

            # Check for structures to annotate
            stripped = line.strip()

            # 1. Class inheritance (VERIFIED if matches blueprint)
            if "class " in stripped and "(" in stripped:
                if self._is_blueprint_inheritance(stripped):
                    if "inheritance" not in annotations_added:
                        comment = f"  # {CertaintyLevel.VERIFIED.value}: Blueprint inheritance"
                        annotated_lines[-1] += comment
                        annotations_added.add("inheritance")
                elif "ActionDesignatorDescription" in stripped:
                    if "inheritance" not in annotations_added:
                        comment = f"  # {CertaintyLevel.HIGH.value}: Framework pattern"
                        annotated_lines[-1] += comment
                        annotations_added.add("inheritance")

            # 2. Decorators (VERIFIED if in blueprint)
            if stripped.startswith("@"):
                decorator_name = stripped.split("(")[0].replace("@", "").strip()
                if self._is_blueprint_decorator(decorator_name):
                    comment = (
                        f"  # {CertaintyLevel.VERIFIED.value}: Blueprint decorator"
                    )
                    annotated_lines[-1] += comment
                elif decorator_name in ["dataclasses.dataclass", "with_tree"]:
                    comment = f"  # {CertaintyLevel.HIGH.value}: Framework pattern"
                    annotated_lines[-1] += comment

            # 3. Method definitions (VERIFIED if in blueprint)
            if stripped.startswith("def "):
                method_name = stripped.split("(")[0].replace("def ", "").strip()
                if self._is_blueprint_method(method_name):
                    comment = f"  # {CertaintyLevel.VERIFIED.value}: Blueprint method"
                    annotated_lines[-1] += comment
                elif method_name in [
                    "perform",
                    "to_sql",
                    "insert",
                    "ground",
                    "__init__",
                    "__iter__",
                ]:
                    comment = f"  # {CertaintyLevel.HIGH.value}: Framework pattern"
                    annotated_lines[-1] += comment

            # 4. _TODO markers for uncertain parts
            if "# TODO" in stripped or "pass  # Implementation" in stripped:
                # Already marked, good
                pass

        return "\n".join(annotated_lines)

    def verify_annotations_preserved(
        self, original_code: str, refined_code: str
    ) -> Tuple[bool, List[str]]:
        """
        Verify that critical annotations were preserved during refinement.

        Args:
            original_code: Code with annotations before refinement
            refined_code: Code after refinement

        Returns:
            (preserved: bool, violations: List[str])
        """
        original_annotations = self.extract_annotations(original_code)
        refined_annotations = self.extract_annotations(refined_code)

        violations = []

        # Check that all VERIFIED annotations are still present
        for annotation in original_annotations:
            if annotation.level == CertaintyLevel.VERIFIED:
                # Check if this target still exists in refined code
                if not self._annotation_exists(annotation, refined_annotations):
                    violations.append(
                        f"Lost {annotation.level.value} annotation on {annotation.target}: {annotation.reason}"
                    )

        preserved = len(violations) == 0
        return preserved, violations

    def restore_annotations(self, original_code: str, refined_code: str) -> str:
        """
        Restore lost VERIFIED annotations to refined code.

        Used as recovery when verify_annotations_preserved detects violations.

        Args:
            original_code: Code with original annotations
            refined_code: Code that lost annotations

        Returns:
            Refined code with VERIFIED annotations restored
        """
        original_annotations = self.extract_annotations(original_code)

        # Filter to only VERIFIED annotations
        verified_annotations = [
            a for a in original_annotations if a.level == CertaintyLevel.VERIFIED
        ]

        # Re-annotate the refined code with verified annotations
        # This is a simplified approach - in practice might need more sophisticated matching
        restored_code = refined_code

        for annotation in verified_annotations:
            # Try to find the target structure in refined code and add annotation
            if annotation.target == "inheritance":
                restored_code = self._restore_inheritance_annotation(
                    restored_code, annotation
                )
            elif annotation.target == "decorator":
                restored_code = self._restore_decorator_annotation(
                    restored_code, annotation
                )
            elif annotation.target == "method":
                restored_code = self._restore_method_annotation(
                    restored_code, annotation
                )

        return restored_code

    def extract_annotations(self, code: str) -> List[Annotation]:
        """
        Extract all meta-commentary annotations from code.

        Args:
            code: Code with inline annotations

        Returns:
            List of Annotation objects
        """
        annotations = []

        for i, line in enumerate(code.split("\n"), 1):
            # Look for annotation patterns: # VERIFIED: ...
            for level in CertaintyLevel:
                pattern = f"# {level.value}:"
                if pattern in line:
                    # Extract the reason
                    reason_match = re.search(
                        f"# {re.escape(level.value)}:\s*(.+)", line
                    )
                    reason = reason_match.group(1) if reason_match else ""

                    # Determine target from context
                    target = self._infer_target(line, reason)

                    annotations.append(
                        Annotation(
                            level=level, target=target, reason=reason, line_number=i
                        )
                    )

        return annotations

    # Helper methods

    def _is_blueprint_inheritance(self, line: str) -> bool:
        """Check if class inheritance matches blueprint."""
        if not self.blueprint:
            return False

        # Check if this is the outer class with correct parent
        if (
            self.blueprint.outer_class_name in line
            and "ActionDesignatorDescription" in line
        ):
            return True

        # Check if this is inner Action class
        if "class Action(" in line and "ActionDesignatorDescription.Action" in line:
            return True

        return False

    def _is_blueprint_decorator(self, decorator_name: str) -> bool:
        """Check if decorator is specified in blueprint."""
        # For now, treat common decorators as verified if blueprint exists
        if not self.blueprint:
            return False

        # Known required decorators
        return decorator_name in ["dataclasses.dataclass", "with_tree"]

    def _is_blueprint_method(self, method_name: str) -> bool:
        """Check if method is specified in blueprint."""
        if not self.blueprint:
            return False

        # Check if method is in blueprint's required methods
        # (This would need access to blueprint's method list)
        # For now, treat standard methods as verified
        return method_name in [
            "perform",
            "to_sql",
            "insert",
            "ground",
            "__init__",
            "__iter__",
        ]

    def _annotation_exists(
        self, annotation: Annotation, annotation_list: List[Annotation]
    ) -> bool:
        """Check if an annotation exists in a list (by target and level)."""
        for a in annotation_list:
            if a.level == annotation.level and a.target == annotation.target:
                return True
        return False

    def _infer_target(self, line: str, reason: str) -> str:
        """Infer what is being annotated from line content and reason."""
        if "inheritance" in reason.lower() or "class " in line:
            return "inheritance"
        elif "decorator" in reason.lower() or line.strip().startswith("@"):
            return "decorator"
        elif "method" in reason.lower() or "def " in line:
            return "method"
        elif "field" in reason.lower():
            return "field"
        else:
            return "unknown"

    def _restore_inheritance_annotation(self, code: str, annotation: Annotation) -> str:
        """Restore inheritance annotation to code."""
        # Find class declaration and add comment
        lines = code.split("\n")
        for i, line in enumerate(lines):
            if "class " in line and "(" in line:
                if f"# {annotation.level.value}" not in line:
                    lines[i] += f"  # {annotation.level.value}: {annotation.reason}"
                    break
        return "\n".join(lines)

    def _restore_decorator_annotation(self, code: str, annotation: Annotation) -> str:
        """Restore decorator annotation to code."""
        lines = code.split("\n")
        for i, line in enumerate(lines):
            if line.strip().startswith("@"):
                if f"# {annotation.level.value}" not in line:
                    lines[i] += f"  # {annotation.level.value}: {annotation.reason}"
                    # Only restore first decorator (avoid duplicates)
                    break
        return "\n".join(lines)

    def _restore_method_annotation(self, code: str, annotation: Annotation) -> str:
        """Restore method annotation to code."""
        lines = code.split("\n")
        for i, line in enumerate(lines):
            if line.strip().startswith("def "):
                if f"# {annotation.level.value}" not in line:
                    lines[i] += f"  # {annotation.level.value}: {annotation.reason}"
                    # Only restore first method (would need better matching for specific methods)
                    break
        return "\n".join(lines)


def add_meta_commentary(
    code: str, blueprint=None, reference_code: Optional[str] = None
) -> str:
    """
    Convenience function to add meta-commentary annotations.

    Args:
        code: Generated code
        blueprint: Optional ADStructuralBlueprint
        reference_code: Optional reference for pattern matching

    Returns:
        Annotated code
    """
    annotator = MetaCommentaryAnnotator(blueprint)
    return annotator.annotate_code(code, reference_code)


def verify_and_restore_annotations(
    original_code: str, refined_code: str, blueprint=None
) -> Tuple[str, bool, List[str]]:
    """
    Verify annotations preserved and restore if needed.

    Args:
        original_code: Code with annotations before refinement
        refined_code: Code after refinement
        blueprint: Optional blueprint for restoration

    Returns:
        (final_code: str, preserved: bool, violations: List[str])
    """
    annotator = MetaCommentaryAnnotator(blueprint)
    preserved, violations = annotator.verify_annotations_preserved(
        original_code, refined_code
    )

    if not preserved:
        # Attempt restoration
        refined_code = annotator.restore_annotations(original_code, refined_code)

    return refined_code, preserved, violations
