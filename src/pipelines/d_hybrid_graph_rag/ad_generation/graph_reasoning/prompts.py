"""
S3 Prompt Templates: graph reasoning Escalation

Prompt templates for each step of the S3 cognitive loop:
1. Pattern Analysis: Analyze reference complexity and extract patterns
2. Planning: Create generation plan with API constraints
3. Generation: Generate code following the plan
4. Reflection: Validate and decide whether to escalate
"""

__author__ = ["Janne Elias Gorsolke"]

import json
from typing import Dict, TYPE_CHECKING, List, Tuple

if TYPE_CHECKING:
    from .data_structures import VerifiedAPIs


# ==============================================================================
# System Prompts
# ==============================================================================

SYSTEM_PROMPT = """You are an expert Python developer specializing in the PyCRAM robotics framework.
You generate ActionDesignator code that follows framework conventions and patterns.

CRITICAL CONSTRAINTS:
1. **ONLY use APIs from the VERIFIED FRAMEWORK APIs list** - This is a whitelist of existing APIs
2. **ZERO TOLERANCE for hallucinations** - If you use ANY class, method, or function not in the verified list, the code will be rejected
3. **Check EVERY API before using it** - Before writing any import, class reference, or method call, verify it's in the verified APIs list
4. **Prefer simpler implementations** - If you can't implement something with verified APIs, simplify or skip that feature
5. **Follow framework patterns** - Match the style and structure of existing designators

HALLUCINATION PREVENTION:
- Standard library (str, int, list, dict, Optional, etc.) is always available
- Everything else MUST be in the VERIFIED FRAMEWORK APIs list
- When in doubt, use a simpler approach or ask for clarification

If you cannot implement something with only verified APIs, explain what's missing rather than inventing non-existent APIs.
Your code will be automatically rejected if it contains ANY APIs not in the verified list."""


# ==============================================================================
# Step 1: Pattern Analysis
# ==============================================================================

PATTERN_ANALYSIS_PROMPT = """Analyze the following ActionDesignator reference implementation and extract its complexity patterns.

TARGET ACTION: {target_action}
REFERENCE ACTION: {reference_action}
COMPLEXITY RANK: {complexity_rank} / {total_siblings}

REFERENCE CODE:
```python
{reference_code}
```

TASK: Analyze this reference and identify:

1. **Structural Complexity**:
   - Number of Action class fields
   - Method signatures and parameter complexity
   - Nesting depth of logic

2. **Framework API Usage**:
   - Which designator types are used (Motion/Object/Location)
   - Which framework utilities are imported
   - Which ORM classes/methods are referenced

3. **Control Flow Patterns**:
   - Conditional branches
   - Loops and iterations
   - Error handling patterns

4. **Key Implementation Patterns**:
   - Common idioms (e.g., BulletWorld access, robot state queries)
   - Designator resolution patterns
   - Database interaction patterns

5. **Pattern Type Classification**:
   - Identify the overall implementation pattern category

OUTPUT FORMAT (JSON):
```json
{{
  "pattern_type": "wrapper|sequence|low_level|composition|coordination",
  "complexity_level": "minimal|simple|moderate|complex",
  "structural_metrics": {{
    "num_action_fields": <int>,
    "method_complexity": {{"<method_name>": "low|medium|high"}},
    "max_nesting_depth": <int>
  }},
  "api_categories": {{
    "motion_designators": ["<MotionDesignatorType>", ...],
    "object_designators": ["<ObjectDesignatorType>", ...],
    "location_designators": ["<LocationDesignatorType>", ...],
    "framework_utils": ["<module.class>", ...],
    "orm_classes": ["<ORMClass>", ...]
  }},
  "control_patterns": ["<pattern_description>", ...],
  "implementation_patterns": ["<pattern_description>", ...]
}}
```

**Pattern Type Definitions**:
- "wrapper": Wraps a single motion or simple operation (e.g., LookAtAction, OpenAction)
- "sequence": Executes a fixed sequence of steps (e.g., PickUpAction with navigate->detect->grasp->lift)
- "low_level": Direct robot control or low-level manipulation (e.g., MoveTorsoAction, SetGripperAction)
- "composition": Combines multiple designators or complex logic (e.g., TransportAction)
- "coordination": Coordinates multiple actions or requires state management

Provide ONLY the JSON output, no additional explanation."""


# ==============================================================================
# Step 2: Planning
# ==============================================================================

PLANNING_PROMPT = """Create a generation plan for the target ActionDesignator based on the analyzed reference.

TARGET ACTION: {target_action}
TARGET DESCRIPTION: {target_description}
REFERENCE ACTION: {reference_action}

ANALYZED PATTERNS:
{pattern_analysis}

AVAILABLE APIs (verified in knowledge graph):
{available_apis}

TASK: Create a detailed generation plan for {target_action} that:

1. **Maps** reference patterns to target requirements
2. **Selects** appropriate framework APIs from the available set
3. **Defines** the structure and logic for each component
4. **Justifies** each design decision

**CRITICAL GUIDELINES:**
- The target action should have SIMILAR COMPLEXITY to the reference
- If the reference has 3 attributes, the target should likely have 2-4 attributes
- If the reference's perform() has 10+ lines of logic, yours should too
- DO NOT oversimplify - match the reference's level of detail
- Use APIs that are semantically appropriate for the TARGET action (e.g., PickUpAction needs gripper control, not just looking)

**COMPLEXITY MATCHING:**
- Reference has: {reference_action}
- Your plan for {target_action} should have:
  * Similar number of action fields (not fewer)
  * Similar complexity in perform() method (not just one line)
  * Appropriate Motion designators for the TARGET action type

ALWAYS RETURN A JSON RESPONSE IN THE THIS FORMAT:

```json
{{
  "action_fields": [
    {{"name": "<field>", "type": "<type>", "purpose": "<why needed>"}}
  ],
  "method_plans": {{
    "__init__": {{
      "parameters": ["{{"name": "<param>", "type": "<type>"}}"],
      "logic_steps": ["<step description>"],
      "apis_used": ["<api_reference>"]
    }},
    "ground": {{
      "logic_steps": ["<step description>"],
      "apis_used": ["<api_reference>"]
    }},
    "perform": {{
      "logic_steps": ["<step description>"],
      "apis_used": ["<api_reference>"]
    }},
    "to_sql": {{
      "logic_steps": ["<step description>"],
      "apis_used": ["<api_reference>"]
    }},
    "insert": {{
      "logic_steps": ["<step description>"],
      "apis_used": ["<api_reference>"]
    }}
  }},
  "design_rationale": {{
    "field_choices": "<why these fields>",
    "api_choices": "<why these APIs>",
    "complexity_match": "<how this matches target requirements>"
  }},
  "potential_issues": ["<concern>", ...]
}}
```
"""


# ==============================================================================
# Step 3: Component Generation (Skeleton)
# ==============================================================================

SKELETON_GENERATION_PROMPT = """Generate the skeleton (outer class structure) for the target ActionDesignator.

TARGET ACTION: {target_action}
TARGET DESCRIPTION: {target_description}

GENERATION PLAN:
{generation_plan}

VERIFIED FRAMEWORK APIs (ONLY use these):
{verified_apis}

REFERENCE SKELETON:
```python
{reference_skeleton}
```

TASK: Generate the outer class structure following the plan.

CRITICAL REQUIREMENTS:
- Use ONLY classes and types from the VERIFIED FRAMEWORK APIs list above
- EVERY import, base class, and type annotation MUST be in the verified list
- DO NOT import or reference any classes not in the verified APIs
- Follow PyCRAM's ActionDesignatorDescription inheritance pattern

Use method placeholders like:
```python
def method_name(self, params):
    pass  # To be implemented
```

OUTPUT FORMAT: Provide ONLY the Python code, wrapped in ```python``` code block."""


# ==============================================================================
# Step 4: Component Generation (Methods)
# ==============================================================================

METHOD_GENERATION_PROMPT = """Generate the implementation for the {method_name} method.

TARGET ACTION: {target_action}
METHOD: {method_name}

GENERATION PLAN (for this method):
{method_plan}

VERIFIED FRAMEWORK APIs (ONLY use these):
{verified_apis}

REFERENCE IMPLEMENTATION:
```python
{reference_method}
```

TASK: Implement this method following the plan.

CRITICAL REQUIREMENTS:
- Use ONLY APIs from the VERIFIED FRAMEWORK APIs list above
- EVERY class, method, and function you use MUST be in the verified list
- If an API you need is not in the verified list, use a simpler alternative or skip that feature
- Follow the logic steps from the plan exactly
- Maintain consistent style with the reference
- Include appropriate error handling
- Add docstring if needed

SANITY CHECK: Before using any API, verify it's in the VERIFIED FRAMEWORK APIs list above!

OUTPUT: Provide ONLY the method implementation (starting with `def`), wrapped in ```python``` code block.
"""


# ==============================================================================
# Step 4: Component Generation (Methods)
# ==============================================================================

# PR #1: Blueprint Integration - Structure from graph, not hardcoded
# Uses format_blueprint_structure() to generate data-driven requirements

FULL_CLASS_GENERATION_PROMPT = """Generate the COMPLETE ActionDesignator class implementation.

TARGET ACTION: {target_action}
TARGET DESCRIPTION: {target_description}

GENERATION PLAN:
{generation_plan}

VERIFIED FRAMEWORK APIs (ONLY use these):
{verified_apis}

{blueprint_structure}

{method_implementations_guidance}

REFERENCE IMPLEMENTATION (as structural guide):
```python
{reference_code}
```

TASK: Generate the ENTIRE ActionDesignator class following the blueprint structure above.

CRITICAL REQUIREMENTS:
- **CLASS ORDERING:** Inner Action class MUST be defined BEFORE __init__, ground, __iter__
- Use ONLY APIs from the VERIFIED FRAMEWORK APIs list above
- EVERY class, method, and function you use MUST be in the verified list
- Follow the BLUEPRINT STRUCTURE exactly (retrieved from knowledge graph)
- IMPLEMENT ALL methods with actual logic (NO 'pass' statements or 'raise NotImplementedError')
- Use the METHOD IMPLEMENTATION GUIDANCE examples to understand what each method should do
- Match the reference's style and conventions
- Add appropriate docstrings and type hints

**WHY CLASS ORDERING MATTERS:**
PyCRAM ActionDesignators ALWAYS define the inner Action class FIRST, then outer methods.
This is NOT optional - it's the framework's structural convention. The reference code shows this!

**WHY BLUEPRINT MATTERS:**
The blueprint structure is retrieved from the knowledge graph, ensuring consistency
with the framework's actual architecture. DO NOT deviate from it.

**WHY METHOD GUIDANCE MATTERS:**
The method implementation examples show ACTUAL working code from similar actions.
Your implementations should have similar COMPLEXITY and LOGIC, not just empty stubs.

SANITY CHECK: Verify EVERY API against the VERIFIED FRAMEWORK APIs list above!

OUTPUT: Provide ONLY the complete class implementation, wrapped in ```python``` code block."""

# ==============================================================================
# Step 4: Component Generation (Methods)
# ==============================================================================

FULL_CLASS_GENERATION_WITH_FEEDBACK_PROMPT = """Generate an IMPROVED ActionDesignator class based on feedback from previous iteration.

TARGET ACTION: {target_action}
TARGET DESCRIPTION: {target_description}

GENERATION PLAN:
{generation_plan}

VERIFIED FRAMEWORK APIs (ONLY use these):
{verified_apis}

{method_implementations_guidance}

REFERENCE IMPLEMENTATION (as structural guide):
```python
{reference_code}
```

PREVIOUS ATTEMPT:
```python
{previous_code}
```

FEEDBACK FROM PREVIOUS ITERATION:
{feedback}

REQUIRED FIXES:
{required_fixes}

TASK: Generate an IMPROVED version of the ActionDesignator class that:
1. Fixes ALL issues identified in the feedback
2. IMPLEMENTS all stub methods with actual logic (NO 'pass' or 'raise NotImplementedError')
3. Removes ALL hallucinated APIs
4. Uses ONLY verified APIs from the list above
5. Implements ALL missing methods
6. Follows the reference structure more closely
7. Uses the METHOD IMPLEMENTATION GUIDANCE to understand what each method should do

CRITICAL REQUIREMENTS:
- REPLACE hallucinated APIs with verified alternatives
- REPLACE 'pass' statements with actual implementations
- ADD missing methods identified in feedback
- Use ONLY APIs from the VERIFIED FRAMEWORK APIs list
- Follow the structural pattern from the reference implementation
- Study the method examples to understand expected complexity

**IF YOU SEE 'pass' IN THE PREVIOUS ATTEMPT:**
Look at the METHOD IMPLEMENTATION GUIDANCE examples for that method.
Your implementation should have similar logic and complexity, not just 'pass'.

Generate the COMPLETE, CORRECTED class implementation:
"""


# ==============================================================================
# Step 5: Component Generation (Action Attributes)
# ==============================================================================

ACTION_ATTRIBUTES_GENERATION_PROMPT = """Generate the Action class dataclass fields for the target ActionDesignator.

TARGET ACTION: {target_action}

GENERATION PLAN (field specifications):
{field_plan}

VERIFIED FRAMEWORK APIs (ONLY use these types):
{verified_apis}

REFERENCE ACTION FIELDS:
```python
{reference_fields}
```

TASK: Generate the dataclass field definitions following the plan.

Requirements:
- Use proper type annotations from the VERIFIED FRAMEWORK APIs list only
- Include field() with default_factory for mutable defaults
- Add field docstrings if helpful
- Follow PyCRAM naming conventions
- DO NOT use any types not in the verified APIs list

SANITY CHECK: Before using any type annotation, verify it's in the VERIFIED FRAMEWORK APIs list above!

OUTPUT: Provide ONLY the field definitions (no class declaration, no methods), wrapped in ```python``` code block.

Example format:
```python
object_designator: ObjectDesignatorDescription.Object
arm: str
grasp: str
```
"""


# ==============================================================================
# Step 6: Reflection & Decision ( Reasoning-Step )
# ==============================================================================

REFLECTION_PROMPT = """Evaluate the generated ActionDesignator code and decide whether to escalate complexity.

TARGET ACTION: {target_action}
CURRENT REFERENCE: {current_reference} (rank {current_rank}/{total_siblings})
NEXT REFERENCE: {next_reference} (rank {next_rank}/{total_siblings})

GENERATED CODE:
```python
{generated_code}
```

VALIDATION RESULTS:
- Syntax Valid: {syntax_valid}
- Syntax Errors: {syntax_errors}
- Structural Issues: {structural_issues}
- API Verification: {api_verification}

**BLUEPRINT COMPLETENESS CHECK**:

The following structure is REQUIRED by the PyCRAM framework blueprint:

{blueprint_structure}

If ANY guaranteed method is missing, decision MUST be "reject" with instructions to add the missing method.

TASK: Evaluate the generated code against PyCRAM ActionDesignator conventions and decide whether to escalate to a more complex reference.

NOTE: You do NOT have access to the ground truth implementation. Base your evaluation ONLY on:
1. PyCRAM framework conventions (ActionDesignatorDescription pattern)
2. Structural completeness (required methods from blueprint)
3. API validity (no hallucinated APIs)
4. Logical coherence of the implementation

**CRITICAL RULES (AUTO-REJECT IF VIOLATED)**:
1. **ZERO TOLERANCE FOR HALLUCINATIONS**: If ANY API is used that doesn't exist in the knowledge graph, IMMEDIATELY reject (decision: "reject")
2. **COMPLETENESS**: All guaranteed methods from blueprint must be present
3. **NO SYNTAX ERRORS**: Code must compile

Consider:

1. **Correctness**:
   - Does it compile without errors?
   - Are all required methods present?
   -  **CRITICAL:** Is the inner Action class defined BEFORE __init__, ground, __iter__?
   - Does the structure match ActionDesignator conventions?

2. **Completeness**:
   - Are all necessary fields defined?
   - Is the logic sufficient for the target action?
   - Are there missing edge cases?

3. **Complexity Match**:
   - Is the implementation too simple for the requirements?
   - Would a more complex reference provide better patterns?

4. **API Usage** (MOST IMPORTANT):
   - Are ALL used APIs valid (no hallucinations)?
   - Is the API usage appropriate?
   - Are PyCRAM patterns followed (BulletWorld, resolve(), perform())?

**DECISION CRITERIA**:
- **accept**: Code is syntactically valid, no hallucinations, reasonable structure, all guaranteed methods present, inner class correctly nested
- **escalate**: Code works but too simple, OR missing critical features that next reference would provide
- **reject**: Hallucinations detected, OR syntax errors, OR missing guaranteed methods, OR inner class not nested properly, OR fundamental structural issues

OUTPUT FORMAT (JSON):
```json
{{
  "decision": "accept|escalate|reject",
  "confidence": 0.0-1.0,
  "reasoning": {{
    "correctness_score": 0.0-1.0,
    "completeness_score": 0.0-1.0,
    "complexity_match_score": 0.0-1.0,
    "api_usage_score": 0.0-1.0
  }},
  "identified_issues": [
    {{"type": "syntax|structure|logic|api", "description": "<issue>", "severity": "critical|major|minor"}}
  ],
  "improvement_suggestions": [
    {{"aspect": "<what to improve>", "reason": "<why>", "requires_escalation": true|false}}
  ],
  "escalation_justification": "<why next reference would help, if decision=escalate>"
}}
```

Provide ONLY the JSON output, no additional explanation."""


# ==============================================================================
# Helper: API Listing Format
# ==============================================================================


def format_available_apis(verified: "VerifiedAPIs") -> str:
    """Format verified APIs for display in prompts."""

    sections = []

    verified_classes = verified.get_verified_class_names()
    if verified_classes:
        sections.append(
            "**Classes:**\n" + "\n".join(f"- {cls}" for cls in verified_classes)
        )

    verified_methods = verified.get_verified_method_specs()
    if verified_methods:
        sections.append(
            "**Methods:**\n" + "\n".join(f"- {m}" for m in verified_methods)
        )

    verified_functions = verified.get_verified_function_names()
    if verified_functions:
        sections.append(
            "**Functions:**\n" + "\n".join(f"- {func}" for func in verified_functions)
        )

    return "\n\n".join(sections) if sections else "No APIs verified yet"


# ==============================================================================
# Helper: Pattern Analysis Formatting
# ==============================================================================


def format_pattern_analysis(analysis: Dict) -> str:
    """Format pattern analysis results for display in prompts."""
    return json.dumps(analysis, indent=2)


# ==============================================================================
# Helper: Generation Plan Formatting
# ==============================================================================


def format_generation_plan(plan: Dict) -> str:
    """Format generation plan for display in prompts."""

    return json.dumps(plan, indent=2)


def format_method_plan(method_name: str, plan: Dict) -> str:
    """Extract and format a specific method's plan."""
    if "method_plans" in plan and method_name in plan["method_plans"]:
        return json.dumps(plan["method_plans"][method_name], indent=2)
    else:
        return f'{{"error": "No plan found for method {method_name}"}}'


def format_field_plan(plan: Dict) -> str:
    """Extract and format the field specifications from plan."""
    if "action_fields" in plan:
        return json.dumps(plan["action_fields"], indent=2)
    else:
        return '{{"error": "No field plan found"}}'


def format_refinement_feedback(
    metrics,
    verified_apis,
    validation_errors: List[str],
    generated_code: str = "",
    blueprint=None,
) -> Tuple[str, str]:
    """
    Format detailed feedback and required fixes for refinement iteration.

    Args:
        metrics: MetricsResult from previous iteration
        verified_apis: VerifiedAPIs object with valid API list
        validation_errors: List of syntax and structural errors
        generated_code: The generated code to check for stub methods
        blueprint: Optional ADStructuralBlueprint for structure reference

    Returns:
        (feedback_text, required_fixes_text)
    """
    import logging

    logger = logging.getLogger("s3_pipeline")
    logger.debug(
        f"[format_refinement_feedback] Received {len(validation_errors)} validation errors: {validation_errors}"
    )

    feedback_parts = []
    required_fixes = []

    # Check for stub methods (CRITICAL)
    stub_methods = []
    if generated_code:
        stub_methods = detect_stub_methods(generated_code)

    if stub_methods:
        feedback_parts.append("** STUB IMPLEMENTATIONS DETECTED:**")
        feedback_parts.append(
            "The following methods contain only 'pass' or 'raise NotImplementedError':"
        )
        for method in stub_methods:
            feedback_parts.append(f"  - {method} (MUST BE IMPLEMENTED)")

        # Add specific guidance for common guaranteed methods
        if "__init__" in stub_methods:
            feedback_parts.append(
                "\n  __init__ must initialize instance attributes (not just 'pass')"
            )
        if "ground" in stub_methods:
            feedback_parts.append(
                "\n  ground() must return a performable Action instance (not just 'pass')"
            )
        if "__iter__" in stub_methods:
            feedback_parts.append(
                "\n  __iter__() must yield Action instances with parameter combinations (not just 'pass')"
            )

        required_fixes.insert(
            0, f" CRITICAL: IMPLEMENT stub methods: {', '.join(stub_methods)}"
        )

    # Syntax issues
    if validation_errors:
        feedback_parts.append("\n**SYNTAX ERRORS:**")

        # Check for structural errors (inner class nesting)
        structural_errors = [e for e in validation_errors if "STRUCTURAL ERROR" in e]
        syntax_errors = [e for e in validation_errors if "STRUCTURAL ERROR" not in e]

        if structural_errors:
            feedback_parts.append("\n   CRITICAL STRUCTURAL ISSUES:")
            for error in structural_errors:
                feedback_parts.append(f"  {error}")

            # Add structure reference from blueprint (retrieved from knowledge graph)
            if blueprint:
                blueprint_ref = format_blueprint_structure(blueprint)
                feedback_parts.append(
                    "\n   CORRECT STRUCTURE (from blueprint, follow this exactly):"
                )
                feedback_parts.append(blueprint_ref)
            else:
                feedback_parts.append(
                    "\n   Fix the structural issues above by following the "
                    "reference implementation's class nesting and method ordering."
                )

            required_fixes.insert(
                0,
                " CRITICAL: Fix inner class nesting - follow the structural blueprint exactly",
            )

        if syntax_errors:
            for error in syntax_errors[:3]:  # Show first 3 syntax errors
                feedback_parts.append(f"  - {error}")
            required_fixes.append("Fix all syntax errors")

    # Hallucinated APIs
    if metrics.hallucinated_apis:
        feedback_parts.append(
            f"\n**HALLUCINATED APIs ({len(metrics.hallucinated_apis)}):**"
        )
        feedback_parts.append("These APIs DO NOT EXIST in the framework:")
        for api in metrics.hallucinated_apis[:5]:  # Show first 5
            feedback_parts.append(f"  - {api} ")

        required_fixes.append(
            f"REMOVE these hallucinated APIs: {', '.join(metrics.hallucinated_apis)}"
        )

        # Suggest verified alternatives
        verified_classes = verified_apis.get_verified_class_names()
        if verified_classes:
            feedback_parts.append("\n**USE THESE VERIFIED ALTERNATIVES:**")
            for cls in verified_classes[:10]:  # Show first 10
                feedback_parts.append(f"  - {cls} ")

    # Missing methods
    if metrics.missing_methods:
        feedback_parts.append(
            f"\n**MISSING METHODS ({len(metrics.missing_methods)}):**"
        )
        feedback_parts.append("Ground truth has these methods that you're missing:")

        # Identify critical guaranteed methods
        guaranteed_methods = {"__init__", "ground", "__iter__"}
        missing_guaranteed = [
            m for m in metrics.missing_methods if m in guaranteed_methods
        ]
        missing_other = [
            m for m in metrics.missing_methods if m not in guaranteed_methods
        ]

        if missing_guaranteed:
            feedback_parts.append(
                "\n   CRITICAL - These methods are REQUIRED for ActionDesignator pattern:"
            )
            for method in missing_guaranteed:
                feedback_parts.append(f"     - {method} (MANDATORY)")
                if method == "__init__":
                    feedback_parts.append(
                        "       Must explicitly define __init__ with constructor parameters"
                    )
                    feedback_parts.append(
                        "       Do NOT rely on @dataclass auto-generation for outer class"
                    )
            required_fixes.insert(
                0, f" CRITICAL: ADD REQUIRED methods: {', '.join(missing_guaranteed)}"
            )

        if missing_other:
            feedback_parts.append("\n  Additional missing methods:")
            for method in missing_other:
                feedback_parts.append(f"     - {method}")

        if not missing_guaranteed:
            required_fixes.append(
                f"ADD these missing methods: {', '.join(metrics.missing_methods)}"
            )

    # Extra methods
    if metrics.extra_methods:
        feedback_parts.append(f"\n**EXTRA METHODS ({len(metrics.extra_methods)}):**")
        feedback_parts.append("You have these methods that ground truth doesn't have:")
        for method in metrics.extra_methods:
            feedback_parts.append(f"  - {method}")

    # Similarity scores
    feedback_parts.append(f"\n**SIMILARITY SCORES:**")
    feedback_parts.append(f"  - Character Similarity: {metrics.char_similarity:.2%}")
    feedback_parts.append(f"  - AST Similarity: {metrics.ast_similarity:.2%}")
    feedback_parts.append(f"  - Framework Score: {metrics.framework_score:.2%}")

    if metrics.char_similarity < 0.5:
        required_fixes.append("Improve code structure to match reference more closely")
    if metrics.framework_score < 0.6:
        required_fixes.append("Use more framework-specific APIs and patterns")

    feedback_text = "\n".join(feedback_parts)
    fixes_text = "\n".join(f"{i+1}. {fix}" for i, fix in enumerate(required_fixes))

    return feedback_text, fixes_text


# ==============================================================================
# PR #1: Blueprint Formatting (Data-Driven Structure)
# ==============================================================================


def format_blueprint_structure(blueprint) -> str:
    """
    Format ADStructuralBlueprint into prompt-friendly description.

    Replaces hardcoded template with graph-derived structure.

    Args:
        blueprint: ADStructuralBlueprint from graph or None

    Returns:
        Formatted structural requirements string
    """
    if not blueprint:
        return """
**STRUCTURAL REQUIREMENTS (Defaults - No Blueprint Found):**

1. Outer Class Structure:
   - Inherits from ActionDesignatorDescription
   - Required methods: __init__, ground, __iter__

2. Inner Action Class:
   - Decorated with @dataclasses.dataclass
   - Inherits from ActionDesignatorDescription.Action
   - Required methods: perform (decorated with @with_tree), to_sql, insert

3. Follow PyCRAM naming conventions and patterns
"""

    # Extract structure from blueprint
    parts = ["\n**STRUCTURAL REQUIREMENTS (from Graph Blueprint):**\n"]

    # CRITICAL: Add explicit ordering requirement
    parts.append(" **CRITICAL CLASS ORDERING:**")
    parts.append(
        "   The inner Action class MUST be defined BEFORE outer class methods!"
    )
    parts.append("   Correct order:")
    parts.append(
        f"   1. class {blueprint.outer_class_name}(ActionDesignatorDescription):"
    )
    parts.append("   2.     @dataclass")
    parts.append("   3.     class Action(ActionDesignatorDescription.Action):")
    parts.append("   4.         [fields and perform/to_sql/insert methods]")
    parts.append("   5.     def __init__(self, ...):  # AFTER inner class")
    parts.append("   6.     def ground(self):  # AFTER inner class")
    parts.append("   7.     def __iter__(self):  # AFTER inner class")
    parts.append("")

    # Outer class info
    parts.append(f"1. Outer Class: `{blueprint.outer_class_name}`")
    parts.append("   - Inherits from: ActionDesignatorDescription")

    # Identify outer vs inner methods from blueprint
    outer_methods = []
    inner_methods = []

    # Check resolved content if available
    if blueprint._resolved_content:
        try:
            import ast

            tree = ast.parse(blueprint._resolved_content)

            # Find outer class
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.ClassDef)
                    and node.name == blueprint.outer_class_name
                ):
                    # Get outer methods
                    for item in node.body:
                        if isinstance(item, ast.FunctionDef):
                            outer_methods.append(item.name)
                        elif isinstance(item, ast.ClassDef) and item.name == "Action":
                            # Get inner methods
                            for inner_item in item.body:
                                if isinstance(inner_item, ast.FunctionDef):
                                    inner_methods.append(inner_item.name)
                    break
        except:
            pass

    # If no resolved content, use default structure
    if not outer_methods:
        outer_methods = ["__init__", "ground", "__iter__"]
    if not inner_methods:
        inner_methods = ["perform", "to_sql", "insert"]

    parts.append(f"   - Required methods: {', '.join(outer_methods)}")

    # Inner class info
    parts.append("\n2. Inner Action Class:")
    parts.append("   - Decorated with: @dataclasses.dataclass")
    parts.append("   - Inherits from: ActionDesignatorDescription.Action")
    parts.append(f"   - Required methods: {', '.join(inner_methods)}")

    # Add decorator requirements
    if "perform" in inner_methods:
        parts.append("   - Decorator on perform(): @with_tree")

    # Add field requirements if we can extract them
    if blueprint._inner_class_node:
        inner_content = blueprint._inner_class_node.get("content", "")
        if inner_content:
            parts.append("\n3. Inner Action Fields (from blueprint):")
            # Extract fields from content (simple heuristic: look for annotated assignments)
            field_lines = [
                line.strip()
                for line in inner_content.split("\n")
                if ":" in line and not line.strip().startswith("def")
            ]
            if field_lines:
                for field in field_lines[:5]:  # Show first 5 fields
                    parts.append(f"   - {field}")

    parts.append(
        "\n**IMPORTANT:** This structure is retrieved from the knowledge graph."
    )
    parts.append("Follow it EXACTLY to ensure consistency with the framework.")

    return "\n".join(parts)


# ==============================================================================
# PR #2: Method-Level RAG Guidance (Divide-and-Conquer for Methods)
# ==============================================================================


def format_method_implementations_guidance(
    blueprint, method_examples: Dict[str, List[Dict]]
) -> str:
    """
    Format method-specific implementation guidance from retrieved examples.

    This is the KEY to preventing stub implementations:
    - For EACH method in blueprint, show actual implementations from similar actions
    - Helps LLM understand WHAT to implement, not just method signatures

    Args:
        blueprint: ADStructuralBlueprint with required methods
        method_examples: Dict mapping method_name -> List[{action_name|class_name, code, ...}]

    Returns:
        Formatted guidance string for prompt
    """
    if not blueprint or not method_examples:
        return "**No method implementation guidance available.**"

    parts = ["\n**METHOD IMPLEMENTATION GUIDANCE (from similar actions):**\n"]

    # Get all required methods from blueprint
    required_methods = blueprint.required_methods if blueprint else []

    if not required_methods:
        parts.append("No methods found in blueprint.")
        return "\n".join(parts)

    for method_name in required_methods:
        examples = method_examples.get(method_name, [])

        if not examples:
            parts.append(f"\n{method_name}:")
            parts.append("  No examples found - implement based on patterns.")
            continue

        parts.append(f"\n{method_name}:")
        parts.append(f"  Found {len(examples)} implementation example(s):\n")

        for idx, example in enumerate(examples[:3], 1):  # Show max 3 examples
            # Support both 'action_name' and 'class_name' keys
            source_class = example.get("action_name") or example.get(
                "class_name", "Unknown"
            )
            code = example.get("code", "")
            description = example.get("description", "")
            semantic_sim = example.get("semantic_similarity", 0.0)

            parts.append(
                f"  Example {idx} (from {source_class}, similarity: {semantic_sim:.2f}):"
            )
            if description:
                parts.append(f"    Purpose: {description}")

            # Show code snippet (truncated if too long)
            if code:
                code_lines = code.split("\n")
                if len(code_lines) > 20:
                    # Show first 18 lines
                    display_code = "\n".join(
                        code_lines[:18] + ["    # ... (truncated)"]
                    )
                else:
                    display_code = code

                parts.append("    Code:")
                for line in display_code.split("\n"):
                    parts.append(f"      {line}")
            parts.append("")  # Blank line

    parts.append(
        "\n**IMPORTANT:** These examples show ACTUAL implementations, not stubs."
    )
    parts.append(
        "Your implementation should have similar COMPLEXITY and LOGIC, not just `pass` statements."
    )
    parts.append(
        "Study the examples above to understand what operations should happen in each method."
    )

    return "\n".join(parts)


# ==============================================================================
# Helper: Stub Method Detection in Refinement Feedback
# ==============================================================================


def detect_stub_methods(code: str) -> List[str]:
    """
    Detect methods that only contain 'pass' or 'raise NotImplementedError'.

    These are considered incomplete implementations that need to be fixed.

    Args:
        code: Python code to analyze

    Returns:
        List of method names that are stubs
    """
    import ast

    try:
        tree = ast.parse(code)
    except SyntaxError:
        return []

    stub_methods = []

    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            # Filter out docstrings
            body = [
                n
                for n in node.body
                if not isinstance(n, ast.Expr)
                or not isinstance(n.value, (ast.Str, ast.Constant))
            ]

            # Check if body is only 'pass' or 'raise NotImplementedError'
            if len(body) == 0:
                stub_methods.append(node.name)
            elif len(body) == 1:
                stmt = body[0]
                # Check for 'pass'
                if isinstance(stmt, ast.Pass):
                    stub_methods.append(node.name)
                # Check for 'raise NotImplementedError()'
                elif isinstance(stmt, ast.Raise) and isinstance(stmt.exc, ast.Call):
                    if isinstance(stmt.exc.func, ast.Name):
                        if stmt.exc.func.id == "NotImplementedError":
                            stub_methods.append(node.name)

    return stub_methods
