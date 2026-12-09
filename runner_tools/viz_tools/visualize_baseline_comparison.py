"""
Cross-baseline comparison visualization for LaTeX presentation.

Generates comparison plots across all three baseline pipelines:
- OneShot One-Shot
- Sibling Few-Shot
- Naive RAG

Useful for highlighting differences in approach and performance.
"""

import sys
import json
from pathlib import Path
from typing import Dict, List, Any
import matplotlib.pyplot as plt
import matplotlib as mpl
import numpy as np

# Configure matplotlib for LaTeX
mpl.use("pgf")
plt.rcParams.update(
    {
        "pgf.texsystem": "pdflatex",
        "font.family": "serif",
        "text.usetex": True,
        "pgf.rcfonts": False,
        "font.size": 10,
        "axes.labelsize": 10,
        "axes.titlesize": 11,
        "legend.fontsize": 9,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
    }
)


def load_pipeline_metrics(run_folder: Path) -> Dict[str, float]:
    """Load key metrics from a baseline run."""
    summary_path = run_folder / "results" / "evaluation_summary.json"

    if not summary_path.exists():
        raise FileNotFoundError(f"Evaluation summary not found: {summary_path}")

    with open(summary_path, "r") as f:
        summary = json.load(f)

    # Extract metrics (handling different structures)
    if "aggregate_metrics" in summary:
        metrics = summary["aggregate_metrics"]
        return {
            "ast_similarity": metrics.get("avg_ast_similarity", 0),
            "char_similarity": metrics.get("avg_char_similarity", 0),
            "line_match": metrics.get("avg_line_match_ratio", 0),
            "correctness": metrics.get(
                "syntactically_correct_rate",
                metrics.get("syntactic_correctness_rate", 0),
            ),
        }
    elif "code_similarity" in summary:  # Naive RAG
        code_sim = summary["code_similarity"]
        return {
            "ast_similarity": code_sim.get("ast_similarity", 0),
            "char_similarity": code_sim.get("char_similarity", 0),
            "line_match": code_sim.get("line_match_ratio", 0),
            "correctness": code_sim.get("syntactic_correctness_rate", 0),
        }
    else:
        raise ValueError("Unknown metrics structure")


def plot_cross_baseline_comparison(
    pipeline_metrics: Dict[str, Dict[str, float]], output_path: Path
):
    """
    Create grouped bar chart comparing all baselines.

    Args:
        pipeline_metrics: Dict mapping pipeline name to metrics dict
        output_path: Directory to save plots
    """
    fig, ax = plt.subplots(figsize=(7, 4))

    # Prepare data
    pipeline_names = list(pipeline_metrics.keys())
    metric_names = ["AST\nSimilarity", "Char\nSimilarity", "Line\nMatch", "Correctness"]
    metric_keys = ["ast_similarity", "char_similarity", "line_match", "correctness"]

    x = np.arange(len(metric_names))
    width = 0.25

    # Colors for each pipeline
    colors = {
        "OneShot": "#FF6B6B",
        "Sibling Few-Shot": "#4A90E2",
        "Naive RAG": "#50C878",
    }

    # Plot bars for each pipeline
    for i, pipeline_name in enumerate(pipeline_names):
        metrics = pipeline_metrics[pipeline_name]
        values = [metrics[key] for key in metric_keys]

        offset = width * (i - 1)
        bars = ax.bar(
            x + offset,
            values,
            width,
            label=pipeline_name,
            color=colors.get(pipeline_name, f"C{i}"),
            alpha=0.8,
            edgecolor="black",
            linewidth=0.8,
        )

        # Add value labels
        for bar in bars:
            height = bar.get_height()
            ax.text(
                bar.get_x() + bar.get_width() / 2.0,
                height + 0.01,
                f"{height:.2f}",
                ha="center",
                va="bottom",
                fontsize=7,
            )

    ax.set_ylabel("Score")
    ax.set_title("Baseline Pipeline Comparison")
    ax.set_xticks(x)
    ax.set_xticklabels(metric_names)
    ax.set_ylim(0, 1.1)
    ax.legend()
    ax.grid(axis="y", alpha=0.3, linestyle="--")

    plt.tight_layout()
    plt.savefig(output_path / "baseline_comparison.pdf", bbox_inches="tight")
    plt.savefig(output_path / "baseline_comparison.pgf", bbox_inches="tight")
    plt.close()

    print("  ✓ Saved cross-baseline comparison plot")


def plot_performance_radar(
    pipeline_metrics: Dict[str, Dict[str, float]], output_path: Path
):
    """
    Create radar chart comparing baseline performance across metrics.
    """
    from math import pi

    fig, ax = plt.subplots(figsize=(6, 6), subplot_kw=dict(projection="polar"))

    # Metrics for radar
    categories = ["AST\nSimilarity", "Char\nSimilarity", "Line\nMatch", "Correctness"]
    metric_keys = ["ast_similarity", "char_similarity", "line_match", "correctness"]
    N = len(categories)

    # Compute angle for each axis
    angles = [n / float(N) * 2 * pi for n in range(N)]
    angles += angles[:1]  # Complete the circle

    # Colors
    colors = {
        "OneShot": "#FF6B6B",
        "Sibling Few-Shot": "#4A90E2",
        "Naive RAG": "#50C878",
    }

    # Plot for each pipeline
    for pipeline_name, metrics in pipeline_metrics.items():
        values = [metrics[key] for key in metric_keys]
        values += values[:1]  # Complete the circle

        ax.plot(
            angles,
            values,
            "o-",
            linewidth=2,
            label=pipeline_name,
            color=colors.get(pipeline_name, "black"),
        )
        ax.fill(angles, values, alpha=0.15, color=colors.get(pipeline_name, "gray"))

    # Fix axis
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(categories, size=9)
    ax.set_ylim(0, 1)
    ax.set_yticks([0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_yticklabels(["0.2", "0.4", "0.6", "0.8", "1.0"], size=8)
    ax.grid(True, linestyle="--", alpha=0.5)

    ax.set_title("Baseline Performance Comparison (Radar)", y=1.08, fontsize=11)
    ax.legend(loc="upper right", bbox_to_anchor=(1.3, 1.1))

    plt.tight_layout()
    plt.savefig(output_path / "baseline_radar.pdf", bbox_inches="tight")
    plt.savefig(output_path / "baseline_radar.pgf", bbox_inches="tight")
    plt.close()

    print("  ✓ Saved radar comparison plot")


def plot_metric_summary_table(
    pipeline_metrics: Dict[str, Dict[str, float]], output_path: Path
):
    """
    Generate LaTeX table with all metrics.
    """
    latex_table = r"""\begin{table}[h]
\centering
\caption{Baseline Pipeline Metrics Comparison}
\begin{tabular}{l|cccc}
\toprule
\textbf{Pipeline} & \textbf{AST Sim.} & \textbf{Char Sim.} & \textbf{Line Match} & \textbf{Correctness} \\
\midrule
"""

    for pipeline_name, metrics in pipeline_metrics.items():
        ast = metrics["ast_similarity"]
        char = metrics["char_similarity"]
        line = metrics["line_match"]
        correct = metrics["correctness"]

        latex_table += f"{pipeline_name} & {ast:.3f} & {char:.3f} & {line:.3f} & {correct:.3f} \\\\\n"

    latex_table += r"""\bottomrule
\end{tabular}
\label{tab:baseline_comparison}
\end{table}
"""

    # Save to file
    table_path = output_path / "baseline_metrics_table.tex"
    with open(table_path, "w") as f:
        f.write(latex_table)

    print(f"  ✓ Saved LaTeX table: {table_path.name}")


def main(run_folders: List[str], output_dir: str = None):
    """
    Generate cross-baseline comparison visualizations.

    Args:
        run_folders: List of run folders (one per baseline)
        output_dir: Optional output directory (default: _output/baseline_comparison/)
    """
    print("\n" + "=" * 70)
    print("CROSS-BASELINE COMPARISON VISUALIZATION")
    print("=" * 70)

    if len(run_folders) < 2:
        print("\nError: Need at least 2 run folders for comparison")
        print("Provide run folders for different baseline pipelines")
        sys.exit(1)

    # Set output directory
    if output_dir is None:
        output_dir = Path("_output/baseline_comparison")
    else:
        output_dir = Path(output_dir)

    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"\nOutput directory: {output_dir}")
    print("\nLoading metrics from runs:")

    # Load metrics from each run
    pipeline_metrics = {}

    for run_path in run_folders:
        run_folder = Path(run_path)

        if not run_folder.exists():
            print(f"  ⚠ Skipping non-existent folder: {run_path}")
            continue

        # Detect pipeline name
        folder_name = run_folder.name.lower()
        parent_name = run_folder.parent.name.lower()

        if "pairwise" in folder_name or "pairwise" in parent_name:
            pipeline_name = "OneShot"
        elif (
            "sibling" in folder_name
            or "fewshot" in folder_name
            or "sibling" in parent_name
        ):
            pipeline_name = "Sibling Few-Shot"
        elif "naive" in folder_name or "rag" in folder_name or "rag" in parent_name:
            pipeline_name = "Naive RAG"
        else:
            pipeline_name = run_folder.name

        try:
            metrics = load_pipeline_metrics(run_folder)
            pipeline_metrics[pipeline_name] = metrics
            print(f"  ✓ Loaded: {pipeline_name} ({run_folder.name})")
        except Exception as e:
            print(f"  ✗ Failed to load {run_path}: {e}")

    if len(pipeline_metrics) < 2:
        print("\nError: Need at least 2 valid pipeline runs")
        sys.exit(1)

    print(f"\nGenerating comparison plots ({len(pipeline_metrics)} pipelines)...")

    # Generate visualizations
    plot_cross_baseline_comparison(pipeline_metrics, output_dir)
    plot_performance_radar(pipeline_metrics, output_dir)
    plot_metric_summary_table(pipeline_metrics, output_dir)

    print("\n" + "=" * 70)
    print("✓ COMPARISON COMPLETE")
    print("=" * 70)
    print(f"\nGenerated files in: {output_dir}")
    for f in sorted(output_dir.glob("*")):
        print(f"  • {f.name}")

    print("\n" + "=" * 70)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(
            "Usage: python visualize_baseline_comparison.py <run_folder_1> <run_folder_2> [run_folder_3] [output_dir]"
        )
        print("\nExample:")
        print("  python visualize_baseline_comparison.py \\")
        print("    _output/baseline_pairwise/run_1_20260104_220045 \\")
        print("    _output/n_shot/run_2_20260105_025908 \\")
        print("    _output/naive_rag/run_11_k12_023157")
        print("\nOr with custom output:")
        print(
            "  python visualize_baseline_comparison.py <run1> <run2> <run3> _output/my_comparison"
        )
        sys.exit(1)

    # Parse arguments
    run_folders = []
    output_dir = None

    for arg in sys.argv[1:]:
        if Path(arg).exists() and Path(arg).is_dir():
            # Check if it's an output dir or run folder
            if (Path(arg) / "results").exists():
                run_folders.append(arg)
            elif not run_folders:  # First non-run dir is output
                output_dir = arg
        elif not Path(arg).exists():
            # Assume it's output dir to be created
            output_dir = arg

    main(run_folders, output_dir)
