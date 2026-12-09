"""
Master visualization script for the Hybrid Graph-RAG Pipeline.

Runs all 4 visualization scripts in sequence for a given experiment run.
"""

import sys
import subprocess
from pathlib import Path
from src.constants.pipeline_types import PipelineType
from visualization_utils import resolve_run_folder


def main(run_folder_path: str, pipeline: str = "hybrid_graph_rag"):
    """Run all visualization scripts."""
    try:
        run_folder = resolve_run_folder(run_folder_path, pipeline=pipeline)
    except FileNotFoundError as e:
        print(f"Error: {e}")
        sys.exit(1)

    if not run_folder.exists():
        print(f"Error: Run folder not found: {run_folder}")
        sys.exit(1)

    print("\n" + "=" * 70)
    print("HYBRID GRAPH-RAG PIPELINE: COMPREHENSIVE VISUALIZATION")
    print("=" * 70)
    print(f"\nRun folder: {run_folder}")
    print(f"Artifacts will be saved to: {run_folder / 'artifacts'}")

    # for hybrid_graph_rag, run all 4 visualization scripts
    scripts = [
        ("visualize_reconstruction.py", "Deterministic Reconstruction"),
        ("visualize_retrieval_experiments.py", "Retrieval Experiments"),
        ("visualize_blueprint_retrieval.py", "Blueprint Retrieval"),
        ("visualize_generation_experiments.py", "Generation Experiments"),
    ]

    runner_tools_dir = Path(__file__).parent

    for script_name, description in scripts:
        print("\n" + "=" * 70)
        print(f"Running: {description}")
        print("=" * 70)

        script_path = runner_tools_dir / script_name

        try:
            result = subprocess.run(
                [sys.executable, str(script_path), str(run_folder)],
                check=True,
                capture_output=False,
            )
        except subprocess.CalledProcessError as e:
            print(f"\n⚠ Warning: {script_name} failed with error code {e.returncode}")
            print(f"  Continuing with remaining scripts...")
            continue
        except FileNotFoundError as e:
            print(f"\n⚠ Warning: Could not find {script_name}")
            print(f"  {e}")
            continue

    print("\n" + "=" * 70)
    print("✓ VISUALIZATION COMPLETE")
    print("=" * 70)

    artifacts_dir = run_folder / "artifacts"
    print(f"\nAll visualizations saved to: {artifacts_dir}")
    print("\nGenerated artifacts structure:")

    if artifacts_dir.exists():
        for subdir in sorted(artifacts_dir.iterdir()):
            if subdir.is_dir():
                print(f"\n  {subdir.name}/")
                for f in sorted(subdir.iterdir()):
                    print(f"    • {f.name}")

    print("\n" + "=" * 70)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        valid_pipelines = PipelineType.list()
        default_pipeline = PipelineType.HYBRID_GRAPH_RAG.value

        print("Usage: python visualize_all.py <run_number_or_path> [-p PIPELINE]")
        print("\nArguments:")
        print("  run_number_or_path         Run number or full path to run folder")
        print(
            f"  -p, --pipeline PIPELINE    Pipeline type (default: {default_pipeline})"
        )
        print("\nSupported pipelines:")
        for pipeline in valid_pipelines:
            default_marker = " (default)" if pipeline == default_pipeline else ""
            print(f"  - {pipeline}{default_marker}")
        print("\nExamples:")
        print("  python visualize_all.py 48")
        print(f"  python visualize_all.py 48 -p {default_pipeline}")
        print(f"  python visualize_all.py 2 -p {valid_pipelines[1]}")
        print(
            f"  python visualize_all.py _output/{default_pipeline}/run_48_{default_pipeline}_193103"
        )
        sys.exit(1)

    # Parse arguments
    run_folder_path = sys.argv[1]
    pipeline = PipelineType.HYBRID_GRAPH_RAG.value
    valid_pipelines = PipelineType.list()

    # Check for -p/--pipeline flag
    if len(sys.argv) >= 4 and sys.argv[2] in ["-p", "--pipeline"]:
        pipeline = sys.argv[3]
    elif len(sys.argv) == 3:
        # Support pipeline name as second argument
        if sys.argv[2] in valid_pipelines:
            pipeline = sys.argv[2]

    main(run_folder_path, pipeline)
