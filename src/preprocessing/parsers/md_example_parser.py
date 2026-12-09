"""
Markdown Parser for PyCRAM 'Examples/Tutorials' Jupyter-Notebook Markdown Files.
Extracts structured information from Jupyter Markdown example files and creates
example/tutorial segments for embedding in RAG experiments.

Structure:
- Each file is a tutorial (EXAMPLE node - structural)
- Each header (##) is a section (EXAMPLE node)
- Each text+code pair within a header is a CODE_EXAMPLE node
"""

import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field

from src.preprocessing.graph_construction.processing.name_translation import (
    generate_node_id,
    generate_md_code_example_name,
    generate_md_section_name,
)


@dataclass
class MarkdownCodeExample:
    """
    Represents a tutorial step: description (text) + code block.
    This maps to a CODE_EXAMPLE node in the graph.
    """

    description: str  # Text before the code block
    code: str
    language: str
    line_range: Tuple[int, int]
    section_title: str  # Parent section title
    file_path: str
    pycram_references: List[str] = field(default_factory=list)
    cross_references: List[str] = field(default_factory=list)


@dataclass
class MarkdownSection:
    """
    Represents a header section in the tutorial.
    This maps to an EXAMPLE node in the graph.
    """

    title: str
    level: int  # Header level (1-6)
    line_range: Tuple[int, int]
    code_examples: List[MarkdownCodeExample] = field(default_factory=list)
    subsections: List["MarkdownSection"] = field(
        default_factory=list
    )  # Nested sections
    pycram_references: List[str] = field(default_factory=list)
    cross_references: List[str] = field(default_factory=list)
    content: str = ""  # Section content with placeholders (no duplication)
    contains: List[str] = (
        None  # List of node IDs this section contains (subsections, code examples)
    )

    def __post_init__(self):
        if self.contains is None:
            self.contains = []


@dataclass
class MarkdownExample:
    """
    Represents a complete tutorial file.
    This maps to an EXAMPLE node (structural) in the graph.
    """

    file_path: str
    title: str
    sections: List[MarkdownSection] = field(default_factory=list)
    jupyter_metadata: Dict[str, Any] = field(default_factory=dict)
    contains: List[str] = (
        None  # List of node IDs this example file contains (top-level sections)
    )

    def __post_init__(self):
        if self.contains is None:
            self.contains = []


class MarkdownExampleParser:
    """
    Simplified parser for Jupyter notebook Markdown files.

    Extraction strategy:
    1. Each file -> EXAMPLE node (structural)
    2. Each header (##, ###, etc.) -> EXAMPLE node (section)
    3. Each text+code pair within header -> CODE_EXAMPLE node
    """

    def __init__(self):
        # Markdown header pattern (ATX-style: # Header)
        self.header_pattern = re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE)

        # Code block pattern (fenced code blocks)
        self.code_block_pattern = re.compile(
            r"```(\w+)?\n(.*?)```", re.DOTALL | re.MULTILINE
        )

        # Jupyter frontmatter pattern
        self.jupyter_frontmatter_pattern = re.compile(r"^---\n(.*?)\n---", re.DOTALL)

        # PyCRAM cross-reference patterns (Sphinx-style)
        self.pycram_ref_patterns = [
            re.compile(r"\{class\}`([^`]+)`"),
            re.compile(r"\{func\}`([^`]+)`"),
            re.compile(r"\{meth\}`([^`]+)`"),
            re.compile(r"\{mod\}`([^`]+)`"),
            re.compile(r"\{attr\}`([^`]+)`"),
            re.compile(r":class:`([^`]+)`"),
            re.compile(r":func:`([^`]+)`"),
            re.compile(r":meth:`([^`]+)`"),
            re.compile(r":mod:`([^`]+)`"),
            re.compile(r":attr:`([^`]+)`"),
        ]

        # Markdown link pattern
        self.link_pattern = re.compile(r"\[([^\]]+)\]\(([^\)]+)\)")

    def parse_file(self, file_path: Path) -> MarkdownExample:
        """
        Parse a Markdown tutorial file.

        Args:
            file_path: Path to the Markdown file

        Returns:
            MarkdownExample object with sections and code examples
        """
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()

        # Extract and remove Jupyter metadata
        jupyter_metadata = self._extract_jupyter_metadata(content)
        content = self.jupyter_frontmatter_pattern.sub("", content).strip()

        # Extract document title
        title = self._extract_title(content, file_path)

        # Parse sections with their code examples
        sections = self._parse_sections(content, str(file_path))

        # Post-process sections to populate contains lists
        for section in sections:
            self._populate_section_contains(section, title, str(file_path))

        example = MarkdownExample(
            file_path=str(file_path),
            title=title,
            sections=sections,
            jupyter_metadata=jupyter_metadata,
        )

        # Populate example's contains list with top-level sections
        for section in sections:
            section_name = generate_md_section_name(title, section.title)
            section_node_id = generate_node_id(section_name, str(file_path))
            example.contains.append(section_node_id)

        return example

    def _extract_jupyter_metadata(self, content: str) -> Dict[str, Any]:
        """Extract Jupyter notebook metadata from YAML frontmatter."""
        match = self.jupyter_frontmatter_pattern.search(content)
        if not match:
            return {}

        metadata = {}
        frontmatter = match.group(1)

        if "jupyter:" in frontmatter:
            metadata["is_jupyter"] = True
            kernel_match = re.search(r"language:\s*(\w+)", frontmatter)
            if kernel_match:
                metadata["language"] = kernel_match.group(1)

        return metadata

    def _extract_title(self, content: str, file_path: Path) -> str:
        """Extract document title from first H1 header or filename."""
        lines = content.split("\n")

        for line in lines:
            match = self.header_pattern.match(line)
            if match and len(match.group(1)) == 1:  # H1 header
                return match.group(2).strip()

        # Fallback to filename
        return file_path.stem.replace("_", " ").title()

    def _parse_sections(self, content: str, file_path: str) -> List[MarkdownSection]:
        """
        Parse all sections in the document.
        Each section contains tutorial steps (text + code pairs).
        Now recursively parses subsections as separate MarkdownSection objects.
        """
        lines = content.split("\n")
        return self._parse_sections_recursive(lines, file_path, 0, len(lines), 1)

    def _parse_sections_recursive(
        self,
        lines: List[str],
        file_path: str,
        start_idx: int,
        end_idx: int,
        parent_level: int,
    ) -> List[MarkdownSection]:
        """
        Recursively parse sections at a given level.

        Args:
            lines: All lines in the document
            file_path: Path to the markdown file
            start_idx: Starting line index
            end_idx: Ending line index
            parent_level: Level of parent section (to find direct children)

        Returns:
            List of MarkdownSection objects at this level
        """
        sections = []
        i = start_idx

        while i < end_idx:
            match = self.header_pattern.match(lines[i])

            if match:
                level = len(match.group(1))
                title = match.group(2).strip()

                # Only process headers that are direct children of parent level
                if level == parent_level:
                    section_start = i + 1

                    # Find section end (next header of same/higher level)
                    section_end = end_idx
                    for j in range(i + 1, end_idx):
                        next_match = self.header_pattern.match(lines[j])
                        if next_match and len(next_match.group(1)) <= level:
                            section_end = j
                            break

                    # Recursively parse subsections (headers with level > current level)
                    subsections = self._parse_sections_recursive(
                        lines, file_path, section_start, section_end, level + 1
                    )

                    # Extract section content EXCLUDING subsections
                    # Find where first subsection starts
                    first_subsection_start = section_end
                    for j in range(section_start, section_end):
                        next_match = self.header_pattern.match(lines[j])
                        if next_match and len(next_match.group(1)) > level:
                            first_subsection_start = j
                            break

                    # Only include content up to first subsection
                    section_content = "\n".join(
                        lines[section_start:first_subsection_start]
                    )

                    # Extract code examples (text + code pairs) from THIS section only
                    # (not including subsections - those will be in subsection objects)
                    code_examples = self._extract_code_examples(
                        section_content, title, file_path, section_start
                    )

                    # Extract references from section content (before subsections)
                    pycram_refs = list(self._extract_pycram_references(section_content))
                    cross_refs = list(self._extract_cross_references(section_content))

                    # Build the full section content for placeholder replacement
                    full_section_content = "\n".join(lines[section_start:section_end])

                    section = MarkdownSection(
                        title=title,
                        level=level,
                        line_range=(section_start, section_end),
                        code_examples=code_examples,
                        subsections=subsections,
                        pycram_references=pycram_refs,
                        cross_references=cross_refs,
                    )

                    # Replace subsections and code examples with placeholders
                    # Use full content for replacement, then trim to just this section
                    content_with_placeholders = (
                        self._replace_subsections_with_placeholders(
                            section, full_section_content, file_path
                        )
                    )
                    content_with_placeholders = (
                        self._replace_code_examples_with_placeholders(
                            section, content_with_placeholders, file_path
                        )
                    )

                    # Update section content with placeholders
                    section_content = content_with_placeholders.strip()
                    section.content = section_content
                    if section_content:
                        # Update line range to match new content
                        section.line_range = (
                            section_start,
                            section_start + section_content.count("\n") + 1,
                        )

                    sections.append(section)
                    i = section_end
                else:
                    # Skip subsections (they will be processed by recursive call)
                    i += 1
            else:
                i += 1

        return sections

    def _extract_code_examples(
        self, section_content: str, section_title: str, file_path: str, line_offset: int
    ) -> List[MarkdownCodeExample]:
        """
        Extract tutorial steps from section content.
        Each step = description (text before code) + code block.
        Extracts ALL code blocks with language tags (python, py, bash, shell, etc.)
        """
        code_examples = []

        # Find all code blocks in this section
        code_blocks = list(self.code_block_pattern.finditer(section_content))

        for i, match in enumerate(code_blocks):
            language = match.group(1) or "text"
            code = match.group(2).strip()

            # Skip empty code blocks
            if not code:
                continue

            # Get text before this code block as description
            # Start from end of previous code block (or beginning of section)
            if i > 0:
                # Text between previous code block and this one
                prev_match = code_blocks[i - 1]
                text_before_code = section_content[prev_match.end() : match.start()]
            else:
                # Text from beginning of section to this code block
                text_before_code = section_content[: match.start()]

            description = text_before_code.strip()

            # Calculate line numbers
            start_line = section_content[: match.start()].count("\n") + line_offset
            end_line = start_line + code.count("\n") + 1

            # Extract references from BOTH description AND code
            pycram_refs = list(self._extract_pycram_references(description))
            pycram_refs.extend(self._extract_pycram_references(code))
            # Remove duplicates while preserving order
            pycram_refs = list(dict.fromkeys(pycram_refs))

            cross_refs = list(self._extract_cross_references(description))

            code_examples.append(
                MarkdownCodeExample(
                    description=description,
                    code=code,
                    language=language,
                    line_range=(start_line, end_line),
                    section_title=section_title,
                    file_path=file_path,
                    pycram_references=pycram_refs,
                    cross_references=cross_refs,
                )
            )

        return code_examples

    def _extract_cross_references(self, content: str) -> List[str]:
        """Extract markdown links (excluding external URLs)."""
        references = []

        for match in self.link_pattern.finditer(content):
            link_url = match.group(2)

            if not link_url.startswith("http"):
                references.append(link_url)

        return references

    def _extract_pycram_references(self, content: str) -> List[str]:
        """
        Extract PyCRAM-specific references from content.

        Handles:
        - Sphinx-style references (:class:`X`, {func}`Y`)
        - Direct class/function names (e.g., NavigateAction, BulletWorld)
        - Import statements (from pycram.X import Y)
        """
        references = set()  # Use set to avoid duplicates

        # 1. Sphinx-style references
        for pattern in self.pycram_ref_patterns:
            for match in pattern.finditer(content):
                ref = match.group(1).lstrip("~")
                references.add(ref)

        # 2. Extract from import statements (very reliable)
        import_pattern = re.compile(
            r"from\s+pycram[\w.]*\s+import\s+([\w\s,]+)", re.MULTILINE
        )
        for match in import_pattern.finditer(content):
            imports = match.group(1).split(",")
            for imp in imports:
                imp = imp.strip().split(" as ")[0].strip()  # Remove aliases
                if imp and imp != "*":
                    references.add(imp)

        # 3. Direct import (import pycram.X)
        direct_import_pattern = re.compile(r"import\s+(pycram[\w.]+)", re.MULTILINE)
        for match in direct_import_pattern.finditer(content):
            module_path = match.group(1)
            # Extract the last part as reference
            last_part = module_path.split(".")[-1]
            if last_part:
                references.add(last_part)

        # 4. Common PyCRAM class/function names
        # Match CamelCase identifiers (class names) that appear in typical usage contexts
        # - After 'new', 'import', '=', '(', etc.
        # - Standalone with common suffixes
        pycram_patterns = [
            # Specific PyCRAM types
            re.compile(
                r"\b([A-Z][a-z]+(?:Action|Designator|Description|World|Object|Robot|Grasp|Motion|Location|Costmap))\b"
            ),
            # Common data types
            re.compile(r"\b(Pose|Quaternion|Transform|Point|Vector3|Color)\b"),
            # After instantiation or assignment
            re.compile(r"(?:=|\(|,)\s*([A-Z][a-z][A-Za-z0-9]*)\s*\("),
            # Type annotations
            re.compile(r":\s*([A-Z][a-z][A-Za-z0-9]*)\b"),
        ]

        for pattern in pycram_patterns:
            for match in pattern.finditer(content):
                ref = match.group(1)
                # Avoid common false positives
                if ref not in [
                    "The",
                    "This",
                    "That",
                    "None",
                    "True",
                    "False",
                    "Type",
                    "Optional",
                    "List",
                    "Dict",
                    "Set",
                    "Tuple",
                    "Union",
                    "Any",
                ]:
                    references.add(ref)

        return list(references)

    def parse_directory(self, directory: Path) -> Dict[str, MarkdownExample]:
        """
        Parse all Markdown files in a directory.

        Args:
            directory: Path to directory containing Markdown files

        Returns:
            Dictionary mapping file_path -> MarkdownExample
        """
        if not directory.exists():
            print(f"Warning: Directory {directory} does not exist")
            return {}

        parsed_examples = {}

        for md_file in directory.rglob("*.md"):
            try:
                example = self.parse_file(md_file)
                parsed_examples[str(md_file)] = example
            except Exception as e:
                print(f"Error parsing {md_file}: {e}")

        return parsed_examples

    def _populate_section_contains(
        self, section: MarkdownSection, parent_name: str, file_path: str
    ) -> None:
        """
        Recursively populate the contains list for a section and its subsections.

        This populates the 'contains' field with node IDs of subsections and code examples,
        creating BELONGS_TO relationships.

        Args:
            section: Markdown section to process
            parent_name: Name of parent (document title or parent section name)
            file_path: Path to the markdown file
        """
        # Generate this section's name using parent context
        section_name = generate_md_section_name(parent_name, section.title)

        # First, recursively process all subsections (passing this section's name as parent)
        for subsection in section.subsections:
            self._populate_section_contains(subsection, section_name, file_path)

        # Populate contains list with subsection node IDs
        for subsection in section.subsections:
            subsection_name = generate_md_section_name(section_name, subsection.title)
            subsection_node_id = generate_node_id(subsection_name, file_path)
            section.contains.append(subsection_node_id)

        # Populate contains list with code example node IDs (using this section's name)
        for idx, code_example in enumerate(section.code_examples):
            example_name = generate_md_code_example_name(section_name, idx)
            example_node_id = generate_node_id(example_name, file_path)
            section.contains.append(example_node_id)

    def _replace_subsections_with_placeholders(
        self, section: MarkdownSection, section_content: str, file_path: str
    ) -> str:
        """
        Replace subsection content with placeholders to prevent duplication.

        Similar to python_parser's method replacement strategy:
        - Subsections (nested headers) should only exist as child nodes
        - Parent section should reference them via placeholder

        Args:
            section: Parent section containing potential subsections
            section_content: Original content of the section
            file_path: Path to the markdown file

        Returns:
            Modified section content with subsection placeholders
        """
        # Process subsections stored in section.subsections
        if not section.subsections:
            return section_content

        modified_content = section_content
        lines = section_content.split("\n")

        # Sort subsections in reverse order (bottom to top) to avoid line shifts
        subsections_sorted = sorted(
            section.subsections, key=lambda s: s.line_range[0], reverse=True
        )

        # For each subsection, replace its content with a placeholder
        for subsection in subsections_sorted:
            # Find the subsection header in the content
            subsection_header_pattern = re.compile(
                rf"^#{{{subsection.level}}}\s+{re.escape(subsection.title)}$",
                re.MULTILINE,
            )
            match = subsection_header_pattern.search(modified_content)

            if match:
                # Find the end of this subsection in the modified content
                header_line_idx = modified_content[: match.start()].count("\n")
                content_lines = modified_content.split("\n")

                # Find where this subsection ends
                end_line_idx = len(content_lines)
                for i in range(header_line_idx + 1, len(content_lines)):
                    if self.header_pattern.match(content_lines[i]):
                        next_level = len(
                            self.header_pattern.match(content_lines[i]).group(1)
                        )
                        if next_level <= subsection.level:
                            end_line_idx = i
                            break

                # Generate node ID for this subsection (use section name generation)
                subsection_name = generate_md_section_name(file_path, subsection.title)
                subsection_node_id = generate_node_id(subsection_name, file_path)

                # Create placeholder (keep header, replace body)
                subsection_header = content_lines[header_line_idx]
                placeholder = (
                    f"{subsection_header}\n<!-- {{:EXAMPLE:{subsection_node_id}}} -->"
                )

                # Replace subsection content
                original_subsection = "\n".join(
                    content_lines[header_line_idx:end_line_idx]
                )
                modified_content = modified_content.replace(
                    original_subsection, placeholder, 1
                )

        return modified_content

    def _replace_code_examples_with_placeholders(
        self, section: MarkdownSection, section_content: str, file_path: str
    ) -> str:
        """
        Replace code example blocks with placeholders to prevent duplication.

        Code examples are stored as separate nodes, so parent section
        should only reference them.

        Args:
            section: Section containing code examples
            section_content: Original content of the section
            file_path: Path to the markdown file

        Returns:
            Modified section content with code example placeholders
        """

        if not section.code_examples:
            return section_content

        modified_content = section_content

        # Process each code example
        for idx, code_example in enumerate(section.code_examples):
            # Generate node ID for this code example
            example_name = generate_md_code_example_name(section.title, idx)
            example_node_id = generate_node_id(example_name, file_path)

            # Create placeholder that includes the description but replaces code
            # Format: description + placeholder code block
            original_code_block = (
                f"```{code_example.language}\n{code_example.code}\n```"
            )
            placeholder_code = f"```{code_example.language}\n# {{:CODE_EXAMPLE:{example_node_id}}}\n```"

            # Replace code block with placeholder
            if original_code_block in modified_content:
                modified_content = modified_content.replace(
                    original_code_block, placeholder_code, 1
                )

        return modified_content
