"""
RST Documentation Parser for PyCRAM
Extracts structured information from reStructuredText files and creates document segments
for embedding in RAG experiments.
"""

import re
from pathlib import Path
from typing import Dict, List, Optional, Set, Union, Any, Tuple
from dataclasses import dataclass

from src.pipelines.d_hybrid_graph_rag.constants.nodes_rel_types import NodeType
from src._global.mixins.casting import WithKey
from src.preprocessing.graph_construction.processing.name_translation import (
    generate_node_id,
    generate_rst_section_name,
    generate_rst_code_example_name,
)


@dataclass
class RSTSection(WithKey):
    """
    Represents a parsed RST section with metadata.
    """

    title: str
    level: int  # Header level (1-6)
    content: str
    line_range: Tuple[int, int]
    code_blocks: List["RSTCodeBlock"]
    subsections: List["RSTSection"]
    references: List[str]  # Cross-references to other docs/code
    contains: List[str] = (
        None  # List of node IDs this section contains (subsections, code blocks)
    )

    def __post_init__(self):
        if self.contains is None:
            self.contains = []

    @classmethod
    def dictkey(cls) -> str:
        return "rst_section"


@dataclass
class RSTCodeBlock(WithKey):
    """
    Represents a code block found in RST documentation.
    """

    code: str
    line_range: Tuple[int, int]
    caption: Optional[str] = None
    original_text: Optional[str] = None  # Original RST format before cleaning
    description: str = ""  # Text that follows the code block (explanation/context)

    @classmethod
    def dictkey(cls) -> str:
        return "rst_code"


@dataclass
class RSTDocument(WithKey):
    """
    Represents a complete parsed RST document ( from '/data/concepts/[thisDoc].rst' )
    """

    file_path: str
    title: str
    content: str
    sections: List[RSTSection]
    code_blocks: List[RSTCodeBlock]
    cross_references: Set[str]
    contains: List[str] = (
        None  # List of node IDs this document contains (top-level sections)
    )

    def __post_init__(self):
        if self.contains is None:
            self.contains = []

    @classmethod
    def dictkey(cls) -> str:
        return "rst_document"


class RSTParser:
    """
    Parser for reStructuredText files that extracts documentation segments
    and identifies connections to PyCRAM code ( from '/data/concepts/[*files].rst' ).
    """

    def __init__(self):
        # RST header patterns
        self.header_patterns = [
            (re.compile(r"^=+$"), 1),  # Level 1: =====
            (re.compile(r"^-+$"), 2),  # Level 2: -----
            (re.compile(r"^\^+$"), 3),  # Level 3: ^^^^^
            (re.compile(r'^"+$'), 4),  # Level 4: """""
            (re.compile(r"^#+$"), 5),  # Level 5: #####
            (re.compile(r"^\*+$"), 6),  # Level 6: *****
        ]

        # Code block pattern
        # use [ \t] instead of \s to avoid capturing non-indented text after blank lines
        # Pattern allows blank lines within code but stops at non-indented text
        self.code_block_pattern = re.compile(
            r"^\.\. code-block::\s*(\w+)?\s*\n((?:[ \t]+.*\n|\n)*)", re.MULTILINE
        )

        # Cross-reference patterns
        self.ref_patterns = [
            re.compile(r":ref:`([^`]+)`"),
            re.compile(r":doc:`([^`]+)`"),
            re.compile(r":class:`([^`]+)`"),
            re.compile(r":func:`([^`]+)`"),
            re.compile(r":meth:`([^`]+)`"),
        ]

    def parse_file(self, file_path: Path) -> RSTDocument:
        """
        Parse a single RST file and return structured representation.
        """

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
        except ValueError as e:
            print(f"Could not read {file_path}: {e}")
            return

        lines = content.split("\n")

        # Extract title, sections, code blocks, references, and concepts

        title = self._extract_document_title(lines)
        sections = self._parse_sections(lines)
        code_blocks = self._extract_code_blocks(content)
        cross_refs = self._extract_cross_references(content)

        rst_doc = RSTDocument(
            file_path=str(file_path),
            title=title,
            content=content,
            sections=sections,
            code_blocks=code_blocks,
            cross_references=cross_refs,
        )

        # Post-process sections to replace code blocks with placeholders
        for section in rst_doc.sections:
            # Extract code blocks that belong to this section
            section.code_blocks = self._extract_code_blocks(section.content)
            # Replace them with placeholders (passing document title as parent context)
            if section.code_blocks:
                section.content = self._replace_code_blocks_with_placeholders(
                    section, rst_doc.title, str(file_path)
                )
            # Populate contains list (using document title as parent)
            self._populate_section_contains(section, rst_doc.title, str(file_path))

        # Populate document's contains list with top-level sections
        for section in rst_doc.sections:
            section_name = generate_rst_section_name(rst_doc.title, section.title)
            section_node_id = generate_node_id(section_name, str(file_path))
            rst_doc.contains.append(section_node_id)

        return rst_doc

    def _extract_document_title(self, lines: List[str]) -> str:
        """Extract the main document title."""

        for i, line in enumerate(lines):
            if i + 1 < len(lines):
                next_line = lines[i + 1]
                for pattern, level in self.header_patterns:
                    if pattern.match(next_line) and len(next_line) >= len(line):
                        if level == 1:  # Main title
                            return line.strip()

        # Fallback: use filename
        return "Untitled Document"

    def _parse_sections(self, lines: List[str]) -> List[RSTSection]:
        """Parse into all indivual sections from all lines in the document."""

        sections = []
        current_section = None

        i = 0
        while i < len(lines):
            line = lines[i].strip()

            # Check if next line is a header underline
            if i + 1 < len(lines):
                next_line = lines[i + 1].strip()
                header_level = self._get_header_level(next_line, len(line))

                if header_level > 0:
                    # Close current section if exists
                    if current_section:
                        current_section.content = current_section.content.strip()
                        sections.append(current_section)

                    # Create new section
                    start_line = i
                    current_section = RSTSection(
                        title=line,
                        level=header_level,
                        content="",
                        line_range=(start_line, start_line),
                        code_blocks=[],
                        subsections=[],
                        references=[],
                    )

                    i += 2  # Skip header and underline
                    continue

            # Add content to current section
            if current_section:
                current_section.content += lines[i] + "\n"
                current_section.line_range = (current_section.line_range[0], i)

            i += 1

        # Add final section
        if current_section:
            current_section.content = current_section.content.strip()
            sections.append(current_section)

        return sections

    def _get_header_level(self, underline: str, title_length: int) -> int:
        """Determine header level from underline pattern."""

        if len(underline) < title_length:
            return 0

        for pattern, level in self.header_patterns:
            if pattern.match(underline):
                return level

        return 0

    def _extract_code_blocks(self, content: str) -> List[RSTCodeBlock]:
        """Extract all code blocks from the .rst - document."""

        code_blocks = []
        matches = list(self.code_block_pattern.finditer(content))

        for i, match in enumerate(matches):
            code_content = match.group(2)
            original_text = match.group(0)  # Store full match including directive

            # Clean up indentation
            lines = code_content.split("\n")
            min_indent = float("inf")
            for line in lines:
                if line.strip():
                    indent = len(line) - len(line.lstrip())
                    min_indent = min(min_indent, indent)

            if min_indent != float("inf"):
                cleaned_lines = []
                for line in lines:
                    if line.strip():
                        cleaned_lines.append(line[min_indent:])
                    else:
                        cleaned_lines.append("")
                code_content = "\n".join(cleaned_lines).strip()

            # Calculate line range (approximation)
            start_line = content[: match.start()].count("\n")
            end_line = content[: match.end()].count("\n")

            # Extract description text that follows this code block
            description = ""
            if i + 1 < len(matches):
                # Text between this code block and the next
                text_after = content[match.end() : matches[i + 1].start()].strip()
            else:
                # Text from this code block to the end of content
                text_after = content[match.end() :].strip()

            # Only take the first paragraph/block after the code as description
            # Stop at next directive, image, header, or after reasonable amount
            if text_after:
                # Stop at next RST directive or image
                directive_pattern = re.compile(r"^\.\.\s+\w+::", re.MULTILINE)
                directive_match = directive_pattern.search(text_after)
                if directive_match:
                    description = text_after[: directive_match.start()].strip()
                else:
                    # Take up to first blank line or max 500 chars
                    lines_after = text_after.split("\n\n", 1)
                    description = lines_after[0].strip()
                    # Limit to reasonable length
                    if len(description) > 500:
                        description = description[:500].rsplit(" ", 1)[0] + "..."

            code_block = RSTCodeBlock(
                code=code_content,
                line_range=(start_line, end_line),
                original_text=original_text,
                description=description,
            )
            code_blocks.append(code_block)

        return code_blocks

    def _populate_section_contains(
        self, section: RSTSection, parent_name: str, file_path: str
    ) -> None:
        """
        Recursively populate the contains list for a section and its subsections.

        This populates the 'contains' field with node IDs of subsections and code blocks,
        creating BELONGS_TO relationships.

        Args:
            section: RST section to process
            parent_name: Name of the parent (document title or parent section name)
            file_path: Path to the RST file
        """
        # Generate this section's name using parent context
        section_name = generate_rst_section_name(parent_name, section.title)

        # First, recursively process all subsections (passing this section's name as parent)
        for subsection in section.subsections:
            self._populate_section_contains(subsection, section_name, file_path)

        # Populate contains list with subsection node IDs
        for subsection in section.subsections:
            subsection_name = generate_rst_section_name(section_name, subsection.title)
            subsection_node_id = generate_node_id(subsection_name, file_path)
            section.contains.append(subsection_node_id)

        # Populate contains list with code block node IDs (using this section's name)
        for idx, code_block in enumerate(section.code_blocks):
            example_name = generate_rst_code_example_name(section_name, idx)
            example_node_id = generate_node_id(example_name, file_path)
            section.contains.append(example_node_id)

    def _extract_cross_references(self, content: str) -> Set[str]:
        """Extract cross-references to other documents or code.
        Extracts references defined by :ref:, :doc:, :class:, :func:, and :meth: roles.
        """

        references = set()

        for pattern in self.ref_patterns:
            matches = pattern.findall(content)
            references.update(matches)

        return references

    def create_document_segments(self, rst_doc: RSTDocument) -> List[Dict[str, Any]]:
        """
        Create document segments suitable for embedding.
        """
        segments = []

        # Create segment for document overview with title for better context
        if rst_doc.title and len(rst_doc.content.strip()) > 100:
            intro_content = self._extract_introduction(rst_doc.content)
            if intro_content:
                segments.append(
                    {
                        "text": f"{rst_doc.title}\n\n{intro_content}",
                        "metadata": {
                            NodeType.dictkey(): "document_overview",
                            "title": rst_doc.title,
                            "file": rst_doc.file_path,
                            "concepts": list(rst_doc.pycram_concepts),
                            "line_range": (1, 50),
                        },
                    }
                )

        # Create segments for each section
        section_count = 0
        for section in rst_doc.sections:
            if (
                len(section.content.strip()) > 10
            ):  # Include more sections - only skip truly empty ones
                segments.append(
                    {
                        "text": f"{section.title}\n\n{section.content}",
                        "metadata": {
                            NodeType.dictkey(): "section",
                            "title": section.title,
                            "section_level": section.level,
                            "file": rst_doc.file_path,
                            "line_range": section.line_range,
                            "concepts": self._extract_concepts_from_text(
                                section.content
                            ),
                        },
                    }
                )
                section_count += 1

        # If no meaningful sections were found, extract paragraphs as fallback
        if section_count == 0:
            paragraphs = self._extract_paragraphs(rst_doc.content)
            for i, paragraph in enumerate(paragraphs):
                segments.append(
                    {
                        "text": paragraph,
                        "metadata": {
                            NodeType.dictkey(): "paragraph",
                            "title": f"Content paragraph {i+1}",
                            "section_level": 1,
                            "file": rst_doc.file_path,
                            "line_range": (
                                0,
                                0,
                            ),
                        },
                    }
                )

        # Create segments for code examples
        for i, code_block in enumerate(rst_doc.code_blocks):
            if (
                code_block.language.lower() == "python"
                and len(code_block.code.strip()) > 20
            ):
                segments.append(
                    {
                        "text": code_block.code,
                        "metadata": {
                            NodeType.dictkey(): "code_example",
                            "language": code_block.language,
                            "file": rst_doc.file_path,
                            "line_range": code_block.line_range,
                            "example_index": i,
                        },
                    }
                )

        return segments

    def _extract_introduction(self, content: str) -> Optional[str]:
        """Extract document introduction (first meaningful paragraph)."""
        lines = content.split("\n")
        intro_lines = []

        for line in lines:
            line = line.strip()
            if not line:
                if intro_lines:  # Stop at first empty line after content
                    break
                continue

            # Skip RST directives and headers
            if (
                line.startswith("..")
                or line.startswith("===")
                or line.startswith("---")
            ):
                continue

            intro_lines.append(line)

        return " ".join(intro_lines)

    def _extract_paragraphs(self, content: str) -> List[str]:
        """Extract paragraphs from content as fallback when sections are sparse."""
        # Split content into paragraphs (separated by double newlines)
        paragraphs = content.split("\n\n")

        cleaned_paragraphs = []
        for para in paragraphs:
            # Clean up the paragraph
            lines = para.strip().split("\n")
            cleaned_lines = []

            for line in lines:
                line = line.strip()
                # Skip RST directives, headers, and other markup
                if (
                    not line
                    or line.startswith("..")
                    or line.startswith("===")
                    or line.startswith("---")
                    or line.startswith("^^^")
                    or line.startswith('"""')
                    or line.startswith("###")
                    or line.startswith("***")
                ):
                    continue
                cleaned_lines.append(line)

            if cleaned_lines:
                cleaned_para = " ".join(cleaned_lines)
                if len(cleaned_para) > 30:
                    cleaned_paragraphs.append(cleaned_para)

        return cleaned_paragraphs

    def link_with_code_concepts(
        self, rst_doc: RSTDocument, parsed_modules: Dict[str, Any]
    ) -> List[Tuple[str, str, str]]:
        """Create links between documentation concepts and code elements."""
        links = []

        # Extract all class and function names from parsed modules
        code_elements = {}
        for module_path, module in parsed_modules.items():
            for cls in module.classes:
                code_elements[cls.name] = {
                    NodeType.dictkey(): "class",
                    "module": module_path,
                    "element": cls,
                }
                for method in cls.methods:
                    code_elements[f"{cls.name}.{method.name}"] = {
                        NodeType.dictkey(): "method",
                        "module": module_path,
                        "element": method,
                        "parent_class": cls.name,
                    }

            for func in module.functions:
                code_elements[func.name] = {
                    NodeType.dictkey(): "function",
                    "module": module_path,
                    "element": func,
                }

        # Find mentions of code elements in documentation
        for concept in rst_doc.pycram_concepts:
            if concept in code_elements:
                code_info = code_elements[concept]
                links.append(
                    (
                        rst_doc.file_path,
                        code_info["module"],
                        f"Documentation for {concept} found in {rst_doc.title}",
                    )
                )

        # Check code examples for actual imports/usage
        for code_block in rst_doc.code_blocks:
            if code_block.language.lower() == "python":
                for element_name, code_info in code_elements.items():
                    if element_name in code_block.code:
                        links.append(
                            (
                                rst_doc.file_path,
                                code_info["module"],
                                f"Code example uses {element_name}",
                            )
                        )

        return links

    def parse_directory(
        self, directory_path: Union[str, Path]
    ) -> Dict[str, RSTDocument]:
        """Parse all RST files in a directory."""
        directory_path = Path(directory_path)
        parsed_docs = {}

        for rst_file in directory_path.rglob("*.rst"):
            if rst_file.name.startswith("."):
                continue

            try:
                rst_doc = self.parse_file(rst_file)
                parsed_docs[str(rst_file)] = rst_doc
            except ValueError as e:
                print(f"Warning: Could not parse {rst_file}: {e}")

        return parsed_docs

    def extract_embedding_data(
        self, rst_doc: RSTDocument
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Extract data formatted for embedding models."""

        embedding_data = {"docs": [], "code": []}

        # Add document segments to docs
        segments = self.create_document_segments(rst_doc)
        for segment in segments:
            if segment["metadata"][NodeType.dictkey()] == "code_example":
                embedding_data["code"].append(segment)
            else:
                embedding_data["docs"].append(segment)

        return embedding_data

    def _replace_code_blocks_with_placeholders(
        self, section: RSTSection, parent_name: str, file_path: str
    ) -> str:
        """
        Replace code blocks in section content with placeholders

        Args:
            section: RST section containing code blocks
            parent_name: Name of parent (document title or parent section name)
            file_path: Path to the RST file

        Returns:
            Modified section content with code block placeholders
        """
        if not section.code_blocks:
            return section.content

        modified_content = section.content

        # Generate this section's name for code block naming
        section_name = generate_rst_section_name(parent_name, section.title)

        for i, code_block in enumerate(section.code_blocks):
            # Generate node ID using section name (not file path) for proper context
            code_name = generate_rst_code_example_name(section_name, i)
            code_node_id = generate_node_id(code_name, file_path)

            # Create placeholder
            placeholder = (
                f".. code-block:: python\n\n   # {{:CODE_EXAMPLE:{code_node_id}}}"
            )

            # Use original_text for matching if available, otherwise fall back to pattern matching
            if (
                code_block.original_text
                and code_block.original_text in modified_content
            ):
                modified_content = modified_content.replace(
                    code_block.original_text, placeholder, 1
                )
            else:
                # Fallback: pattern-based matching (old approach)
                code_block_pattern = re.compile(
                    r"^\.\. code-block::\s*\w*\s*\n(?:\s+.*\n)*", re.MULTILINE
                )
                matches = list(code_block_pattern.finditer(modified_content))
                for match in matches:
                    if code_block.code in match.group(0):
                        modified_content = (
                            modified_content[: match.start()]
                            + placeholder
                            + modified_content[match.end() :]
                        )
                        break

        return modified_content
