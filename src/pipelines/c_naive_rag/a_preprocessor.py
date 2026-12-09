"""
Preprocessor for Naive RAG Pipeline

Loads and chunks documents from multiple source types (Python, RST, Markdown)
for embedding-based retrieval. Uses existing parsers to create structured chunks.

Supports caching to avoid redundant parsing across ablation runs.
"""

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Dict, Any, Optional, TYPE_CHECKING
from enum import Enum

from src._global.constants.paths import Paths
from src._global.base_classes.preprocessor import Preprocessor
from src._global.base_classes.abstract.pipeline_component import PipelineResult
from src._global.base_classes.metadata import ComponentMetadata
from src.preprocessing.parsers.python_parser import PythonCodeParser
from src.preprocessing.parsers.rst_parser import RSTParser
from src.preprocessing.parsers.md_example_parser import MarkdownExampleParser

if TYPE_CHECKING:
    from src.pipelines.c_naive_rag.cache_manager import NaiveRAGCacheManager


logger = logging.getLogger(__name__)

# Regex to detect placeholder patterns
PLACEHOLDER_PATTERN = re.compile(r"\{:[A-Z_]+:[^}]+\}")


from src.pipelines.c_naive_rag._config import SourceType


@dataclass
class DocumentChunk:
    """Represents a chunk of text for embedding."""

    content: str
    source_type: SourceType
    file_path: str
    chunk_id: str
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "content": self.content,
            "source_type": self.source_type.value,
            "file_path": self.file_path,
            "chunk_id": self.chunk_id,
            "metadata": self.metadata,
        }


@dataclass
class ActionDesignator:
    """Represents an action designator for generation."""

    name: str
    code: str
    user_prompt: str
    class_name: Optional[str] = None  # Extracted class name from code
    file_path: Optional[str] = None  # Source file path


@dataclass
class NaiveRAGPreprocessResult(PipelineResult):
    """Result of preprocessing documents for naive RAG."""

    chunks: List[DocumentChunk] = field(default_factory=list)
    action_designators: List[ActionDesignator] = field(default_factory=list)
    total_chunks: int = 0
    chunks_by_source: Dict[str, int] = field(default_factory=dict)

    @property
    def body(self) -> Dict[str, Any]:
        return {
            "total_chunks": self.total_chunks,
            "chunks_by_source": self.chunks_by_source,
            "action_designators": [ad.name for ad in self.action_designators],
        }


class NaiveRAGPreprocessor(Preprocessor):
    """
    Preprocessor that chunks documents from multiple source types.

    Uses specialized parsers for:
    - Python code (PythonCodeParser)
    - RST documentation (RSTParser)
    - Markdown examples (MarkdownExampleParser)
    - Action designators (direct loading)

    Supports optional caching to avoid re-parsing across ablation runs.
    """

    def __init__(
        self,
        source_types: List[SourceType] = None,
        ad_dir: str = "inputs/action_designators",
        cache_manager: Optional["NaiveRAGCacheManager"] = None,
    ):
        """
        Initialize preprocessor.

        Args:
            source_types: List of source types to include. If None, uses all.
            ad_dir: Directory containing action designators
            cache_manager: Optional cache manager for persistent caching
        """
        if source_types is None:
            source_types = [
                SourceType.PYTHON,
                SourceType.RST,
                SourceType.MARKDOWN,
            ]

        self.source_types = source_types
        self.ad_dir = Path(ad_dir)
        self.cache_manager = cache_manager

        # Initialize parsers
        self.python_parser = PythonCodeParser()
        self.rst_parser = RSTParser()
        self.md_parser = MarkdownExampleParser()

        self.config = {
            "source_types": [st.value for st in source_types],
            "ad_directory": str(ad_dir),
        }

    def run(self, data: Any = None) -> NaiveRAGPreprocessResult:
        """
        Chunk all documents from specified source types.

        Uses cache if available, otherwise parses and caches results.

        Returns:
            NaiveRAGPreprocessResult with all chunks and action designators
        """
        # Try loading from cache first
        if self.cache_manager and self.cache_manager.has_preprocess_cache():
            cached_result = self.cache_manager.load_preprocess_cache()
            if cached_result:
                logger.info(
                    f"Loaded {cached_result.total_chunks} chunks from cache "
                    f"(key: {self.cache_manager.cache_key})"
                )
                print(
                    f"  [CACHE HIT] Loaded {cached_result.total_chunks} chunks from cache"
                )
                return cached_result

        # No cache - run full preprocessing
        result = self._preprocess_documents()

        # Save to cache for future runs
        if self.cache_manager:
            self.cache_manager.save_preprocess_cache(result)
            print(f"  [CACHE SAVE] Saved {result.total_chunks} chunks to cache")

        return result

    def _preprocess_documents(self) -> NaiveRAGPreprocessResult:
        """
        Internal method to preprocess all documents (no caching).

        Returns:
            NaiveRAGPreprocessResult with all chunks and action designators
        """
        chunks = []
        chunks_by_source = {}

        # Process each source type
        if SourceType.PYTHON in self.source_types:
            python_chunks = self._chunk_python_files()
            chunks.extend(python_chunks)
            chunks_by_source[SourceType.PYTHON.value] = len(python_chunks)
            print(f"Chunked {len(python_chunks)} Python code segments")

        if SourceType.RST in self.source_types:
            rst_chunks = self._chunk_rst_files()
            chunks.extend(rst_chunks)
            chunks_by_source[SourceType.RST.value] = len(rst_chunks)
            print(f"Chunked {len(rst_chunks)} RST documentation sections")

        if SourceType.MARKDOWN in self.source_types:
            md_chunks = self._chunk_markdown_files()
            chunks.extend(md_chunks)
            chunks_by_source[SourceType.MARKDOWN.value] = len(md_chunks)
            print(f"Chunked {len(md_chunks)} Markdown example sections")

        # Filter out invalid chunks and validate for placeholders
        original_count = len(chunks)
        valid_chunks = []
        placeholder_warnings = 0

        for i, chunk in enumerate(chunks):
            if not hasattr(chunk, "content") or chunk.content is None:
                print(
                    f"Warning: Chunk {i} ({chunk.chunk_id if hasattr(chunk, 'chunk_id') else 'unknown'}) has no content attribute"
                )
                continue
            if not isinstance(chunk.content, str):
                print(
                    f"Warning: Chunk {i} ({chunk.chunk_id}) has non-string content: {type(chunk.content)}"
                )
                continue
            if not chunk.content.strip():
                continue

            # Validate: Check for unexpanded placeholders
            if PLACEHOLDER_PATTERN.search(chunk.content):
                placeholder_warnings += 1
                print(
                    f"WARNING: Chunk {chunk.chunk_id} contains unexpanded placeholders! "
                    f"This will degrade retrieval quality. Consider using _original_full_code."
                )
                # Still add it, but warn

            valid_chunks.append(chunk)

        chunks = valid_chunks
        if len(chunks) < original_count:
            print(f"Filtered out {original_count - len(chunks)} invalid chunks")
        if placeholder_warnings > 0:
            print(
                f"(!)  {placeholder_warnings} chunks contain placeholders - retrieval quality may be degraded!"
            )

        # Load action designators
        action_designators = self._load_action_designators()

        result = NaiveRAGPreprocessResult(
            chunks=chunks,
            action_designators=action_designators,
            total_chunks=len(chunks),
            chunks_by_source=chunks_by_source,
        )

        print(f"Total chunks: {len(chunks)}")
        print(f"Action designators: {len(action_designators)}")

        return result

    def _chunk_python_files(self) -> List[DocumentChunk]:
        """Chunk Python source files using PythonCodeParser."""
        chunks = []
        python_dir = Paths.DATA_SOURCE_DIR.into()

        if not python_dir.exists():
            print(f"Warning: Python source directory not found: {python_dir}")
            return chunks

        # Parse all Python files
        parsed_modules = self.python_parser.parse_directory(python_dir)

        for file_path, module in parsed_modules.items():
            # Create chunks for classes
            for cls in module.classes:
                # Use original full code (before placeholder replacement) for RAG
                # This ensures LLM sees complete code, not {:METHOD:...} placeholders
                class_code = getattr(cls, "_original_full_code", cls.code)

                chunk = DocumentChunk(
                    content=class_code,
                    source_type=SourceType.PYTHON,
                    file_path=file_path,
                    chunk_id=f"python_class_{cls.name}",
                    metadata={
                        "type": "class",
                        "name": cls.name,
                        "class_name": cls.name,  # For filtering
                        "docstring": cls.docstring or "",
                        "methods": [m.name for m in cls.methods],
                        "line_range": cls.line_range,
                    },
                )
                chunks.append(chunk)

                # Also create method chunks for granular retrieval
                # Methods contain original full code (with docstrings)
                for method in cls.methods:
                    method_code = getattr(method, "_original_full_code", method.code)

                    method_chunk = DocumentChunk(
                        content=method_code,
                        source_type=SourceType.PYTHON,
                        file_path=file_path,
                        chunk_id=f"python_method_{cls.name}.{method.name}",
                        metadata={
                            "type": "method",
                            "class": cls.name,
                            "class_name": cls.name,  # For filtering
                            "name": method.name,
                            "docstring": method.docstring or "",
                            "line_range": method.line_range,
                        },
                    )
                    chunks.append(method_chunk)

            # Create chunks for top-level functions
            for func in module.functions:
                func_code = getattr(func, "_original_full_code", func.code)

                chunk = DocumentChunk(
                    content=func_code,
                    source_type=SourceType.PYTHON,
                    file_path=file_path,
                    chunk_id=f"python_function_{func.name}",
                    metadata={
                        "type": "function",
                        "name": func.name,
                        "docstring": func.docstring or "",
                        "line_range": func.line_range,
                    },
                )
                chunks.append(chunk)

        return chunks

    def _expand_placeholders_in_content(self, content: str, source_type: str) -> str:
        """
        Expand CODE_EXAMPLE placeholders in content for naive RAG.

        For RST/Markdown chunks, placeholders reference code examples.
        We replace them with actual code to preserve semantic meaning.

        Args:
            content: Content potentially containing placeholders
            source_type: Source type for logging

        Returns:
            Content with placeholders expanded or removed
        """
        if not PLACEHOLDER_PATTERN.search(content):
            return content

        # For now, simply remove placeholders and add a note
        # Future: could resolve from parsed code_blocks/code_examples
        expanded = content
        placeholders = PLACEHOLDER_PATTERN.findall(content)

        for placeholder in placeholders:
            # Extract the type and ID from placeholder
            # Format: {:CODE_EXAMPLE:DocName_section_code_0_id}
            expanded = expanded.replace(
                placeholder, "\n[Code example omitted - see original documentation]\n"
            )

        return expanded

    def _chunk_rst_files(self) -> List[DocumentChunk]:
        """Chunk RST documentation files using RSTParser."""
        chunks = []
        concepts_dir = Paths.DATA_CONCEPTS_DIR.into()

        if not concepts_dir.exists():
            print(f"Warning: RST concepts directory not found: {concepts_dir}")
            return chunks

        # Parse all RST files
        for rst_file in concepts_dir.rglob("*.rst"):
            try:
                parsed_doc = self.rst_parser.parse_file(rst_file)

                # Create chunks for each section
                for section in parsed_doc.sections:
                    # Expand placeholders in content for naive RAG
                    expanded_content = self._expand_placeholders_in_content(
                        section.content, "rst"
                    )

                    chunk = DocumentChunk(
                        content=expanded_content,
                        source_type=SourceType.RST,
                        file_path=str(rst_file),
                        chunk_id=f"rst_{rst_file.stem}_{section.title}",
                        metadata={
                            "title": section.title,
                            "level": section.level,
                            "code_blocks": len(section.code_blocks),
                        },
                    )
                    chunks.append(chunk)
            except Exception as e:
                print(f"Error parsing RST file {rst_file}: {e}")

        return chunks

    def _chunk_markdown_files(self) -> List[DocumentChunk]:
        """Chunk Markdown example files using MarkdownExampleParser."""
        chunks = []
        examples_dir = Paths.DATA_EXAMPLES_DIR.into()

        if not examples_dir.exists():
            print(f"Warning: Markdown examples directory not found: {examples_dir}")
            return chunks

        # Parse all Markdown files
        for md_file in examples_dir.rglob("*.md"):
            try:
                parsed_doc = self.md_parser.parse_file(md_file)

                # Create chunks for code examples from all sections
                chunk_idx = 0
                for section in parsed_doc.sections:
                    for code_example in section.code_examples:
                        # Combine description and code for better context
                        content = f"{code_example.description}\n\n```{code_example.language}\n{code_example.code}\n```"

                        chunk = DocumentChunk(
                            content=content,
                            source_type=SourceType.MARKDOWN,
                            file_path=str(md_file),
                            chunk_id=f"md_{md_file.stem}_code_{chunk_idx}",
                            metadata={
                                "language": code_example.language,
                                "section": section.title,
                                "description": (
                                    code_example.description[:100] + "..."
                                    if len(code_example.description) > 100
                                    else code_example.description
                                ),
                            },
                        )
                        chunks.append(chunk)
                        chunk_idx += 1

                # Create chunks for sections with text
                for section in parsed_doc.sections:
                    if section.content.strip():
                        # Expand placeholders in markdown section content
                        expanded_content = self._expand_placeholders_in_content(
                            section.content, "markdown"
                        )

                        chunk = DocumentChunk(
                            content=expanded_content,
                            source_type=SourceType.MARKDOWN,
                            file_path=str(md_file),
                            chunk_id=f"md_{md_file.stem}_{section.title}",
                            metadata={
                                "title": section.title,
                                "level": section.level,
                            },
                        )
                        chunks.append(chunk)
            except Exception as e:
                print(f"Error parsing Markdown file {md_file}: {e}")

        return chunks

    def _load_action_designators(self) -> List[ActionDesignator]:
        """Load all action designators."""
        from src._global.constants.action_designators import (
            ActionDesignatorType,
        )
        import ast

        action_designators = []

        if not self.ad_dir.exists():
            raise FileNotFoundError(
                f"Action designator directory not found: {self.ad_dir}"
            )

        ad_files = [
            f
            for f in self.ad_dir.iterdir()
            if f.suffix == ".py" and not f.name.startswith("_")
        ]

        user_prompts = ActionDesignatorType.all_user_prompts()

        for ad_file in ad_files:
            with open(ad_file, "r", encoding="utf-8") as f:
                code = f.read()

            name = ad_file.stem

            # Extract class name from AST
            class_name = None
            try:
                tree = ast.parse(code)
                for node in ast.walk(tree):
                    if isinstance(node, ast.ClassDef):
                        # Get the first class definition (should be the AD class)
                        class_name = node.name
                        break
            except SyntaxError as e:
                print(f"Warning: Could not parse {ad_file} to extract class name: {e}")

            # Find matching user prompt
            user_prompt = None
            for class_name_key, prompt in user_prompts.items():
                if class_name_key.lower().replace("action", "") == name.lower():
                    user_prompt = prompt
                    break

            if user_prompt is None:
                user_prompt = f"Generate code for {name} action."

            action_designators.append(
                ActionDesignator(
                    name=name,
                    code=code,
                    user_prompt=user_prompt,
                    class_name=class_name,
                    file_path=str(ad_file),
                )
            )

        return sorted(action_designators, key=lambda x: x.name)

    def get_metadata(self) -> ComponentMetadata:
        """Return metadata about preprocessing."""
        return ComponentMetadata(
            component_name="NaiveRAGPreprocessor",
            component_type="preprocessor",
            config=self.config,
        )
