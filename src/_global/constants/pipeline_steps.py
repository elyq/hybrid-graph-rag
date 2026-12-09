"""Manage the execution of the main experiment through various flags and progress stages."""

from enum import Enum
from typing import List, Optional


# Ordered pipeline steps for the hybrid graph RAG pipeline (excludes DRY).
_HYBRID_STEP_ORDER: List[str] = [
    "pp",
    "emb",
    "ing",
    "recon",
    "ret",
    "bp",
    "gen",
    "eval",
]


class Progress(Enum):
    """
    Enum for different progress stages in the experiment pipeline.
    These stages can be used to track and report the progress of the experiment.

    - Values are abbreviated for easier command-line usage.

    > **Not all stages exists in all pipelines, but at least `[ "pp", "emb", "gen", "eval" ]`.**

    Usage:
    ```
        # with main (-s: skip, -p: progress, -o: only):
        >>> main -s pp # 'skip' for preprocessing stage, run to end
        #
        >>> main -p recon # 'progress' _up to_ including reconstruction stage
        #
        >>> main -s pp -p eval # don't run preprocessing and don't run evaluation but _everything in between_
        #
        >>> main -o emb # 'only' run embedding stage
        #
        >>> main -s pp -p emb -o emb # *don't do this*, however 'only' overrides both 'skip' and 'progress'
    ```
    """

    DRY = "dry"  # see if things compile
    PREPROCESSING = "pp"  # Step a_: Parse source code
    EMBEDDING = "emb"  # Step b_: Generate embeddings
    NEO4J_INGEST = "ing"  # |- Inbetween-step after embedding and before experiments: ingest into Neo4j
    RECONSTRUCTION = (
        "recon"  # Step c_: Deterministic reconstruction (ground truth, correctness)
    )
    RETRIEVAL_EXPERIMENTS = (
        "ret"  # Step d_: Retrieval strategy experiments (recall, graph utilization)
    )
    BLUEPRINT_RETRIEVAL = "bp"  # Step e_: ActionDesignator retrieval and reconstruction (extract blueprint to be used as skeleton)
    GENERATION_EXPERIMENTS = (
        "gen"  # Step f_: Full code generation experiments (accuracy+recall+correctness)
    )
    EVALUATION = "eval"  # Step g_: Evaluation and analysis (additional analysis, visualizations, discussions data)

    @classmethod
    def from_str(cls, stage_str: str) -> Optional["Progress"]:
        """Get Progress enum member from string or None if not found."""

        for member in cls:
            if member.value.lower() == stage_str.lower():
                return member
        return None

    @classmethod
    def get_flags(cls) -> list[str]:
        """Get all valid flags for Progress enum members."""
        return [member.value for member in cls]

    @classmethod
    def ordered_steps(cls) -> List["Progress"]:
        """Hybrid pipeline steps in execution order (excludes DRY)."""
        return [cls(v) for v in _HYBRID_STEP_ORDER]

    @classmethod
    def should_run(
        cls,
        step: "Progress",
        *,
        skip: Optional["Progress"] = None,
        only: Optional["Progress"] = None,
        progress: Optional["Progress"] = None,
    ) -> bool:
        """Determine whether a pipeline step should execute.

        Logic:
        - `only` overrides everything: only that step runs.
        - `skip`: skip all steps up to and including this one.
        - `progress`: run up to and including this step, then stop.
        """
        ordered = cls.ordered_steps()
        if step not in ordered:
            return False

        step_idx = ordered.index(step)

        # `only` overrides: run this step and nothing else
        if only is not None:
            return step == only

        # `skip`: skip all steps up to and including the skip target
        if skip is not None and skip in ordered:
            skip_idx = ordered.index(skip)
            if step_idx <= skip_idx:
                return False

        # `progress`: run up to and including the progress target
        if progress is not None and progress in ordered:
            progress_idx = ordered.index(progress)
            if step_idx > progress_idx:
                return False

        return True

    @classmethod
    def should_exit_after(
        cls,
        step: "Progress",
        *,
        only: Optional["Progress"] = None,
        progress: Optional["Progress"] = None,
    ) -> bool:
        """Check whether the pipeline should stop after this step."""
        if only is not None:
            return step == only
        if progress is not None:
            return step == progress
        return False
