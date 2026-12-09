"""
Visualization script for Step 3: Blueprint Retrieval (Strategy Experiment)

Analyzes different strategies for identifying the correct ActionDesignator class
before full code generation. Tests 10 different retrieval approaches.
"""

import json
import sys
from pathlib import Path
from typing import Dict

import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
import pandas as pd
from collections import defaultdict, Counter

plt.style.use("seaborn-v0_8-darkgrid")
sns.set_palette("husl")


def load_blueprint_data(run_folder: Path) -> Dict:
    """Load blueprint retrieval strategy comparison results."""
    blueprint_file = (
        run_folder
        / "blueprint_retrieval"
        / "strategy_experiment"
        / "strategy_comparison.json"
    )

    if not blueprint_file.exists():
        raise FileNotFoundError(f"Blueprint results not found: {blueprint_file}")

    with open(blueprint_file, "r") as f:
        return json.load(f)


def create_accuracy_comparison(data: Dict, output_dir: Path):
    """Bar chart comparing accuracy across all strategies."""
    strategy_accuracy = data["strategy_accuracy"]
    strategy_recall = data["strategy_recall"]

    strategies = list(strategy_accuracy.keys())
    accuracies = [strategy_accuracy[s] for s in strategies]
    recalls = [strategy_recall[s] for s in strategies]

    # Sort by accuracy
    sorted_indices = np.argsort(accuracies)[::-1]
    strategies = [strategies[i] for i in sorted_indices]
    accuracies = [accuracies[i] for i in sorted_indices]
    recalls = [recalls[i] for i in sorted_indices]

    x = np.arange(len(strategies))
    width = 0.35

    fig, ax = plt.subplots(figsize=(14, 7))

    bars1 = ax.bar(
        x - width / 2, accuracies, width, label="Accuracy", color="#3498db", alpha=0.9
    )
    bars2 = ax.bar(
        x + width / 2, recalls, width, label="Recall", color="#2ecc71", alpha=0.9
    )

    ax.set_xlabel("Retrieval Strategy", fontsize=12, fontweight="bold")
    ax.set_ylabel("Score", fontsize=12, fontweight="bold")
    ax.set_title(
        "Blueprint Retrieval: Strategy Accuracy & Recall Comparison",
        fontsize=14,
        fontweight="bold",
        pad=20,
    )
    ax.set_xticks(x)
    ax.set_xticklabels(
        [s.replace("_", "\n") for s in strategies], rotation=45, ha="right", fontsize=9
    )
    ax.legend(loc="upper right", fontsize=11)
    ax.set_ylim([0, 1.1])
    ax.grid(axis="y", alpha=0.3)

    # Add value labels
    def autolabel(bars):
        for bar in bars:
            height = bar.get_height()
            ax.annotate(
                f"{height:.1%}",
                xy=(bar.get_x() + bar.get_width() / 2, height),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=8,
                fontweight="bold" if height >= 0.9 else "normal",
            )

    autolabel(bars1)
    autolabel(bars2)

    # Highlight perfect strategies
    ax.axhline(
        y=1.0,
        color="r",
        linestyle="--",
        linewidth=1.5,
        alpha=0.5,
        label="Perfect Score",
    )

    plt.tight_layout()
    plt.savefig(output_dir / "accuracy_comparison.png", dpi=300, bbox_inches="tight")
    plt.close()


def create_time_vs_accuracy(data: Dict, output_dir: Path):
    """Scatter plot showing time vs accuracy tradeoff."""
    strategy_accuracy = data["strategy_accuracy"]
    strategy_times = data["strategy_avg_time_ms"]

    strategies = list(strategy_accuracy.keys())
    accuracies = [strategy_accuracy[s] for s in strategies]
    times = [strategy_times[s] for s in strategies]

    fig, ax = plt.subplots(figsize=(12, 8))

    # Color by accuracy
    colors = [
        "#27ae60" if acc == 1.0 else "#3498db" if acc >= 0.7 else "#e74c3c"
        for acc in accuracies
    ]

    scatter = ax.scatter(
        times,
        accuracies,
        s=200,
        c=colors,
        alpha=0.7,
        edgecolors="black",
        linewidths=1.5,
    )

    # Add labels for each point
    for i, strategy in enumerate(strategies):
        ax.annotate(
            strategy.replace("_", "\n"),
            (times[i], accuracies[i]),
            xytext=(5, 5),
            textcoords="offset points",
            fontsize=8,
            alpha=0.8,
            bbox=dict(boxstyle="round,pad=0.3", facecolor="yellow", alpha=0.3),
        )

    ax.set_xlabel("Average Retrieval Time (ms)", fontsize=12, fontweight="bold")
    ax.set_ylabel("Accuracy", fontsize=12, fontweight="bold")
    ax.set_title(
        "Blueprint Retrieval: Accuracy vs Speed Tradeoff",
        fontsize=14,
        fontweight="bold",
        pad=20,
    )
    ax.set_ylim([0, 1.1])
    ax.grid(True, alpha=0.3)

    # Add ideal region
    ax.axhline(
        y=1.0,
        color="green",
        linestyle="--",
        linewidth=1,
        alpha=0.5,
        label="Perfect Accuracy",
    )
    median_time = np.median(times)
    ax.axvline(
        x=median_time,
        color="orange",
        linestyle="--",
        linewidth=1,
        alpha=0.5,
        label="Median Time",
    )

    ax.legend(loc="lower right", fontsize=10)

    plt.tight_layout()
    plt.savefig(output_dir / "time_vs_accuracy.png", dpi=300, bbox_inches="tight")
    plt.close()


def create_combined_metrics(data: Dict, output_dir: Path):
    """Multi-metric comparison chart."""
    strategy_accuracy = data["strategy_accuracy"]
    strategy_times = data["strategy_avg_time_ms"]
    strategy_ast = data.get("strategy_avg_ast_similarity", {})

    strategies = list(strategy_accuracy.keys())

    # Normalize metrics for comparison
    accuracies = [strategy_accuracy[s] for s in strategies]
    times = [strategy_times[s] for s in strategies]
    ast_sims = [strategy_ast.get(s, 0) for s in strategies]

    # Normalize time (invert so higher is better)
    max_time = max(times)
    norm_times = [1 - (t / max_time) for t in times]

    # Sort by accuracy
    sorted_indices = np.argsort(accuracies)[::-1]
    strategies = [strategies[i] for i in sorted_indices]
    accuracies = [accuracies[i] for i in sorted_indices]
    norm_times = [norm_times[i] for i in sorted_indices]
    ast_sims = [ast_sims[i] for i in sorted_indices]

    x = np.arange(len(strategies))
    width = 0.25

    fig, ax = plt.subplots(figsize=(16, 8))

    bars1 = ax.bar(
        x - width, accuracies, width, label="Accuracy", color="#3498db", alpha=0.8
    )
    bars2 = ax.bar(
        x, norm_times, width, label="Speed (normalized)", color="#f39c12", alpha=0.8
    )
    bars3 = ax.bar(
        x + width, ast_sims, width, label="AST Similarity", color="#2ecc71", alpha=0.8
    )

    ax.set_xlabel("Retrieval Strategy", fontsize=12, fontweight="bold")
    ax.set_ylabel("Normalized Score", fontsize=12, fontweight="bold")
    ax.set_title(
        "Blueprint Retrieval: Multi-Metric Strategy Comparison",
        fontsize=14,
        fontweight="bold",
        pad=20,
    )
    ax.set_xticks(x)
    ax.set_xticklabels(
        [s.replace("_", "\n") for s in strategies], rotation=45, ha="right", fontsize=8
    )
    ax.legend(loc="upper right", fontsize=11)
    ax.set_ylim([0, 1.1])
    ax.grid(axis="y", alpha=0.3)

    plt.tight_layout()
    plt.savefig(output_dir / "combined_metrics.png", dpi=300, bbox_inches="tight")
    plt.close()


def create_per_action_heatmap(data: Dict, output_dir: Path):
    """Heatmap showing which strategies work for which ActionDesignators."""
    # This requires loading individual action results
    # For now, create a summary based on overall metrics

    strategy_accuracy = data["strategy_accuracy"]
    strategy_recall = data["strategy_recall"]
    strategy_ast = data.get("strategy_avg_ast_similarity", {})

    strategies = list(strategy_accuracy.keys())

    # Create matrix
    metrics_matrix = []
    metric_labels = ["Accuracy", "Recall", "AST Similarity"]

    for strategy in strategies:
        row = [
            strategy_accuracy[strategy],
            strategy_recall[strategy],
            strategy_ast.get(strategy, 0),
        ]
        metrics_matrix.append(row)

    metrics_matrix = np.array(metrics_matrix)

    fig, ax = plt.subplots(figsize=(10, 14))

    im = ax.imshow(metrics_matrix, cmap="RdYlGn", aspect="auto", vmin=0, vmax=1)

    ax.set_xticks(np.arange(len(metric_labels)))
    ax.set_yticks(np.arange(len(strategies)))
    ax.set_xticklabels(metric_labels, fontsize=11)
    ax.set_yticklabels([s.replace("_", " ") for s in strategies], fontsize=9)

    # Add colorbar
    cbar = plt.colorbar(im, ax=ax)
    cbar.set_label("Score", rotation=270, labelpad=20, fontweight="bold")

    # Add text annotations
    for i in range(len(strategies)):
        for j in range(len(metric_labels)):
            text = ax.text(
                j,
                i,
                f"{metrics_matrix[i, j]:.2f}",
                ha="center",
                va="center",
                color="black" if metrics_matrix[i, j] < 0.7 else "white",
                fontsize=9,
                fontweight="bold",
            )

    ax.set_title(
        "Blueprint Retrieval: Strategy Metrics Heatmap",
        fontsize=14,
        fontweight="bold",
        pad=20,
    )

    plt.tight_layout()
    plt.savefig(output_dir / "strategy_heatmap.png", dpi=300, bbox_inches="tight")
    plt.close()


def generate_latex_table(data: Dict, output_dir: Path):
    """Generate LaTeX-ready table data with comprehensive metrics."""
    strategy_accuracy = data["strategy_accuracy"]
    strategy_recall = data["strategy_recall"]
    strategy_times = data["strategy_avg_time_ms"]
    strategy_ast = data.get("strategy_avg_ast_similarity", {})
    strategy_line = data.get("strategy_avg_line_similarity", {})
    strategy_codebert = data.get("strategy_avg_codebert_similarity", {})

    strategies = list(strategy_accuracy.keys())

    table_rows = []
    for strategy in strategies:
        table_rows.append(
            {
                "strategy": strategy,
                "accuracy": f"{strategy_accuracy[strategy]:.1%}",
                "recall": f"{strategy_recall[strategy]:.1%}",
                "avg_time_ms": f"{strategy_times[strategy]:.1f}",
                "ast_similarity": f"{strategy_ast.get(strategy, 0):.3f}",
                "line_similarity": f"{strategy_line.get(strategy, 0):.3f}",
                "codebert_similarity": f"{strategy_codebert.get(strategy, 0):.3f}",
            }
        )

    # Sort by accuracy
    table_rows.sort(key=lambda x: float(x["accuracy"].strip("%")), reverse=True)

    # Main table data
    table_data = {
        "header": [
            "Strategy",
            "Accuracy",
            "Recall",
            "Avg Time (ms)",
            "AST Sim",
            "Line Sim",
            "CodeBERT",
        ],
        "rows": table_rows,
        "total_actions": data["total_actions"],
    }

    with open(output_dir / "latex_table.json", "w") as f:
        json.dump(table_data, f, indent=2)

    # Generate LaTeX code (compact version)
    latex_code_compact = generate_latex_code(table_data, include_all_metrics=False)
    with open(output_dir / "blueprint_table_compact.tex", "w") as f:
        f.write(latex_code_compact)

    # Generate LaTeX code (full version with all metrics)
    latex_code_full = generate_latex_code(table_data, include_all_metrics=True)
    with open(output_dir / "blueprint_table_full.tex", "w") as f:
        f.write(latex_code_full)

    # Generate per-action detailed table
    generate_per_action_latex_table(data, output_dir)


def generate_latex_code(table_data: Dict, include_all_metrics: bool = False) -> str:
    """Generate actual LaTeX table code."""
    if include_all_metrics:
        latex = """\\begin{table}[htbp]
\\centering
\\caption{Blueprint Retrieval Strategy Comparison (Full Metrics)}
\\label{tab:blueprint_strategies_full}
\\small
\\begin{tabular}{lcccccc}
\\toprule
\\textbf{Strategy} & \\textbf{Accuracy} & \\textbf{Recall} & \\textbf{Time (ms)} & \\textbf{AST} & \\textbf{Line} & \\textbf{CodeBERT} \\\\
\\midrule
"""
        for row in table_data["rows"]:
            strategy_name = row["strategy"].replace("_", r"\_")
            latex += f"{strategy_name} & {row['accuracy']} & {row['recall']} & "
            latex += f"{row['avg_time_ms']} & {row['ast_similarity']} & "
            latex += f"{row['line_similarity']} & {row['codebert_similarity']} \\\\\n"
    else:
        latex = """\\begin{table}[htbp]
\\centering
\\caption{Blueprint Retrieval Strategy Comparison}
\\label{tab:blueprint_strategies}
\\begin{tabular}{lcccc}
\\toprule
\\textbf{Strategy} & \\textbf{Accuracy} & \\textbf{Recall} & \\textbf{Avg Time} & \\textbf{AST Sim.} \\\\
\\midrule
"""
        for row in table_data["rows"]:
            strategy_name = row["strategy"].replace("_", r"\_")
            latex += f"{strategy_name} & {row['accuracy']} & {row['recall']} & "
            latex += f"{row['avg_time_ms']} & {row['ast_similarity']} \\\\\n"

    latex += f"""\\midrule
\\multicolumn{{{len(table_data['header'])}}}{{l}}{{Total ActionDesignators tested: {table_data['total_actions']}}} \\\\
\\bottomrule
\\end{{tabular}}
\\end{{table}}
"""
    return latex


def generate_per_action_latex_table(data: Dict, output_dir: Path):
    """Generate per-action success rate table."""
    detailed = data["detailed_results"]

    # Helper to normalize action names
    def normalize_name(name: str) -> str:
        """Remove nested class suffix like .Action from names."""
        if ".Action" in name:
            return name.split(".")[0]
        return name

    # Aggregate by action
    action_stats = defaultdict(lambda: {"correct": 0, "total": 0, "strategies": []})

    for strategy, results in detailed.items():
        for result in results:
            action = normalize_name(result["action_name"])
            action_stats[action]["total"] += 1
            if result["correct"]:
                action_stats[action]["correct"] += 1
                action_stats[action]["strategies"].append(strategy)

    # Create table
    latex = """\\begin{table}[htbp]
\\centering
\\caption{Per-Action Success Rate Across Strategies}
\\label{tab:per_action_success}
\\begin{tabular}{lcc}
\\toprule
\\textbf{ActionDesignator} & \\textbf{Success Rate} & \\textbf{Successful Strategies} \\\\
\\midrule
"""

    for action in sorted(action_stats.keys()):
        stats = action_stats[action]
        success_rate = stats["correct"] / stats["total"] if stats["total"] > 0 else 0
        rate_str = f"{success_rate:.1%}"
        count_str = f"{stats['correct']}/{stats['total']}"

        action_name = action.replace("Action", "").replace("_", r"\_")
        latex += f"{action_name} & {rate_str} ({count_str}) & {stats['correct']} \\\\\n"

    latex += """\\bottomrule
\\end{tabular}
\\end{table}
"""

    with open(output_dir / "per_action_table.tex", "w") as f:
        f.write(latex)


def create_all_similarity_metrics(data: Dict, output_dir: Path):
    """Compare all similarity metrics across strategies."""
    strategies = list(data["strategy_accuracy"].keys())

    # Gather all similarity metrics
    ast_sims = [data["strategy_avg_ast_similarity"][s] for s in strategies]
    line_sims = [data["strategy_avg_line_similarity"][s] for s in strategies]
    codebert_sims = [data["strategy_avg_codebert_similarity"][s] for s in strategies]

    # Sort by accuracy for consistent ordering
    sorted_indices = np.argsort([data["strategy_accuracy"][s] for s in strategies])[
        ::-1
    ]
    strategies = [strategies[i] for i in sorted_indices]
    ast_sims = [ast_sims[i] for i in sorted_indices]
    line_sims = [line_sims[i] for i in sorted_indices]
    codebert_sims = [codebert_sims[i] for i in sorted_indices]

    x = np.arange(len(strategies))
    width = 0.25

    fig, ax = plt.subplots(figsize=(16, 8))

    bars1 = ax.bar(
        x - width, ast_sims, width, label="AST Similarity", color="#3498db", alpha=0.8
    )
    bars2 = ax.bar(
        x, line_sims, width, label="Line Match Ratio", color="#2ecc71", alpha=0.8
    )
    bars3 = ax.bar(
        x + width,
        codebert_sims,
        width,
        label="CodeBERT Similarity",
        color="#9b59b6",
        alpha=0.8,
    )

    ax.set_xlabel("Retrieval Strategy", fontsize=12, fontweight="bold")
    ax.set_ylabel("Similarity Score", fontsize=12, fontweight="bold")
    ax.set_title(
        "Blueprint Retrieval: All Similarity Metrics Comparison",
        fontsize=14,
        fontweight="bold",
        pad=20,
    )
    ax.set_xticks(x)
    ax.set_xticklabels(
        [s.replace("_", "\n") for s in strategies], rotation=45, ha="right", fontsize=8
    )
    ax.legend(loc="upper right", fontsize=11)
    ax.set_ylim([0, 1.1])
    ax.grid(axis="y", alpha=0.3)

    # Add value labels on top of bars
    def autolabel(bars):
        for bar in bars:
            height = bar.get_height()
            ax.annotate(
                f"{height:.2f}",
                xy=(bar.get_x() + bar.get_width() / 2, height),
                xytext=(0, 2),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=7,
            )

    autolabel(bars1)
    autolabel(bars2)
    autolabel(bars3)

    plt.tight_layout()
    plt.savefig(output_dir / "all_similarity_metrics.png", dpi=300, bbox_inches="tight")
    plt.close()


def create_confusion_matrix(data: Dict, output_dir: Path):
    """Show which strategies confused which actions."""
    detailed = data["detailed_results"]

    # Helper to normalize action names (remove .Action suffix)
    def normalize_name(name: str) -> str:
        """Remove nested class suffix like .Action from candidate names."""
        if ".Action" in name:
            return name.split(".")[0]
        return name

    # Get all actions
    all_actions = set()
    for strategy_results in detailed.values():
        for result in strategy_results:
            all_actions.add(normalize_name(result["action_name"]))

    all_actions = sorted(all_actions)
    n_actions = len(all_actions)

    # Create one confusion matrix per strategy (only for incorrect retrievals)
    strategies_with_errors = []

    for strategy, results in detailed.items():
        # Check if this strategy has any errors
        has_errors = any(not r["correct"] for r in results)
        if has_errors:
            strategies_with_errors.append((strategy, results))

    if not strategies_with_errors:
        print("  ⚠ No errors found - skipping confusion matrix")
        return

    # Create subplots for strategies with errors
    n_strategies = len(strategies_with_errors)
    cols = min(3, n_strategies)
    rows = (n_strategies + cols - 1) // cols

    fig, axes = plt.subplots(rows, cols, figsize=(6 * cols, 5 * rows))
    if n_strategies == 1:
        axes = [axes]
    else:
        axes = axes.flatten() if n_strategies > 1 else [axes]

    for idx, (strategy, results) in enumerate(strategies_with_errors):
        ax = axes[idx]

        # Build confusion matrix: actual -> retrieved
        confusion = np.zeros((n_actions, n_actions))

        for result in results:
            if not result["correct"]:
                actual_name = normalize_name(result["action_name"])
                candidate_name = normalize_name(result["candidate_name"])

                # Skip if the candidate name is not in our action list
                if candidate_name not in all_actions:
                    continue

                actual_idx = all_actions.index(actual_name)
                retrieved_idx = all_actions.index(candidate_name)
                confusion[actual_idx, retrieved_idx] += 1

        # Plot
        im = ax.imshow(confusion, cmap="Reds", aspect="auto", vmin=0)

        ax.set_xticks(np.arange(n_actions))
        ax.set_yticks(np.arange(n_actions))
        ax.set_xticklabels(
            [a.replace("Action", "") for a in all_actions], rotation=90, fontsize=8
        )
        ax.set_yticklabels([a.replace("Action", "") for a in all_actions], fontsize=8)

        ax.set_xlabel("Retrieved", fontsize=10, fontweight="bold")
        ax.set_ylabel("Actual", fontsize=10, fontweight="bold")
        ax.set_title(
            f'{strategy.replace("_", " ").title()}', fontsize=11, fontweight="bold"
        )

        # Add text annotations for non-zero values
        for i in range(n_actions):
            for j in range(n_actions):
                if confusion[i, j] > 0:
                    ax.text(
                        j,
                        i,
                        f"{int(confusion[i, j])}",
                        ha="center",
                        va="center",
                        color="white",
                        fontsize=10,
                        fontweight="bold",
                    )

    # Hide unused subplots
    for idx in range(n_strategies, len(axes)):
        axes[idx].axis("off")

    plt.suptitle(
        "Blueprint Retrieval: Confusion Matrices (Errors Only)",
        fontsize=14,
        fontweight="bold",
        y=1.02,
    )
    plt.tight_layout()
    plt.savefig(output_dir / "confusion_matrices.png", dpi=300, bbox_inches="tight")
    plt.close()


def create_per_action_success_rate(data: Dict, output_dir: Path):
    """Show success rate per action across all strategies."""
    detailed = data["detailed_results"]

    # Helper to normalize action names
    def normalize_name(name: str) -> str:
        """Remove nested class suffix like .Action from names."""
        if ".Action" in name:
            return name.split(".")[0]
        return name

    # Aggregate by action
    action_stats = defaultdict(lambda: {"correct": 0, "total": 0})

    for strategy_results in detailed.values():
        for result in strategy_results:
            action = normalize_name(result["action_name"])
            action_stats[action]["total"] += 1
            if result["correct"]:
                action_stats[action]["correct"] += 1

    # Calculate success rates
    actions = sorted(action_stats.keys())
    success_rates = [
        action_stats[a]["correct"] / action_stats[a]["total"] for a in actions
    ]

    # Sort by success rate
    sorted_indices = np.argsort(success_rates)
    actions = [actions[i] for i in sorted_indices]
    success_rates = [success_rates[i] for i in sorted_indices]

    fig, ax = plt.subplots(figsize=(12, 8))

    colors = [
        "#e74c3c" if rate < 0.5 else "#f39c12" if rate < 0.8 else "#27ae60"
        for rate in success_rates
    ]

    bars = ax.barh(
        actions,
        success_rates,
        color=colors,
        alpha=0.8,
        edgecolor="black",
        linewidth=1.2,
    )

    ax.set_xlabel("Success Rate (Correct Retrieval)", fontsize=12, fontweight="bold")
    ax.set_ylabel("ActionDesignator", fontsize=12, fontweight="bold")
    ax.set_title(
        "Per-Action Success Rate Across All Strategies",
        fontsize=14,
        fontweight="bold",
        pad=20,
    )
    ax.set_xlim([0, 1.1])
    ax.grid(axis="x", alpha=0.3)

    # Add value labels
    for i, (bar, rate) in enumerate(zip(bars, success_rates)):
        ax.text(
            rate + 0.02, i, f"{rate:.1%}", va="center", fontsize=10, fontweight="bold"
        )

    # Add difficulty annotation
    ax.axvline(
        x=0.5,
        color="red",
        linestyle="--",
        linewidth=1,
        alpha=0.5,
        label="Hard Threshold",
    )
    ax.axvline(
        x=0.8,
        color="orange",
        linestyle="--",
        linewidth=1,
        alpha=0.5,
        label="Medium Threshold",
    )
    ax.legend(loc="lower right", fontsize=10)

    plt.tight_layout()
    plt.savefig(output_dir / "per_action_success.png", dpi=300, bbox_inches="tight")
    plt.close()


def create_structural_features_analysis(data: Dict, output_dir: Path):
    """Analyze structural features of retrieved candidates."""
    detailed = data["detailed_results"]

    # Aggregate structural features by strategy
    feature_stats = defaultdict(lambda: defaultdict(int))

    for strategy, results in detailed.items():
        for result in results:
            features = result.get("structural_features", {})
            for feature, value in features.items():
                if value:
                    feature_stats[strategy][feature] += 1

    if not feature_stats:
        print("  ⚠ No structural features found - skipping analysis")
        return

    # Convert to DataFrame for easier plotting
    strategies = sorted(feature_stats.keys())
    all_features = sorted(set(f for s in feature_stats.values() for f in s.keys()))

    matrix = []
    for strategy in strategies:
        row = [feature_stats[strategy].get(f, 0) for f in all_features]
        matrix.append(row)

    matrix = np.array(matrix)

    fig, ax = plt.subplots(figsize=(12, 10))

    im = ax.imshow(matrix, cmap="YlGnBu", aspect="auto")

    ax.set_xticks(np.arange(len(all_features)))
    ax.set_yticks(np.arange(len(strategies)))
    ax.set_xticklabels(
        [f.replace("_", " ").title() for f in all_features],
        rotation=45,
        ha="right",
        fontsize=10,
    )
    ax.set_yticklabels([s.replace("_", " ").title() for s in strategies], fontsize=10)

    # Add colorbar
    cbar = plt.colorbar(im, ax=ax)
    cbar.set_label("Count", rotation=270, labelpad=20, fontweight="bold")

    # Add text annotations
    for i in range(len(strategies)):
        for j in range(len(all_features)):
            text = ax.text(
                j,
                i,
                f"{int(matrix[i, j])}",
                ha="center",
                va="center",
                color="white" if matrix[i, j] > matrix.max() / 2 else "black",
                fontsize=9,
                fontweight="bold",
            )

    ax.set_title(
        "Structural Features of Retrieved Candidates by Strategy",
        fontsize=14,
        fontweight="bold",
        pad=20,
    )

    plt.tight_layout()
    plt.savefig(output_dir / "structural_features.png", dpi=300, bbox_inches="tight")
    plt.close()


def create_concept_analysis(data: Dict, output_dir: Path):
    """Analyze anchor concepts used in retrieval."""
    detailed = data["detailed_results"]

    concept_usage = defaultdict(lambda: {"system": Counter(), "user": Counter()})

    for strategy, results in detailed.items():
        for result in results:
            concepts = result.get("anchor_concepts", {})

            # System concept
            sys_concept = concepts.get("system_concept", {})
            if sys_concept.get("type") == "implicit":
                concept_usage[strategy]["system"]["implicit"] += 1
            elif "node_id" in sys_concept:
                concept_usage[strategy]["system"]["explicit"] += 1

            # User concept
            user_concept = concepts.get("user_concept", {})
            if user_concept.get("type") == "implicit":
                concept_usage[strategy]["user"]["implicit"] += 1
            elif "node_id" in user_concept:
                concept_usage[strategy]["user"]["explicit"] += 1

    if not concept_usage:
        print("  ⚠ No concept data found - skipping concept analysis")
        return

    # Create visualization
    strategies = sorted(concept_usage.keys())
    implicit_sys = [concept_usage[s]["system"]["implicit"] for s in strategies]
    explicit_sys = [concept_usage[s]["system"]["explicit"] for s in strategies]
    implicit_usr = [concept_usage[s]["user"]["implicit"] for s in strategies]
    explicit_usr = [concept_usage[s]["user"]["explicit"] for s in strategies]

    x = np.arange(len(strategies))
    width = 0.2

    fig, ax = plt.subplots(figsize=(14, 7))

    ax.bar(
        x - 1.5 * width,
        implicit_sys,
        width,
        label="System (Implicit)",
        color="#3498db",
        alpha=0.7,
    )
    ax.bar(
        x - 0.5 * width,
        explicit_sys,
        width,
        label="System (Explicit)",
        color="#2980b9",
        alpha=0.9,
    )
    ax.bar(
        x + 0.5 * width,
        implicit_usr,
        width,
        label="User (Implicit)",
        color="#2ecc71",
        alpha=0.7,
    )
    ax.bar(
        x + 1.5 * width,
        explicit_usr,
        width,
        label="User (Explicit)",
        color="#27ae60",
        alpha=0.9,
    )

    ax.set_xlabel("Strategy", fontsize=12, fontweight="bold")
    ax.set_ylabel("Count", fontsize=12, fontweight="bold")
    ax.set_title(
        "Anchor Concept Types Used in Retrieval", fontsize=14, fontweight="bold", pad=20
    )
    ax.set_xticks(x)
    ax.set_xticklabels(
        [s.replace("_", "\n") for s in strategies], rotation=45, ha="right", fontsize=9
    )
    ax.legend(loc="upper right", fontsize=10)
    ax.grid(axis="y", alpha=0.3)

    plt.tight_layout()
    plt.savefig(output_dir / "concept_analysis.png", dpi=300, bbox_inches="tight")
    plt.close()


def create_candidate_score_distribution(data: Dict, output_dir: Path):
    """Show distribution of candidate scores for correct vs incorrect retrievals."""
    detailed = data["detailed_results"]

    correct_scores = []
    incorrect_scores = []

    for strategy_results in detailed.values():
        for result in strategy_results:
            score = result.get("candidate_score", 0)
            if result["correct"]:
                correct_scores.append(score)
            else:
                incorrect_scores.append(score)

    fig, ax = plt.subplots(figsize=(12, 7))

    bins = np.linspace(0, 1, 20)

    ax.hist(
        correct_scores,
        bins=bins,
        alpha=0.7,
        label="Correct",
        color="#27ae60",
        edgecolor="black",
        linewidth=1.2,
    )
    ax.hist(
        incorrect_scores,
        bins=bins,
        alpha=0.7,
        label="Incorrect",
        color="#e74c3c",
        edgecolor="black",
        linewidth=1.2,
    )

    ax.set_xlabel("Candidate Score", fontsize=12, fontweight="bold")
    ax.set_ylabel("Frequency", fontsize=12, fontweight="bold")
    ax.set_title(
        "Distribution of Candidate Scores: Correct vs Incorrect",
        fontsize=14,
        fontweight="bold",
        pad=20,
    )
    ax.legend(fontsize=11)
    ax.grid(axis="y", alpha=0.3)

    # Add median lines
    if correct_scores:
        median_correct = np.median(correct_scores)
        ax.axvline(
            median_correct,
            color="#27ae60",
            linestyle="--",
            linewidth=2,
            label=f"Median Correct: {median_correct:.2f}",
        )
    if incorrect_scores:
        median_incorrect = np.median(incorrect_scores)
        ax.axvline(
            median_incorrect,
            color="#e74c3c",
            linestyle="--",
            linewidth=2,
            label=f"Median Incorrect: {median_incorrect:.2f}",
        )

    ax.legend(fontsize=10)

    plt.tight_layout()
    plt.savefig(output_dir / "score_distribution.png", dpi=300, bbox_inches="tight")
    plt.close()


def create_execution_time_breakdown(data: Dict, output_dir: Path):
    """Detailed execution time analysis."""
    detailed = data["detailed_results"]

    # Collect times per strategy per action
    strategy_times = defaultdict(list)

    for strategy, results in detailed.items():
        for result in results:
            time_ms = result.get("execution_time_ms", 0)
            strategy_times[strategy].append(time_ms)

    strategies = sorted(strategy_times.keys())

    fig, ax = plt.subplots(figsize=(14, 8))

    positions = np.arange(len(strategies))
    bp = ax.boxplot(
        [strategy_times[s] for s in strategies],
        positions=positions,
        labels=[s.replace("_", "\n") for s in strategies],
        patch_artist=True,
        showmeans=True,
        meanprops=dict(marker="D", markerfacecolor="red", markersize=8),
    )

    # Color the boxes
    colors = plt.cm.viridis(np.linspace(0, 1, len(strategies)))
    for patch, color in zip(bp["boxes"], colors):
        patch.set_facecolor(color)
        patch.set_alpha(0.7)

    ax.set_xlabel("Strategy", fontsize=12, fontweight="bold")
    ax.set_ylabel("Execution Time (ms)", fontsize=12, fontweight="bold")
    ax.set_title(
        "Execution Time Distribution by Strategy",
        fontsize=14,
        fontweight="bold",
        pad=20,
    )
    ax.grid(axis="y", alpha=0.3)
    plt.xticks(rotation=45, ha="right", fontsize=9)

    plt.tight_layout()
    plt.savefig(output_dir / "execution_time_boxplot.png", dpi=300, bbox_inches="tight")
    plt.close()


def generate_qualitative_summary(data: Dict, output_dir: Path):
    """Generate text-based qualitative summary."""
    detailed = data["detailed_results"]

    summary_lines = []
    summary_lines.append("=" * 80)
    summary_lines.append("QUALITATIVE ANALYSIS SUMMARY")
    summary_lines.append("=" * 80)
    summary_lines.append("")

    # Strategy-level analysis
    for strategy in sorted(detailed.keys()):
        results = detailed[strategy]

        summary_lines.append(f"\n{'─' * 80}")
        summary_lines.append(f"Strategy: {strategy.upper().replace('_', ' ')}")
        summary_lines.append(f"{'─' * 80}")

        correct_count = sum(1 for r in results if r["correct"])
        total_count = len(results)
        accuracy = correct_count / total_count if total_count > 0 else 0

        summary_lines.append(
            f"Accuracy: {accuracy:.1%} ({correct_count}/{total_count})"
        )
        summary_lines.append(
            f"Avg Time: {np.mean([r['execution_time_ms'] for r in results]):.1f} ms"
        )
        summary_lines.append(
            f"Avg Score: {np.mean([r['candidate_score'] for r in results]):.3f}"
        )

        # Errors analysis
        errors = [r for r in results if not r["correct"]]
        if errors:
            summary_lines.append(f"\nErrors ({len(errors)}):")
            for err in errors:
                summary_lines.append(
                    f"  • {err['action_name']} → {err['candidate_name']}"
                )
                summary_lines.append(
                    f"    Reason: {err.get('correctness_reason', 'N/A')}"
                )
                summary_lines.append(f"    Score: {err['candidate_score']:.3f}")
        else:
            summary_lines.append("\n✓ Perfect accuracy - no errors!")

        # Structural features summary
        feature_counts = defaultdict(int)
        for r in results:
            for feat, val in r.get("structural_features", {}).items():
                if val:
                    feature_counts[feat] += 1

        if feature_counts:
            summary_lines.append(f"\nStructural Features:")
            for feat, count in sorted(feature_counts.items()):
                summary_lines.append(
                    f"  • {feat.replace('_', ' ').title()}: {count}/{total_count}"
                )

        # Similarity metrics
        if results:
            avg_ast = np.mean(
                [
                    r.get("similarity_metrics", {}).get("ast_similarity", 0)
                    for r in results
                ]
            )
            avg_line = np.mean(
                [
                    r.get("similarity_metrics", {}).get("line_match_ratio", 0)
                    for r in results
                ]
            )
            avg_emb = np.mean(
                [
                    r.get("similarity_metrics", {}).get("embedding_similarity", 0)
                    for r in results
                ]
            )

            summary_lines.append(f"\nSimilarity Metrics (avg):")
            summary_lines.append(f"  • AST: {avg_ast:.3f}")
            summary_lines.append(f"  • Line Match: {avg_line:.3f}")
            summary_lines.append(f"  • Embedding: {avg_emb:.3f}")

    # Overall best/worst
    summary_lines.append(f"\n\n{'═' * 80}")
    summary_lines.append("OVERALL RANKINGS")
    summary_lines.append(f"{'═' * 80}")

    strategy_accuracy = data["strategy_accuracy"]
    sorted_strategies = sorted(
        strategy_accuracy.items(), key=lambda x: x[1], reverse=True
    )

    summary_lines.append("\nBy Accuracy:")
    for i, (strat, acc) in enumerate(sorted_strategies, 1):
        summary_lines.append(f"  {i}. {strat.replace('_', ' ').title()}: {acc:.1%}")

    strategy_times = data["strategy_avg_time_ms"]
    sorted_by_time = sorted(strategy_times.items(), key=lambda x: x[1])

    summary_lines.append("\nBy Speed (fastest first):")
    for i, (strat, time) in enumerate(sorted_by_time, 1):
        summary_lines.append(f"  {i}. {strat.replace('_', ' ').title()}: {time:.1f} ms")

    summary_text = "\n".join(summary_lines)

    # Save to file
    with open(output_dir / "qualitative_summary.txt", "w") as f:
        f.write(summary_text)

    print("\n" + summary_text)


def main(run_folder_path: str):
    """Main execution function."""
    run_folder = Path(run_folder_path)

    if not run_folder.exists():
        print(f"Error: Run folder not found: {run_folder}")
        sys.exit(1)

    print("=" * 60)
    print("STEP 3: Blueprint Retrieval Visualization")
    print("=" * 60)

    output_dir = run_folder / "artifacts" / "blueprint_retrieval"
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"\nLoading data from: {run_folder}")
    data = load_blueprint_data(run_folder)
    print(f"✓ Loaded results for {data['total_actions']} ActionDesignators")
    print(f"✓ Comparing {len(data['strategy_accuracy'])} strategies")

    print("\nGenerating visualizations...")

    print("  • Creating accuracy comparison...")
    create_accuracy_comparison(data, output_dir)

    print("  • Creating time vs accuracy plot...")
    create_time_vs_accuracy(data, output_dir)

    print("  • Creating combined metrics chart...")
    create_combined_metrics(data, output_dir)

    print("  • Creating strategy heatmap...")
    create_per_action_heatmap(data, output_dir)

    print("  • Generating LaTeX tables...")
    generate_latex_table(data, output_dir)

    print("  • Creating all similarity metrics comparison...")
    create_all_similarity_metrics(data, output_dir)

    print("  • Creating confusion matrices for errors...")
    create_confusion_matrix(data, output_dir)

    print("  • Creating per-action success rate analysis...")
    create_per_action_success_rate(data, output_dir)

    print("  • Analyzing structural features...")
    create_structural_features_analysis(data, output_dir)

    print("  • Analyzing anchor concepts...")
    create_concept_analysis(data, output_dir)

    print("  • Analyzing candidate score distribution...")
    create_candidate_score_distribution(data, output_dir)

    print("  • Analyzing execution time breakdown...")
    create_execution_time_breakdown(data, output_dir)

    print("  • Generating qualitative summary...")
    generate_qualitative_summary(data, output_dir)

    print(f"\n✓ All visualizations saved to: {output_dir}")
    print("\nGenerated files:")
    for f in sorted(output_dir.iterdir()):
        print(f"  • {f.name}")

    print("\n" + "=" * 60)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python visualize_blueprint_retrieval.py <run_folder_path>")
        sys.exit(1)

    main(sys.argv[1])
