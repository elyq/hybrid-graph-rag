"""
Entity Extraction Pipeline for PyCRAM Knowledge Graph.


This module implements the complete entity extraction pipeline to identify and integrate:
1. Extract high-level PyCRAM concepts from all files
2. Create concept nodes
3. Map concepts to existing nodes as keywords
4. Create relationships between concepts and existing nodes
5. Generate relationship descriptions via LLM
"""

import json
from typing import Dict, List, Tuple, Any
from dataclasses import dataclass
import dotenv
from groq import Groq

from src._global.constants.paths import Paths
from src._global.constants.pipeline_types import PipelineType
from src.pipelines.d_hybrid_graph_rag.constants.nodes_rel_types import (
    NodeType,
    RelationType,
)
from src._global.constants.models import ExtractionModel
from src.preprocessing.graph_construction.rag_objects.node import Node, Relationship
from src.preprocessing.graph_construction.processing.name_translation import (
    generate_node_id,
)
from src.tools.pretty_print import banner

# ==============================================================================


@dataclass
class ExtractedConcept:
    """Represents some extracted PyCRAM concept when extracting it via LLM"""

    name: str
    description: str = ""
    related_concepts: List[str] = None

    def __post_init__(self):
        if self.related_concepts is None:
            self.related_concepts = []


@dataclass
class ConceptRelation:
    """Represents a relationship between concepts extracted via LLM"""

    source: str
    target: str
    description: str


# ==============================================================================

CONCEPT_EXTRACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "concepts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "Name of the PyCRAM concept (e.g., 'MotionDesignator', 'BulletWorld', 'Costmap')",
                    },
                    "description": {
                        "type": "string",
                        "description": "Meaningful description of what this concept represents in PyCRAM and what role it plays and how it is used.",
                    },
                },
                "required": ["name", "description"],
                "additionalProperties": False,
            },
            "description": "List of high-level PyCRAM concepts found in this file",
        },
        "relationships": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "source": {
                        "type": "string",
                        "description": "Source concept name (must be from concepts list)",
                    },
                    "target": {
                        "type": "string",
                        "description": "Target concept name (must be from concepts list)",
                    },
                    "description": {
                        "type": "string",
                        "description": "How and why these concepts relate to each other in the context of PyCRAM.",
                    },
                },
                "required": ["source", "target", "description"],
                "additionalProperties": False,
            },
            "description": "Relationships between the extracted concepts",
        },
    },
    "required": ["concepts", "relationships"],
    "additionalProperties": False,
}

CONCEPT_EXTRACTION_PROMPT = """You are analyzing PyCRAM framework files to extract high-level concepts and their relationships.

**Your task:**
Extract PyCRAM-specific concepts from the provided file. Focus on:
- Core architectural components (e.g., BulletWorld, Designators, Costmaps)
- Important classes and their purposes
- Design patterns and abstractions
- Key data structures and models

**Already extracted concepts:**
{existing_concepts}

**Guidelines:**
1. Only add NEW concepts not in the existing list
2. Concept names should match PyCRAM terminology exactly
3. Focus on _meaningful, functional and causal_ relationship descriptions. Concepts should be linked based on how they interact or depend on each other in PyCRAM.
4. Only create relationships between concepts mentioned in THIS file. You may **add** or extend on existing relationships.
5. If no new concepts are found, return empty lists

**File content:**
{file_content}
"""

NODE_DESCRIPTION_SCHEMA = {
    "type": "object",
    "properties": {
        "description": {
            "type": "string",
            "description": "A meaningful description of what this node represents and its role in PyCRAM",
        }
    },
    "required": ["description"],
    "additionalProperties": False,
}

NODE_DESCRIPTION_PROMPT = """Generate a meaningful description for this PyCRAM knowledge graph node.

**Node Information:**
- Name: {name}
- Type: {node_type}
- Content: {content}

**Guidelines:**
- Focus on what this node represents in PyCRAM
- Explain its purpose and role
- Keep it concise but informative (2-4 sentences)
- Use technical terminology where appropriate
"""

RELATIONSHIP_DESCRIPTION_SCHEMA = {
    "type": "object",
    "properties": {
        "relationships": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "source": {"type": "string"},
                    "target": {"type": "string"},
                    "description": {
                        "type": "string",
                        "description": "How and why these concepts relate in PyCRAM context",
                    },
                },
                "required": ["source", "target", "description"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["relationships"],
    "additionalProperties": False,
}

RELATIONSHIP_DESCRIPTION_PROMPT = """Generate meaningful descriptions for these PyCRAM relationships.

**Relationships to describe:**
{relationships}

**Context (Concept Descriptions):**
{concept_context}

**Instructions:**
For each relationship above, generate a JSON object with:
- "source": the source concept/node name (exactly as shown)
- "target": the target concept/node name (exactly as shown)
- "description": explain HOW and WHY these relate in PyCRAM context (2-4 sentences)

**Guidelines:**
- Focus on functional dependencies and interactions
- Be specific to PyCRAM architecture
- Keep descriptions concise but informative
"""


class EntityExtraction:
    """
    Still belongs to preprocessing module:
        Complete extraction pipeline for extracting and integrating PyCRAM concepts
        into the knowledge graph on top of existing nodes/relationships.
    """

    def __init__(self, model: ExtractionModel = ExtractionModel.LLAMA_4_17B):
        key = dotenv.get_key(key_to_get="GROQ_API_KEY", dotenv_path=".env")
        self.client = Groq(api_key=key, max_retries=5)
        self.model = model

        self.data_dir = Paths.DATA.into()
        self.output_dir = PipelineType.HYBRID_GRAPH_RAG.outpath()
        self.nodes_relations_file = self.output_dir / "nodes_relations.json"
        self.concepts_file = self.output_dir / "extracted_concepts.json"

        # Cumulative tracking
        self.extracted_concepts: Dict[str, ExtractedConcept] = {}
        self.concept_relations: List[ConceptRelation] = []

    def _query_llm(
        self, file_content: str, existing_concepts: List[str]
    ) -> Dict[str, Any]:
        """Query LLM to extract concepts from a file"""

        existing_str = ", ".join(existing_concepts) if existing_concepts else "None yet"
        prompt = CONCEPT_EXTRACTION_PROMPT.format(
            existing_concepts=existing_str,
            file_content=file_content,  # [:15000]  # Limit content size
        )

        attempts = 3
        for attempt in range(attempts):
            try:
                response = self.client.chat.completions.create(
                    messages=[
                        {
                            "role": "system",
                            "content": "You are an expert at analyzing PyCRAM framework code and documentation.",
                        },
                        {"role": "user", "content": prompt},
                    ],
                    model=self.model.value,
                    temperature=0.0,
                    max_completion_tokens=5000,
                    seed=1618033,
                    response_format={
                        "type": "json_schema",
                        "json_schema": {
                            "name": "PyCRAM_Concept_Extraction",
                            "description": "Extract high-level concepts from PyCRAM files",
                            "schema": CONCEPT_EXTRACTION_SCHEMA,
                            "strict": True,
                        },
                    },
                )

                content = response.choices[0].message.content
                return json.loads(content)

            except Exception as e:
                print(f"  Attempt {attempt + 1} failed: {e}")
                if attempt == attempts - 1:
                    return {"concepts": [], "relationships": []}

        return {"concepts": [], "relationships": []}

    def step1_extract_concepts(self) -> Dict[str, ExtractedConcept]:
        """Step 1: Extract concepts from all files (.rst -> .md -> .py)"""

        print("\n" + "=" * 70)
        print("STEP 1: Extracting PyCRAM Concepts from Files")
        print("=" * 70)

        # Check if concepts already extracted
        if self.concepts_file.exists():
            print(f" Found existing concepts file: {self.concepts_file}")
            print("  Loading cached concepts (delete file to rerun extraction)")
            with open(self.concepts_file, "r", encoding="utf-8") as f:
                cached_data = json.load(f)

            # Reconstruct extracted_concepts
            concepts_dict = cached_data.get(
                "concepts", cached_data
            )  # Support both old and new format
            for name, data in concepts_dict.items():
                self.extracted_concepts[name] = ExtractedConcept(
                    name=data["name"],
                    description=data["description"],
                    related_concepts=data.get("related_concepts", []),
                )

            # Reconstruct concept_relations (if using new format)
            if "relationships" in cached_data:
                for rel_data in cached_data["relationships"]:
                    self.concept_relations.append(
                        ConceptRelation(
                            source=rel_data["source"],
                            target=rel_data["target"],
                            description=rel_data["description"],
                        )
                    )

            print(f"  Loaded {len(self.extracted_concepts)} cached concepts")
            print(f"  Loaded {len(self.concept_relations)} cached relationships")
            return self.extracted_concepts

        # Process files in order: .rst -> .md -> .py
        file_patterns = [
            ("RST Documentation", "**/*.rst"),
            ("Markdown Examples", "**/*.md"),
            ("Python Source", "**/*.py"),
        ]

        total_files = 0
        for category, pattern in file_patterns:
            files = list(self.data_dir.glob(pattern))
            print(f"\n{category}: {len(files)} files")

            for file_path in sorted(files):
                total_files += 1
                print(f"  [{total_files}] Processing: {file_path.name}")

                try:
                    content = file_path.read_text(encoding="utf-8")
                except Exception as e:
                    print(f"    (!)  Failed to read file: {e}")
                    continue

                # Get existing concept names for context
                existing_names = list(self.extracted_concepts.keys())

                # Query LLM
                result = self._query_llm(content, existing_names)

                # Process new concepts
                new_concepts = result.get("concepts", [])
                for concept_data in new_concepts:
                    name = concept_data["name"]
                    if name not in self.extracted_concepts:
                        self.extracted_concepts[name] = ExtractedConcept(
                            name=name,
                            description=concept_data.get("description", ""),
                            related_concepts=[],
                        )
                        print(f"    + New concept: {name}")

                # Process relationships
                for rel_data in result.get("relationships", []):
                    source = rel_data["source"]
                    target = rel_data["target"]

                    # Add to concept_relations for later graph building
                    self.concept_relations.append(
                        ConceptRelation(
                            source=source,
                            target=target,
                            description=rel_data["description"],
                        )
                    )

                    # Update related_concepts in ExtractedConcept
                    if source in self.extracted_concepts:
                        if (
                            target
                            not in self.extracted_concepts[source].related_concepts
                        ):
                            self.extracted_concepts[source].related_concepts.append(
                                target
                            )
                    if target in self.extracted_concepts:
                        if (
                            source
                            not in self.extracted_concepts[target].related_concepts
                        ):
                            self.extracted_concepts[target].related_concepts.append(
                                source
                            )

        print(f"\n Extraction complete: {len(self.extracted_concepts)} unique concepts")

        self._save_concepts()

        return self.extracted_concepts

    def step2_create_concept_nodes(self) -> Dict[str, Node]:
        """Step 2: Create Node objects for each extracted concept"""

        banner("STEP 2: Creating Concept Nodes")

        concept_nodes = {}

        for name, concept in self.extracted_concepts.items():
            node_id = generate_node_id(name, concept.description)

            node = Node(
                id=node_id,
                name=name,
                node_type=NodeType.CONCEPT,
                content=concept.description,
                description=concept.description,
                file_path=None,
                line_range=None,
            )

            concept_nodes[node_id] = node
            # print(f"  + Created concept node: {name} ({node_id})")

        print(f"\n Created {len(concept_nodes)} concept nodes")

        return concept_nodes

    def _generate_node_description(
        self, name: str, node_type: str, content: str
    ) -> str:
        """Generate description for a node using LLM"""
        prompt = NODE_DESCRIPTION_PROMPT.format(
            name=name, node_type=node_type, content=content[:3000]
        )

        try:
            response = self.client.chat.completions.create(
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert at documenting PyCRAM framework components.",
                    },
                    {"role": "user", "content": prompt},
                ],
                model=self.model.value,
                temperature=0.0,
                max_completion_tokens=300,
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": "Node_Description",
                        "description": "Generate node description",
                        "schema": NODE_DESCRIPTION_SCHEMA,
                        "strict": True,
                    },
                },
            )

            result = json.loads(response.choices[0].message.content)
            return result.get("description", "")
        except Exception as e:
            print(f"    (!)  Failed to generate description: {e}")
            return f"PyCRAM {node_type}: {name}"

    def step3_attach_keywords(self, nodes_data: Dict[str, Any]) -> Dict[str, Any]:
        """Step 3: Attach concept names as keywords to existing nodes and generate missing descriptions"""

        banner("STEP 3: Attach Concepts as Keywords + Generating Missing Descriptions")

        concept_names = set(self.extracted_concepts.keys())
        updated_count = 0
        description_count = 0

        for node_id, node_data in nodes_data.items():
            content = node_data.get("content", "")
            name = node_data.get("name", "")
            description = node_data.get("description", "")

            # Generate description if missing or empty
            if not description or description.strip() == "":
                print(f"  Generating description for: {name}")
                node_data["description"] = self._generate_node_description(
                    name, node_data.get("node_type", "unknown"), content
                )
                description_count += 1

            # Find which concepts appear in this node
            found_concepts = set()
            search_text = f"{name} {content} {description}".lower()

            for concept_name in concept_names:
                # Match whole words to avoid partial matches
                concept_lower = concept_name.lower()
                if concept_lower in search_text:
                    found_concepts.add(concept_name)

            if found_concepts:
                # Add to keywords field (always as list, regardless of node modality)
                existing_keywords = node_data.get("keywords", [])
                if isinstance(existing_keywords, str):
                    existing_keywords = [existing_keywords]
                elif existing_keywords is None:
                    existing_keywords = []

                updated_keywords = set(existing_keywords) | found_concepts
                node_data["keywords"] = sorted(updated_keywords)
                updated_count += 1

        print(f"\n Updated {updated_count} nodes with concept keywords")
        print(f" Generated {description_count} missing descriptions")

        return nodes_data

    def step4_create_relationships(
        self, concept_nodes: Dict[str, Node], nodes_data: Dict[str, Any]
    ) -> Tuple[Dict[str, Node], Dict[str, Any]]:
        """Step 4: Create concept-to-concept and non-concept->concept relationships"""

        banner("STEP 4: Creating Concept Relationships")

        concept_name_to_id = {
            node.name: node_id for node_id, node in concept_nodes.items()
        }

        # 1. Create concept-to-concept relationships (deduplicated)
        print("\nCreating concept-to-concept relationships:")

        # Group relationships by source-target pair to merge duplicates
        rel_dict = {}
        for rel in self.concept_relations:
            source_id = concept_name_to_id.get(rel.source)
            target_id = concept_name_to_id.get(rel.target)

            if source_id and target_id:
                key = (source_id, target_id)
                if key not in rel_dict:
                    rel_dict[key] = []
                rel_dict[key].append(rel.description)

        # Create deduplicated relationships with merged descriptions
        concept_rel_count = 0
        for (source_id, target_id), descriptions in rel_dict.items():
            # Merge descriptions if multiple exist
            merged_description = " | ".join(set(descriptions))

            relationship = Relationship(
                target_id=target_id,
                relationship_type=RelationType.RELATES_TO,
                metadata={
                    "description": merged_description,
                    "needs_enhancement": True,  # Mark for LLM enhancement in step 5
                },
            )
            concept_nodes[source_id].relationships.append(relationship)
            concept_rel_count += 1

        print(f"  Created {concept_rel_count} unique concept-to-concept relationships")
        duplicates_merged = len(self.concept_relations) - concept_rel_count
        if duplicates_merged > 0:
            print(f"  Merged {duplicates_merged} duplicate relationships")

        # 2. Create non-concept -> concept relationships based on keywords
        print("\nCreating non-concept -> concept relationships:")
        non_concept_rel_count = 0
        for node_id, node_data in nodes_data.items():
            keywords = node_data.get("keywords", [])
            if not keywords:
                continue

            # Get existing relationships
            existing_rels = node_data.get("relationships", [])

            # For each keyword that matches a concept, create a relationship
            for keyword in keywords:
                concept_id = concept_name_to_id.get(keyword)
                if concept_id:
                    # Check if relationship already exists
                    already_exists = any(
                        r.get("target_id") == concept_id
                        and r.get(RelationType.dictkey())
                        == RelationType.RELATES_TO.value
                        for r in existing_rels
                    )

                    if not already_exists:
                        existing_rels.append(
                            {
                                "target_id": concept_id,
                                RelationType.dictkey(): RelationType.RELATES_TO.value,
                                "weight": 0.8,
                                "metadata": {
                                    "description": f"References concept: {keyword}",
                                    "needs_enhancement": True,  # Mark for step 5
                                },
                            }
                        )
                        non_concept_rel_count += 1

            node_data["relationships"] = existing_rels

        print(f"  Created {non_concept_rel_count} non-concept -> concept relationships")
        print(f"\n Relationship creation complete")

        return concept_nodes, nodes_data

    def step5_describe_relationships(
        self, concept_nodes: Dict[str, Node], nodes_data: Dict[str, Any]
    ) -> Tuple[Dict[str, Node], Dict[str, Any]]:
        """Step 5: Use LLM to enhance relationship descriptions for both concept and non-concept nodes"""

        banner("STEP 5: Enhancing Relationship Descriptions (LLM)")

        # Collect all relationships that need descriptions
        relationships_to_describe = []
        concept_name_to_id = {
            node.name: node_id for node_id, node in concept_nodes.items()
        }
        id_to_concept_name = {
            node_id: node.name for node_id, node in concept_nodes.items()
        }

        # 1. Collect from concept_nodes (Node objects)
        for node_id, node in concept_nodes.items():
            source_name = node.name
            for rel in node.relationships:
                target_name = id_to_concept_name.get(rel.target_id)
                if target_name:
                    # Check if needs enhancement
                    needs_enhancement = rel.metadata.get("needs_enhancement", False)
                    current_desc = rel.metadata.get("description", "")

                    if (
                        needs_enhancement
                        or not current_desc
                        or current_desc.strip() == ""
                    ):
                        relationships_to_describe.append(
                            {
                                "source": source_name,
                                "target": target_name,
                                "source_id": node_id,
                                "target_id": rel.target_id,
                                "rel_object": rel,
                                "is_concept_node": True,
                            }
                        )

        # 2. Collect from nodes_data (dict entries with generic descriptions)
        for node_id, node_data in nodes_data.items():
            if node_id in concept_nodes:  # Skip concept nodes (already handled)
                continue

            source_name = node_data.get("name", node_id)
            relationships = node_data.get("relationships", [])

            for rel in relationships:
                # Check if needs enhancement
                metadata = rel.get("metadata", {})
                current_desc = metadata.get("description", "")

                if metadata.get("needs_enhancement") or current_desc.startswith(
                    "References concept:"
                ):
                    target_id = rel.get("target_id")
                    target_name = id_to_concept_name.get(target_id)

                    if target_name:  # Only enhance if targeting a concept
                        relationships_to_describe.append(
                            {
                                "source": source_name,
                                "target": target_name,
                                "source_id": node_id,
                                "target_id": target_id,
                                "rel_dict": rel,  # Dictionary, not object
                                "is_concept_node": False,
                            }
                        )

        if not relationships_to_describe:
            total_concept_rels = sum(
                len(node.relationships) for node in concept_nodes.values()
            )
            print(
                f"  All {total_concept_rels} concept relationships already have descriptions"
            )
            sample_count = 0
            print("\n  Sample relationship descriptions:")
            for node_id, node in concept_nodes.items():
                if node.relationships and sample_count < 3:
                    for rel in node.relationships[:1]:
                        target_name = id_to_concept_name.get(rel.target_id, "unknown")
                        desc = rel.metadata.get("description", "")
                        print(f"    {node.name} -> {target_name}:")
                        print(f"      {desc[:150]}{'...' if len(desc) > 150 else ''}")
                        sample_count += 1
                if sample_count >= 3:
                    break
            return concept_nodes, nodes_data

        print(
            f"  Enhancing {len(relationships_to_describe)} relationship descriptions..."
        )
        print(
            f"    - Concept node relationships: {sum(1 for r in relationships_to_describe if r['is_concept_node'])}"
        )
        print(
            f"    - Non-concept -> concept relationships: {sum(1 for r in relationships_to_describe if not r['is_concept_node'])}"
        )

        # Process in batches to avoid token limits
        batch_size = 10  # Reduced from 20 to avoid overwhelming LLM
        enhanced_count = 0

        for i in range(0, len(relationships_to_describe), batch_size):
            batch = relationships_to_describe[i : i + batch_size]

            # Build MINIMAL context: only concepts involved in THIS batch
            batch_concept_names = set()
            for r in batch:
                batch_concept_names.add(r["source"])
                batch_concept_names.add(r["target"])

            # Only include relevant concept descriptions
            concept_context = "\n".join(
                [
                    f"- {name}: {self.extracted_concepts[name].description}"
                    for name in sorted(batch_concept_names)
                    if name in self.extracted_concepts
                ]
            )

            # Format relationships for prompt with explicit source/target labels
            rel_list = "\n".join(
                [
                    f"{idx + 1}. source: \"{r['source']}\" -> target: \"{r['target']}\""
                    for idx, r in enumerate(batch)
                ]
            )

            prompt = RELATIONSHIP_DESCRIPTION_PROMPT.format(
                relationships=rel_list, concept_context=concept_context
            )

            try:
                response = self.client.chat.completions.create(
                    messages=[
                        {
                            "role": "system",
                            "content": "You are an expert at describing relationships in the PyCRAM framework.",
                        },
                        {"role": "user", "content": prompt},
                    ],
                    model=self.model.value,
                    temperature=0.0,
                    max_completion_tokens=4000,  # Increased for batch of 10
                    response_format={
                        "type": "json_schema",
                        "json_schema": {
                            "name": "Relationship_Descriptions",
                            "description": "Generate relationship descriptions",
                            "schema": RELATIONSHIP_DESCRIPTION_SCHEMA,
                            "strict": True,
                        },
                    },
                )

                result = json.loads(response.choices[0].message.content)
                descriptions = result.get("relationships", [])

                # Apply descriptions back to relationship objects/dicts
                for idx, desc_data in enumerate(descriptions):
                    if idx < len(batch):
                        rel_info = batch[idx]
                        new_description = desc_data["description"]

                        if rel_info["is_concept_node"]:
                            # Update Node object's Relationship
                            rel_info["rel_object"].metadata[
                                "description"
                            ] = new_description
                            rel_info["rel_object"].metadata.pop(
                                "needs_enhancement", None
                            )
                        else:
                            # Update dict entry's relationship
                            if "metadata" not in rel_info["rel_dict"]:
                                rel_info["rel_dict"]["metadata"] = {}
                            rel_info["rel_dict"]["metadata"][
                                "description"
                            ] = new_description
                            rel_info["rel_dict"]["metadata"].pop(
                                "needs_enhancement", None
                            )

                        enhanced_count += 1

                print(
                    f"     Batch {i // batch_size + 1} enhanced {len(descriptions)} relationships"
                )

            except Exception as e:
                error_msg = str(e)
                print(f"    (!)  Batch {i // batch_size + 1} failed: {error_msg[:200]}")
                if batch:
                    print(
                        f"       First rel in batch: {batch[0]['source']} -> {batch[0]['target']}"
                    )
                continue

        print(f"\n Enhanced {enhanced_count} relationship descriptions")

        return concept_nodes, nodes_data

    def run(self) -> None:
        """Execute the complete pipeline"""

        banner("ENTITY EXTRACTION PIPELINE")

        # Step 1: Extract concepts
        self.step1_extract_concepts()

        # Step 2: Create concept nodes
        concept_nodes = self.step2_create_concept_nodes()

        # Load existing nodes
        print(f"\nLoading existing nodes from {self.nodes_relations_file}")
        if not self.nodes_relations_file.exists():
            print("  (!)  nodes_relations.json not found, creating empty structure")
            nodes_data = {}
        else:
            with open(self.nodes_relations_file, "r", encoding="utf-8") as f:
                nodes_data = json.load(f)
            print(f"  Loaded {len(nodes_data)} existing nodes")

        # Step 3: Attach keywords
        nodes_data = self.step3_attach_keywords(nodes_data)

        # Step 4: Create relationships
        concept_nodes, nodes_data = self.step4_create_relationships(
            concept_nodes, nodes_data
        )

        # NOTE: Step 5 DISABLED - Relationship embeddings not used in experiments
        # Skipping LLM calls to generate relationship descriptions saves significant time
        # concept_nodes, nodes_data = self.step5_describe_relationships(
        #     concept_nodes, nodes_data
        # )
        print(
            "\n[SKIPPED] Step 5: Relationship description enhancement (disabled - not used)"
        )

        # Merge concept nodes into main nodes data
        print("\nMerging concept nodes with existing nodes...")
        for concept_id, concept_node in concept_nodes.items():
            nodes_data[concept_id] = concept_node.to_json()

        # Save final results
        self._save_final_results(nodes_data)

        banner("PIPELINE COMPLETE")

        print(f"Total nodes: {len(nodes_data)}")
        print(f"  - Concept nodes: {len(concept_nodes)}")
        print(f"  - Other nodes: {len(nodes_data) - len(concept_nodes)}")
        print(f"\nResults saved to: {self.output_dir}")

    def _save_concepts(self):
        """Save extracted concepts and relationships to JSON"""
        self.output_dir.mkdir(parents=True, exist_ok=True)

        concepts_data = {
            "concepts": {
                name: {
                    "name": c.name,
                    "description": c.description,
                    "related_concepts": c.related_concepts,
                }
                for name, c in self.extracted_concepts.items()
            },
            "relationships": [
                {
                    "source": rel.source,
                    "target": rel.target,
                    "description": rel.description,
                }
                for rel in self.concept_relations
            ],
        }

        with open(self.concepts_file, "w", encoding="utf-8") as f:
            json.dump(concepts_data, f, indent=2, ensure_ascii=False)

        print(
            f"  Saved {len(self.extracted_concepts)} concepts and {len(self.concept_relations)} relationships to {self.concepts_file}"
        )

    def _save_final_results(self, nodes_data: Dict[str, Any]):
        """Save final integrated nodes data"""
        self.output_dir.mkdir(parents=True, exist_ok=True)

        with open(self.nodes_relations_file, "w", encoding="utf-8") as f:
            json.dump(nodes_data, f, indent=2, ensure_ascii=False)

        print(f"  Saved nodes to {self.nodes_relations_file}")


if __name__ == "__main__":
    pipeline = EntityExtraction()
    pipeline.run()
