"""
Visualization script for Step 4: Generation Experiments

Analyzes full ActionDesignator code generation results across different
exemplar selection strategies (S0: random, S1: leave-one-out, S2: context-aware).
"""

import json
import sys
from pathlib import Path
from typing import Dict, List

import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns

plt.style.use("seaborn-v0_8-darkgrid")
sns.set_palette("husl")


def load_generation_data(run_folder: Path) -> Dict:
    """Load generation experiment results."""
    gen_dir = run_folder / "generation_experiments"

    if not gen_dir.exists():
        raise FileNotFoundError(f"Generation experiments folder not found: {gen_dir}")

    summary_file = gen_dir / "all_strategies_summary.json"

    with open(summary_file, "r") as f:
        data = json.load(f)

    return data


def create_strategy_comparison_table(data: Dict, output_dir: Path):
    """Multi-panel comparison of all strategies across key metrics."""
    strategies_data = data["per_strategy_results"]

    strategies = list(strategies_data.keys())

    # Extract metrics
    total_actions = [strategies_data[s]["total_actions"] for s in strategies]
    syntax_valid = [strategies_data[s]["syntax_valid_count"] for s in strategies]

    # Whole-class metrics
    char_sims = [
        strategies_data[s]["similarity_metrics"]["avg_char_similarity"]
        for s in strategies
    ]
    ast_sims = [
        strategies_data[s]["similarity_metrics"]["avg_ast_similarity"]
        for s in strategies
    ]
    line_matches = [
        strategies_data[s]["similarity_metrics"]["avg_line_match_ratio"]
        for s in strategies
    ]

    # Method-level metrics
    method_char = [
        strategies_data[s]["method_level_metrics"]["avg_char_similarity"]
        for s in strategies
    ]
    method_ast = [
        strategies_data[s]["method_level_metrics"]["avg_ast_similarity"]
        for s in strategies
    ]
    method_line = [
        strategies_data[s]["method_level_metrics"]["avg_line_match_ratio"]
        for s in strategies
    ]

    # Framework metrics
    framework_scores = [
        strategies_data[s]["framework_metrics"]["avg_framework_score"]
        for s in strategies
    ]
    structural_comp = [
        strategies_data[s]["framework_metrics"]["avg_structural_completeness"]
        for s in strategies
    ]

    # Create multi-panel figure
    fig, axes = plt.subplots(3, 2, figsize=(16, 14))
    fig.suptitle(
        "Generation Experiments: Strategy Comparison Across All Metrics",
        fontsize=16,
        fontweight="bold",
        y=0.995,
    )

    x = np.arange(len(strategies))
    width = 0.6
    colors = ["#3498db", "#e74c3c", "#2ecc71"]

    strategy_labels = [s.replace("_", "\n") for s in strategies]

    # Panel 1: Success Rates
    ax = axes[0, 0]
    syntax_rates = [sv / ta for sv, ta in zip(syntax_valid, total_actions)]
    bars = ax.bar(x, syntax_rates, width, color=colors, alpha=0.8)
    ax.set_ylabel("Success Rate", fontsize=11, fontweight="bold")
    ax.set_title("Syntax Validity Rate", fontsize=12, fontweight="bold")
    ax.set_ylim([0, 1.1])
    ax.grid(axis="y", alpha=0.3)
    ax.set_xticks(x)
    ax.set_xticklabels(strategy_labels, fontsize=9)
    for i, bar in enumerate(bars):
        height = bar.get_height()
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            height,
            f"{height:.1%}",
            ha="center",
            va="bottom",
            fontsize=9,
            fontweight="bold",
        )

    # Panel 2: Whole-Class Code Similarity
    ax = axes[0, 1]
    bar_width = 0.25
    bars1 = ax.bar(
        x - bar_width, char_sims, bar_width, label="Char", color="#3498db", alpha=0.8
    )
    bars2 = ax.bar(x, ast_sims, bar_width, label="AST", color="#2ecc71", alpha=0.8)
    bars3 = ax.bar(
        x + bar_width, line_matches, bar_width, label="Line", color="#f39c12", alpha=0.8
    )
    ax.set_ylabel("Similarity Score", fontsize=11, fontweight="bold")
    ax.set_title("Whole-Class Code Similarity", fontsize=12, fontweight="bold")
    ax.set_ylim([0, 1.0])
    ax.grid(axis="y", alpha=0.3)
    ax.set_xticks(x)
    ax.set_xticklabels(strategy_labels, fontsize=9)
    ax.legend(fontsize=9)

    # Panel 3: Method-Level Similarity
    ax = axes[1, 0]
    bars1 = ax.bar(
        x - bar_width, method_char, bar_width, label="Char", color="#3498db", alpha=0.8
    )
    bars2 = ax.bar(x, method_ast, bar_width, label="AST", color="#2ecc71", alpha=0.8)
    bars3 = ax.bar(
        x + bar_width, method_line, bar_width, label="Line", color="#f39c12", alpha=0.8
    )
    ax.set_ylabel("Similarity Score", fontsize=11, fontweight="bold")
    ax.set_title(
        "Method-Level Code Similarity (excl. stubs)", fontsize=12, fontweight="bold"
    )
    ax.set_ylim([0, 1.0])
    ax.grid(axis="y", alpha=0.3)
    ax.set_xticks(x)
    ax.set_xticklabels(strategy_labels, fontsize=9)
    ax.legend(fontsize=9)

    # Panel 4: Framework Metrics
    ax = axes[1, 1]
    bars1 = ax.bar(
        x - width / 4,
        framework_scores,
        width / 2,
        label="Framework Score",
        color="#9b59b6",
        alpha=0.8,
    )
    bars2 = ax.bar(
        x + width / 4,
        structural_comp,
        width / 2,
        label="Structural Complete.",
        color="#16a085",
        alpha=0.8,
    )
    ax.set_ylabel("Score", fontsize=11, fontweight="bold")
    ax.set_title("Framework & Structural Metrics", fontsize=12, fontweight="bold")
    ax.set_ylim([0, 1.1])
    ax.grid(axis="y", alpha=0.3)
    ax.set_xticks(x)
    ax.set_xticklabels(strategy_labels, fontsize=9)
    ax.legend(fontsize=9)

    # Panel 5: Retrieval Quality
    ax = axes[2, 0]
    nodes_retrieved = [
        strategies_data[s]["retrieval_metrics"]["avg_nodes_retrieved"]
        for s in strategies
    ]
    retrieval_scores = [
        strategies_data[s]["retrieval_metrics"]["avg_retrieval_score"]
        for s in strategies
    ]

    ax2 = ax.twinx()
    bars1 = ax.bar(
        x - width / 4,
        nodes_retrieved,
        width / 2,
        label="Avg Nodes",
        color="#e67e22",
        alpha=0.8,
    )
    bars2 = ax2.bar(
        x + width / 4,
        retrieval_scores,
        width / 2,
        label="Retrieval Score",
        color="#c0392b",
        alpha=0.8,
    )

    ax.set_ylabel("Nodes Retrieved", fontsize=11, fontweight="bold", color="#e67e22")
    ax2.set_ylabel("Retrieval Score", fontsize=11, fontweight="bold", color="#c0392b")
    ax.set_title("Retrieval Metrics", fontsize=12, fontweight="bold")
    ax.grid(axis="y", alpha=0.3)
    ax.set_xticks(x)
    ax.set_xticklabels(strategy_labels, fontsize=9)
    ax.tick_params(axis="y", labelcolor="#e67e22")
    ax2.tick_params(axis="y", labelcolor="#c0392b")

    # Panel 6: Generation Time
    ax = axes[2, 1]
    gen_times = [strategies_data[s]["avg_generation_time_ms"] for s in strategies]
    bars = ax.bar(x, gen_times, width, color=colors, alpha=0.8)
    ax.set_ylabel("Time (ms)", fontsize=11, fontweight="bold")
    ax.set_title("Average Generation Time", fontsize=12, fontweight="bold")
    ax.grid(axis="y", alpha=0.3)
    ax.set_xticks(x)
    ax.set_xticklabels(strategy_labels, fontsize=9)
    for i, bar in enumerate(bars):
        height = bar.get_height()
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            height,
            f"{height:.0f}",
            ha="center",
            va="bottom",
            fontsize=9,
        )

    plt.tight_layout()
    plt.savefig(output_dir / "strategy_comparison.png", dpi=300, bbox_inches="tight")
    plt.close()


def create_per_action_heatmap(data: Dict, output_dir: Path):
    """Heatmap showing similarity for each ActionDesignator across strategies."""
    strategies_data = data["per_strategy_results"]
    strategies = list(strategies_data.keys())

    # Collect per-action metrics
    action_names = None
    metrics_by_strategy = {}

    for strategy in strategies:
        per_action = strategies_data[strategy]["per_action_metrics"]
        if action_names is None:
            action_names = list(per_action.keys())

        ast_sims = [per_action[action]["ast_similarity"] for action in action_names]
        metrics_by_strategy[strategy] = ast_sims

    # Create matrix
    matrix = np.array([metrics_by_strategy[s] for s in strategies])

    fig, ax = plt.subplots(figsize=(14, 6))

    im = ax.imshow(matrix, cmap="RdYlGn", aspect="auto", vmin=0, vmax=1)

    ax.set_xticks(np.arange(len(action_names)))
    ax.set_yticks(np.arange(len(strategies)))
    ax.set_xticklabels(action_names, rotation=45, ha="right", fontsize=10)
    ax.set_yticklabels([s.replace("_", " ") for s in strategies], fontsize=11)

    # Add colorbar
    cbar = plt.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label(
        "AST Similarity", rotation=270, labelpad=20, fontweight="bold", fontsize=11
    )

    # Add text annotations
    for i in range(len(strategies)):
        for j in range(len(action_names)):
            text = ax.text(
                j,
                i,
                f"{matrix[i, j]:.2f}",
                ha="center",
                va="center",
                color="black" if matrix[i, j] < 0.5 else "white",
                fontsize=8,
                fontweight="bold",
            )

    ax.set_title(
        "Per-ActionDesignator AST Similarity Across Strategies",
        fontsize=14,
        fontweight="bold",
        pad=20,
    )

    plt.tight_layout()
    plt.savefig(output_dir / "per_action_heatmap.png", dpi=300, bbox_inches="tight")
    plt.close()


def create_multi_metric_heatmaps(data: Dict, output_dir: Path):
    """
    Create heatmaps for multiple metrics across all ActionDesignators and strategies.

    Metric semantics:
    - char_similarity, ast_similarity, line_match_ratio: Whole class comparison (includes all code)
    - component_ast_similarity: Method-level AST comparison (excludes stubs, focuses on method bodies)
    - framework_score: PyCRAM framework-specific correctness
    - structural_completeness: Completeness of generated structure
    """
    strategies_data = data["per_strategy_results"]
    strategies = list(strategies_data.keys())

    # Define metrics to visualize
    metrics_config = [
        {
            "key": "char_similarity",
            "title": "Character Similarity (Whole Class)",
            "filename": "heatmap_char_similarity.png",
            "cmap": "RdYlGn",
        },
        {
            "key": "ast_similarity",
            "title": "AST Similarity (Whole Class)",
            "filename": "heatmap_ast_similarity.png",
            "cmap": "RdYlGn",
        },
        {
            "key": "line_match_ratio",
            "title": "Line Match Ratio",
            "filename": "heatmap_line_match.png",
            "cmap": "RdYlGn",
        },
        {
            "key": "component_ast_similarity",
            "title": "Component AST Similarity (Methods Only)",
            "filename": "heatmap_component_ast.png",
            "cmap": "RdYlGn",
        },
        {
            "key": "framework_score",
            "title": "Framework Score",
            "filename": "heatmap_framework.png",
            "cmap": "viridis",
        },
        {
            "key": "structural_completeness",
            "title": "Structural Completeness",
            "filename": "heatmap_structural.png",
            "cmap": "plasma",
        },
    ]

    # Get action names
    action_names = None
    for strategy in strategies:
        per_action = strategies_data[strategy]["per_action_metrics"]
        if action_names is None:
            action_names = list(per_action.keys())
            break

    # Create a heatmap for each metric
    for metric_info in metrics_config:
        metric_key = metric_info["key"]

        # Collect metric values
        metrics_by_strategy = {}
        for strategy in strategies:
            per_action = strategies_data[strategy]["per_action_metrics"]
            metric_values = [
                per_action[action].get(metric_key, 0.0) for action in action_names
            ]
            metrics_by_strategy[strategy] = metric_values

        # Create matrix
        matrix = np.array([metrics_by_strategy[s] for s in strategies])

        # Create figure
        fig, ax = plt.subplots(figsize=(14, 6))

        im = ax.imshow(matrix, cmap=metric_info["cmap"], aspect="auto", vmin=0, vmax=1)

        ax.set_xticks(np.arange(len(action_names)))
        ax.set_yticks(np.arange(len(strategies)))
        ax.set_xticklabels(action_names, rotation=45, ha="right", fontsize=10)
        ax.set_yticklabels([s.replace("_", " ") for s in strategies], fontsize=11)

        # Add colorbar
        cbar = plt.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
        cbar.set_label(
            metric_info["title"],
            rotation=270,
            labelpad=20,
            fontweight="bold",
            fontsize=11,
        )

        # Add text annotations
        for i in range(len(strategies)):
            for j in range(len(action_names)):
                value = matrix[i, j]
                text = ax.text(
                    j,
                    i,
                    f"{value:.2f}",
                    ha="center",
                    va="center",
                    color="black" if value < 0.5 else "white",
                    fontsize=8,
                    fontweight="bold",
                )

        ax.set_title(
            f"Per-ActionDesignator {metric_info['title']} Across Strategies",
            fontsize=14,
            fontweight="bold",
            pad=20,
        )

        plt.tight_layout()
        plt.savefig(output_dir / metric_info["filename"], dpi=300, bbox_inches="tight")
        plt.close()


def create_framework_vs_similarity_scatter(data: Dict, output_dir: Path):
    """Scatter plot showing framework score vs code similarity."""
    strategies_data = data["per_strategy_results"]

    fig, ax = plt.subplots(figsize=(12, 8))

    colors = ["#3498db", "#e74c3c", "#2ecc71"]
    markers = ["o", "s", "^"]

    for idx, (strategy, sdata) in enumerate(strategies_data.items()):
        per_action = sdata["per_action_metrics"]

        framework_scores = [
            per_action[action]["framework_score"] for action in per_action
        ]
        ast_sims = [per_action[action]["ast_similarity"] for action in per_action]

        ax.scatter(
            framework_scores,
            ast_sims,
            s=150,
            c=colors[idx],
            marker=markers[idx],
            alpha=0.7,
            edgecolors="black",
            linewidths=1.5,
            label=strategy.replace("_", " "),
        )

    ax.set_xlabel("Framework Score", fontsize=12, fontweight="bold")
    ax.set_ylabel("AST Similarity", fontsize=12, fontweight="bold")
    ax.set_title(
        "Framework Score vs Code Similarity", fontsize=14, fontweight="bold", pad=20
    )
    ax.set_xlim([0, 1.05])
    ax.set_ylim([0, 1.05])
    ax.grid(True, alpha=0.3)
    ax.legend(loc="lower right", fontsize=11)

    # Add diagonal reference line
    ax.plot([0, 1], [0, 1], "k--", alpha=0.3, linewidth=1, label="Perfect correlation")

    plt.tight_layout()
    plt.savefig(
        output_dir / "framework_vs_similarity.png", dpi=300, bbox_inches="tight"
    )
    plt.close()


def create_similarity_distribution(data: Dict, output_dir: Path):
    """Box plots showing distribution of similarity scores."""
    strategies_data = data["per_strategy_results"]
    strategies = list(strategies_data.keys())

    # Collect distributions
    char_dists = []
    ast_dists = []
    framework_dists = []

    for strategy in strategies:
        per_action = strategies_data[strategy]["per_action_metrics"]

        char_sims = [per_action[action]["char_similarity"] for action in per_action]
        ast_sims = [per_action[action]["ast_similarity"] for action in per_action]
        framework_scores = [
            per_action[action]["framework_score"] for action in per_action
        ]

        char_dists.append(char_sims)
        ast_dists.append(ast_sims)
        framework_dists.append(framework_scores)

    fig, axes = plt.subplots(1, 3, figsize=(18, 6))

    strategy_labels = [s.replace("_", "\n") for s in strategies]
    positions = range(len(strategies))

    # Character Similarity
    bp1 = axes[0].boxplot(
        char_dists,
        positions=positions,
        patch_artist=True,
        showmeans=True,
        meanline=True,
    )
    axes[0].set_title(
        "Character Similarity Distribution", fontsize=12, fontweight="bold"
    )
    axes[0].set_ylabel("Similarity Score", fontsize=11, fontweight="bold")
    axes[0].set_xticks(positions)
    axes[0].set_xticklabels(strategy_labels, fontsize=10)
    axes[0].grid(axis="y", alpha=0.3)
    axes[0].set_ylim([0, 1.05])

    # AST Similarity
    bp2 = axes[1].boxplot(
        ast_dists, positions=positions, patch_artist=True, showmeans=True, meanline=True
    )
    axes[1].set_title("AST Similarity Distribution", fontsize=12, fontweight="bold")
    axes[1].set_ylabel("Similarity Score", fontsize=11, fontweight="bold")
    axes[1].set_xticks(positions)
    axes[1].set_xticklabels(strategy_labels, fontsize=10)
    axes[1].grid(axis="y", alpha=0.3)
    axes[1].set_ylim([0, 1.05])

    # Framework Score
    bp3 = axes[2].boxplot(
        framework_dists,
        positions=positions,
        patch_artist=True,
        showmeans=True,
        meanline=True,
    )
    axes[2].set_title("Framework Score Distribution", fontsize=12, fontweight="bold")
    axes[2].set_ylabel("Framework Score", fontsize=11, fontweight="bold")
    axes[2].set_xticks(positions)
    axes[2].set_xticklabels(strategy_labels, fontsize=10)
    axes[2].grid(axis="y", alpha=0.3)
    axes[2].set_ylim([0, 1.05])

    # Color boxes
    colors = ["#3498db", "#e74c3c", "#2ecc71"]
    for bp, color in zip([bp1, bp2, bp3], ["#3498db", "#2ecc71", "#9b59b6"]):
        for patch, c in zip(bp["boxes"], [color] * len(strategies)):
            patch.set_facecolor(c)
            patch.set_alpha(0.7)

    fig.suptitle(
        "Generation Quality: Score Distributions Across Strategies",
        fontsize=14,
        fontweight="bold",
        y=1.00,
    )

    plt.tight_layout()
    plt.savefig(
        output_dir / "similarity_distributions.png", dpi=300, bbox_inches="tight"
    )
    plt.close()


def generate_latex_table(data: Dict, output_dir: Path):
    """Generate LaTeX-ready table data."""
    strategies_data = data["per_strategy_results"]

    table_data = {
        "header": [
            "Strategy",
            "Total",
            "Valid",
            "Char Sim.",
            "AST Sim.",
            "Line Match",
            "Method AST",
            "Framework",
            "Avg Time (ms)",
        ],
        "rows": [],
    }

    for strategy, sdata in strategies_data.items():
        row = {
            "strategy": strategy,
            "total": sdata["total_actions"],
            "valid": sdata["syntax_valid_count"],
            "char_sim": f"{sdata['similarity_metrics']['avg_char_similarity']:.2%}",
            "ast_sim": f"{sdata['similarity_metrics']['avg_ast_similarity']:.2%}",
            "line_match": f"{sdata['similarity_metrics']['avg_line_match_ratio']:.2%}",
            "method_ast": f"{sdata['method_level_metrics']['avg_ast_similarity']:.2%}",
            "framework": f"{sdata['framework_metrics']['avg_framework_score']:.2%}",
            "avg_time": f"{sdata['avg_generation_time_ms']:.0f}",
        }
        table_data["rows"].append(row)

    table_data["execution_time"] = data["total_execution_time_seconds"]

    with open(output_dir / "latex_table.json", "w") as f:
        json.dump(table_data, f, indent=2)

    # Generate LaTeX code
    latex_code = generate_latex_code(table_data)
    with open(output_dir / "generation_table.tex", "w") as f:
        f.write(latex_code)


def generate_latex_code(table_data: Dict) -> str:
    """Generate actual LaTeX table code."""
    latex = """\\begin{table}[htbp]
\\centering
\\caption{Generation Experiments: Strategy Comparison}
\\label{tab:generation_strategies}
\\scriptsize
\\begin{tabular}{lcccccccc}
\\toprule
\\textbf{Strategy} & \\textbf{Total} & \\textbf{Valid} & \\textbf{Char} & \\textbf{AST} & \\textbf{Line} & \\textbf{M-AST} & \\textbf{Frmwrk} & \\textbf{Time} \\\\
\\midrule
"""

    for row in table_data["rows"]:
        strategy_name = row["strategy"].replace("_", r"\_")
        latex += f"{strategy_name} & {row['total']} & {row['valid']} & "
        latex += f"{row['char_sim']} & {row['ast_sim']} & {row['line_match']} & "
        latex += f"{row['method_ast']} & {row['framework']} & {row['avg_time']} \\\\\n"

    latex += f"""\\midrule
\\multicolumn{{9}}{{l}}{{Total execution time: {table_data['execution_time']:.1f}s}} \\\\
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
    print("STEP 4: Generation Experiments Visualization")
    print("=" * 60)

    output_dir = run_folder / "artifacts" / "generation_experiments"
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"\nLoading data from: {run_folder}")
    data = load_generation_data(run_folder)

    num_strategies = len(data["per_strategy_results"])
    print(f"✓ Loaded results for {num_strategies} generation strategies")

    print("\nGenerating visualizations...")

    print("  • Creating strategy comparison panel...")
    create_strategy_comparison_table(data, output_dir)

    print("  • Creating per-action heatmap (AST)...")
    create_per_action_heatmap(data, output_dir)

    print("  • Creating multi-metric heatmaps...")
    create_multi_metric_heatmaps(data, output_dir)

    print("  • Creating framework vs similarity scatter plot...")
    create_framework_vs_similarity_scatter(data, output_dir)

    print("  • Creating similarity distributions...")
    create_similarity_distribution(data, output_dir)

    print("  • Generating LaTeX tables...")
    generate_latex_table(data, output_dir)

    print(f"\n✓ All visualizations saved to: {output_dir}")
    print("\nGenerated files:")
    for f in sorted(output_dir.iterdir()):
        print(f"  • {f.name}")

    print("\n" + "=" * 60)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python visualize_generation_experiments.py <run_folder_path>")
        sys.exit(1)

    main(sys.argv[1])
