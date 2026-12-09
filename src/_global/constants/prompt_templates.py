"""
Prompt Templates

- Templatees for various stages of code generation for PyCRAM robotics framework.
- '{...}' placeholders to be filled in at runtime.
"""

# ======================================================================================================================

FRAMEWORK_NOTES = """You are generating code for the PyCRAM robotics framework.
Follow the structural patterns shown in the retrieved blueprints **exactly**.
Output ONLY the requested code - no imports, no helper classes, no explanations."""

# -----------------------------------------------------------------------------------------------------------------------

SKELETON_PROMPT = """Create a skeleton for `{ACTION}Action` following this blueprint exactly:

```python
{EXEMPLAR_CODE}
```

1. Adapt class/method names for `{ACTION}`.
2. Use `pass` for method bodies.
3. Output ONLY the class definition (no imports, no helper classes).
"""
# -----------------------------------------------------------------------------------------------------------------------

SKELETON_MULTI_PROMPT = """Create a skeleton for `{ACTION}Action` by studying these blueprints:
---

{ALL_EXEMPLARS}

---
Identify the common structural pattern. Adapt for `{ACTION}`. Use `pass` for method bodies.
Output ONLY the class definition (no imports, no helper classes).
"""
# -----------------------------------------------------------------------------------------------------------------------

METHOD_PROMPT = """Implement `{METHOD}` for `{ACTION}Action` following this pattern:

```python
{EXEMPLAR_METHOD}
```

1. Identify the common pattern.
2. Adapt for `{ACTION}` semantics.
3. Output ONLY the method definition.
"""
# -----------------------------------------------------------------------------------------------------------------------

METHOD_MULTI_PROMPT = """Implement `{METHOD}` for `{ACTION}Action` by studying these patterns:

{ALL_METHODS}

1. Identify the common pattern.
2. Adapt for `{ACTION}` semantics.
3. Output ONLY the method definition.
"""
# -----------------------------------------------------------------------------------------------------------------------

ACTION_ATTRIBUTES_PROMPT = """Define dataclass attributes for `{ACTION}Action.Action` following this pattern:

```python
{EXEMPLAR_ATTRIBUTES}
```

Adapt attribute names/types for `{ACTION}` semantics.
Output ONLY the attribute definitions (no class declaration, no methods).
"""

# -----------------------------------------------------------------------------------------------------------------------

ACTION_ATTRIBUTES_MULTI_PROMPT = """Define dataclass attributes for `{ACTION}Action.Action` by studying these patterns:

{ALL_ATTRIBUTES}

Identify the common attribute patterns. Adapt for `{ACTION}` semantics.
Output ONLY the attribute definitions (no class declaration, no methods).
"""

# -----------------------------------------------------------------------------------------------------------------------
MERGE_PROMPT = """Assemble `{ACTION}Action` from these components:

{COMPONENTS}

{STRUCTURAL_REFERENCE}

=== CRITICAL REQUIREMENTS ===
1. The output MUST replicate the EXACT member ordering and nesting from the pattern above — treat it as a formatting spec
2. Combine the provided components into a single syntactically correct class with proper indentation
3. VALIDATION CHECK: Review ALL methods for self.attribute references
4. MANDATORY: ANY self.attribute used in methods MUST be declared as a dataclass field
5. For inner dataclass: all self.* references must be in the field list at the top
6. REMOVE any self.method() calls that are not actual declared methods
7. Ensure all attributes have proper type annotations
8. Use framework classes/functions directly (e.g., MoveTCPMotion not self.move_tcp)

Output ONLY the class definition (no imports, no helper classes, no ORM definitions).
"""
# DOC
"""Combine generated components into a complete `{ACTION}Action` class definition.
- Combine skeleton, attributes, and methods.
- Ensure syntactic correctness and proper indentation.
- Validate that all `self.<attribute>` references in methods are declared as dataclass fields.
"""
# -----------------------------------------------------------------------------------------------------------------------


# ======================================================================================================================
# S2 Prompts: Framework-Augmented Generation

S2_METHOD_GENERATION_PROMPT = """Implement `{METHOD}` for `{ACTION}Action`.

=== TASK DESCRIPTION ===
{COMPONENT_DESCRIPTION}

{FRAMEWORK_API_CONSTRAINTS}

=== REPRESENTATIVE SIBLING IMPLEMENTATIONS ===
These examples show STRUCTURAL PATTERNS for implementing {METHOD}.
Study the control flow, error handling, and overall logic structure.

{SIBLING_METHODS}

NOTE: These are EXAMPLES of structure, not exhaustive. Adapt the pattern that fits {ACTION} best.

=== RELEVANT FRAMEWORK COMPONENTS ===
ONLY USE THESE EXISTING PyCRAM classes/methods:

{FRAMEWORK_CONTEXT}

=== GENERATION RULES ===
1. Use sibling examples for STRUCTURE (control flow, error handling, logic patterns)
2. Use framework components for API CALLS (Motion classes, utilities, ORM classes)
3. ONLY use classes/methods from "Available Framework Components" or API constraints above
4. If you reference `self.<attribute>`, ensure it's declared in the class
5. Prefer high-level framework methods when available
6. DO NOT invent classes or methods not explicitly listed

Output ONLY the `{METHOD}` method definition.
"""

# DOC

"""Define dataclass attributes for `{ACTION}Action.Action`."""

# -----------------------------------------------------------------------------------------------------------------------
# S2 Categorized Prompt: Per-Concept Framework Context

S2_CATEGORIZED_METHOD_PROMPT = """Implement `{METHOD}` for `{ACTION}Action`.

=== TASK ===
Implement the `{METHOD}` method using ONLY the exemplar patterns below for structure and the framework components listed for implementation. Study how similar actions accomplish their goals and adapt these patterns using available PyCRAM APIs.

=== EXEMPLAR IMPLEMENTATIONS ===
These show STRUCTURAL PATTERNS for implementing {METHOD}.
Study control flow, error handling, and logic structure.

{SIBLING_METHODS}

=== FRAMEWORK CONTEXT ===
ONLY USE these existing PyCRAM components grouped by concept:

{CONCEPT_SECTIONS}

=== CONSTRAINTS ===
1. Use exemplars for STRUCTURE (control flow patterns)
2. Use framework components for IMPLEMENTATION (actual API calls)
3. ONLY use classes/methods explicitly listed above
4. Prefer same-named methods from exemplars if available
5. Otherwise COMBINE lower-level framework methods
6. NEVER hallucinate methods not in the context

Output ONLY the `{METHOD}` method definition.
"""

# DOC
# ======================================================================================================================
# Baseline Pipeline Prompts
# ======================================================================================================================

# Pipeline 1: OneShot One-Shot
BASELINE_ONESHOT_PROMPT = """You are generating code for the PyCRAM robotics framework.

Your task is to generate a new ActionDesignator class based on a single example.

=== EXAMPLE ACTION DESIGNATOR ===
Here is an example of a complete {SOURCE_ACTION}Action class:

```python
{SOURCE_CODE}
```

=== YOUR TASK ===
Generate a complete {TARGET_ACTION}Action class following the same structural pattern and conventions.

Requirements:
1. Study the example's structure: class hierarchy, dataclass pattern, method signatures
2. Adapt all names, parameters, and logic to match {TARGET_ACTION} semantics
3. Maintain the same overall structure (dataclass, inner Action class, etc.)
4. Output ONLY the complete class definition
5. Do NOT include imports, helper classes, or explanations

Generate the {TARGET_ACTION}Action class:
"""

# -----------------------------------------------------------------------------------------------------------------------

# Pipeline 2: Long Context
BASELINE_LONGCONTEXT_PROMPT = """You are generating code for the PyCRAM robotics framework.

Your task is to generate a new ActionDesignator class by learning from multiple examples.

=== AVAILABLE EXAMPLES ===
Study the following ActionDesignator implementations to understand the framework patterns:

{ALL_EXAMPLES}

=== YOUR TASK ===
Generate a complete {TARGET_ACTION}Action class following the patterns observed in the examples above.

Requirements:
1. Identify common structural patterns across all examples
2. Note variations in implementation based on action semantics
3. Choose the most appropriate pattern for {TARGET_ACTION}
4. Adapt names, parameters, and logic to match {TARGET_ACTION} semantics
5. Output ONLY the complete class definition
6. Do NOT include imports, helper classes, or explanations

Consider the nature of the {TARGET_ACTION} action and select the most appropriate implementation pattern from the examples above.

Generate the {TARGET_ACTION}Action class:
"""

# -----------------------------------------------------------------------------------------------------------------------

# Pipeline 3: Naive RAG
BASELINE_NAIVE_RAG_PROMPT = """You are generating code for the PyCRAM robotics framework.

User Request: {USER_PROMPT}

Your task is to generate a new ActionDesignator class that implements the requested action.

=== RETRIEVED ACTIONDESIGNATOR EXAMPLES ===
Study these ActionDesignator implementations carefully - they show the EXACT pattern you must follow:

{RETRIEVED_EXAMPLES}

=== GENERATION GUIDELINES ===
1. Identify the common structural pattern across all retrieved examples above (class nesting, member ordering, indentation)
2. Your generated class MUST follow the same structure — replicate the exact layout as a formatting spec
3. Adapt names, parameters, and logic to match {ACTION_NAME} semantics
4. Use appropriate Motion classes for the action (as seen in the examples)
5. Output ONLY the complete class definition - no imports, no explanations

Generate the {ACTION_NAME}Action class:"""
