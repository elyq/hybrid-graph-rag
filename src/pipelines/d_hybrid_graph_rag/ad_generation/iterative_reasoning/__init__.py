"""
S4 Iterative Reasoning Pipeline (DEPRECATED)

DEPRECATED: This module is not included in the thesis evaluation and has been
excluded from the active experiment pipeline due to high token cost.
The code is preserved for reference but is not executed in any pipeline run.

---

A sophisticated graph reasoning approach with explicit thought tracking.
Each component is developed through an iterative Question -> Plan -> Cypher -> Context loop.

Key Features:
- Explicit thought tracking per component (Impressions, Questions, Plans, Cypher, Context)
- Iterative retrieval with follow-up queries
- Component-wise generation with skeleton abstraction
- Final grounding check against sibling ActionDesignators

Pipeline Steps:
1. Retrieve reference sibling ActionDesignator
2. For each component:
   a. Collect impressions
   b. Formulate questions
   c. Create retrieval plans
   d. Generate Cypher queries
   e. Execute queries and gather context
   f. Generate component implementation
3. Merge all components
4. Perform grounding check against siblings
5. Apply corrections if needed
"""

__author__ = ["Janne Elias Gorsolke"]

from .data_structures import (
    Thought,
    ThoughtStatus,
    ComponentThoughts,
    ComponentStatus,
    SkeletonWithThoughts,
    S4Config,
    S4IterState,
    GroundingResult,
)
from .pipeline import IterativeReasoningPipeline
from .persistence import S4DataPersistence

__all__ = [
    # Data Structures
    "Thought",
    "ThoughtStatus",
    "ComponentThoughts",
    "ComponentStatus",
    "SkeletonWithThoughts",
    "S4Config",
    "S4IterState",
    "GroundingResult",
    # Pipeline
    "IterativeReasoningPipeline",
    # Persistence
    "S4DataPersistence",
]
