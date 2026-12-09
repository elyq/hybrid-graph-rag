"""
ActionDesignator Reconstruction purely from the Neo4J Knowledge Graph - no LLM usage
"""

__author__ = ["Janne Elias Gorsolke"]

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional

from src._global.constants.paths import INPUT_DIR
from src._global.constants.paths import IMPORTS_FILE
from src._global.constants.paths import RECON_RESULTS_JSON
from src.metrics.code_similarity import CodeSimilarityMetrics, compute_code_similarity
from src.tools.pretty_print import banner
from src.pipelines.d_hybrid_graph_rag.graph_store.neo4j_store import (
    Neo4jGraphStore,
    Neo4jConfig,
)


@dataclass
class ReconstructedActionDesignator:
    """Result of reconstructing a single ActionDesignator from the graph."""

    name: str
    node_id: str
    reconstructed_code: str
    original_code: str
    similarity_metrics: CodeSimilarityMetrics
    reconstruction_metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "name": self.name,
            "node_id": self.node_id,
            "reconstructed_code": self.reconstructed_code,
            "original_code": self.original_code,
            "similarity_metrics": self.similarity_metrics.to_dict(),
            "reconstruction_metadata": self.reconstruction_metadata,
            "created_at": self.created_at,
        }

    def save(self, output_dir: Optional[Path] = None) -> Path:
        """Save reconstructed code to file."""
        save_dir = output_dir
        save_dir.mkdir(parents=True, exist_ok=True)

        filepath = save_dir / f"{self.name.lower()}.py"
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(self.reconstructed_code)

        return filepath


@dataclass
class ReconstructionResultBatch:
    """Results from reconstructing all ActionDesignators."""

    results: List[ReconstructedActionDesignator]
    total_count: int
    success_count: int
    failed_count: int
    average_similarity: float
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "total_count": self.total_count,
            "successful_count": self.success_count,
            "failed_count": self.failed_count,
            "average_similarity": self.average_similarity,
            "results": [r.to_dict() for r in self.results],
            "created_at": self.created_at,
        }

    def save(self, filepath: Optional[Path] = None) -> Path:
        """Save batch results to JSON."""
        filepath.parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)
        return filepath

    def summary(self) -> str:
        """Human-readable summary."""

        lines = [
            f"{'='*80}",
            f"ActionDesignator Reconstruction Results",
            f"{'='*80}",
            f"Total: {self.total_count}",
            f"Successful: {self.success_count}",
            f"Failed: {self.failed_count}",
            f"Average Similarity: {self.average_similarity:.2%}",
            f"{'='*80}",
            "",
        ]

        for result in self.results:
            lines.append(f" {result.name}")
            lines.append(f"   Node ID: {result.node_id}")
            lines.append(
                f"   Perfect Match: {'' if result.similarity_metrics.exact_match else '✗'}"
            )
            lines.append(
                f"   Char Similarity: {result.similarity_metrics.char_similarity:.2%}"
            )
            lines.append(
                f"   AST Similarity: {result.similarity_metrics.ast_similarity:.2%}"
            )
            lines.append(
                f"   Line Match: {result.similarity_metrics.line_match_ratio:.2%}"
            )
            lines.append("")

        return "\n".join(lines)


class ActionDesignatorReconstructor:
    """Reconstructs ActionDesignator classes purely from Neo4j knowledge graph.

    This is a sanity check to see whether the documentation and code snippets can be
    fully reassembled into valid ActionDesignator source files.
    """

    def __init__(
        self,
        neo4j_config: Optional[Neo4jConfig] = None,
        graph_store: Optional["Neo4jGraphStore"] = None,
        input_dir: Optional[Path] = None,
        output_dir: Optional[Path] = None,
        clean_temp: bool = True,
    ):
        # Reuse existing graph_store if provided (avoids redundant connections)
        if graph_store:
            self.graph_store = graph_store
        else:
            self.graph_store = Neo4jGraphStore(neo4j_config or Neo4jConfig())
            # Only connect if not already connected
            if not self.graph_store.driver:
                self.graph_store.connect()

        self.input_dir = input_dir or INPUT_DIR
        self.output_dir = output_dir
        self.imports = self._load_imports()

    def _load_imports(self) -> str:
        """Load import statements from _imports.py."""
        if IMPORTS_FILE.exists():
            with open(IMPORTS_FILE, "r", encoding="utf-8") as f:
                content = f.read()
                # Remove shebang and type ignore comments
                lines = content.splitlines()
                import_lines = [
                    line
                    for line in lines
                    if not line.startswith("#!")
                    and not line.strip() == "# type: ignore"
                    and line.strip()  # Remove empty lines
                ]
                return "\n".join(import_lines)
        return ""

    @staticmethod
    def _unescape_code(code: str) -> str:
        """
        Unescape code content retrieved from Neo4j.

        Note: Neo4j Python driver already handles escaping, so this is mostly a no-op.
        We keep it for potential edge cases.

        Args:
            code: Raw code string from Neo4j

        Returns:
            Code string (usually unchanged)
        """
        # The Neo4j Python driver already unescapes strings for us
        # So we just return the code as-is
        return code

    def find_all_action_designators(self) -> List[Dict[str, Any]]:
        """
        Query Neo4j to find all ActionDesignator classes via parent module.

        Retrieves classes defined in 'src.designators.action_designator' module.

        Returns:
            List of node data dictionaries for each ActionDesignator class
        """

        query = """
        MATCH (module:MODULE)-[:DEFINES]->(cls:CLASS)
        WHERE module.content = "src.designators.action_designator"
        RETURN cls.id AS node_id, cls.name AS name, cls.content AS content,
               cls.description AS description, cls.type AS type
        ORDER BY cls.name
        """

        try:
            results = self.graph_store.query(query)
            print(f" Found {len(results)} ActionDesignator classes in graph")
            return results
        except Exception as e:
            print(f"(!) Failed to query ActionDesignators: {e}")
            return []

    def get_node_by_id(self, node_id: str) -> Optional[Dict[str, Any]]:
        """
        Fetch a node by its ID with content and description.

        Args:
            node_id: Node ID to fetch

        Returns:
            Dict with node_id, name, type, content, description
        """

        query = """
        MATCH (n {id: $node_id})
        RETURN n.id AS node_id, n.name AS name, n.type AS type,
               n.content AS content, n.description AS description
        """

        try:
            results = self.graph_store.query(query, {"node_id": node_id})
            return results[0] if results else None
        except Exception as e:
            print(f"(!)  Failed to fetch node {node_id}: {e}")
            return None

    def resolve_placeholder_recursive(
        self, placeholder: str, current_indent: int = 0
    ) -> Optional[str]:
        """
        Recursively resolve a placeholder by fetching node content and description from Neo4j.

        Args:
            placeholder: Placeholder string like {:CLASS:ClassName_abc123}
            current_indent: Current indentation level in spaces

        Returns:
            Resolved code with proper indentation and docstrings, or None if not found
        """
        # Extract node ID from placeholder
        # Pattern: {:TYPE:name_id} or {:TYPE:Class.name_id}
        match = re.search(r"\{:([A-Z]+):(.+?)_([a-f0-9]+)\}", placeholder)
        if not match:
            return None

        node_type, name_part, node_id_suffix = match.groups()

        # Try to find the node - try suffix first, then full name_suffix
        node_data = self.get_node_by_id(node_id_suffix)
        if not node_data:
            full_id = f"{name_part}_{node_id_suffix}"
            node_data = self.get_node_by_id(full_id)

        if not node_data:
            print(f"(!)  Could not resolve placeholder: {placeholder}")
            return None

        # Get content only - ignore descriptions (they are KG metadata, not code)
        content = node_data.get("content", "")

        # Recursively resolve any nested placeholders in content
        if "{:" in content:
            content = self._resolve_all_placeholders_recursive(content, current_indent)

        return content

    def _resolve_all_placeholders_recursive(
        self, content: str, base_indent: int = 0
    ) -> str:
        """
        Recursively resolve all placeholders in content with proper indentation.

        Args:
            content: Code content with placeholders
            base_indent: Base indentation level for this content

        Returns:
            Content with all placeholders resolved and properly indented
        """
        lines = content.split("\n")
        result_lines = []

        for line in lines:
            # Find all placeholders in this line
            placeholders = re.findall(r"\{:[A-Z]+:[^}]+\}", line)

            if not placeholders:
                result_lines.append(line)
                continue

            # Get the indentation of the line containing the placeholder
            placeholder_indent = len(line) - len(line.lstrip())
            target_indent = base_indent + placeholder_indent

            # Replace each placeholder
            for placeholder in placeholders:
                # Recursively resolve with increased indentation
                resolved = self.resolve_placeholder_recursive(
                    placeholder, target_indent
                )

                if resolved:
                    # Adjust the resolved content's indentation
                    adjusted_resolved = self._adjust_indentation(
                        resolved, target_indent
                    )

                    # If the line only contains the placeholder (and whitespace), replace entire line
                    if line.strip() == placeholder:
                        # Split the adjusted content into lines and add them all
                        resolved_lines = adjusted_resolved.split("\n")
                        result_lines.extend(resolved_lines)
                        break  # Don't append the original line
                    else:
                        # Inline replacement (rare case)
                        line = line.replace(placeholder, adjusted_resolved)
                else:
                    # Keep placeholder if resolution failed
                    line = line.replace(placeholder, f"# UNRESOLVED: {placeholder}")
            else:
                # If we didn't break (no full-line placeholder), append the modified line
                result_lines.append(line)

        # Post-process: fix nested function indentation
        result_lines = self._fix_nested_function_indentation(result_lines, base_indent)

        return "\n".join(result_lines)

    def _insert_docstring_if_missing(
        self, code: str, description: str, base_indent: int = 0
    ) -> str:
        """
        Insert a docstring into code if it doesn't already have one.

        Handles class and method definitions, including multi-line signatures.

        Args:
            code: Source code
            description: Docstring text to insert
            base_indent: Base indentation level

        Returns:
            Code with docstring inserted if appropriate
        """
        lines = code.split("\n")
        if not lines:
            return code

        # Find first line with actual code (class or def)
        first_code_line_idx = None
        for i, line in enumerate(lines):
            stripped = line.strip()
            if stripped and not stripped.startswith("#"):
                first_code_line_idx = i
                break

        if first_code_line_idx is None:
            return code

        first_line = lines[first_code_line_idx].strip()

        # Check if it's a class or method definition
        is_class = first_line.startswith("class ")
        is_method = first_line.startswith("def ")

        if not (is_class or is_method):
            return code

        # For methods/functions, find the end of the signature
        # Signature ends with either '):' or ':' (for return type annotations like '-> Base:')
        signature_end_idx = first_code_line_idx
        if is_method:
            for i in range(first_code_line_idx, len(lines)):
                stripped = lines[i].strip()
                # Check for end of signature: either '):' or '->' patterns
                if stripped.endswith("):") or (
                    stripped.endswith(":") and "->" in stripped
                ):
                    signature_end_idx = i
                    break

        # Check if next non-empty line after signature is already a docstring
        next_idx = signature_end_idx + 1
        while next_idx < len(lines) and not lines[next_idx].strip():
            next_idx += 1

        if next_idx < len(lines):
            next_line = lines[next_idx].strip()
            if next_line.startswith('"""') or next_line.startswith("'''"):
                # Already has docstring
                return code

        # Insert docstring after the signature end line
        indent = len(lines[first_code_line_idx]) - len(
            lines[first_code_line_idx].lstrip()
        )
        docstring_indent = indent + 4  # One level deeper
        indent_str = " " * docstring_indent

        # Format description to handle :param and :return: on separate lines
        formatted_description = self._format_docstring_description(
            description, indent_str
        )

        # Build docstring
        docstring_lines = [f'{indent_str}"""']
        docstring_lines.extend(formatted_description)
        docstring_lines.append(f'{indent_str}"""')

        # Insert after signature end line
        lines[signature_end_idx + 1 : signature_end_idx + 1] = docstring_lines

        return "\n".join(lines)

    @staticmethod
    def _format_docstring_description(description: str, indent_str: str) -> List[str]:
        """
        Format a docstring description, putting :param and :return: on separate lines.

        Args:
            description: Raw description string
            indent_str: Indentation string to use for each line

        Returns:
            List of formatted docstring lines
        """
        # Split by :param and :return: markers
        import re

        # Replace patterns like ":param name:" with newline + ":param name:"
        # and ":return:" with newline + ":return:"
        formatted = re.sub(r"\s*(:param\s+\w+:)", r"\n\1", description)
        formatted = re.sub(r"\s*(:return:)", r"\n\1", formatted)

        # Split into lines and remove empty lines at start/end
        lines = [line.strip() for line in formatted.split("\n")]
        lines = [line for line in lines if line]  # Remove empty lines

        # Add a blank line before the first :param or :return: if it exists
        for i, line in enumerate(lines):
            if line.startswith(":param") or line.startswith(":return:"):
                if i > 0:  # Only add blank line if there's content before it
                    lines.insert(i, "")
                break

        # Add indentation to each line
        return [
            f"{indent_str}{line}" if line else indent_str.rstrip() for line in lines
        ]

    def reconstruct_action_designator(
        self,
        node_id: str,
        name: str,
        content: str,
        description: Optional[str] = None,
    ) -> str:
        """
        Reconstruct complete ActionDesignator code from graph node.

        Recursively resolves all placeholders using only the content field.
        Descriptions are ignored as they are KG metadata, not source code.

        Args:
            node_id: Node ID in graph
            name: ActionDesignator class name
            content: Content field from node (may contain placeholders)
            description: IGNORED - KG metadata only

        Returns:
            Complete source code from content fields only
        """
        # Recursively resolve all placeholders starting at base indentation 0
        # Only uses content fields, completely ignoring description fields
        resolved_content = self._resolve_all_placeholders_recursive(
            content, base_indent=0
        )

        # Assemble complete file
        parts = []

        # Add shebang and type ignore
        parts.append("#! pylint: skip-file")
        parts.append("# type: ignore")
        parts.append("")
        parts.append("")

        # Optionally add imports (disabled for now)
        include_imports = False
        if self.imports and include_imports:
            parts.append(self.imports)
            parts.append("")
            parts.append("")

        # Add class code
        parts.append(resolved_content)

        return "\n".join(parts)

    def load_original_code(self, name: str) -> Optional[str]:
        """
        Load original ActionDesignator code from input directory.

        Args:
            name: ActionDesignator class name (e.g., 'ParkArmsAction')

        Returns:
            Original source code or None if not found
        """
        # Try to find file by name
        filename = f"{name.lower().replace('action', '')}.py"
        filepath = self.input_dir / filename

        if not filepath.exists():
            # Try alternative naming
            filepath = self.input_dir / f"{name.lower()}.py"

        if filepath.exists():
            with open(filepath, "r", encoding="utf-8") as f:
                return f.read()

        print(f"(!)  Original file not found for {name}")
        return None

    def reconstruct_actiondesig(
        self,
        node_id: str,
        name: str,
        content: str,
        description: Optional[str] = None,
        compute_embedding: bool = False,
        embedding_fn: Optional[callable] = None,
    ) -> ReconstructedActionDesignator:
        """
        Reconstruct a single ActionDesignator and compare with original.

        Args:
            node_id: Graph node ID
            name: ActionDesignator name
            content: Node content with placeholders
            description: Class-level description/docstring
            compute_embedding: Whether to compute embedding similarity
            embedding_fn: Function to encode code

        Returns:
            ReconstructedActionDesignator with metrics
        """
        print(f">>> Reconstructing {name}...")

        reconstructed = self.reconstruct_action_designator(
            node_id, name, content, description
        )

        original = self.load_original_code(name)
        if not original:
            original = ""

        # Compare directly without docstring stripping
        # (Docstring stripping with astor can mangle nested functions)
        metrics = compute_code_similarity(
            original,
            reconstructed,
            compute_embedding=compute_embedding,
            embedding_fn=embedding_fn,
        )

        result = ReconstructedActionDesignator(
            name=name,
            node_id=node_id,
            reconstructed_code=reconstructed,
            original_code=original,
            similarity_metrics=metrics,
            reconstruction_metadata={
                "has_original": bool(original),
                "reconstructed_lines": len(reconstructed.splitlines()),
                "original_lines": len(original.splitlines()) if original else 0,
            },
        )

        if self.output_dir:
            # Save result (pipeline may also save centrally)
            result.save(self.output_dir)

        print(f"   {name}: {metrics.char_similarity:.2%} similarity")

        return result

    def reconstruct_all(
        self,
        compute_embedding: bool = False,
        embedding_fn: Optional[callable] = None,
    ) -> ReconstructionResultBatch:
        """
        Reconstruct all ActionDesignators from the graph.

        Args:
            compute_embedding: Whether to compute embedding-based similarity
            embedding_fn: Function to encode code (code_str -> np.ndarray)

        Returns:
            ReconstructionBatchResult with all results and metrics
        """
        banner(" Starting ActionDesignator Reconstruction")

        # Find all ActionDesignators
        designators = self.find_all_action_designators()

        if not designators:
            print("(!) No ActionDesignators found in graph")
            return ReconstructionResultBatch(
                results=[],
                total_count=0,
                success_count=0,
                failed_count=0,
                average_similarity=0.0,
            )

        # Reconstruct each one
        results = []
        for designator in designators:
            try:
                result = self.reconstruct_actiondesig(
                    node_id=designator["node_id"],
                    name=designator["name"],
                    content=designator["content"],
                    description=designator.get("description"),
                    compute_embedding=compute_embedding,
                    embedding_fn=embedding_fn,
                )
                results.append(result)
            except Exception as e:
                print(f"(!) Failed to reconstruct {designator['name']}: {e}")
                import traceback

                traceback.print_exc()

        # Compute summary metrics
        successful = [r for r in results if r.original_code]
        failed_count = len(results) - len(successful)

        avg_similarity = 0.0
        if successful:
            avg_similarity = sum(
                r.similarity_metrics.char_similarity for r in successful
            ) / len(successful)

        batch_result = ReconstructionResultBatch(
            results=results,
            total_count=len(designators),
            success_count=len(successful),
            failed_count=failed_count,
            average_similarity=avg_similarity,
        )

        # Save to the output directory (which is now set by the pipeline)
        results_file = self.output_dir / RECON_RESULTS_JSON
        batch_result.save(results_file)
        print("\n" + batch_result.summary())
        return batch_result

    def close(self):
        """Close Neo4j connection."""
        if self.graph_store:
            self.graph_store.close()

    def __del__(self):
        self.close()

    @staticmethod
    def _adjust_indentation(code: str, target_indent: int) -> str:
        """
        Adjust the indentation of a code block to match target indentation.

        This preserves relative indentation within the block.

        Args:
            code: Code block to adjust
            target_indent: Number of spaces for base indentation

        Returns:
            Code with adjusted indentation
        """
        if not code or not code.strip():
            return code

        lines = code.split("\n")

        # Find the minimum indentation in the code (ignoring empty lines)
        non_empty_lines = [line for line in lines if line.strip()]
        if not non_empty_lines:
            return code

        min_indent = min(len(line) - len(line.lstrip()) for line in non_empty_lines)

        # Adjust each line
        adjusted_lines = []
        for line in lines:
            if line.strip():  # Non-empty line
                # Remove old base indentation and add new
                current_indent = len(line) - len(line.lstrip())
                relative_indent = current_indent - min_indent
                new_line = " " * (target_indent + relative_indent) + line.lstrip()
                adjusted_lines.append(new_line)
            else:
                # Keep empty lines as-is
                adjusted_lines.append(line)

        return "\n".join(adjusted_lines)

    @staticmethod
    def _strip_docstrings(code: str) -> str:
        """
        Remove all docstrings from Python code for fair comparison.

        This removes:
        - Module-level docstrings
        - Class docstrings
        - Function/method docstrings
        - Inline string literals that are docstrings

        Args:
            code: Python source code

        Returns:
            Code with all docstrings removed
        """
        try:
            import ast
            import astor
        except ImportError:
            astor = None

        try:
            tree = ast.parse(code)
        except SyntaxError:
            return code

        # Remove docstrings by walking the AST
        for node in ast.walk(tree):
            # Check for docstrings in modules, classes, and functions
            if isinstance(
                node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
            ):
                if (
                    node.body
                    and isinstance(node.body[0], ast.Expr)
                    and isinstance(node.body[0].value, ast.Constant)
                    and isinstance(node.body[0].value.value, str)
                ):
                    # This is a docstring - remove it
                    node.body.pop(0)

        # Convert back to source code
        if astor:
            return astor.to_source(tree)
        else:
            # Fallback: use ast.unparse (Python 3.9+)
            try:
                return ast.unparse(tree)
            except AttributeError:
                # Python < 3.9, return original
                return code

    def _fix_nested_function_indentation(
        self, lines: List[str], base_indent: int = 0
    ) -> List[str]:
        """
        Fix indentation of nested functions that appear inside method bodies.

        Detects patterns like:
            def parent_method(self):
                # some code
            def nested_function():  # <-- Wrong indentation!
                # nested code

        And corrects to:
            def parent_method(self):
                # some code
                def nested_function():  # <-- Correct indentation
                    # nested code

        Args:
            lines: List of code lines
            base_indent: Base indentation level

        Returns:
            List of lines with corrected nested function indentation
        """
        if not lines:
            return lines

        result = []
        i = 0

        while i < len(lines):
            line = lines[i]
            stripped = line.strip()

            # Check if this is a method/function definition with self parameter (instance method)
            if stripped.startswith("def ") and "(self" in stripped and ":" in stripped:
                current_indent = len(line) - len(line.lstrip())
                result.append(line)
                i += 1

                # Track the method body's expected indentation
                expected_body_indent = current_indent + 4

                # Flag to track if we've seen any method body content
                has_body_content = False
                # Flag to track if we've seen a terminating statement (return/raise)
                method_terminated = False

                # Process method body
                while i < len(lines):
                    body_line = lines[i]
                    body_stripped = body_line.strip()

                    if not body_stripped:  # Empty line
                        result.append(body_line)
                        i += 1
                        continue

                    body_indent = len(body_line) - len(body_line.lstrip())

                    # Track if we've seen a terminating statement (return/raise)
                    if body_stripped.startswith("return") or body_stripped.startswith(
                        "raise"
                    ):
                        method_terminated = True
                        result.append(body_line)
                        i += 1
                        has_body_content = True
                        continue

                    # Simple rule: After termination, any 'def' must be a sibling method (unreachable code)
                    # Exit and let it be processed at the correct class level
                    if method_terminated and body_stripped.startswith("def "):
                        break

                    # Check if this is a nested function with WRONG indentation
                    # (at same level as parent method instead of inside it)
                    # Key: we've seen body content AND now see a def at parent method level WITHOUT self
                    if (
                        body_stripped.startswith("def ")
                        and body_indent <= current_indent
                        and has_body_content
                        and "(self" not in body_stripped
                    ):  # Not another instance method

                        # This is a nested function incorrectly dedented
                        # Re-indent it to be inside the parent method
                        nested_indent = expected_body_indent
                        dedent_amount = body_indent

                        # Collect the entire function (signature + body)
                        nested_function_lines = [body_line]
                        i += 1

                        # Collect multi-line signature if present
                        signature_complete = body_stripped.rstrip().endswith(":")
                        while not signature_complete and i < len(lines):
                            sig_line = lines[i]
                            nested_function_lines.append(sig_line)
                            signature_complete = sig_line.strip().endswith(":")
                            i += 1

                        # Find where the nested function body ends
                        # It ends when we hit a line at dedent_amount or less (back to parent level)
                        # OR after a return statement (functions typically end with return)
                        last_was_return = False
                        while i < len(lines):
                            next_line = lines[i]
                            next_stripped = next_line.strip()

                            if not next_stripped:  # Empty line
                                nested_function_lines.append(next_line)
                                i += 1
                                # If we just saw a return, empty line might signal end
                                if last_was_return:
                                    break
                                continue

                            next_indent = len(next_line) - len(next_line.lstrip())

                            # Check if we've exited the nested function
                            if next_indent <= dedent_amount:
                                # We've reached code at parent method level or a new def
                                break

                            # Check if this is a return statement (end of nested function)
                            if next_stripped.startswith("return"):
                                nested_function_lines.append(next_line)
                                i += 1
                                # Nested function ends at return statement
                                break

                            nested_function_lines.append(next_line)
                            i += 1
                            last_was_return = False

                        # Now re-indent all collected lines
                        # Signature lines (def ... and closing ):) should be at nested_indent
                        # Body lines should be at nested_indent + 4
                        signature_ended = False

                        for nf_line in nested_function_lines:
                            nf_stripped = nf_line.strip()
                            if not nf_stripped:
                                result.append(nf_line)
                                continue

                            nf_indent = len(nf_line) - len(nf_line.lstrip())

                            # Check if this is still part of signature
                            if not signature_ended:
                                # Signature lines: def, parameters, and closing ):
                                if nf_stripped.startswith(
                                    "def "
                                ) or nf_stripped.startswith("):"):
                                    # def line or closing paren - align with nested_indent
                                    corrected_nf_line = (
                                        " " * nested_indent + nf_stripped
                                    )
                                else:
                                    # Parameter line - indent more (nested_indent + 4)
                                    corrected_nf_line = (
                                        " " * (nested_indent + 4) + nf_stripped
                                    )

                                result.append(corrected_nf_line)

                                # Check if signature just ended
                                if nf_stripped.endswith(":"):
                                    signature_ended = True
                            else:
                                # Body lines - should be at nested_indent + 4, with relative indentation preserved
                                # The body in the original is at dedent_amount + 4 (standard Python indent)
                                # We need to map that to nested_indent + 4
                                original_body_base = dedent_amount + 4
                                target_body_base = nested_indent + 4

                                # Calculate relative indent beyond the original body base
                                relative_beyond_body = nf_indent - original_body_base
                                corrected_nf_line = (
                                    " "
                                    * (target_body_base + max(0, relative_beyond_body))
                                    + nf_stripped
                                )
                                result.append(corrected_nf_line)

                        # Now handle any code that comes after the nested function
                        # This includes:
                        # 1. Code at dedent_amount (same level as wrong def)
                        # 2. Code at nested_body_indent (unreachable code after return in wrong data)
                        nested_body_indent = dedent_amount + 4

                        while i < len(lines):
                            continuation_line = lines[i]
                            continuation_stripped = continuation_line.strip()

                            if not continuation_stripped:
                                result.append(continuation_line)
                                i += 1
                                continue

                            continuation_indent = len(continuation_line) - len(
                                continuation_line.lstrip()
                            )

                            # If we hit another def at parent method level or exited method entirely
                            if (
                                continuation_indent <= current_indent
                                and continuation_stripped
                            ):
                                # Exit to outer loop
                                break

                            # Re-indent continuation lines to parent method body level
                            # Handle both code at dedent_amount AND code at nested_body_indent
                            if continuation_indent <= nested_body_indent:
                                # Code at wrong def level or wrong body level -> parent method body
                                corrected_cont = (
                                    " " * expected_body_indent + continuation_stripped
                                )
                                result.append(corrected_cont)
                            else:
                                # Code indented beyond nested body (e.g., nested loops/conditionals)
                                relative = continuation_indent - nested_body_indent
                                corrected_cont = (
                                    " " * (expected_body_indent + relative)
                                    + continuation_stripped
                                )
                                result.append(corrected_cont)
                            i += 1

                        # Continue processing parent method body
                        continue

                    # Check if we've exited the parent method body entirely
                    # (new instance method or class-level def at same/outer level)
                    if (
                        body_indent <= current_indent
                        and body_stripped.startswith("def ")
                        and "(self" in body_stripped
                    ):
                        # Next instance method - exit parent method processing
                        break

                    # Normal body line - keep as is and mark that we've seen content
                    has_body_content = True
                    result.append(body_line)
                    i += 1
            else:
                # Not an instance method definition - keep as is
                result.append(line)
                i += 1

        return result
