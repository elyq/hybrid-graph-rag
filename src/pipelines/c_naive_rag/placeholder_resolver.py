"""
Placeholder Resolver for Naive RAG Pipeline

Recursively resolves placeholders in retrieved chunks to provide complete code context.
This addresses the issue where parsers create placeholders like {:METHOD:ClassName.method_hash}
that degrade retrieval quality when left unexpanded.

Strategy:
- When a chunk is retrieved, scan for placeholder patterns
- Look up the referenced content from parsed structures
- Recursively expand until no more placeholders remain
- Return fully-expanded content for LLM context
"""

import re
import logging
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Any

from src.pipelines.c_naive_rag.a_preprocessor import DocumentChunk, SourceType


logger = logging.getLogger(__name__)

# Placeholder patterns used by parsers
# Format: {:TYPE:identifier_hash}
# Examples: {:METHOD:ClassName.method_name_abc123}, {:CLASS:InnerClass_def456}
PLACEHOLDER_PATTERN = re.compile(r"\{:([A-Z_]+):([^}]+)\}")


@dataclass
class ResolvedChunk:
    """A chunk with placeholders fully resolved."""

    original_chunk: DocumentChunk
    resolved_content: str
    placeholders_resolved: int
    referenced_chunks: List[str]  # IDs of chunks used to resolve placeholders


class PlaceholderResolver:
    """
    Resolves placeholders in retrieved chunks by looking up referenced content.

    Builds a lookup index from all available chunks, then recursively expands
    placeholders to produce complete code context.
    """

    def __init__(self, chunks: List[DocumentChunk]):
        """
        Initialize resolver with all available chunks.

        Args:
            chunks: All document chunks from preprocessing
        """
        self.chunks = chunks
        self._index = self._build_index()

    def _build_index(self) -> Dict[str, DocumentChunk]:
        """
        Build lookup index for chunk resolution.

        Index keys:
        - chunk_id (e.g., "python_method_ClassName.method_name")
        - name from metadata (e.g., "ClassName.method_name")
        - qualified name patterns
        """
        index: Dict[str, DocumentChunk] = {}

        for chunk in self.chunks:
            # Index by chunk_id
            index[chunk.chunk_id] = chunk

            # Index by metadata name
            if chunk.metadata:
                name = chunk.metadata.get("name")
                if name:
                    index[name] = chunk

                    # For methods, also index by class.method
                    class_name = chunk.metadata.get("class")
                    if class_name and name:
                        qualified = f"{class_name}.{name}"
                        index[qualified] = chunk

                # For classes, index by class name
                chunk_type = chunk.metadata.get("type")
                if chunk_type == "class":
                    class_name = chunk.metadata.get("class_name") or name
                    if class_name:
                        index[class_name] = chunk

        return index

    def resolve_chunk(
        self,
        chunk: DocumentChunk,
        max_depth: int = 5,
    ) -> ResolvedChunk:
        """
        Resolve all placeholders in a chunk recursively.

        Args:
            chunk: The chunk to resolve
            max_depth: Maximum recursion depth to prevent infinite loops

        Returns:
            ResolvedChunk with fully expanded content
        """
        resolved_content = chunk.content
        placeholders_resolved = 0
        referenced_chunks: List[str] = []
        visited: Set[str] = {chunk.chunk_id}

        resolved_content, count, refs = self._resolve_recursive(
            content=resolved_content,
            depth=0,
            max_depth=max_depth,
            visited=visited,
        )

        placeholders_resolved = count
        referenced_chunks = list(refs)

        return ResolvedChunk(
            original_chunk=chunk,
            resolved_content=resolved_content,
            placeholders_resolved=placeholders_resolved,
            referenced_chunks=referenced_chunks,
        )

    def _resolve_recursive(
        self,
        content: str,
        depth: int,
        max_depth: int,
        visited: Set[str],
    ) -> tuple[str, int, Set[str]]:
        """
        Recursively resolve placeholders in content.

        Returns:
            Tuple of (resolved_content, count_resolved, referenced_chunk_ids)
        """
        if depth >= max_depth:
            return content, 0, set()

        matches = list(PLACEHOLDER_PATTERN.finditer(content))
        if not matches:
            return content, 0, set()

        total_resolved = 0
        all_refs: Set[str] = set()

        # Process matches in reverse order to preserve positions
        for match in reversed(matches):
            placeholder_type = match.group(1)  # e.g., "METHOD", "CLASS"
            identifier = match.group(2)  # e.g., "ClassName.method_name_hash"

            # Try to find the referenced chunk
            replacement = self._lookup_placeholder(placeholder_type, identifier)

            if replacement:
                ref_chunk_id = replacement.get("chunk_id", identifier)
                all_refs.add(ref_chunk_id)

                # Get the content to substitute
                ref_content = replacement.get("content", "")

                # Avoid infinite recursion
                if ref_chunk_id not in visited:
                    visited.add(ref_chunk_id)

                    # Recursively resolve nested placeholders
                    ref_content, nested_count, nested_refs = self._resolve_recursive(
                        content=ref_content,
                        depth=depth + 1,
                        max_depth=max_depth,
                        visited=visited,
                    )
                    total_resolved += nested_count
                    all_refs.update(nested_refs)

                # Replace placeholder with resolved content
                content = (
                    content[: match.start()] + ref_content + content[match.end() :]
                )
                total_resolved += 1
            else:
                # Could not resolve - leave a comment instead of raw placeholder
                comment = f"# [Unresolved: {placeholder_type} {identifier}]"
                content = content[: match.start()] + comment + content[match.end() :]
                logger.debug(
                    f"Could not resolve placeholder: {placeholder_type}:{identifier}"
                )

        return content, total_resolved, all_refs

    def _lookup_placeholder(
        self,
        placeholder_type: str,
        identifier: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Look up placeholder reference in the index.

        Args:
            placeholder_type: Type like "METHOD", "CLASS", "FUNCTION"
            identifier: The identifier string (may include hash suffix)

        Returns:
            Dict with 'content' and 'chunk_id' if found, None otherwise
        """
        # Try direct lookup
        if identifier in self._index:
            chunk = self._index[identifier]
            return {"content": chunk.content, "chunk_id": chunk.chunk_id}

        # Try without hash suffix (format: name_hash)
        # Split on last underscore and try lookup
        if "_" in identifier:
            base_name = "_".join(identifier.rsplit("_", 1)[:-1])
            if base_name in self._index:
                chunk = self._index[base_name]
                return {"content": chunk.content, "chunk_id": chunk.chunk_id}

        # Try partial matching for method names
        # e.g., "ClassName.method_name_abc123" -> "ClassName.method_name"
        for key, chunk in self._index.items():
            if identifier.startswith(key) or key.startswith(identifier.split("_")[0]):
                return {"content": chunk.content, "chunk_id": chunk.chunk_id}

        return None

    def resolve_chunks(
        self,
        chunks: List[DocumentChunk],
        max_depth: int = 5,
    ) -> List[ResolvedChunk]:
        """
        Resolve placeholders in multiple chunks.

        Args:
            chunks: List of chunks to resolve
            max_depth: Maximum recursion depth

        Returns:
            List of ResolvedChunks with expanded content
        """
        resolved = []
        for chunk in chunks:
            resolved_chunk = self.resolve_chunk(chunk, max_depth=max_depth)
            resolved.append(resolved_chunk)

            if resolved_chunk.placeholders_resolved > 0:
                logger.debug(
                    f"Resolved {resolved_chunk.placeholders_resolved} placeholders "
                    f"in {chunk.chunk_id}"
                )

        return resolved


def expand_retrieved_context(
    retrieved_chunks: List[Dict[str, Any]],
    all_chunks: List[DocumentChunk],
    max_depth: int = 5,
) -> List[Dict[str, Any]]:
    """
    Convenience function to expand placeholders in retrieved chunk data.

    Used by the querier to expand context before building the LLM prompt.

    Args:
        retrieved_chunks: List of retrieved chunk dicts (from retrieval)
        all_chunks: All available chunks (for placeholder resolution)
        max_depth: Maximum recursion depth

    Returns:
        List of chunk dicts with 'content' field expanded
    """
    resolver = PlaceholderResolver(all_chunks)

    # Build quick lookup for retrieved chunks
    expanded = []
    for chunk_data in retrieved_chunks:
        chunk_id = chunk_data.get("chunk_id", "")

        # Find the original DocumentChunk
        original_chunk = None
        for c in all_chunks:
            if c.chunk_id == chunk_id:
                original_chunk = c
                break

        if original_chunk:
            resolved = resolver.resolve_chunk(original_chunk, max_depth=max_depth)
            expanded_data = chunk_data.copy()
            expanded_data["content"] = resolved.resolved_content
            expanded_data["placeholders_resolved"] = resolved.placeholders_resolved

            if resolved.placeholders_resolved > 0:
                expanded_data["referenced_chunks"] = resolved.referenced_chunks

            expanded.append(expanded_data)
        else:
            # Chunk not found, keep original
            expanded.append(chunk_data)

    return expanded
