"""
Rule-Based Preprocessor for Hybrid Graph RAG to parse the three different
document types: Python source code, RST documentation, and Markdown examples.

Converts documents chunks into RAG nodes and relationships using predefined parsing rules.
"""

from typing import Dict, List, Any, Optional
from pathlib import Path

from src.pipelines.d_hybrid_graph_rag.constants.field_key import FieldKey
from src.pipelines.d_hybrid_graph_rag.constants.nodes_rel_types import (
    NodeModality,
    NodeType,
)
from src.preprocessing.graph_construction.processing.name_translation import (
    generate_node_id,
    extract_module_path,
)
from src.preprocessing.graph_construction.rag_objects.node import Relationship
from src.preprocessing.graph_construction.processing.parsing_rules import (
    create_pycram_parsing_rules,
)
from src.preprocessing.graph_construction.processing.relationship_postprocessor import (
    apply_relationship_fixes,
)
from src.preprocessing.graph_construction.processing.name_translation import (
    generate_rst_section_name,
)
from src.preprocessing.parsers.python_parser import (
    PythonCodeParser,
    PythonModule,
    ParsedClass,
    ParsedFunction,
)
from src.preprocessing.parsers.rst_parser import (
    RSTParser,
    RSTDocument,
    RSTSection,
    RSTCodeBlock,
)
from src.preprocessing.parsers.md_example_parser import (
    MarkdownExampleParser,
    MarkdownExample,
    MarkdownSection,
    MarkdownCodeExample,
)

# ==============================================================================


class RuleBasedPreprocessor:
    """
    Preprocessor that uses parsing rules to create RAG nodes and relationships.
    """

    def __init__(self, metadata_tracker=None, enable_description_generation=True):
        """
        Initializes:
        - Python, RST, and Markdown parsers
        - Rule registry with PyCRAM-specific rules
        - Optional description generator
        - Storage for parsed nodes
        """

        self.python_parser = PythonCodeParser()
        self.rst_parser = RSTParser()
        self.md_parser = MarkdownExampleParser()
        self.rule_registry = create_pycram_parsing_rules()
        self.metadata_tracker = metadata_tracker

        # Storage for parsed nodes
        self.all_nodes: Dict[str, Dict[str, Any]] = {}
        self.node_name_to_id: Dict[str, str] = {}

    # ==========================================================================
    # Convert Parsed Data to Rule Format

    def _convert_python_class(
        self, cls: ParsedClass, module: PythonModule, parent_class_name: str = None
    ) -> Dict[str, Any]:
        """Convert ParsedClass to rule-compatible dictionary."""
        data = {
            "source_type": "python_class",
            FieldKey.NAME.value: cls.name,
            FieldKey.CONTENT.value: cls.code,
            "docstring": cls.docstring,
            "file_path": module.file_path,
            "line_range": cls.line_range,
            "inheritance": cls.inheritance,
            "decorators": cls.decorators,
            "attributes": cls.attributes,
            "defines": cls.defines,  # Child node IDs
        }
        if parent_class_name:
            data["parent_class"] = parent_class_name
        return data

    def _convert_python_method(
        self, method: ParsedFunction, class_name: str, module: PythonModule
    ) -> Dict[str, Any]:
        """Convert ParsedFunction (method) to rule-compatible dictionary."""
        module_path = extract_module_path(module.file_path)
        method_name = f"{class_name}.{method.name}"
        qualified_name = f"{module_path}.{method_name}" if module_path else method_name

        return {
            "source_type": "python_method",
            FieldKey.NAME.value: method_name,
            FieldKey.QUALIFIED_NAME.value: qualified_name,
            FieldKey.CONTENT.value: method.code,
            "docstring": method.docstring,
            "file_path": module.file_path,
            "line_range": method.line_range,
            "parameters": method.args,
            "return_type": method.returns,
            "decorators": method.decorators,
            "class_name": class_name,
        }

    def _convert_python_function(
        self, func: ParsedFunction, module: PythonModule
    ) -> Dict[str, Any]:
        """Convert ParsedFunction to rule-compatible dictionary."""
        return {
            "source_type": "python_function",
            FieldKey.NAME.value: func.name,
            FieldKey.CONTENT.value: func.code,
            "docstring": func.docstring,
            "file_path": module.file_path,
            "line_range": func.line_range,
            "parameters": func.args,
            "return_type": func.returns,
            "decorators": func.decorators,
        }

    def _convert_rst_section(
        self, section: RSTSection, rst_doc: RSTDocument, parent_name: str
    ) -> Dict[str, Any]:
        """Convert RSTSection to rule-compatible dictionary."""
        return {
            "source_type": "rst_section",
            FieldKey.TITLE.value: section.title,
            FieldKey.CONTENT.value: section.content,
            "file_path": rst_doc.file_path,
            "parent_name": parent_name,  # Parent section or document title
            "line_range": section.line_range,
            "section_level": section.level,
            "keywords": [],
            "contains": section.contains,  # Child node IDs
        }

    def _convert_rst_document(self, rst_doc: RSTDocument) -> Dict[str, Any]:
        """Convert RSTDocument to rule-compatible dictionary (CONCEPT node)."""
        return {
            "source_type": "rst_document",
            FieldKey.TITLE.value: rst_doc.title,
            FieldKey.CONTENT.value: "",  # Structural node
            FieldKey.DESCRIPTION.value: f"Documentation concept: {rst_doc.title}",
            "file_path": rst_doc.file_path,
            "cross_references": list(rst_doc.cross_references),
            "contains": rst_doc.contains,  # Child node IDs
            "keywords": [],  # Extract from title
        }

    def _convert_rst_code_block(
        self,
        code_block: RSTCodeBlock,
        index: int,
        parent_section_name: str,
        file_path: str,
    ) -> Dict[str, Any]:
        """Convert CodeBlock to rule-compatible dictionary."""
        file_name = Path(file_path).stem
        return {
            "source_type": "rst_code_block",
            FieldKey.CONTENT.value: code_block.code,
            FieldKey.DESCRIPTION.value: code_block.description,
            "language": "python",  # Assuming Python for now
            "caption": code_block.caption,
            "file_path": file_path,
            "file_name": file_name,
            "line_range": code_block.line_range,
            "index": index,
            "parent_section_name": parent_section_name,  # Full hierarchical name
            "pycram_references": [],
            "keywords": [],
        }

    def _convert_md_section(
        self, section: MarkdownSection, md_doc: MarkdownExample, parent_name: str
    ) -> Dict[str, Any]:
        """Convert MarkdownSection to rule-compatible dictionary (EXAMPLE node)."""
        return {
            "source_type": "md_section",
            FieldKey.TITLE.value: section.title,
            FieldKey.CONTENT.value: section.content,
            "file_path": md_doc.file_path,
            "parent_name": parent_name,  # Parent section or document title
            "line_range": section.line_range,
            "section_level": section.level,
            "pycram_references": section.pycram_references,
            "cross_references": section.cross_references,
            "is_jupyter": md_doc.jupyter_metadata.get("is_jupyter", False),
            "contains": section.contains,  # Child node IDs
            "keywords": [],
        }

    def _convert_md_example_file(self, md_doc: MarkdownExample) -> Dict[str, Any]:
        """Convert MarkdownExample file to rule-compatible dictionary (EXAMPLE structural node)."""
        return {
            "source_type": "md_example_file",
            FieldKey.TITLE.value: md_doc.title,
            FieldKey.CONTENT.value: "",  # Structural node
            FieldKey.DESCRIPTION.value: f"Tutorial/Example: {md_doc.title}",
            "file_path": md_doc.file_path,
            "is_jupyter": md_doc.jupyter_metadata.get("is_jupyter", False),
            "jupyter_metadata": md_doc.jupyter_metadata,
            "contains": md_doc.contains,  # Child node IDs
            "pycram_references": [],
            "keywords": [],
        }

    def _convert_md_code_example(
        self, code_example: MarkdownCodeExample, index: int, parent_section_name: str
    ) -> Dict[str, Any]:
        """Convert MarkdownCodeExample to rule-compatible dictionary (CODE_EXAMPLE node)."""
        file_name = Path(code_example.file_path).stem
        return {
            "source_type": "md_code_example",
            FieldKey.DESCRIPTION.value: code_example.description,
            FieldKey.CONTENT.value: code_example.code,
            "language": code_example.language,
            "file_path": code_example.file_path,
            "file_name": file_name,
            "line_range": code_example.line_range,
            "index": index,
            "section_title": code_example.section_title,
            "parent_section_name": parent_section_name,  # Full hierarchical name
            "pycram_references": code_example.pycram_references,
            "cross_references": code_example.cross_references,
            "keywords": [],
        }

    def _convert_python_module(self, module: PythonModule) -> Dict[str, Any]:
        """Convert PythonModule to rule-compatible dictionary."""
        from pathlib import Path

        module_name = Path(module.file_path).stem
        module_path = extract_module_path(module.file_path)
        return {
            "source_type": "python_module",
            FieldKey.NAME.value: module_name,
            FieldKey.CONTENT.value: module_path,  # Store module path in content field
            "module_docstring": module.module_docstring or "",
            "file_path": module.file_path,
            "lines": module.lines,
            "imports": module.imports,
            "dependencies": list(module.dependencies),
            "defines": module.defines,  # Child node IDs
        }

    # ==========================================================================
    # Process Raw Parsed Data

    def _process_class_recursively(
        self, cls: ParsedClass, module: PythonModule, parent_name: str = ""
    ) -> List[Dict[str, Any]]:
        """
        Recursively process a class and its inner classes.
        """

        raw_data_items = []

        # Build fully qualified class name
        full_class_name = f"{parent_name}.{cls.name}" if parent_name else cls.name

        # Add the class itself
        class_data = self._convert_python_class(cls, module, parent_name)
        if parent_name:
            # Update name to be fully qualified for nested classes
            class_data[FieldKey.NAME.value] = full_class_name
        raw_data_items.append(class_data)

        # Process methods of this class
        for method in cls.methods:
            method_data = self._convert_python_method(method, full_class_name, module)
            raw_data_items.append(method_data)

        # Recursively process inner classes
        for inner_class in cls.inner_classes:
            inner_items = self._process_class_recursively(
                inner_class, module, full_class_name
            )
            raw_data_items.extend(inner_items)

        return raw_data_items

    def process_python_modules(
        self, parsed_modules: Dict[str, PythonModule]
    ) -> List[Dict[str, Any]]:
        """
        Convert parsed Python modules to rule-compatible format.
        Now includes MODULE structural nodes.
        """

        raw_data_items = []

        for file_path, module in parsed_modules.items():
            # Add MODULE structural node
            raw_data_items.append(self._convert_python_module(module))

            for cls in module.classes:
                class_items = self._process_class_recursively(cls, module)
                raw_data_items.extend(class_items)

            for func in module.functions:
                raw_data_items.append(self._convert_python_function(func, module))

        return raw_data_items

    def process_rst_documents(
        self, parsed_rst_docs: Dict[str, RSTDocument]
    ) -> List[Dict[str, Any]]:
        """
        Convert parsed RST documents to rule-compatible format.
        Now includes CONCEPT structural nodes.

        Args:
            parsed_rst_docs: Dictionary of file_path -> RSTDocument

        Returns:
            List of raw data dictionaries ready for rule processing
        """
        raw_data_items = []

        for file_path, rst_doc in parsed_rst_docs.items():
            # Add CONCEPT structural node (document-level)
            raw_data_items.append(self._convert_rst_document(rst_doc))

            # Process sections recursively (with document title as parent)
            for section in rst_doc.sections:
                section_items = self._process_rst_section_recursive(
                    section, rst_doc, parent_name=rst_doc.title
                )
                raw_data_items.extend(section_items)

        return raw_data_items

    def _process_rst_section_recursive(
        self, section: RSTSection, rst_doc: RSTDocument, parent_name: str
    ) -> List[Dict[str, Any]]:
        """
        Recursively process an RST section and all its subsections.

        Args:
            section: The section to process
            rst_doc: The parent RST document
            parent_name: Name of the parent (document title or parent section name)

        Returns:
            List of raw data items for this section, its code blocks, and subsections
        """
        items = []

        # Skip empty sections
        if not section.title.strip() and not section.content.strip():
            return items

        section_name = generate_rst_section_name(parent_name, section.title)

        # Add the section itself (pass parent_name for name generation)
        items.append(self._convert_rst_section(section, rst_doc, parent_name))

        # Process code blocks within this section (passing section's full name)
        for idx, code_block in enumerate(section.code_blocks):
            items.append(
                self._convert_rst_code_block(
                    code_block, idx, section_name, rst_doc.file_path
                )
            )

        # Recursively process subsections (passing this section's name as parent)
        for subsection in section.subsections:
            subsection_items = self._process_rst_section_recursive(
                subsection, rst_doc, parent_name=section_name
            )
            items.extend(subsection_items)

        return items

    def process_md_examples(
        self, parsed_md_examples: Dict[str, MarkdownExample]
    ) -> List[Dict[str, Any]]:
        """
        Convert parsed Markdown examples to rule-compatible format.
        Now includes EXAMPLE file-level structural nodes.

        Structure:
        - Each file -> EXAMPLE node (structural)
        - Each section (header) -> EXAMPLE node (recursively processes subsections)
        - Each code example (text+code) -> CODE_EXAMPLE node

        Args:
            parsed_md_examples: Dictionary of file_path -> MarkdownExample

        Returns:
            List of raw data dictionaries ready for rule processing
        """
        raw_data_items = []

        for file_path, md_doc in parsed_md_examples.items():
            # Add EXAMPLE file-level structural node
            raw_data_items.append(self._convert_md_example_file(md_doc))

            # Process each top-level section recursively (with document title as parent)
            for section in md_doc.sections:
                section_items = self._process_md_section_recursive(
                    section, md_doc, parent_name=md_doc.title
                )
                raw_data_items.extend(section_items)

        return raw_data_items

    def _process_md_section_recursive(
        self, section: MarkdownSection, md_doc: MarkdownExample, parent_name: str
    ) -> List[Dict[str, Any]]:
        """
        Recursively process a markdown section and all its subsections.

        Args:
            section: The section to process
            md_doc: The parent markdown document
            parent_name: Name of the parent (document title or parent section name)

        Returns:
            List of raw data items for this section, its code examples, and subsections
        """
        items = []

        # Skip empty sections (both title and content empty)
        # These are structural artifacts from the parser
        if not section.title.strip() and not section.content.strip():
            return items

        # Generate this section's full hierarchical name
        from src.preprocessing.graph_construction.processing.name_translation import (
            generate_md_section_name,
        )

        section_name = generate_md_section_name(parent_name, section.title)

        # Add the section itself (pass parent_name for name generation)
        items.append(self._convert_md_section(section, md_doc, parent_name))

        # Process code examples within this section (passing section's full name)
        for idx, code_example in enumerate(section.code_examples):
            # Only process Python code examples
            if code_example.language.lower() in ["python", "py"]:
                items.append(
                    self._convert_md_code_example(code_example, idx, section_name)
                )

        # Recursively process subsections (passing this section's name as parent)
        for subsection in section.subsections:
            subsection_items = self._process_md_section_recursive(
                subsection, md_doc, parent_name=section_name
            )
            items.extend(subsection_items)

        return items

    # ========================================
    # Apply Rules to Create Nodes

    def create_nodes_from_raw_data(
        self, raw_data_items: List[Dict[str, Any]], debug: bool = False
    ) -> Dict[str, Dict[str, Any]]:
        """
        Apply parsing rules to raw data to create nodes-like dictionaries.
        - look up parsing rule for each raw data item
        - generate unique IDs for each node
        - saves and returns dictionary of nodes
        """

        nodes = {}
        rejected_items = []  # Track rejected items for debugging
        rejected_by_type = {}  # Count rejections by source_type

        for raw_data in raw_data_items:

            node_attrs = self.rule_registry.parse_node(raw_data, debug=debug)

            if node_attrs is None:
                # Track rejected item
                source_type = raw_data.get("source_type", "unknown")
                rejected_items.append(raw_data)
                rejected_by_type[source_type] = rejected_by_type.get(source_type, 0) + 1
                continue

            node_id = generate_node_id(
                node_attrs.get(FieldKey.NAME.value),
                node_attrs.get(FieldKey.FILE_PATH.value),
            )

            nodes[node_id] = node_attrs
            self.node_name_to_id[node_attrs[FieldKey.NAME.value]] = node_id

        # Log rejection statistics
        if rejected_items:
            print(f"    Rejected {len(rejected_items)} items during parsing:")
            for source_type, count in sorted(rejected_by_type.items()):
                print(f"     - {source_type}: {count} rejected")

            if debug:
                print("\n   Debug: Sample rejected items:")
                for item in rejected_items[:5]:  # Show first 5 rejected items
                    print(
                        f"     - source_type={item.get('source_type')}, name={item.get('name', item.get('title', 'N/A'))}"
                    )

        return nodes

    # ==========================================================================
    # Processing Complete /data/* Directories, one for each document type

    def process_directory(
        self, source_dir: Path, concepts_dir: Path, examples_dir: Optional[Path] = None
    ) -> Dict[str, Dict[str, Any]]:
        """
        Preprocessing entry method: processes source code and documentation directories to create RAG nodes.
        """

        print("1. Parsing Python code...")
        parsed_modules = {}
        if source_dir.exists():
            parsed_modules = self.python_parser.parse_directory(source_dir)
            print(f"    Parsed {len(parsed_modules)} Python modules")

            if self.metadata_tracker:
                for module in parsed_modules.values():
                    file_path = str(module.file_path)
                    file_size = (
                        Path(file_path).stat().st_size
                        if Path(file_path).exists()
                        else 0
                    )

                    self.metadata_tracker.start_document(
                        file_path, "python", file_size, module.lines
                    )
        else:
            print(f"   ✗ Source directory not found: {source_dir}")

        print("2. Parsing RST documentation...")
        parsed_rst_docs = {}
        if concepts_dir.exists():
            parsed_rst_docs = self.rst_parser.parse_directory(concepts_dir)
            print(f"    Parsed {len(parsed_rst_docs)} RST documents")

            # Track each RST file in metadata
            if self.metadata_tracker:
                for doc in parsed_rst_docs.values():
                    file_path = str(doc.file_path)
                    file_size = (
                        Path(file_path).stat().st_size
                        if Path(file_path).exists()
                        else 0
                    )
                    line_count = len(doc.content.splitlines()) if doc.content else 0
                    self.metadata_tracker.start_document(
                        file_path, "rst", file_size, line_count
                    )
        else:
            print(f"   ✗ Concepts directory not found: {concepts_dir}")

        print("3. Parsing Markdown examples...")
        parsed_md_examples = {}
        if examples_dir and examples_dir.exists():
            parsed_md_examples = self.md_parser.parse_directory(examples_dir)
            print(f"    Parsed {len(parsed_md_examples)} Markdown examples")

            if self.metadata_tracker:
                for example in parsed_md_examples.values():
                    file_path = str(example.file_path)
                    file_size = (
                        Path(file_path).stat().st_size
                        if Path(file_path).exists()
                        else 0
                    )
                    line_count = 0
                    if example.sections:
                        for section in example.sections:
                            if section.line_range:
                                line_count += (
                                    section.line_range[1] - section.line_range[0]
                                )

                    self.metadata_tracker.start_document(
                        file_path, "markdown", file_size, line_count
                    )
        else:
            print(f"   ✗ Examples directory not found or not provided: {examples_dir}")

        print("4. Converting parsed data to rule format...")
        python_raw_data = self.process_python_modules(parsed_modules)
        rst_raw_data = self.process_rst_documents(parsed_rst_docs)
        md_raw_data = self.process_md_examples(parsed_md_examples)
        all_raw_data = python_raw_data + rst_raw_data + md_raw_data
        print(f"    Prepared {len(all_raw_data)} items for rule processing")

        print("5. Applying node parsing rules...")
        nodes = self.create_nodes_from_raw_data(all_raw_data)
        print(f"    Created {len(nodes)} nodes")

        print("6. Building symbolic relationships between nodes...")
        total_relationships = 0
        for node_id, node_attrs in nodes.items():
            relationships = self.rule_registry.find_relationships(
                node_id, node_attrs, nodes
            )
            node_attrs[Relationship.plural_key()] = relationships
            total_relationships += len(relationships)
        print(f"    Created {total_relationships} relationships")

        print("7. Applying relationship post-processing...")
        fix_stats = apply_relationship_fixes(nodes, verbose=False)
        total_fixes = sum(fix_stats.values())
        if total_fixes > 0:
            print(f"    Applied {total_fixes} relationship fixes")
            # Recount relationships after fixes
            total_relationships = sum(
                len(node.get(Relationship.plural_key(), [])) for node in nodes.values()
            )
        else:
            print(f"    No relationship fixes needed")

        if self.metadata_tracker:
            all_file_paths = (
                list(parsed_modules.keys())
                + list(parsed_rst_docs.keys())
                + list(parsed_md_examples.keys())
            )
            for file_path in all_file_paths:
                self.metadata_tracker.finish_document(file_path=str(file_path))

        # Count node types
        node_type_counts = {}
        for node in nodes.values():
            node_type = node.get(NodeType.dictkey(), "unknown")
            node_type_counts[node_type] = node_type_counts.get(node_type, 0) + 1

        print("   Node types:")
        for node_type, count in sorted(node_type_counts.items()):
            print(f"     - {node_type}: {count}")

        chunks_data = {}
        for node_id, node_attrs in nodes.items():
            # Skip nodes missing required fields
            if (
                FieldKey.NAME.value not in node_attrs
                or FieldKey.CONTENT.value not in node_attrs
            ):
                print(f"    Skipping node {node_id}: missing name or content field")
                continue

            chunks_data[node_id] = {
                FieldKey.NAME.value: node_attrs[FieldKey.NAME.value],
                NodeType.dictkey(): node_attrs.get(NodeType.dictkey()),
                NodeModality.dictkey(): node_attrs.get(NodeModality.dictkey()),
                FieldKey.CONTENT.value: node_attrs[FieldKey.CONTENT.value],
                FieldKey.DESCRIPTION.value: node_attrs.get(FieldKey.DESCRIPTION.value),
                FieldKey.FILE_PATH.value: node_attrs.get(FieldKey.FILE_PATH.value),
                Relationship.plural_key(): node_attrs.get(
                    Relationship.plural_key(), []
                ),
            }

        print(f"    Created {len(chunks_data)} data entries")
        print(" Rule-based preprocessing complete!")

        return chunks_data
