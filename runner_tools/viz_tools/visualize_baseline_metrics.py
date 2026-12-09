"""
Visualization script for baseline pipeline metrics.

Generates plots for presentation of baseline results (PNG/PDF).
Supports all three baseline pipelines:
- OneShot One-Shot
- Sibling Few-Shot
- Naive RAG
"""

import sys
import json
from pathlib import Path
from typing import Dict, Any, List
import matplotlib.pyplot as plt
import matplotlib as mpl
import numpy as np

from visualization_utils import resolve_run_folder


# Configure matplotlib for standard output (no LaTeX dependency)
mpl.use("Agg")  # Non-interactive backend for saving files
plt.rcParams.update(
    {
        "font.family": "sans-serif",
        "font.size": 10,
        "axes.labelsize": 10,
        "axes.titlesize": 11,
        "legend.fontsize": 9,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "figure.dpi": 300,  # High-res output
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
    }
)


def load_evaluation_results(run_folder: Path) -> Dict[str, Any]:
    """Load evaluation results from run folder."""
    summary_path = run_folder / "results" / "evaluation_summary.json"
    detailed_path = run_folder / "results" / "detailed_evaluations.json"

    if not summary_path.exists():
        raise FileNotFoundError(f"Evaluation summary not found: {summary_path}")

    with open(summary_path, "r") as f:
        summary = json.load(f)

    detailed = None
    if detailed_path.exists():
        with open(detailed_path, "r") as f:
            detailed = json.load(f)

    return {"summary": summary, "detailed": detailed}


def plot_code_similarity_metrics(
    data: Dict[str, Any], output_path: Path, pipeline_name: str
):
    """
    Plot code similarity metrics as bar chart.

    Metrics: AST similarity, char similarity, line match ratio, correctness rate.
    """
    fig, ax = plt.subplots(figsize=(5, 3))

    summary = data["summary"]

    # Extract metrics based on pipeline structure
    if "aggregate_metrics" in summary:
        metrics = summary["aggregate_metrics"]
        metric_names = [
            "AST\nSimilarity",
            "Char\nSimilarity",
            "Line\nMatch",
            "Correct\nRate",
        ]
        values = [
            metrics.get("avg_ast_similarity", 0),
            metrics.get("avg_char_similarity", 0),
            metrics.get("avg_line_match_ratio", 0),
            metrics.get(
                "syntactically_correct_rate",
                metrics.get("syntactic_correctness_rate", 0),
            ),
        ]
    elif "code_similarity" in summary:  # Naive RAG structure
        code_sim = summary["code_similarity"]
        metric_names = [
            "AST\nSimilarity",
            "Char\nSimilarity",
            "Line\nMatch",
            "Correct\nRate",
        ]
        values = [
            code_sim.get("ast_similarity", 0),
            code_sim.get("char_similarity", 0),
            code_sim.get("line_match_ratio", 0),
            code_sim.get("syntactic_correctness_rate", 0),
        ]
    else:
        raise ValueError("Unknown metrics structure")

    colors = ["#4A90E2", "#7B68EE", "#50C878", "#FF6B6B"]
    bars = ax.bar(
        metric_names, values, color=colors, alpha=0.8, edgecolor="black", linewidth=0.8
    )

    # Add value labels on bars
    for bar in bars:
        height = bar.get_height()
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            height + 0.02,
            f"{height:.3f}",
            ha="center",
            va="bottom",
            fontsize=8,
        )

    ax.set_ylabel("Score")
    ax.set_ylim(0, 1.1)
    ax.set_title(f"Code Similarity Metrics: {pipeline_name}")
    ax.grid(axis="y", alpha=0.3, linestyle="--")

    plt.tight_layout()
    plt.savefig(output_path / "code_similarity_metrics.pdf", bbox_inches="tight")
    plt.savefig(output_path / "code_similarity_metrics.png", bbox_inches="tight")
    plt.close()

    print(f"  ✓ Saved code similarity metrics plot")


def plot_per_target_heatmap(
    data: Dict[str, Any], output_path: Path, pipeline_name: str
):
    """
    Plot per-target performance heatmap.
    """
    summary = data["summary"]

    # Extract per-target metrics
    if "per_target_metrics" in summary:
        per_target = summary["per_target_metrics"]
    elif "per_target_summary" in summary:
        per_target = summary["per_target_summary"]
    else:
        print("  ⚠ No per-target metrics found, skipping heatmap")
        return

    if not per_target:
        print("  ⚠ Empty per-target metrics, skipping heatmap")
        return

    # Extract target names and metrics
    targets = sorted(per_target.keys())
    metric_keys = list(next(iter(per_target.values())).keys())

    # Create matrix
    matrix = np.array([[per_target[t].get(m, 0) for m in metric_keys] for t in targets])

    fig, ax = plt.subplots(figsize=(6, max(3, len(targets) * 0.3)))

    im = ax.imshow(matrix, cmap="RdYlGn", aspect="auto", vmin=0, vmax=1)

    # Set ticks
    ax.set_xticks(np.arange(len(metric_keys)))
    ax.set_yticks(np.arange(len(targets)))
    ax.set_xticklabels([m.replace("avg_", "").replace("_", "\n") for m in metric_keys])
    ax.set_yticklabels([t.replace("_", " ").title() for t in targets])

    # Rotate x labels
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right", rotation_mode="anchor")

    # Add colorbar
    cbar = plt.colorbar(im, ax=ax)
    cbar.set_label("Score", rotation=270, labelpad=15)

    # Add values in cells
    for i in range(len(targets)):
        for j in range(len(metric_keys)):
            text = ax.text(
                j,
                i,
                f"{matrix[i, j]:.2f}",
                ha="center",
                va="center",
                color="black",
                fontsize=7,
            )

    ax.set_title(f"Per-Target Performance: {pipeline_name}")
    plt.tight_layout()

    plt.savefig(output_path / "per_target_heatmap.pdf", bbox_inches="tight")
    plt.savefig(output_path / "per_target_heatmap.png", bbox_inches="tight")
    plt.close()

    print(f"  ✓ Saved per-target heatmap")


def plot_pairwise_matrix(data: Dict[str, Any], output_path: Path):
    """
    Plot source-target similarity matrix for pairwise pipeline.
    """
    detailed = data.get("detailed")
    if not detailed:
        print("  ⚠ No detailed data for pairwise matrix")
        return

    # Build matrix from pair evaluations
    sources = sorted(set(p["source"] for p in detailed))
    targets = sorted(set(p["target"] for p in detailed))

    # Create matrix
    matrix = np.zeros((len(sources), len(targets)))
    for pair in detailed:
        i = sources.index(pair["source"])
        j = targets.index(pair["target"])
        matrix[i, j] = pair["metrics"]["ast_similarity"]

    fig, ax = plt.subplots(figsize=(7, 6))

    im = ax.imshow(matrix, cmap="RdYlGn", aspect="auto", vmin=0, vmax=1)

    # Set ticks
    ax.set_xticks(np.arange(len(targets)))
    ax.set_yticks(np.arange(len(sources)))
    ax.set_xticklabels([t.replace("_", "\n") for t in targets], fontsize=7)
    ax.set_yticklabels([s.replace("_", "\n") for s in sources], fontsize=7)

    ax.set_xlabel("Target AD")
    ax.set_ylabel("Source AD (Example)")

    # Add colorbar
    cbar = plt.colorbar(im, ax=ax)
    cbar.set_label("AST Similarity", rotation=270, labelpad=15)

    ax.set_title("OneShot Generation: Source-Target AST Similarity")
    plt.tight_layout()

    plt.savefig(output_path / "pairwise_matrix.pdf", bbox_inches="tight")
    plt.savefig(output_path / "pairwise_matrix.png", bbox_inches="tight")
    plt.close()

    print(f"  ✓ Saved pairwise similarity matrix")


def plot_retrieval_metrics(data: Dict[str, Any], output_path: Path):
    """
    Plot retrieval metrics for naive RAG pipeline.
    """
    summary = data["summary"]

    if "retrieval" not in summary:
        print("  ⚠ No retrieval metrics found")
        return

    retrieval = summary["retrieval"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8, 3))

    # Plot 1: Retrieval quality metrics
    metric_names = [
        "Avg\nRetrieval\nTime (ms)",
        "Avg\nSimilarity\nScore",
        "Avg\nChunks\nRetrieved",
    ]
    values = [
        retrieval["avg_retrieval_time_ms"],
        retrieval["avg_similarity_score"] * 100,  # Scale to same order
        retrieval["avg_chunks_retrieved"],
    ]
    colors = ["#FF6B6B", "#4A90E2", "#50C878"]

    bars = ax1.bar(
        metric_names, values, color=colors, alpha=0.8, edgecolor="black", linewidth=0.8
    )

    for bar, val in zip(bars, values):
        ax1.text(
            bar.get_x() + bar.get_width() / 2.0,
            bar.get_height() + max(values) * 0.02,
            f"{val:.1f}",
            ha="center",
            va="bottom",
            fontsize=8,
        )

    ax1.set_ylabel("Value")
    ax1.set_title("Retrieval Quality Metrics")
    ax1.grid(axis="y", alpha=0.3, linestyle="--")

    # Plot 2: Source type distribution
    source_dist = retrieval["retrieval_by_source_type"]
    source_types = list(source_dist.keys())
    counts = list(source_dist.values())

    colors_pie = ["#4A90E2", "#7B68EE", "#50C878"]
    wedges, texts, autotexts = ax2.pie(
        counts,
        labels=source_types,
        autopct="%1.1f\\%%",
        colors=colors_pie,
        startangle=90,
    )

    for text in texts:
        text.set_fontsize(9)
    for autotext in autotexts:
        autotext.set_color("white")
        autotext.set_fontsize(8)
        autotext.set_weight("bold")

    ax2.set_title("Retrieved Chunks by Source Type")

    plt.tight_layout()
    plt.savefig(output_path / "retrieval_metrics.pdf", bbox_inches="tight")
    plt.savefig(output_path / "retrieval_metrics.png", bbox_inches="tight")
    plt.close()

    print(f"  ✓ Saved retrieval metrics plot")


def plot_generation_time_distribution(data: Dict[str, Any], output_path: Path):
    """
    Plot distribution of generation times.
    """
    detailed = data.get("detailed")
    if not detailed:
        print("  ⚠ No detailed data for generation time distribution")
        return

    times = [d["generation_time_ms"] for d in detailed if "generation_time_ms" in d]

    if not times:
        print("  ⚠ No generation times found")
        return

    fig, ax = plt.subplots(figsize=(5, 3))

    ax.hist(
        times, bins=20, color="#4A90E2", alpha=0.7, edgecolor="black", linewidth=0.8
    )

    ax.axvline(
        np.mean(times),
        color="red",
        linestyle="--",
        linewidth=2,
        label=f"Mean: {np.mean(times):.0f} ms",
    )
    ax.axvline(
        np.median(times),
        color="green",
        linestyle="--",
        linewidth=2,
        label=f"Median: {np.median(times):.0f} ms",
    )

    ax.set_xlabel("Generation Time (ms)")
    ax.set_ylabel("Frequency")
    ax.set_title("Generation Time Distribution")
    ax.legend()
    ax.grid(axis="y", alpha=0.3, linestyle="--")

    plt.tight_layout()
    plt.savefig(output_path / "generation_time_distribution.pdf", bbox_inches="tight")
    plt.savefig(output_path / "generation_time_distribution.png", bbox_inches="tight")
    plt.close()

    print(f"  ✓ Saved generation time distribution")


def detect_pipeline_type(run_folder: Path) -> str:
    """Detect pipeline type from run folder name or config."""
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

    # Try to read from config
    config_path = run_folder / "metadata" / "pipeline_config.json"
    if config_path.exists():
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


def main(run_folder_path: str, pipeline: str = None):
    """Generate all baseline visualizations."""
    # Resolve run folder
    try:
        # Try each baseline pipeline
        for pl in ["oneshot", "n_shot", "naive_rag"]:
            try:
                run_folder = resolve_run_folder(run_folder_path, pipeline=pl)
                break
            except FileNotFoundError:
                continue
        else:
            # If none worked, try without pipeline specification
            run_folder = Path(run_folder_path)
            if not run_folder.exists():
                raise FileNotFoundError(f"Run folder not found: {run_folder_path}")
    except Exception as e:
        print(f"Error resolving run folder: {e}")
        sys.exit(1)

    print("\n" + "=" * 70)
    print("BASELINE PIPELINE: LaTeX VISUALIZATION")
    print("=" * 70)
    print(f"\nRun folder: {run_folder}")

    # Detect pipeline type
    pipeline_type = detect_pipeline_type(run_folder)
    pipeline_names = {
        "pairwise": "OneShot One-Shot",
        "n_shot": "Sibling Few-Shot",
        "naive_rag": "Naive RAG",
    }
    pipeline_name = pipeline_names.get(pipeline_type, pipeline_type)

    print(f"Pipeline type: {pipeline_name}")

    # Create output directory
    output_dir = run_folder / "artifacts" / "latex_plots"
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"\nGenerating LaTeX plots in: {output_dir}")

    # Load evaluation results
    try:
        data = load_evaluation_results(run_folder)
    except FileNotFoundError as e:
        print(f"\n✗ Error: {e}")
        sys.exit(1)

    # Generate plots
    print("\nGenerating plots:")

    # Common plots for all pipelines
    plot_code_similarity_metrics(data, output_dir, pipeline_name)
    plot_per_target_heatmap(data, output_dir, pipeline_name)
    plot_generation_time_distribution(data, output_dir)

    # Pipeline-specific plots
    if pipeline_type == "pairwise":
        plot_pairwise_matrix(data, output_dir)
    elif pipeline_type == "naive_rag":
        plot_retrieval_metrics(data, output_dir)

    print("\n" + "=" * 70)
    print("✓ VISUALIZATION COMPLETE")
    print("=" * 70)
    print(f"\nLaTeX plots saved to: {output_dir}")
    print("\nGenerated files:")
    for f in sorted(output_dir.glob("*")):
        print(f"  • {f.name}")

    print("\n" + "=" * 70)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(
            "Usage: python visualize_baseline_metrics.py <run_number_or_path> [pipeline]"
        )
        print("\nExamples:")
        print("  python visualize_baseline_metrics.py 1")
        print(
            "  python visualize_baseline_metrics.py _output/n_shot/run_2_20260105_025908"
        )
        print("  python visualize_baseline_metrics.py 5 naive_rag")
        sys.exit(1)

    run_path = sys.argv[1]
    pipeline = sys.argv[2] if len(sys.argv) > 2 else None

    main(run_path, pipeline)
