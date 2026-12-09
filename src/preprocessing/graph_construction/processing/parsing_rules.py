"""
Rule-based Parsing System for RAG Node Creation

This module defines declarative rules for parsing different types of nodes and relationships.
Each rule specifies conditions for when a piece of raw data should be parsed as a specific
node type, and what relationships should be created.
"""

import re
from typing import Dict, List, Optional, Callable, Any, Union
from dataclasses import dataclass, field

from src.pipelines.d_hybrid_graph_rag.constants.field_key import FieldKey
from src.preprocessing.graph_construction.processing.name_translation import (
    generate_md_section_name,
    generate_rst_section_name,
    generate_md_code_example_name,
    generate_rst_code_example_name,
)

from src.pipelines.d_hybrid_graph_rag.constants.nodes_rel_types import (
    NodeModality,
    RelationType,
    NodeType,
)


@dataclass
class NodeParsingRule:
    """
    Defines a rule for parsing raw data into a specific node type.

    A rule consists of:
    - Conditions: Functions that check if the rule applies to given data
    - Extractors: Functions that extract node attributes from the data
    - Validators: Functions that validate the parsed node
    """

    name: str
    """Name of this parsing rule (e.g., 'python_class', 'rst_section')."""

    node_type: NodeType
    """The NodeType enum value for this rule."""

    # Condition functions
    applies_to: Callable[[Dict[str, Any]], bool]
    """Function that returns True if this rule should be applied to the data."""

    # Extractor functions
    extract_name: Callable[[Dict[str, Any]], str]
    """Extract the node name from raw data."""

    extract_content: Callable[[Dict[str, Any]], str]
    """Extract the main content from raw data."""

    extract_description: Optional[Callable[[Dict[str, Any]], str]] = None
    """Extract description/documentation."""

    extract_metadata: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]] = None
    """Extract additional metadata."""

    # Validation
    validate: Optional[Callable[[Dict[str, Any]], bool]] = None
    """Optional validation function. Returns True if node should be created."""

    # Minimum requirements
    min_content_length: int = 10
    """Minimum content length to create node."""

    required_fields: List[str] = field(default_factory=list)
    """Required fields in raw data."""

    def _clean_content(self, content: str) -> str:
        """Cleans content by removing excessive whitespace and newlines.
        We _do_ want to keep some formatting (like indentation) for code snippets.
        """
        if not content:
            return ""

        s = content.replace("\n", " ").replace("\r", " ")
        s = re.sub(r"\s+", " ", s)
        s = s.strip()
        return s

    def is_applicable(self, raw_data: Dict[str, Any], debug: bool = False) -> bool:
        """
        Check if this rule should be applied to the given raw data.

        Args:
            raw_data: Dictionary containing raw parsed data
            debug: If True, print detailed debug information

        Returns:
            True if this rule should create a node from this data
        """
        # Check required fields
        for field_name in self.required_fields:
            # Convert FieldKey enum to string value for comparison
            field_key = field_name.value if hasattr(field_name, "value") else field_name
            if field_key not in raw_data:
                if debug:
                    print(
                        f"         (!) Rule '{self.name}': Missing required field '{field_key}'"
                    )
                return False

        # Check if rule applies
        if not self.applies_to(raw_data):
            if debug:
                print(f"         (!) Rule '{self.name}': applies_to returned False")
            return False

        # Check content length
        try:
            content = self.extract_content(raw_data)
            if len(content.strip()) < self.min_content_length:
                if debug:
                    print(
                        f"         (!) Rule '{self.name}': Content too short ({len(content.strip())} < {self.min_content_length})"
                    )
                return False
        except (KeyError, AttributeError, TypeError) as e:
            if debug:
                print(
                    f"         (!) Rule '{self.name}': Failed to extract content - {e}"
                )
            return False

        # Run custom validation if provided
        if self.validate and not self.validate(raw_data):
            if debug:
                print(f"         (!) Rule '{self.name}': Custom validation failed")
            return False

        if debug:
            print(f"          Rule '{self.name}': All checks passed!")
        return True

    def parse(
        self, raw_data: Dict[str, Any], debug: bool = False
    ) -> Optional[Dict[str, Any]]:
        """
        Parse raw data into node attributes according to this rule.

        Args:
            raw_data: Dictionary containing raw parsed data
            debug: If True, print detailed debug information

        Returns:
            Dictionary of node attributes, or None if parsing failed
        """
        if not self.is_applicable(raw_data, debug=debug):
            return None

        try:
            # Extract content and description, then prune them
            content = self.extract_content(raw_data)

            if NodeModality.from_node_type(self.node_type) != NodeModality.CODE:
                content = self._clean_content(content)

            modality_val = NodeModality.from_node_type(self.node_type).value

            node_attrs = {
                FieldKey.NAME.value: self.extract_name(raw_data),
                FieldKey.CONTENT.value: content,
                NodeType.dictkey(): self.node_type.value,
                NodeModality.dictkey(): modality_val,
            }

            # Add description if extractor provided, and clean it
            if self.extract_description:
                description = self.extract_description(raw_data)
                node_attrs[FieldKey.DESCRIPTION.value] = (
                    self._clean_content(description)
                    if node_attrs[NodeType.dictkey()] != NodeType.CODE_EXAMPLE.value
                    else description
                )

            # Add metadata if extractor provided
            if self.extract_metadata:
                metadata = self.extract_metadata(raw_data)
                node_attrs.update(metadata)

            return node_attrs

        except (KeyError, AttributeError, TypeError) as e:
            print(f"Failed to parse with rule '{self.name}': {type(e).__name__}: {e}")
            import traceback

            traceback.print_exc()
            return None


@dataclass
class RelationshipParsingRule:
    """
    Defines a rule for detecting and creating relationships between nodes.

    A relationship rule specifies:
    - When the relationship should be created
    - How to identify the target node
    - What type and weight to assign
    """

    name: str
    """Name of this relationship rule."""

    relationship_type: RelationType
    """Type of relationship to create."""

    # Detection function (required)
    detect_targets: Callable[
        [str, Dict[str, Any], Dict[str, Dict[str, Any]]], List[str]
    ]
    """
    Function that finds target node IDs for this relationship.

    Args:
        source_node_id: The ID of the source node
        source_node: Dictionary of source node attributes
        all_nodes: Dictionary mapping node_id -> node attributes

    Returns:
        List of target node IDs
    """

    # Source node conditions (optional)
    source_node_type: Optional[Union[str, NodeType]] = None
    """If specified, only apply to nodes of this type."""

    # Weight calculation
    calculate_weight: Optional[Callable[[Dict[str, Any], Dict[str, Any]], float]] = None
    """Optional function to calculate relationship weight based on source and target."""

    # Metadata extraction
    extract_metadata: Optional[
        Callable[[Dict[str, Any], Dict[str, Any]], Dict[str, Any]]
    ] = None
    """Optional function to extract relationship metadata."""

    def should_apply_to_source(self, source_node: Dict[str, Any]) -> bool:
        """Check if this rule should be applied to the source node."""
        if self.source_node_type:
            # Handle both string and NodeType enum
            if isinstance(self.source_node_type, NodeType):
                expected_type = self.source_node_type.value
            else:
                expected_type = self.source_node_type

            if source_node.get(NodeType.dictkey()) != expected_type:
                return False

        return True

    def find_relationships(
        self,
        source_node_id: str,
        source_node: Dict[str, Any],
        all_nodes: Dict[str, Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Find all relationships from source node according to this rule.

        Args:
            source_node_id: The ID of the source node
            source_node: Dictionary of source node attributes
            all_nodes: Dictionary mapping node_id -> node attributes
        """

        if not self.should_apply_to_source(source_node):
            return []

        try:
            target_ids = self.detect_targets(source_node_id, source_node, all_nodes)

            relationships = []
            for target_id in target_ids:
                if target_id not in all_nodes:
                    continue

                target_node = all_nodes[target_id]

                # Calculate weight
                if self.calculate_weight:
                    weight = self.calculate_weight(source_node, target_node)
                else:
                    weight = self.relationship_type.weight

                # Extract metadata
                metadata = {}
                if self.extract_metadata:
                    metadata = self.extract_metadata(source_node, target_node)

                relationships.append(
                    {
                        "target_id": target_id,
                        RelationType.dictkey(): self.relationship_type.value,
                        "weight": weight,
                        "metadata": metadata,
                    }
                )

            return relationships

        except Exception as e:
            print(f"Failed to find relationships with rule '{self.name}': {e}")
            return []


class ParsingRuleRegistry:
    """
    Registry of all parsing rules for nodes and relationships.

    This centralizes all parsing logic in one place, making it easy to:
    - Add new node types
    - Modify existing rules
    - See all parsing logic at a glance
    """

    def __init__(self):
        self.node_rules: List[NodeParsingRule] = []
        self.relationship_rules: List[RelationshipParsingRule] = []

    def register_node_rule(self, rule: NodeParsingRule) -> None:
        """Register a node parsing rule."""
        self.node_rules.append(rule)

    def register_relationship_rule(self, rule: RelationshipParsingRule) -> None:
        """Register a relationship parsing rule."""
        self.relationship_rules.append(rule)

    def parse_node(
        self, raw_data: Dict[str, Any], debug: bool = False
    ) -> Optional[Dict[str, Any]]:
        """
        Parse raw data using the first matching rule.

        Args:
            raw_data: Dictionary containing raw parsed data
            debug: If True, print detailed debug information

        Returns:
            Node attributes dictionary, or None if no rule matched
        """
        if debug:
            print(
                f"      > Trying to match {len(self.node_rules)} rules for: {raw_data.get('source_type')}"
            )

        for rule in self.node_rules:
            node_attrs = rule.parse(raw_data, debug=debug)
            if node_attrs is not None:
                if debug:
                    print(f"       Matched rule '{rule.name}'")
                return node_attrs

        if debug:
            print(f"      (!) No rule matched")
        return None

    def find_relationships(
        self,
        source_node_id: str,
        source_node: Dict[str, Any],
        all_nodes: Dict[str, Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Find all relationships from source node using all applicable rules.

        Args:
            source_node_id: The ID of the source node
            source_node: Dictionary of source node attributes
            all_nodes: Dictionary mapping node_id -> node attributes

        Returns:
            List of relationship dictionaries
        """
        all_relationships = []

        for rule in self.relationship_rules:
            relationships = rule.find_relationships(
                source_node_id, source_node, all_nodes
            )
            all_relationships.extend(relationships)

        return all_relationships


# ============================================================================
# Pre-defined Parsing Rules for PyCRAM


def create_pycram_parsing_rules() -> ParsingRuleRegistry:
    """
    Create the standard set of all parsing rules for our KG nodes and relatons.
    """

    registry = ParsingRuleRegistry()

    # ==========================================================================
    # Node Parsing Rules

    # Rule: Python : NodeType.MODULE (structural)
    registry.register_node_rule(
        NodeParsingRule(
            name="python_module",
            node_type=NodeType.MODULE,
            applies_to=lambda d: d.get("source_type") == "python_module",
            extract_name=lambda d: d.get(FieldKey.NAME.value, ""),
            extract_content=lambda d: d.get(FieldKey.CONTENT.value, ""),
            extract_description=lambda d: d.get("module_docstring", ""),
            extract_metadata=lambda d: {
                "file_path": d.get("file_path"),
                "module_path": d.get("module_path"),  # Python module notation
                "lines": d.get("lines", 0),
                "imports": d.get("imports", []),
                "dependencies": d.get("dependencies", []),
                "defines": d.get("defines", []),  # Child node IDs (classes, functions)
            },
            min_content_length=0,  # Modules can be empty
            required_fields=[FieldKey.NAME.value, "file_path"],
        )
    )

    # Rule: RST : NodeType.CONCEPT (structural)
    registry.register_node_rule(
        NodeParsingRule(
            name="rst_document",
            node_type=NodeType.CONCEPT,
            applies_to=lambda d: d.get("source_type") == "rst_document",
            extract_name=lambda d: d.get(FieldKey.TITLE.value, "")
            .strip()
            .replace(" ", "_")
            .replace("-", "_"),
            extract_content=lambda d: d.get(FieldKey.CONTENT.value, ""),
            extract_description=lambda d: d.get(FieldKey.DESCRIPTION.value, "")
            or f"Documentation concept: {d.get(FieldKey.TITLE.value, '')}",
            extract_metadata=lambda d: {
                "file_path": d.get("file_path"),
                "cross_references": d.get("cross_references", []),
                "contains": d.get("contains", []),  # Child node IDs (sections)
                "keywords": d.get("keywords", []),
            },
            min_content_length=0,  # Concepts can delegate to sections
            required_fields=[FieldKey.TITLE.value, "file_path"],
        )
    )

    # Rule: Markdown : NodeType.EXAMPLE (file-level structural)
    # Only .md files can be EXAMPLE nodes
    registry.register_node_rule(
        NodeParsingRule(
            name="md_example_file",
            node_type=NodeType.EXAMPLE,
            applies_to=lambda d: d.get("source_type") == "md_example_file",
            extract_name=lambda d: d.get(FieldKey.TITLE.value, "")
            .strip()
            .replace(" ", "_")
            .replace("-", "_"),
            extract_content=lambda d: d.get(FieldKey.CONTENT.value, ""),
            extract_description=lambda d: d.get(FieldKey.DESCRIPTION.value, "")
            or f"Tutorial/Example: {d.get(FieldKey.TITLE.value, '')}",
            extract_metadata=lambda d: {
                "file_path": d.get("file_path"),
                "is_jupyter": d.get("is_jupyter", False),
                "jupyter_metadata": d.get("jupyter_metadata", {}),
                "contains": d.get("contains", []),  # Child node IDs (sections)
                "pycram_references": d.get("pycram_references", []),
                "keywords": d.get("keywords", []),
            },
            min_content_length=0,  # Example files can delegate to sections
            required_fields=[FieldKey.TITLE.value, "file_path"],
        )
    )

    # Rule: Markdown sections : NodeType.EXAMPLE
    # Only .md chunks can be EXAMPLE nodes
    registry.register_node_rule(
        NodeParsingRule(
            name="md_tutorial_section",
            node_type=NodeType.EXAMPLE,
            applies_to=lambda d: d.get("source_type") == "md_section",
            extract_name=lambda d: generate_md_section_name(
                d.get("parent_name", ""), d[FieldKey.TITLE.value]
            ),
            extract_content=lambda d: d[FieldKey.CONTENT.value],
            extract_description=lambda d: d.get(FieldKey.DESCRIPTION.value, ""),
            extract_metadata=lambda d: {
                "file_path": d.get("file_path"),
                "line_range": d.get("line_range"),
                "section_level": d.get("section_level", 1),
                "is_jupyter": d.get("is_jupyter", False),
                "pycram_references": d.get("pycram_references", []),
                "cross_references": d.get("cross_references", []),
                "contains": d.get("contains", []),  # Child node IDs
                "keywords": d.get("keywords", []),
            },
            validate=lambda d: len(d.get(FieldKey.TITLE.value, "").strip()) > 0,
            min_content_length=30,
            required_fields=[FieldKey.TITLE.value, FieldKey.CONTENT.value],
        )
    )
    # Rule: Python : NodeType.CLASS
    registry.register_node_rule(
        NodeParsingRule(
            name="python_class",
            node_type=NodeType.CLASS,
            applies_to=lambda d: d.get("source_type") == "python_class",
            extract_name=lambda d: d.get(FieldKey.NAME.value, ""),
            extract_content=lambda d: d[FieldKey.CONTENT.value],
            extract_description=lambda d: d.get("docstring", ""),
            extract_metadata=lambda d: {
                "file_path": d.get("file_path"),
                "module_path": d.get("module_path"),  # Python module notation
                "line_range": d.get("line_range"),
                "inheritance": d.get("inheritance", []),
                "decorators": d.get("decorators", []),
                "attributes": d.get("attributes", []),
                "parent_class": d.get("parent_class"),
                "defines": d.get("defines", []),
            },
            min_content_length=20,
            required_fields=[FieldKey.NAME.value, FieldKey.CONTENT.value],
        )
    )

    # Rule: Python : NodeType.METHOD
    registry.register_node_rule(
        NodeParsingRule(
            name="python_method",
            node_type=NodeType.METHOD,
            applies_to=lambda d: d.get("source_type") == "python_method",
            extract_name=lambda d: d.get(FieldKey.NAME.value, ""),
            extract_content=lambda d: d[FieldKey.CONTENT.value],
            extract_description=lambda d: d.get("docstring", ""),
            extract_metadata=lambda d: {
                "file_path": d.get("file_path"),
                "module_path": d.get("module_path"),  # Python module notation
                "line_range": d.get("line_range"),
                "parameters": d.get("parameters", []),
                "return_type": d.get("return_type"),
                "decorators": d.get("decorators", []),
                "class_name": d.get("class_name"),
            },
            min_content_length=15,
            required_fields=[FieldKey.NAME.value, FieldKey.CONTENT.value],
        )
    )

    # Rule: Python : NodeType.FUNCTION
    registry.register_node_rule(
        NodeParsingRule(
            name="python_function",
            node_type=NodeType.FUNCTION,
            applies_to=lambda d: d.get("source_type") == "python_function",
            extract_name=lambda d: d.get(FieldKey.NAME.value, ""),
            extract_content=lambda d: d[FieldKey.CONTENT.value],
            extract_description=lambda d: d.get("docstring", ""),
            extract_metadata=lambda d: {
                "file_path": d.get("file_path"),
                "module_path": d.get("module_path"),  # Python module notation
                "line_range": d.get("line_range"),
                "parameters": d.get("parameters", []),
                "return_type": d.get("return_type"),
                "decorators": d.get("decorators", []),
            },
            min_content_length=15,
            required_fields=[FieldKey.NAME.value, FieldKey.CONTENT.value],
        )
    )

    # Rule: RST sections : NodeType.DOCUMENTATION
    # RST chunks are generally DOCUMENTATION unless they're code blocks
    registry.register_node_rule(
        NodeParsingRule(
            name="rst_section",
            node_type=NodeType.DOCUMENTATION,
            applies_to=lambda d: d.get("source_type") == "rst_section",
            extract_name=lambda d: generate_rst_section_name(
                d.get("parent_name", ""), d[FieldKey.TITLE.value]
            ),
            extract_content=lambda d: d[FieldKey.CONTENT.value],
            extract_description=lambda d: d.get(FieldKey.DESCRIPTION.value, ""),
            extract_metadata=lambda d: {
                "file_path": d.get("file_path"),
                "line_range": d.get("line_range"),
                "section_level": d.get("section_level", 1),
                "doc_type": d.get("doc_type", "general"),
                "keywords": d.get("keywords", []),
            },
            validate=lambda d: len(d.get(FieldKey.TITLE.value, "").strip()) > 0,
            min_content_length=0,  # Allow empty sections (headers, structural nodes)
            required_fields=[FieldKey.TITLE.value, FieldKey.CONTENT.value],
        )
    )

    # Rule: RST code blocks : NodeType.CODE_EXAMPLE
    # RST embedded code becomes CODE_EXAMPLE
    registry.register_node_rule(
        NodeParsingRule(
            name="rst_code_example",
            node_type=NodeType.CODE_EXAMPLE,
            applies_to=lambda d: d.get("source_type") == "rst_code_block"
            and d.get("language") == "python",
            extract_name=lambda d: generate_rst_code_example_name(
                d.get("parent_section_name", d.get("file_name", "unknown")),
                d.get("index", 0),
            ),
            extract_content=lambda d: d[FieldKey.CONTENT.value],
            extract_description=lambda d: d.get(FieldKey.DESCRIPTION.value, ""),
            extract_metadata=lambda d: {
                "file_path": d.get("file_path"),
                "line_range": d.get("line_range"),
                "language": d.get("language", "python"),
                "example_index": d.get("index", 0),
                "pycram_references": d.get("pycram_references", []),
                "keywords": d.get("keywords", []),
            },
            min_content_length=20,
            required_fields=[FieldKey.CONTENT.value],
        )
    )

    # Rule: Markdown code blocks : NodeType.CODE_EXAMPLE
    # MD embedded code becomes CODE_EXAMPLE
    registry.register_node_rule(
        NodeParsingRule(
            name="md_code_example",
            node_type=NodeType.CODE_EXAMPLE,
            applies_to=lambda d: d.get("source_type") == "md_code_example"
            and d.get("language") == "python",
            extract_name=lambda d: generate_md_code_example_name(
                d.get("parent_section_name", d.get("file_name", "unknown")),
                d.get("index", 0),
            ),
            extract_content=lambda d: d[FieldKey.CONTENT.value],
            extract_description=lambda d: d.get(FieldKey.DESCRIPTION.value, "")
            or f"Code example: {d.get(FieldKey.TITLE.value, '')}",
            extract_metadata=lambda d: {
                "file_path": d.get("file_path"),
                "line_range": d.get("line_range"),
                "language": d.get("language", "python"),
                "example_index": d.get("index", 0),
                "is_jupyter": d.get("is_jupyter", False),
                "pycram_references": d.get("pycram_references", []),
                "keywords": d.get("keywords", []),
            },
            min_content_length=10,  # More lenient for inline examples
            required_fields=[FieldKey.CONTENT.value],
        )
    )

    # ==========================================================================
    # ==========================================================================
    # Relationship Parsing Rules
    # ==========================================================================
    # ==========================================================================

    # Rule: Class Inheritance (from metadata, not arbitrary matching)
    # Only match exact full names from inheritance list (e.g., "Designator.Action")
    registry.register_relationship_rule(
        RelationshipParsingRule(
            name="class_inheritance",
            relationship_type=RelationType.INHERITS_FROM,
            source_node_type=NodeType.CLASS.value,
            detect_targets=lambda source_node_id, source, all_nodes: [
                node_id
                for node_id, node in all_nodes.items()
                if node.get(NodeType.dictkey()) == NodeType.CLASS.value
                and node[FieldKey.NAME.value] in source.get("inheritance", [])
            ],
        )
    )

    # Rule: Module IMPORTS other modules (from dependencies metadata), Correct
    registry.register_relationship_rule(
        RelationshipParsingRule(
            name="module_imports",
            relationship_type=RelationType.IMPORTS,
            source_node_type=NodeType.MODULE.value,
            detect_targets=lambda source_node_id, source, all_nodes: [
                node_id
                for node_id, node in all_nodes.items()
                if node.get(NodeType.dictkey()) == NodeType.MODULE.value
                and node[FieldKey.NAME.value] in source.get("dependencies", [])
            ],
            calculate_weight=lambda source, target: 0.7,
            extract_metadata=lambda source, target: {
                "relationship_source": "module_imports_metadata",
            },
        )
    )

    # Rule: CODE_EXAMPLE demonstrates CODE (from pycram_references metadata)
    registry.register_relationship_rule(
        RelationshipParsingRule(
            name="code_example_demonstrates_code",
            relationship_type=RelationType.DEMONSTRATES,
            source_node_type=NodeType.CODE_EXAMPLE.value,
            detect_targets=lambda source_node_id, source, all_nodes: [
                node_id
                for node_id, node in all_nodes.items()
                if node.get(NodeModality.dictkey()) == NodeModality.CODE.value
                and len(node.get(FieldKey.NAME.value, "")) >= 3
                and (
                    # Match from pycram_references metadata (preferred)
                    node[FieldKey.NAME.value] in source.get("pycram_references", [])
                    or any(
                        node[FieldKey.NAME.value] in ref
                        for ref in source.get("pycram_references", [])
                    )
                    # Fallback: check if code name appears in code example content
                    or node[FieldKey.NAME.value]
                    in source.get(FieldKey.CONTENT.value, "")
                )
            ],
            calculate_weight=lambda source, target: 0.85,
            extract_metadata=lambda source, target: {
                "usage_type": "code_demonstration",
            },
        )
    )

    # Rule: EXAMPLE demonstrates CODE (from pycram_references metadata)
    registry.register_relationship_rule(
        RelationshipParsingRule(
            name="example_demonstrates_code",
            relationship_type=RelationType.DEMONSTRATES,
            source_node_type=NodeType.EXAMPLE.value,
            detect_targets=lambda source_node_id, source, all_nodes: [
                node_id
                for node_id, node in all_nodes.items()
                if node.get(NodeModality.dictkey()) == NodeModality.CODE.value
                and len(node.get(FieldKey.NAME.value, "")) >= 3
                and (
                    # Match from pycram_references metadata
                    node[FieldKey.NAME.value] in source.get("pycram_references", [])
                    or any(
                        node[FieldKey.NAME.value] in ref
                        for ref in source.get("pycram_references", [])
                    )
                )
            ],
            calculate_weight=lambda source, target: 0.8,
            extract_metadata=lambda source, target: {
                "usage_type": "tutorial_demonstration",
            },
        )
    )

    # ==========================================================================
    # *Structural* Relationship Rules (using contains/defines metadata fields)

    # Rule: Module DEFINES Class/Function (from defines metadata field)
    registry.register_relationship_rule(
        RelationshipParsingRule(
            name="module_defines_members",
            relationship_type=RelationType.DEFINES,
            source_node_type=NodeType.MODULE.value,
            detect_targets=lambda source_node_id, source, all_nodes: [
                target_id
                for target_id in source.get("defines", [])
                if target_id in all_nodes  # Ensure target exists
            ],
            calculate_weight=lambda source, target: 1.0,
            extract_metadata=lambda source, target: {
                "relationship_source": "module_defines_field",
            },
        )
    )

    # Rule: Class DEFINES Method/Inner Class (from defines metadata field)
    registry.register_relationship_rule(
        RelationshipParsingRule(
            name="class_defines_members",
            relationship_type=RelationType.DEFINES,
            source_node_type=NodeType.CLASS.value,
            detect_targets=lambda source_node_id, source, all_nodes: [
                target_id
                for target_id in source.get("defines", [])
                if target_id in all_nodes  # Ensure target exists
            ],
            calculate_weight=lambda source, target: 1.0,
            extract_metadata=lambda source, target: {
                "relationship_source": "class_defines_field",
            },
        )
    )

    # Rule: CONCEPT DEFINES DOCUMENTATION sections (from contains metadata field)
    registry.register_relationship_rule(
        RelationshipParsingRule(
            name="documentation_documents_concept",
            relationship_type=RelationType.DOCUMENTS,
            source_node_type=NodeType.DOCUMENTATION.value,
            detect_targets=lambda source_node_id, source, concepts: [
                target_id
                for target_id in source.get("contains", [])
                if target_id in concepts
                and concepts[target_id].get(NodeType.dictkey())
                == NodeType.CONCEPT.value
            ],
            calculate_weight=lambda source, target: 1.0,
            extract_metadata=lambda source, target: {
                "relationship_source": "concept_contains_field",
            },
        )
    )

    # Rule: CONCEPT DEFINES CODE_EXAMPLE (from contains metadata field)
    # RST code blocks are linked to their parent concept
    registry.register_relationship_rule(
        RelationshipParsingRule(
            name="code_example_demonstrates_concept",
            relationship_type=RelationType.DEMONSTRATES,
            source_node_type=NodeType.CODE_EXAMPLE.value,
            detect_targets=lambda source_node_id, source, all_nodes: [
                target_id
                for target_id in source.get("contains", [])
                if target_id in all_nodes
                and all_nodes[target_id].get(NodeType.dictkey())
                == NodeType.CONCEPT.value
            ],
            calculate_weight=lambda source, target: 1.0,
            extract_metadata=lambda source, target: {
                "relationship_source": "concept_contains_code_example",
            },
        )
    )

    # Rule: EXAMPLE (file) DEFINES EXAMPLE (sections) - using BELONGS_TO
    # But CODE_EXAMPLE should use ILLUSTRATES instead (handled by dedicated rule below)
    registry.register_relationship_rule(
        RelationshipParsingRule(
            name="sections_belongs_to_example_file",
            relationship_type=RelationType.BELONGS_TO,
            source_node_type=NodeType.DOCUMENTATION.value,
            detect_targets=lambda source_node_id, source, all_nodes: [
                target_id
                for target_id in source.get("contains", [])
                if target_id in all_nodes  # Ensure target exists
            ],
            calculate_weight=lambda source, target: 1.0,
            extract_metadata=lambda source, target: {
                "relationship_source": "example_contains_field",
            },
        )
    )

    # Rule: DOCUMENTATION documents CODE (Class|Method|Function|Module)
    # Documentation mentions/documents code entities by name or reference
    registry.register_relationship_rule(
        RelationshipParsingRule(
            name="documentation_documents_code",
            relationship_type=RelationType.DOCUMENTS,
            source_node_type=NodeType.DOCUMENTATION.value,
            detect_targets=lambda source_node_id, source, all_nodes: [
                node_id
                for node_id, node in all_nodes.items()
                if node.get(NodeModality.dictkey()) == NodeModality.CODE.value
                and node.get(NodeType.dictkey())
                in [
                    NodeType.CLASS.value,
                    NodeType.METHOD.value,
                    NodeType.FUNCTION.value,
                    NodeType.MODULE.value,
                ]
                and len(node.get(FieldKey.NAME.value, "")) >= 3
                and (
                    # Check if code entity name appears in documentation content
                    node[FieldKey.NAME.value] in source.get(FieldKey.CONTENT.value, "")
                    or node[FieldKey.NAME.value] in source.get(FieldKey.TITLE.value, "")
                    # Check keywords field
                    or node[FieldKey.NAME.value] in source.get("keywords", [])
                )
            ],
            calculate_weight=lambda source, target: 0.7,
            extract_metadata=lambda source, target: {
                "relationship_source": "documentation_mentions_code",
            },
        )
    )

    # Rule: CODE_EXAMPLE illustrates DOCUMENTATION/EXAMPLE
    # Matches CODE_EXAMPLE nodes to DOCUMENTATION/EXAMPLE nodes via:
    # 1. Placeholder patterns in content ({:CODE_EXAMPLE:...})
    # 2. Same file path (all CODE_EXAMPLE nodes illustrate their parent DOCUMENTATION/EXAMPLE)
    # 3. Contains metadata (RST sections)
    registry.register_relationship_rule(
        RelationshipParsingRule(
            name="code_example_illustrates_documentation",
            relationship_type=RelationType.ILLUSTRATES,
            source_node_type=NodeType.CODE_EXAMPLE.value,
            detect_targets=lambda source_node_id, source, all_nodes: [
                node_id
                for node_id, node in all_nodes.items()
                if node.get(NodeType.dictkey())
                in [NodeType.DOCUMENTATION.value, NodeType.EXAMPLE.value]
                and (
                    # Pattern 1: Code example placeholder in documentation content
                    f"{{:CODE_EXAMPLE:{source_node_id}}}"
                    in node.get(FieldKey.CONTENT.value, "")
                    # Pattern 2: Same file path (CODE_EXAMPLE illustrates its parent doc/example)
                    or source.get(FieldKey.FILE_PATH.value)
                    == node.get(FieldKey.FILE_PATH.value)
                    # Pattern 3: Contains metadata (RST sections have this)
                    or source_node_id in node.get("contains", [])
                )
            ],
            calculate_weight=lambda source, target: 0.8,
            extract_metadata=lambda source, target: {
                "relationship_source": "code_example_illustrates_parent",
                "parent_type": target.get(NodeType.dictkey()),
            },
        )
    )

    # Rule: Content hyperlinks create REFERENCES relationships
    # Detect {:METHOD:...}, {:CLASS:...}, {:FUNCTION:...} patterns in content
    # Enhanced matching: try exact node_id match, then fuzzy matching by name/hash
    def _find_hyperlink_targets(source_node_id, source, all_nodes):
        import re

        content = source.get(FieldKey.CONTENT.value, "")
        hyperlink_pattern = re.compile(r"\{:(\w+):([^}]+)\}")
        hyperlinks = hyperlink_pattern.findall(content)

        if not hyperlinks:
            return []

        targets = []
        for ref_type, ref_name in hyperlinks:
            # Try exact node_id match first
            if ref_name in all_nodes:
                targets.append(ref_name)
                continue

            # Try fuzzy matching: extract hash suffix and match by name + hash
            parts = ref_name.rsplit("_", 1)
            if len(parts) == 2:
                name_part, hash_part = parts
                for node_id in all_nodes:
                    if node_id.endswith(f"_{hash_part}"):
                        node_base = node_id.rsplit("_", 1)[0]
                        if name_part in node_base or node_base in name_part:
                            targets.append(node_id)
                            break
                else:
                    # Fallback: match by name
                    for node_id, node in all_nodes.items():
                        if node.get(FieldKey.NAME.value) == ref_name:
                            targets.append(node_id)
                            break

        return targets

    registry.register_relationship_rule(
        RelationshipParsingRule(
            name="content_hyperlink_references",
            relationship_type=RelationType.BELONGS_TO,
            source_node_type=NodeType.DOCUMENTATION,
            detect_targets=_find_hyperlink_targets,
            calculate_weight=lambda source, target: 1.0,
            extract_metadata=lambda source, target: {
                "relationship_source": "content_hyperlink",
            },
        )
    )

    return registry
