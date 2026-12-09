"""
Master visualization script for Baseline Pipelines.

Generates LaTeX-ready artifacts for presentation:
- Flow diagrams (TikZ source .tex files - no compilation)
- Metric plots (PNG/PDF via matplotlib)
- Summary tables

Supports:
- Baseline 1: OneShot One-Shot
- Baseline 2: Sibling Few-Shot
- Baseline 3: Naive RAG
"""

import sys
import subprocess
import shutil
from pathlib import Path
from visualization_utils import resolve_run_folder


def detect_pipeline_type(run_folder: Path) -> str:
    """Detect baseline pipeline type."""
    folder_name = run_folder.name.lower()
    folder_path = str(run_folder).lower()

    if "pairwise" in folder_name or "pairwise" in folder_path:
        return "pairwise"
    elif (
        "sibling" in folder_name or "fewshot" in folder_name or "sibling" in folder_path
    ):
        return "n_shot"
    elif "naive" in folder_name or "rag" in folder_name or "naive" in folder_path:
        return "naive_rag"

    # Try reading config
    config_path = run_folder / "metadata" / "pipeline_config.json"
    if config_path.exists():
        import json

        with open(config_path, "r") as f:
            config = json.load(f)
            pipeline = config.get("pipeline", "").lower()

            if "pairwise" in pipeline:
                return "pairwise"
            elif "sibling" in pipeline or "fewshot" in pipeline:
                return "n_shot"
            elif "naive" in pipeline or "rag" in pipeline:
                return "naive_rag"

    raise ValueError(f"Could not detect pipeline type from: {run_folder}")


def main(run_folder_path: str):
    """Run complete baseline visualization pipeline."""
    # Resolve run folder - try each baseline pipeline type
    run_folder = None
    for pipeline in ["oneshot", "n_shot", "naive_rag"]:
        try:
            run_folder = resolve_run_folder(run_folder_path, pipeline=pipeline)
            break
        except FileNotFoundError:
            continue

    if run_folder is None:
        # Try as direct path
        run_folder = Path(run_folder_path)
        if not run_folder.exists():
            print(f"Error: Run folder not found: {run_folder_path}")
            sys.exit(1)

    print("\n" + "=" * 70)
    print("BASELINE PIPELINE: COMPREHENSIVE LaTeX VISUALIZATION")
    print("=" * 70)
    print(f"\nRun folder: {run_folder}")

    # Detect pipeline type
    try:
        pipeline_type = detect_pipeline_type(run_folder)
    except ValueError as e:
        print(f"Error: {e}")
        sys.exit(1)

    pipeline_names = {
        "pairwise": "OneShot One-Shot",
        "n_shot": "Sibling Few-Shot",
        "naive_rag": "Naive RAG",
    }
    pipeline_name = pipeline_names[pipeline_type]

    print(f"Pipeline: {pipeline_name}")

    # Create artifacts directory
    artifacts_dir = run_folder / "artifacts"
    latex_dir = artifacts_dir / "latex_plots"
    diagrams_dir = artifacts_dir / "flow_diagrams"

    latex_dir.mkdir(parents=True, exist_ok=True)
    diagrams_dir.mkdir(parents=True, exist_ok=True)

    print(f"Artifacts directory: {artifacts_dir}")

    # Step 1: Copy flow diagram LaTeX source
    print("\n" + "=" * 70)
    print("Step 1: Copying Flow Diagram LaTeX Source")
    print("=" * 70)

    runner_tools_dir = Path(__file__).parent
    diagram_files = {
        "pairwise": "pairwise_flow.tex",
        "n_shot": "n_shot_flow.tex",
        "naive_rag": "naive_rag_flow.tex",
    }

    diagram_file = diagram_files[pipeline_type]
    diagram_path = runner_tools_dir / "latex_diagrams" / diagram_file

    if diagram_path.exists():
        dest_path = diagrams_dir / diagram_file
        shutil.copy2(diagram_path, dest_path)
        print(f"  ✓ Copied: {diagram_file} → {dest_path.relative_to(run_folder)}")
    else:
        print(f"  ⚠ Diagram not found: {diagram_path}")

    # Step 2: Generate metric plots (matplotlib/pandas)
    print("\n" + "=" * 70)
    print("Step 2: Generating Metric Plots (PNG/PDF)")
    print("=" * 70)

    metrics_script = runner_tools_dir / "visualize_baseline_metrics.py"

    if metrics_script.exists():
        try:
            result = subprocess.run(
                [sys.executable, str(metrics_script), str(run_folder)],
                check=True,
                capture_output=False,
            )
        except subprocess.CalledProcessError as e:
            print(
                f"\n⚠ Warning: Metrics visualization failed with error code {e.returncode}"
            )
            print("  Continuing...")
    else:
        print(f"  ⚠ Metrics script not found: {metrics_script}")

    # Summary
    print("\n" + "=" * 70)
    print("✓ VISUALIZATION COMPLETE")
    print("=" * 70)
    print(f"\nAll artifacts saved to: {artifacts_dir}")
    print("\nGenerated structure:")

    if artifacts_dir.exists():
        for subdir in sorted(artifacts_dir.iterdir()):
            if subdir.is_dir():
                print(f"\n  {subdir.name}/")
                for f in sorted(subdir.iterdir()):
                    if f.is_file():
                        print(f"    • {f.name}")

    print("\n" + "=" * 70)
    print("\nUsage in LaTeX presentation:")
    print(f"  Flow diagram source: {diagrams_dir / diagram_file}")
    print(
        f"  Use \\input{{{diagrams_dir.relative_to(run_folder)}/{diagram_file}}} or copy content"
    )
    print(f"\n  Plot images:")
    print("    \\includegraphics{<path>/code_similarity_metrics.pdf}")
    print("    \\includegraphics{<path>/per_target_heatmap.pdf}")

    if pipeline_type == "pairwise":
        print("    \\includegraphics{<path>/pairwise_matrix.pdf}")
    elif pipeline_type == "naive_rag":
        print("    \\includegraphics{<path>/retrieval_metrics.pdf}")

    print("\n" + "=" * 70)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python visualize_baseline_all.py <run_number_or_path>")
        print("\nExamples:")
        print("  python visualize_baseline_all.py 2")
        print("  python visualize_baseline_all.py _output/n_shot/run_2_20260105_025908")
        print("\nSupported pipelines:")
        print("  - OneShot One-Shot (_output/pairwise/)")
        print("  - Sibling Few-Shot (_output/n_shot/)")
        print("  - Naive RAG (_output/naive_rag/)")
        sys.exit(1)

    main(sys.argv[1])
