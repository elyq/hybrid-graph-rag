"""
Helper utilities for visualization scripts.
"""

from pathlib import Path


def resolve_run_folder(run_identifier: str, pipeline: str = "hybrid_graph_rag") -> Path:
    """
    Resolve run folder from either full path or run number.

    Args:
        run_identifier: Either full path or run number (e.g., "48")
        pipeline: Pipeline name (default: hybrid_graph_rag)

    Returns:
        Path to run folder

    Examples:
        >>> resolve_run_folder("48")
        Path("_output/hybrid_graph_rag/run_48_hybrid_graph_rag_193103")

        >>> resolve_run_folder("_output/hybrid_graph_rag/run_48_hybrid_graph_rag_193103")
        Path("_output/hybrid_graph_rag/run_48_hybrid_graph_rag_193103")
    """
    run_path = Path(run_identifier)

    # If it's a valid path, use it directly
    if run_path.exists() and run_path.is_dir():
        return run_path

    # Try to find by run number
    base_dir = Path("_output") / pipeline

    if not base_dir.exists():
        raise FileNotFoundError(f"Pipeline output directory not found: {base_dir}")

    # Find matching run folder
    matching_runs = sorted(base_dir.glob(f"run_{run_identifier}_*"))

    if not matching_runs:
        raise FileNotFoundError(
            f"No run found matching number '{run_identifier}' in {base_dir}"
        )

    if len(matching_runs) > 1:
        print(f"\n⚠ Multiple runs found for number {run_identifier}:")
        for run in matching_runs:
            print(f"  • {run.name}")
        print(f"\nUsing most recent: {matching_runs[-1].name}\n")

    return matching_runs[-1]
