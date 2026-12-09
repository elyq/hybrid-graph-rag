"""
Visualization script for Step 1: Deterministic Reconstruction Results

Generates plots and LaTeX-ready tables showing how well ActionDesignators
can be reconstructed from the knowledge graph structure.
"""

import json
import sys
from pathlib import Path
from typing import Dict, List

import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
from matplotlib.patches import Rectangle

# Set style
plt.style.use("seaborn-v0_8-darkgrid")
sns.set_palette("husl")


def load_reconstruction_data(run_folder: Path) -> Dict:
    """Load reconstruction results from JSON."""
    recon_file = (
        run_folder / "deterministic_reconstruction" / "_reconstruction_results.json"
    )

    if not recon_file.exists():
        raise FileNotFoundError(f"Reconstruction results not found: {recon_file}")

    with open(recon_file, "r") as f:
        return json.load(f)


def create_similarity_comparison(data: Dict, output_dir: Path):
    """Bar chart comparing similarity metrics across ActionDesignators."""
    results = data["results"]

    ad_names = [r["name"].replace("Action", "") for r in results]
    char_sim = [r["similarity_metrics"]["char_similarity"] for r in results]
    ast_sim = [r["similarity_metrics"]["ast_similarity"] for r in results]
    line_match = [r["similarity_metrics"]["line_match_ratio"] for r in results]

    x = np.arange(len(ad_names))
    width = 0.25

    fig, ax = plt.subplots(figsize=(14, 6))

    bars1 = ax.bar(
        x - width, char_sim, width, label="Character Similarity", color="#3498db"
    )
    bars2 = ax.bar(x, ast_sim, width, label="AST Similarity", color="#2ecc71")
    bars3 = ax.bar(
        x + width, line_match, width, label="Line Match Ratio", color="#e74c3c"
    )

    ax.set_xlabel("ActionDesignator", fontsize=12, fontweight="bold")
    ax.set_ylabel("Similarity Score", fontsize=12, fontweight="bold")
    ax.set_title(
        "Reconstruction Quality: Similarity Metrics per ActionDesignator",
        fontsize=14,
        fontweight="bold",
        pad=20,
    )
    ax.set_xticks(x)
    ax.set_xticklabels(ad_names, rotation=45, ha="right")
    ax.legend(loc="lower right", fontsize=10)
    ax.set_ylim([0, 1.05])
    ax.grid(axis="y", alpha=0.3)

    # Add value labels on bars
    def autolabel(bars):
        for bar in bars:
            height = bar.get_height()
            if height > 0.95:
                ax.annotate(
                    f"{height:.2f}",
                    xy=(bar.get_x() + bar.get_width() / 2, height),
                    xytext=(0, 3),
                    textcoords="offset points",
                    ha="center",
                    va="bottom",
                    fontsize=7,
                )

    autolabel(bars1)
    autolabel(bars2)
    autolabel(bars3)

    plt.tight_layout()
    plt.savefig(output_dir / "similarity_comparison.png", dpi=300, bbox_inches="tight")
    plt.close()


def create_metrics_heatmap(data: Dict, output_dir: Path):
    """Heatmap showing all metrics for all ActionDesignators."""
    results = data["results"]

    ad_names = [r["name"].replace("Action", "") for r in results]

    metrics_matrix = []
    metric_labels = [
        "Char\nSimilarity",
        "AST\nSimilarity",
        "Line\nMatch",
        "Embedding\nSimilarity",
    ]

    for r in results:
        metrics = r["similarity_metrics"]
        row = [
            metrics["char_similarity"],
            metrics["ast_similarity"],
            metrics["line_match_ratio"],
            metrics.get("embedding_similarity", 0.0),
        ]
        metrics_matrix.append(row)

    metrics_matrix = np.array(metrics_matrix).T

    fig, ax = plt.subplots(figsize=(14, 6))

    im = ax.imshow(metrics_matrix, cmap="RdYlGn", aspect="auto", vmin=0, vmax=1)

    ax.set_xticks(np.arange(len(ad_names)))
    ax.set_yticks(np.arange(len(metric_labels)))
    ax.set_xticklabels(ad_names, rotation=45, ha="right")
    ax.set_yticklabels(metric_labels)

    # Add colorbar
    cbar = plt.colorbar(im, ax=ax)
    cbar.set_label("Similarity Score", rotation=270, labelpad=20, fontweight="bold")

    # Add text annotations
    for i in range(len(metric_labels)):
        for j in range(len(ad_names)):
            text = ax.text(
                j,
                i,
                f"{metrics_matrix[i, j]:.2f}",
                ha="center",
                va="center",
                color="black",
                fontsize=8,
                fontweight="bold" if metrics_matrix[i, j] == 1.0 else "normal",
            )

    ax.set_title(
        "Reconstruction Metrics Heatmap", fontsize=14, fontweight="bold", pad=20
    )

    plt.tight_layout()
    plt.savefig(output_dir / "metrics_heatmap.png", dpi=300, bbox_inches="tight")
    plt.close()


def create_overview_stats(data: Dict, output_dir: Path):
    """Create a visual statistics overview."""
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.axis("off")

    # Calculate statistics
    total = data["total_count"]
    successful = data["successful_count"]
    failed = data["failed_count"]
    avg_similarity = data["average_similarity"]

    perfect_reconstructions = sum(
        1 for r in data["results"] if r["similarity_metrics"]["exact_match"]
    )

    avg_char = np.mean(
        [r["similarity_metrics"]["char_similarity"] for r in data["results"]]
    )
    avg_ast = np.mean(
        [r["similarity_metrics"]["ast_similarity"] for r in data["results"]]
    )
    avg_line = np.mean(
        [r["similarity_metrics"]["line_match_ratio"] for r in data["results"]]
    )

    # Create stats boxes
    stats_text = f"""
    Deterministic Reconstruction Overview
    {'=' * 50}

    Total ActionDesignators:           {total}
    Successfully Reconstructed:        {successful} ({successful/total*100:.1f}%)
    Failed:                            {failed}

    Perfect Reconstructions:           {perfect_reconstructions} ({perfect_reconstructions/total*100:.1f}%)
    Average Overall Similarity:        {avg_similarity:.2%}

    Metric Averages:
      • Character Similarity:          {avg_char:.2%}
      • AST Similarity:                {avg_ast:.2%}
      • Line Match Ratio:              {avg_line:.2%}

    Conclusion: Graph structure preserves {avg_similarity:.1%} of
    original ActionDesignator code structure.
    """

    ax.text(
        0.1,
        0.5,
        stats_text,
        fontsize=11,
        family="monospace",
        verticalalignment="center",
        bbox=dict(boxstyle="round", facecolor="wheat", alpha=0.3),
    )

    plt.savefig(output_dir / "overview_stats.png", dpi=300, bbox_inches="tight")
    plt.close()


def generate_latex_table(data: Dict, output_dir: Path):
    """Generate LaTeX-ready table data."""
    results = data["results"]

    table_data = {
        "header": [
            "ActionDesignator",
            "Char Sim.",
            "AST Sim.",
            "Line Match",
            "Embed. Sim.",
            "Perfect",
        ],
        "rows": [],
    }

    for r in results:
        metrics = r["similarity_metrics"]
        row = {
            "name": r["name"].replace("Action", ""),
            "char_similarity": f"{metrics['char_similarity']:.2%}",
            "ast_similarity": f"{metrics['ast_similarity']:.2%}",
            "line_match_ratio": f"{metrics['line_match_ratio']:.2%}",
            "embedding_similarity": f"{metrics.get('embedding_similarity', 0):.2%}",
            "exact_match": "✓" if metrics["exact_match"] else "✗",
        }
        table_data["rows"].append(row)

    # Add summary row
    avg_char = np.mean([r["similarity_metrics"]["char_similarity"] for r in results])
    avg_ast = np.mean([r["similarity_metrics"]["ast_similarity"] for r in results])
    avg_line = np.mean([r["similarity_metrics"]["line_match_ratio"] for r in results])
    perfect = sum(1 for r in results if r["similarity_metrics"]["exact_match"])

    table_data["summary"] = {
        "total": data["total_count"],
        "successful": data["successful_count"],
        "perfect_count": perfect,
        "avg_char": f"{avg_char:.2%}",
        "avg_ast": f"{avg_ast:.2%}",
        "avg_line": f"{avg_line:.2%}",
        "overall_avg": f"{data['average_similarity']:.2%}",
    }

    with open(output_dir / "latex_table.json", "w") as f:
        json.dump(table_data, f, indent=2)

    # Also generate actual LaTeX code
    latex_code = generate_latex_code(table_data)
    with open(output_dir / "reconstruction_table.tex", "w") as f:
        f.write(latex_code)


def generate_latex_code(table_data: Dict) -> str:
    """Generate actual LaTeX table code."""
    latex = """\\begin{table}[htbp]
\\centering
\\caption{Deterministic Reconstruction Results}
\\label{tab:reconstruction}
\\begin{tabular}{lccccl}
\\toprule
\\textbf{ActionDesignator} & \\textbf{Char} & \\textbf{AST} & \\textbf{Line} & \\textbf{Embed.} & \\textbf{Perfect} \\\\
\\midrule
"""

    for row in table_data["rows"]:
        latex += (
            f"{row['name']} & {row['char_similarity']} & {row['ast_similarity']} & "
        )
        latex += f"{row['line_match_ratio']} & {row['embedding_similarity']} & {row['exact_match']} \\\\\n"

    summary = table_data["summary"]
    latex += f"""\\midrule
\\textbf{{Average}} & {summary['avg_char']} & {summary['avg_ast']} & {summary['avg_line']} & - & {summary['perfect_count']}/{summary['total']} \\\\
\\bottomrule
\\end{{tabular}}
\\end{{table}}
"""
    return latex


def main(run_folder_path: str):
    """Main execution function."""
    run_folder = Path(run_folder_path)

    if not run_folder.exists():
        print(f"Error: Run folder not found: {run_folder}")
        sys.exit(1)

    print("=" * 60)
    print("STEP 1: Deterministic Reconstruction Visualization")
    print("=" * 60)

    # Create output directory
    output_dir = run_folder / "artifacts" / "reconstruction"
    output_dir.mkdir(parents=True, exist_ok=True)

    # Load data
    print(f"\nLoading data from: {run_folder}")
    data = load_reconstruction_data(run_folder)
    print(f"✓ Loaded {data['total_count']} reconstruction results")

    # Generate visualizations
    print("\nGenerating visualizations...")

    print("  • Creating similarity comparison chart...")
    create_similarity_comparison(data, output_dir)

    print("  • Creating metrics heatmap...")
    create_metrics_heatmap(data, output_dir)

    print("  • Creating overview statistics...")
    create_overview_stats(data, output_dir)

    print("  • Generating LaTeX tables...")
    generate_latex_table(data, output_dir)

    print(f"\n✓ All visualizations saved to: {output_dir}")
    print("\nGenerated files:")
    for f in sorted(output_dir.iterdir()):
        print(f"  • {f.name}")

    print("\n" + "=" * 60)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python visualize_reconstruction.py <run_folder_path>")
        print(
            "Example: python visualize_reconstruction.py _output/hybrid_graph_rag/run_48_hybrid_graph_rag_193103"
        )
        sys.exit(1)

    main(sys.argv[1])
