"""
Universal visualization script for all RAG-PyCRAM pipelines.

Automatically detects pipeline type and runs appropriate visualization.
"""

import sys
import subprocess
from pathlib import Path
from visualization_utils import resolve_run_folder


def detect_pipeline_from_path(path: Path) -> str:
    """Detect pipeline type from path."""
    path_str = str(path).lower()

    if "hybrid" in path_str or "graph_rag" in path_str:
        return "hybrid_graph_rag"
    elif "pairwise" in path_str:
        return "baseline_pairwise"
    elif "sibling" in path_str or "fewshot" in path_str:
        return "n_shot"
    elif "naive" in path_str or "rag" in path_str:
        return "naive_rag"

    return None


def main(run_folder_path: str, pipeline: str = None):
    """Run appropriate visualization based on pipeline type."""

    # Try to resolve run folder
    run_folder = None
    detected_pipeline = None

    # If pipeline specified, use it
    if pipeline:
        try:
            run_folder = resolve_run_folder(run_folder_path, pipeline=pipeline)
            detected_pipeline = pipeline
        except FileNotFoundError:
            pass

    # Try as direct path
    if run_folder is None:
        test_path = Path(run_folder_path)
        if test_path.exists() and test_path.is_dir():
            run_folder = test_path
            detected_pipeline = detect_pipeline_from_path(test_path)

    # Try all pipeline types
    if run_folder is None:
        for pl in [
            "hybrid_graph_rag",
            "baseline_pairwise",
            "n_shot",
            "naive_rag",
        ]:
            try:
                run_folder = resolve_run_folder(run_folder_path, pipeline=pl)
                detected_pipeline = pl
                break
            except FileNotFoundError:
                continue

    if run_folder is None or not run_folder.exists():
        print(f"Error: Could not resolve run folder: {run_folder_path}")
        print("\nTried:")
        print("  - Direct path")
        print("  - All known pipeline types")
        sys.exit(1)

    if detected_pipeline is None:
        print(f"Error: Could not detect pipeline type for: {run_folder}")
        print("Please specify with --pipeline flag")
        sys.exit(1)

    print("\n" + "=" * 70)
    print("UNIVERSAL RAG-PYCRAM VISUALIZATION")
    print("=" * 70)
    print(f"\nRun folder: {run_folder}")
    print(f"Pipeline: {detected_pipeline}")

    # Determine which visualization script to use
    runner_tools_dir = Path(__file__).parent

    if detected_pipeline == "hybrid_graph_rag":
        script = runner_tools_dir / "visualize_all.py"
    else:
        script = runner_tools_dir / "visualize_baseline_all.py"

    if not script.exists():
        print(f"\nError: Visualization script not found: {script}")
        sys.exit(1)

    print(f"Using: {script.name}")
    print("=" * 70)

    # Run the appropriate visualization script
    try:
        result = subprocess.run(
            [sys.executable, str(script), str(run_folder), "-p", detected_pipeline],
            check=True,
        )
        sys.exit(result.returncode)
    except subprocess.CalledProcessError as e:
        print(f"\n✗ Visualization failed with error code {e.returncode}")
        sys.exit(e.returncode)
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
        sys.exit(130)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python visualize_run.py <run_number_or_path> [-p PIPELINE]")
        print("\nArguments:")
        print("  run_number_or_path         Run number or full path to run folder")
        print(
            "  -p, --pipeline PIPELINE    Pipeline type (auto-detect if not specified)"
        )
        print("\nSupported pipelines:")
        print("  - hybrid_graph_rag")
        print("  - baseline_pairwise")
        print("  - n_shot")
        print("  - naive_rag")
        print("\nExamples:")
        print("  # Auto-detect pipeline from run number")
        print("  python visualize_run.py 48")
        print("  ")
        print("  # Specify pipeline explicitly")
        print("  python visualize_run.py 2 -p n_shot")
        print("  ")
        print("  # Use full path (auto-detects pipeline)")
        print("  python visualize_run.py _output/n_shot/run_2_20260105_025908")
        print("\nNote: Run numbers are not unique across pipelines.")
        print("      Use -p flag or full path for disambiguation.")
        sys.exit(1)

    # Parse arguments
    run_folder_path = sys.argv[1]
    pipeline = None

    # Check for -p/--pipeline flag
    if len(sys.argv) >= 4 and sys.argv[2] in ["-p", "--pipeline"]:
        pipeline = sys.argv[3]
    elif len(sys.argv) == 3:
        # Support pipeline name as second argument
        if sys.argv[2] in [
            "hybrid_graph_rag",
            "baseline_pairwise",
            "n_shot",
            "naive_rag",
        ]:
            pipeline = sys.argv[2]

    main(run_folder_path, pipeline)
