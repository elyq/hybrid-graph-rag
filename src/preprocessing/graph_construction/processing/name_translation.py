"""
Generic utilities for generating unique node IDs and standardized names, mainly
for parsing.
"""

import hashlib
from pathlib import Path


def extract_module_path(filepath: str, base_dir: str = "data") -> str:
    """
    Extract Python module path from file path.

    Converts file path to Python module notation (dot-separated).
    E.g., '/path/to/data/src/designators/action_designator.py'
          -> 'src.designators.action_designator'

    Args:
        filepath: Absolute or relative file path
        base_dir: Base directory to start module path from (default: 'data')

    Returns:
        Module path in Python notation (e.g., 'src.designators.action_designator')
    """

    path = Path(filepath)

    # Remove .py extension
    if path.suffix == ".py":
        path = path.with_suffix("")

    parts = path.parts

    # Find base_dir in path and take everything after it
    try:
        base_idx = parts.index(base_dir)
        module_parts = parts[base_idx + 1 :]
    except ValueError:
        # If base_dir not found, try to find 'src' as fallback
        try:
            src_idx = parts.index("src")
            module_parts = parts[src_idx:]
        except ValueError:
            # Last resort: use filename only
            module_parts = [path.stem]

    return ".".join(module_parts)


def generate_node_id(name: str, filepath: str) -> str:
    """
    Generate unique ID for node based on name+filepath hash.

    Args:
        name: Semantic name for the node
        filepath: Content to hash for uniqueness

    Returns:
        Unique node ID in format: {name}_{content_hash}
    """
    content_hash = hashlib.md5(filepath.encode()).hexdigest()[:8]
    return f"{name}_{content_hash}"


def generate_code_example_name(file_path: str, line_start: int) -> str:
    """
    Generate standardized name for code example nodes.

    Args:
        file_path: Path to source file
        line_start: Starting line number of code block

    Returns:
        Standardized name: code_{filename}_{line_start}
    """
    filename = Path(file_path).stem
    return f"{filename}_{line_start}"


def generate_method_name(class_name: str, method_name: str) -> str:
    """
    Generate standardized name for method nodes.

    Args:
        class_name: Name of parent class
        method_name: Name of method

    Returns:
        Standardized name: {class_name}.{method_name}
    """
    return f"{class_name}.{method_name}"


def generate_inner_class_name(outer_class: str, inner_class: str) -> str:
    """
    Generate standardized name for inner class nodes.

    Args:
        outer_class: Name of outer/parent class
        inner_class: Name of inner class

    Returns:
        Standardized name: {outer_class}.{inner_class}
    """
    return f"{outer_class}.{inner_class}"


def generate_md_code_example_name(parent_section_name: str, index: int) -> str:
    """
    Generate standardized name for markdown code example nodes.

    Args:
        parent_section_name: Name of the parent section containing this code block
        index: Index of code block within that specific section

    Returns:
        Standardized name: {parent_section_name}_code_{index}
    """
    return f"{parent_section_name}_code_{index}"


def generate_rst_code_example_name(parent_section_name: str, index: int) -> str:
    """
    Generate standardized name for RST code example nodes.

    Args:
        parent_section_name: Name of the parent section containing this code block
        index: Index of code block within that specific section

    Returns:
        Standardized name: {parent_section_name}_code_{index}
    """
    return f"{parent_section_name}_code_{index}"


def generate_md_section_name(parent_name: str, section_title: str) -> str:
    """
    Generate standardized name for markdown section nodes.

    Args:
        parent_name: Name of parent section (or filename for top-level)
        section_title: Title of this section

    Returns:
        Standardized name: {parent_name}_{section_slug}
    """
    section_slug = section_title.replace(" ", "_").replace("-", "_").lower()
    return f"{parent_name}_{section_slug}"


def generate_rst_section_name(parent_name: str, section_title: str) -> str:
    """
    Generate standardized name for RST section nodes.

    Args:
        parent_name: Name of parent section (or filename for top-level)
        section_title: Title of this section

    Returns:
        Standardized name: {parent_name}_{section_slug}
    """
    section_slug = section_title.replace(" ", "_").replace("-", "_").lower()
    return f"{parent_name}_{section_slug}"
