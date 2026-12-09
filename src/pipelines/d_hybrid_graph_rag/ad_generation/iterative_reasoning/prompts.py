"""
S4 Iterative Reasoning Prompts

Prompt templates for each step of the iterative reasoning loop:
1. Impressions: Initial analysis of each component
2. Questions: Formulate questions to answer
3. Plans: Create retrieval plans for each question
4. Cypher: Generate Cypher queries for retrieval
5. Implementation: Generate code from gathered context
6. Merge: Combine components into final class
7. Grounding: Verify against sibling implementations
"""

__author__ = ["Janne Elias Gorsolke"]

from typing import List, Dict, Optional, Any


# ==============================================================================
# System Prompt (shared knowledge about the graph)
# ==============================================================================

GRAPH_SYSTEM_KNOWLEDGE = """
## Neo4j Knowledge Graph Structure

You have access to a Neo4j knowledge graph containing PyCRAM framework code and documentation.

**Node Labels:**
- CLASS: Python classes (275 nodes)
- METHOD: Methods within classes (632 nodes)
- FUNCTION: Standalone functions (101 nodes)
- MODULE: Python modules (47 nodes)
- CONCEPT: Framework concepts (333 nodes)
- CODEEXAMPLE: Code examples (185 nodes)
- EXAMPLE: Documentation examples (129 nodes)
- DOCUMENTATION: Documentation text (41 nodes)

**Relationship Types:**
- (CLASS|MODULE) -[:DEFINES]-> (CLASS|METHOD|FUNCTION)
- (CLASS) -[:INHERITS_FROM]-> (CLASS)
- (ANY) -[:RELATES_TO]-> (CONCEPT)
- (CODEEXAMPLE) -[:DEMONSTRATES]-> (CLASS|METHOD|FUNCTION|MODULE)
- (CODEEXAMPLE) -[:ILLUSTRATES]-> (DOCUMENTATION|EXAMPLE)
- (DOCUMENTATION) -[:DOCUMENTS]-> (CLASS|METHOD|FUNCTION|MODULE)
- (MODULE) -[:IMPORTS]-> (MODULE)

**Node Properties (ONLY these exist):**
- `name`: Full node name (e.g., "PickUpAction.Action.perform")
- `content`: Code/text content - contains the actual source code or text
- `description`: Natural language description/summary
- `file_path`: Source file location
- `keywords`: Related concept names

**IMPORTANT:** There are no other properties. Things like `polymorphic_identity`, `parameters`, `return_type` etc. are NOT separate properties - they exist INSIDE the `content` string. Use `c.content CONTAINS 'keyword'` to find them.

**CRITICAL: Module Disambiguation:**
Classes with the same name exist in different modules! Always distinguish:
- **ActionDesignator classes** are in: `src.designators.action_designator` (file_path contains `/designators/`)
- **ORM mapping classes** are in: `src.orm.action_designator` (file_path contains `/orm/`)

To filter by module path, use:
```cypher
MATCH (m:MODULE)-[:DEFINES]->(c:CLASS)
WHERE m.content = "src.designators.action_designator"
  AND c.name CONTAINS 'PickUpAction'
RETURN c.name, c.content LIMIT 5
```

Or filter by file_path:
```cypher
MATCH (c:CLASS)
WHERE c.file_path CONTAINS '/designators/' AND c.name CONTAINS 'Action'
RETURN c.name, c.content LIMIT 5
```

**CRITICAL Query Guidelines:**
1. Names can be nested with dots: `OuterClass.InnerClass.method_name`
2. Use `CONTAINS` for flexible matching (names often have prefixes)
3. Return `n.content` for code, `n.description` for explanations
4. Use `[:DEFINES]->` (single hop) or `[:DEFINES*..2]` (up to 2 hops) for definitions
5. Always use LIMIT to avoid excessive results
6. **Always filter by file_path or module when searching for ActionDesignator classes**

**Working Query Examples:**

Find classes by name:
```cypher
MATCH (c:CLASS) WHERE c.name CONTAINS 'PickUpAction'
RETURN c.name AS name, c.content AS content LIMIT 5
```

Find methods defined by a class:
```cypher
MATCH (c:CLASS)-[:DEFINES]->(m:METHOD)
WHERE c.name CONTAINS 'Action' AND m.name CONTAINS 'perform'
RETURN c.name AS class_name, m.name AS method_name, m.content AS content
LIMIT 5
```

Find concepts related to a class:
```cypher
MATCH (c:CLASS)-[:RELATES_TO]->(concept:CONCEPT)
WHERE c.name CONTAINS 'Action'
RETURN c.name AS class_name, concept.name AS concept_name
LIMIT 10
```

Search content for specific patterns:
```cypher
MATCH (c:CLASS)
WHERE c.content CONTAINS 'polymorphic_identity'
RETURN c.name AS name, c.content AS content
LIMIT 10
```

Find parent class via inheritance:
```cypher
MATCH (c:CLASS)-[:INHERITS_FROM]->(parent:CLASS)
WHERE c.name CONTAINS 'PickUpAction'
RETURN c.name AS child, parent.name AS parent, parent.content AS parent_content
LIMIT 5
```
"""


# ==============================================================================
# Step 1: Impressions Prompt
# ==============================================================================

IMPRESSIONS_PROMPT = """You are analyzing an ActionDesignator component to gather initial impressions.

{graph_system_knowledge}

**Target ActionDesignator:** {target_action}
**Component to Analyze:** {component_name}
**Component Signature:** {component_signature}

**Framework Context (from discovery phase):**
{discovery_context}

**Reference Implementation (from sibling ActionDesignator):**
```python
{reference_code}
```

**TASK:** Provide initial impressions about this component. Consider:
1. What is the purpose of this component in the ActionDesignator pattern?
2. What are the key aspects that need to be understood before implementation?
3. What dependencies or interactions with other components exist?
4. What framework-specific knowledge might be needed?

Be specific but concise. These impressions will guide the formulation of questions.

**OUTPUT FORMAT:**
Provide a paragraph (3-5 sentences) summarizing your initial impressions about implementing this component.
"""


# ==============================================================================
# Step 2: Question Formulation Prompt
# ==============================================================================

QUESTION_PROMPT = """You are formulating questions to guide implementation of an ActionDesignator component.

{graph_system_knowledge}

**Target ActionDesignator:** {target_action}
**Component:** {component_name}
**Signature:** {component_signature}

**Framework Context (from discovery phase):**
{discovery_context}

**Initial Impressions:**
{impressions}

**Reference Implementation:**
```python
{reference_code}
```

**TASK:** Based on the impressions and the discovered framework context, formulate specific questions that need to be answered to implement this component correctly.

Consider:
- What parameters/types are required for the target action?
- What Motion classes or framework APIs should be used (based on discovered context)?
- What patterns from similar components should be followed?
- What could go wrong if not implemented correctly?

**OUTPUT FORMAT (JSON):**
```json
{{
  "questions": [
    {{
      "question": "<specific question>",
      "priority": "high|medium|low",
      "category": "api|pattern|type|dependency"
    }}
  ]
}}
```

Generate 2-4 focused questions that leverage the discovered APIs and context.
"""


# ==============================================================================
# Step 3: Planning Prompt
# ==============================================================================

PLAN_PROMPT = """You are creating a retrieval plan to answer a question about ActionDesignator implementation.

{graph_system_knowledge}

**Target ActionDesignator:** {target_action}
**Component:** {component_name}
**Question:** {question}

**Already Discovered Context (use this to guide your plan):**
{discovery_context}

**TASK:** Create a plan for how to retrieve the necessary information from the knowledge graph to answer this question.

Consider:
- Which node types are most relevant? (CLASS, METHOD, CONCEPT, CODEEXAMPLE, etc.)
- If the question mentions a specific class (e.g., MoveJointsMotion) from the discovered context, query for it directly
- Which relationships should be traversed?
- What name patterns or keywords to search for?

**OUTPUT FORMAT:**
Provide a brief plan (2-3 sentences) describing:
1. What to search for (node types, names, keywords - be SPECIFIC if discovered classes are relevant)
2. How to search (relationships, patterns)
3. What information to extract (content, description, related nodes)

Do NOT write the actual Cypher query yet - just outline the approach.
"""


# ==============================================================================
# Step 4: Cypher Generation Prompt
# ==============================================================================

CYPHER_PROMPT = """You are generating a Cypher query to retrieve information from the PyCRAM knowledge graph.

{graph_system_knowledge}

**Target ActionDesignator:** {target_action}
**Component:** {component_name}
**Question:** {question}
**Retrieval Plan:** {plan}

**Already Discovered APIs (query these DIRECTLY when relevant):**
{discovery_context}

**TASK:** Generate a SINGLE Neo4j Cypher query based on the retrieval plan.

**CRITICAL RULES:**
1. Generate exactly ONE query - no multiple MATCH...RETURN blocks
2. Node properties are ONLY: id, name, content, description, file_path, keywords
3. Search for patterns INSIDE content using: `c.content CONTAINS 'keyword'`
4. Use `CONTAINS` for name matching (names have prefixes like `PickUpAction.Action.perform`)
5. Always use LIMIT (5-10) and aliases in RETURN
6. If you need data from multiple sources, use UNION ALL (with matching columns)
7. **ALWAYS include node id in RETURN** for deduplication (e.g., `c.id AS node_id`)
8. **NEVER query for {target_action}** - it's the target we're generating, not a reference!
9. **When the question mentions specific class names** (from discovered APIs above), query for them EXACTLY using `c.name = 'ClassName'`

**IMPORTANT:** Do NOT retrieve nodes for "{target_action}" - this is the ActionDesignator we are trying to generate.
Look for SIBLING ActionDesignators (e.g., PickUpAction, PlaceAction, SetGripperAction) as references.
Use the DISCOVERED APIs above to guide what specific classes/methods to query for.

**COMPONENT TO GRAPH MAPPING:**
- "outer_class" → search for CLASS nodes with ActionDesignator names (NOT {target_action})
- "__init__" → search for METHOD nodes where name CONTAINS '__init__'
- "ground" → search for METHOD nodes where name CONTAINS 'ground'
- "perform" → search for METHOD nodes where name CONTAINS 'perform'
- "inner_class" → search for CLASS nodes where name CONTAINS '.Action'

**OUTPUT FORMAT:**
Return ONLY a single Cypher query in a cypher code block. No explanation.

**WORKING EXAMPLES:**

Find similar ActionDesignator classes (NOT the target):
```cypher
MATCH (c:CLASS)
WHERE c.file_path CONTAINS '/designators/'
  AND c.name CONTAINS 'Action'
  AND NOT c.name CONTAINS '.'
  AND NOT c.name CONTAINS '{target_action}'
RETURN c.id AS node_id, c.name AS name, c.content AS content
LIMIT 5
```

Find a specific method in sibling ActionDesignators:
```cypher
MATCH (c:CLASS)-[:DEFINES]->(m:METHOD)
WHERE c.file_path CONTAINS '/designators/'
  AND c.name CONTAINS 'Action'
  AND NOT c.name CONTAINS '{target_action}'
  AND m.name CONTAINS 'perform'
RETURN m.id AS node_id, m.name AS name, m.content AS content
LIMIT 10
```

Find Motion designators (these are OK to query):
```cypher
MATCH (c:CLASS)
WHERE c.name CONTAINS 'Motion' AND c.file_path CONTAINS '/designators/'
RETURN c.id AS node_id, c.name AS name, c.content AS content
LIMIT 5
```

Find SPECIFIC named Motion designators (when question mentions specific classes like MoveJointsMotion):
```cypher
MATCH (c:CLASS)
WHERE c.file_path CONTAINS '/designators/'
  AND (c.name = 'MoveJointsMotion' OR c.name = 'MoveGripperMotion')
RETURN c.id AS node_id, c.name AS name, c.content AS content, c.description AS description
```

Use UNION ALL for multiple patterns (columns must match):
```cypher
MATCH (c:CLASS) WHERE c.name CONTAINS 'PickUpAction' AND NOT c.name CONTAINS '.'
RETURN c.id AS node_id, c.name AS name, c.content AS content LIMIT 3
UNION ALL
MATCH (c:CLASS) WHERE c.name CONTAINS 'PlaceAction' AND NOT c.name CONTAINS '.'
RETURN c.id AS node_id, c.name AS name, c.content AS content LIMIT 3
```
"""


# ==============================================================================
# Step 4b: Cypher Retry Prompt (when previous query failed)
# ==============================================================================

CYPHER_RETRY_PROMPT = """You are fixing a failed Cypher query for the PyCRAM knowledge graph.

{graph_system_knowledge}

**Target ActionDesignator:** {target_action}
**Component:** {component_name}
**Question:** {question}
**Retrieval Plan:** {plan}

**PREVIOUS QUERY THAT FAILED:**
```cypher
{previous_query}
```

**ERROR MESSAGE:**
{error_message}

**TASK:** Fix the Cypher query. Generate exactly ONE simple query.

**CRITICAL REMINDERS:**
- **NEVER query for {target_action}** - look for sibling ActionDesignators instead!
- **ALWAYS include node id** in RETURN (e.g., `c.id AS node_id`)

**COMMON FIXES:**
- "RETURN can only be used at the end" → You have multiple statements. Use ONLY ONE MATCH...RETURN or use UNION ALL
- "Variable not defined" → Check variable names are consistent
- Multiple queries → Combine with UNION ALL (columns must match exactly)
- No results → Try broader CONTAINS patterns or different node types
- Data leakage → Make sure you're NOT querying for {target_action}

**CORRECT UNION ALL PATTERN:**
```cypher
MATCH (c:CLASS) WHERE c.name CONTAINS 'PickUp' AND NOT c.name CONTAINS '{target_action}'
RETURN c.id AS node_id, c.name AS name, c.content AS content LIMIT 3
UNION ALL
MATCH (c:CLASS) WHERE c.name CONTAINS 'Place' AND NOT c.name CONTAINS '{target_action}'
RETURN c.id AS node_id, c.name AS name, c.content AS content LIMIT 3
```

**OUTPUT FORMAT:**
Return ONLY a single corrected Cypher query in a cypher code block.

```cypher
<your fixed query here>
```
"""


# ==============================================================================
# Step 5: Implementation Prompt
# ==============================================================================

IMPLEMENTATION_PROMPT = """You are implementing an ActionDesignator component based on gathered context.

**Target ActionDesignator:** {target_action}
**Component:** {component_name}
**Component Signature:** {component_signature}

**Framework Context (available classes/methods):**
{discovery_context}

**Reference Implementation:**
```python
{reference_code}
```

**Gathered Context:**
{context_summary}

**Thoughts & Questions Answered:**
{thoughts_summary}

**TASK:** Generate the implementation code for this component.

**REQUIREMENTS:**
1. Follow the EXACT patterns from the reference implementation
2. Use only APIs that appear in the context (do NOT hallucinate APIs)
3. Match the structural patterns of similar ActionDesignators
4. Include proper type hints
5. Use ORM classes ONLY in to_sql() method, NOT in ActionDesignator logic

**CRITICAL - DO NOT:**
- Include imports
- Include comments (docstrings are OK)
- Use APIs not found in context
- Deviate from the reference pattern

**OUTPUT FORMAT:**
Return ONLY the Python code for this component (method body or attribute definitions).
No explanations, no markdown code block markers - just the raw Python code.
"""


# ==============================================================================
# Step 6: Merge Prompt
# ==============================================================================

MERGE_PROMPT = """You are merging generated components into a complete ActionDesignator class.

**Target ActionDesignator:** {target_action}
**Base Class:** ActionDesignatorDescription

**Generated Components:**
{components_summary}

**Reference Structure:**
```python
{reference_structure}
```

**TASK:** Merge all components into a complete, coherent ActionDesignator class.

**CRITICAL OUTPUT REQUIREMENTS:**
1. Output ONLY the class definition - NO imports, NO comments outside docstrings
2. Start with exactly: `class {target_action}(ActionDesignatorDescription):`
3. Do NOT include `if __name__ == "__main__":` blocks
4. Do NOT include example usage code
5. Ensure proper indentation (outer class, inner class, methods)
6. Follow the EXACT structure of the reference (dataclass Action, __init__, ground, etc.)

**STRUCTURAL PATTERN (follow this exactly):**
```python
class {target_action}(ActionDesignatorDescription):
    \"\"\"Docstring.\"\"\"

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        field: Type
        \"\"\"field docstring\"\"\"

        @with_tree
        def perform(self) -> None:
            ...

        def to_sql(self) -> Base:
            ...

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            ...

    def __init__(self, ..., resolver=None):
        ...

    def ground(self) -> Action:
        ...

    def __iter__(self):
        ...
```

**OUTPUT FORMAT:**
Return ONLY the Python class - no markdown code blocks, no imports, no extra text.
Start directly with `class {target_action}(ActionDesignatorDescription):`
"""


# ==============================================================================
# Step 7: Grounding Check Prompt
# ==============================================================================

GROUNDING_PROMPT = """You are performing a grounding check on a generated ActionDesignator.

**Target ActionDesignator:** {target_action}

**Generated Implementation:**
```python
{generated_code}
```

**Sibling Implementations for Comparison:**
{sibling_code_samples}

**TASK:** Compare the generated implementation against sibling ActionDesignators to verify:
1. Structural correctness (methods, inner class, inheritance)
2. Field consistency (fields used consistently across methods)
3. Pattern adherence (follows framework conventions)
4. API correctness (uses valid framework APIs)

**OUTPUT FORMAT:**
Return ONLY a JSON object (no markdown, no explanation text). Start with `{{` and end with `}}`.

```json
{{
  "passed": true|false,
  "similarity_score": <0.0-1.0>,
  "structural_check": {{
    "has_required_methods": true|false,
    "has_inner_action_class": true|false,
    "follows_inheritance": true|false
  }},
  "field_check": {{
    "fields_consistent": true|false,
    "mismatches": ["<field issue>"]
  }},
  "issues": ["<issue description>"],
  "suggestions": ["<how to fix>"]
}}
```

Be strict - only pass if the implementation is structurally correct and follows patterns.
**IMPORTANT:** Your response must be ONLY the JSON object. Do not include headers like "### Grounding Check Report" or explanatory text.
"""


# ==============================================================================
# Final Review Prompt
# ==============================================================================

FINAL_REVIEW_PROMPT = """You are performing a final review of an ActionDesignator implementation.

**Target ActionDesignator:** {target_action}

**Current Implementation:**
```python
{generated_code}
```

**Grounding Feedback:**
{grounding_feedback}

**TASK:** Apply the suggested fixes to create a corrected implementation.

Focus on:
1. Fixing any field inconsistencies
2. Correcting method signatures if needed
3. Verifying inner class structure follows the ActionDesignator pattern

**CRITICAL OUTPUT REQUIREMENTS:**
1. Output ONLY the class definition - NO imports at all
2. NO comments outside of docstrings
3. NO `if __name__ == "__main__":` blocks
4. NO example usage code
5. Start directly with `class {target_action}(ActionDesignatorDescription):`

**OUTPUT FORMAT:**
Return ONLY the corrected Python class - no markdown, no imports, no extra text.
"""


# ==============================================================================
# Formatting Helpers
# ==============================================================================


def format_context_summary(thoughts: List[Dict]) -> str:
    """Format gathered context from thoughts for prompt inclusion."""
    lines = []
    for i, thought in enumerate(thoughts, 1):
        question = thought.get("question", "")
        context = thought.get("context", [])

        lines.append(f"\n**Q{i}:** {question}")
        if context:
            for j, ctx in enumerate(context[:3], 1):  # Limit context items
                truncated = ctx[:500] + "..." if len(ctx) > 500 else ctx
                lines.append(f"  Context {j}: {truncated}")
        else:
            lines.append("  No context retrieved.")

    return "\n".join(lines) if lines else "No context gathered."


def format_thoughts_summary(thoughts: List[Dict]) -> str:
    """Format thoughts summary for implementation prompt."""
    lines = []
    for thought in thoughts:
        q = thought.get("question", "")
        p = thought.get("plan", "")
        ctx_count = len(thought.get("context", []))
        lines.append(f"- Q: {q}")
        lines.append(f"  Plan: {p}")
        lines.append(f"  Context items: {ctx_count}")

    return "\n".join(lines) if lines else "No thoughts recorded."


def format_components_summary(components: Dict[str, str]) -> str:
    """Format component code for merge prompt."""
    lines = []
    for name, code in components.items():
        lines.append(f"\n## {name}:")
        lines.append(f"```python\n{code}\n```")

    return "\n".join(lines)


def format_sibling_samples(siblings: List[Dict], limit: int = 3) -> str:
    """Format sibling ActionDesignator code for grounding check."""
    lines = []
    for sibling in siblings[:limit]:
        name = sibling.get("name", "Unknown")
        code = sibling.get("code", "")
        truncated = code[:1500] + "..." if len(code) > 1500 else code
        lines.append(f"\n**{name}:**")
        lines.append(f"```python\n{truncated}\n```")

    return "\n".join(lines) if lines else "No sibling samples available."


def format_discovery_context(discovery_results: Dict[str, Any]) -> str:
    """Format discovery results for prompt inclusion."""
    if not discovery_results:
        return "No discovery context available."

    lines = []

    # ActionDesignator classes (most important)
    action_designators = discovery_results.get("action_designators", [])
    if action_designators:
        names = [
            item if isinstance(item, str) else item.get("name", str(item))
            for item in action_designators[:10]
        ]
        lines.append(f"**Available ActionDesignators:** {', '.join(names)}")

    # Motion designators
    motion_designators = discovery_results.get("motion_designators", [])
    if motion_designators:
        names = [
            item if isinstance(item, str) else item.get("name", str(item))
            for item in motion_designators[:8]
        ]
        lines.append(f"**Motion Designators:** {', '.join(names)}")

    # Key methods
    key_methods = discovery_results.get("key_methods", [])
    if key_methods:
        names = [
            item if isinstance(item, str) else item.get("name", str(item))
            for item in key_methods[:15]
        ]
        lines.append(f"**Key Methods:** {', '.join(names)}")

    # ORM classes (to avoid)
    orm_classes = discovery_results.get("orm_classes", [])
    if orm_classes:
        names = [
            item if isinstance(item, str) else item.get("name", str(item))
            for item in orm_classes[:8]
        ]
        lines.append(
            f"**ORM Classes (avoid in ActionDesignator logic):** {', '.join(names)}"
        )

    return "\n".join(lines) if lines else "No discovery context available."


def format_dynamic_discovery(dynamic_discovery) -> str:
    """
    Format dynamic discovery results for prompt inclusion.

    This provides the LLM with target-specific context discovered from the graph,
    including related Motion classes, ORM classes, and framework attributes.

    Args:
        dynamic_discovery: DynamicDiscoveryResult object or dict
    """
    if not dynamic_discovery:
        return ""

    # Handle both dict and object
    if hasattr(dynamic_discovery, "format_for_prompt"):
        return (
            f"\n### Target-Specific Discovery\n{dynamic_discovery.format_for_prompt()}"
        )

    # Handle dict format (from to_dict())
    if isinstance(dynamic_discovery, dict):
        lines = []

        # Keywords used
        keywords = dynamic_discovery.get("search_keywords", [])
        if keywords:
            lines.append(f"**Search Keywords:** {', '.join(keywords)}")

        # API discovery
        api = dynamic_discovery.get("api_discovery", {})

        motion_classes = api.get("motion_classes", {})
        if motion_classes:
            motion_lines = []
            for name, sig in motion_classes.items():
                params = sig.get("init_params", [])
                if params:
                    motion_lines.append(f"  - {name}({', '.join(params)})")
                else:
                    motion_lines.append(f"  - {name}")
            lines.append(f"**Discovered Motion Classes:**\n" + "\n".join(motion_lines))

        orm_classes = api.get("orm_classes", {})
        if orm_classes:
            orm_lines = []
            for name, sig in orm_classes.items():
                params = sig.get("init_params", [])
                if params:
                    orm_lines.append(f"  - {name}({', '.join(params)})")
                else:
                    orm_lines.append(f"  - {name}")
            lines.append(f"**Discovered ORM Classes:**\n" + "\n".join(orm_lines))

        framework_attrs = api.get("framework_attributes", [])
        if framework_attrs:
            lines.append(f"**Framework Attributes:** {', '.join(framework_attrs)}")

        related_actions = api.get("related_actions", [])
        if related_actions:
            lines.append(
                f"**Actions using similar APIs:** {', '.join(related_actions)}"
            )

        if lines:
            return "\n### Target-Specific Discovery\n" + "\n".join(lines)

    return ""


def get_graph_knowledge() -> str:
    """Return the graph system knowledge for prompt injection."""
    return GRAPH_SYSTEM_KNOWLEDGE
