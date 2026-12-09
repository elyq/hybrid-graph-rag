"""
Simplified Graph RAG Preprocessing Pipeline
"""

__author__ = ["Janne Elias Gorsolke"]

import json
from pathlib import Path

from dataclasses import dataclass
from typing import Dict, List, Any

from src._global.constants.paths import NODES_RELATIONS_FILE, Paths
from src._global.constants.pipeline_types import PipelineType
from src.pipelines.d_hybrid_graph_rag.constants.nodes_rel_types import NodeType
from src._global.base_classes.preprocessor import Preprocessor
from src._global.base_classes.abstract.pipeline_component import PipelineResult
from src.preprocessing.graph_construction.rag_objects.node import Node
from src.preprocessing.graph_construction.processing.rule_preprocessor import (
    RuleBasedPreprocessor,
)
from src.preprocessing.graph_construction.processing.entity_rel_extraction import (
    EntityExtraction,
)
from src.tools.metadata_tracker import MetadataTracker
from src._global.constants.models import ExtractionModel
from src.tools.pretty_print import banner


@dataclass
class HybridRAGPreprocessResult(PipelineResult):
    """Results from simplified graph RAG preprocessing"""

    nodes_relations_data: Dict[str, Any]

    def show(self):
        structural_nodes: List[Dict[str, Any]] = []
        example_nodes: List[Dict[str, Any]] = []
        code_nodes: List[Dict[str, Any]] = []
        text_nodes: List[Dict[str, Any]] = []
        concept_nodes: List[Dict[str, Any]] = []
        unknown_nodes: List[Dict[str, Any]] = []

        nodes_with_keywords = 0

        for _, node_data in self.nodes_relations_data.items():
            node_type = NodeType.from_str(
                node_data.get(NodeType.dictkey(), "UNKNOWN~NodeType")
            )

            nodes_with_keywords += 1 if node_data.get("keywords") else 0

            match node_type:
                case NodeType.CLASS | NodeType.METHOD | NodeType.FUNCTION:
                    code_nodes.append(node_data)
                case NodeType.DOCUMENTATION:
                    text_nodes.append(node_data)
                case NodeType.CODE_EXAMPLE:
                    example_nodes.append(node_data)
                case NodeType.CONCEPT:
                    concept_nodes.append(node_data)
                case NodeType.MODULE | NodeType.EXAMPLE:
                    structural_nodes.append(node_data)
                case _:
                    unknown_nodes.append(node_data)

        has_unknown = len(unknown_nodes) > 0

        banner("Preprocessing Results - Hybrid RAG")

        print(f"Source code nodes: {len(code_nodes)}")
        print(f"Documentation/Text nodes: {len(text_nodes)}")
        print(f"Example nodes (from docs): {len(example_nodes)}")
        print(f"Structural nodes (modules, etc.): {len(structural_nodes)}")
        print(f"Concept nodes (extracted entities): {len(concept_nodes)}")
        print(f"  -- Nodes enriched with keywords: {nodes_with_keywords}")

        if has_unknown:
            print(f"(!)  Unrecognized nodes found: {len(unknown_nodes)}")
        print(f"\nTotal nodes: {len(self.nodes_relations_data)}")

    def save(self) -> None:
        """Save all preprocessing results to disk."""
        output_dir = PipelineType.HYBRID_GRAPH_RAG.outpath()
        nodes_rel_file = output_dir / NODES_RELATIONS_FILE

        output_dir.mkdir(parents=True, exist_ok=True)
        with open(nodes_rel_file, "w", encoding="utf-8") as f:
            json.dump(self.nodes_relations_data, f, indent=2, ensure_ascii=False)
        print(f" Saved preprocessing results to {output_dir}")

    @classmethod
    def load(cls) -> "HybridRAGPreprocessResult":
        """Load preprocessing results from a directory."""
        nodes_rel_file = PipelineType.HYBRID_GRAPH_RAG.outpath() / NODES_RELATIONS_FILE

        with open(nodes_rel_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        return cls(nodes_relations_data=data)


class HybridGraphRAGPreprocessor(Preprocessor):
    """
    Hybrid Graph RAG Preprocessing Pipeline

    * Step 1: Rule-based file processing to extract nodes and relationships.
    * Step 2: Entity extraction and concept integration using PyCRAM.
    * Step 3: Apply
    """

    def __init__(
        self,
        extract_entities: bool = True,
        extraction_model: ExtractionModel = ExtractionModel.LLAMA_4_17B,
    ):
        self.metadata_tracker = MetadataTracker()
        self.rule_based_preprocessor = RuleBasedPreprocessor(
            metadata_tracker=self.metadata_tracker
        )
        self.extract_entities = extract_entities
        self.extraction_model = extraction_model
        self.code_nodes: Dict[str, Node] = {}
        self.concept_nodes: Dict[str, Node] = {}
        self.embeddings_data: Dict[str, Any] = {}

    # pylint: disable=redefined-builtin, signature-differs
    def run(self) -> HybridRAGPreprocessResult:

        banner("HYBRID GRAPH RAG PREPROCESSING PIPELINE")

        print("\nStep 1: Rule-based file processing...")

        source_dir = Paths.DATA_SOURCE_DIR.into()
        concepts_dir = Paths.DATA_CONCEPTS_DIR.into()
        examples_dir = Paths.DATA_EXAMPLES_DIR.into()
        output_dir = PipelineType.HYBRID_GRAPH_RAG.outpath()

        data_chunks = self.rule_based_preprocessor.process_directory(
            source_dir=source_dir,
            concepts_dir=concepts_dir,
            examples_dir=examples_dir,
        )

        print(f"   Extracted {len(data_chunks)} node/doc-chunks from files")

        if self.extract_entities:

            print("\nStep 2: PyCRAM Entity extraction and concept integration...")
            entity_extraction = EntityExtraction(model=self.extraction_model)

            temp_save_path = output_dir / NODES_RELATIONS_FILE
            output_dir.mkdir(parents=True, exist_ok=True)

            with open(temp_save_path, "w", encoding="utf-8") as f:
                json.dump(data_chunks, f, indent=2, ensure_ascii=False)

            print(
                f"\nStep 3: Extract entities, augment KG with Conceptual Relationships"
            )
            entity_extraction.run()

            with open(temp_save_path, "r", encoding="utf-8") as f:
                data_chunks = json.load(f)

            print(f"   Graph enriched with concept nodes and keywords")
        else:
            print("\nStep 2: Skipping entity extraction (disabled)")

        result = HybridRAGPreprocessResult(nodes_relations_data=data_chunks)

        result.save()

        banner("PREPROCESSING COMPLETE")

        return result
