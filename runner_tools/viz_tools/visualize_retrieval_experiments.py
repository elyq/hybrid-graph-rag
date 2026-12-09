"""
Visualization script for Step 2: Retrieval Experiments

Analyzes and visualizes results from systematic retrieval strategy comparison,
testing 15 different retrieval approaches across various modalities and configurations.
"""

import json
import sys
from pathlib import Path
from typing import Dict, List

import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
from matplotlib import cm

plt.style.use("seaborn-v0_8-darkgrid")
sns.set_palette("husl")


def load_retrieval_data(run_folder: Path) -> Dict:
    """Load retrieval experiment results."""
    exp_dir = run_folder / "retrieval_experiments"

    if not exp_dir.exists():
        raise FileNotFoundError(f"Retrieval experiments folder not found: {exp_dir}")

    # Load summary
    summary_file = exp_dir / "01_execution_summary.json"
    with open(summary_file, "r") as f:
        summary = json.load(f)

    # Load individual strategy results
    strategy_dir = exp_dir / "by_strategy"
    strategies = {}

    for strategy_file in strategy_dir.glob("*.json"):
        strategy_name = strategy_file.stem
        with open(strategy_file, "r") as f:
            strategies[strategy_name] = json.load(f)

    return {"summary": summary, "strategies": strategies, "exp_dir": exp_dir}


def create_strategy_comparison(data: Dict, output_dir: Path):
    """Grouped bar chart comparing all retrieval strategies."""
    strategies = data["strategies"]

    # Extract metrics for each strategy
    strategy_names = []
    success_rates = []
    avg_times = []
    avg_retrieval_counts = []

    for name, experiments in sorted(strategies.items()):
        # experiments is a list directly
        if not isinstance(experiments, list):
            continue

        # Calculate metrics
        total = len(experiments)
        successful = sum(1 for exp in experiments if exp.get("success", False))
        success_rate = successful / total if total > 0 else 0

        times = [
            exp.get("retrieval", {}).get("execution_time_ms", 0)
            for exp in experiments
            if exp.get("success")
        ]
        avg_time = np.mean(times) if times else 0

        retrieval_counts = [
            exp.get("retrieval", {}).get("total_retrieved", 0)
            for exp in experiments
            if exp.get("success")
        ]
        avg_retrieval = np.mean(retrieval_counts) if retrieval_counts else 0

        strategy_names.append(name.replace("_", "\n"))
        success_rates.append(success_rate)
        avg_times.append(avg_time)
        avg_retrieval_counts.append(avg_retrieval)

    # Create figure with subplots
    fig, axes = plt.subplots(3, 1, figsize=(16, 12))

    x = np.arange(len(strategy_names))
    width = 0.6

    # Success Rate
    bars1 = axes[0].bar(x, success_rates, width, color="#2ecc71", alpha=0.8)
    axes[0].set_ylabel("Success Rate", fontsize=12, fontweight="bold")
    axes[0].set_title(
        "Retrieval Strategy Comparison", fontsize=14, fontweight="bold", pad=20
    )
    axes[0].set_ylim([0, 1.05])
    axes[0].grid(axis="y", alpha=0.3)
    axes[0].axhline(y=1.0, color="r", linestyle="--", linewidth=1, alpha=0.5)

    # Average Time
    bars2 = axes[1].bar(x, avg_times, width, color="#3498db", alpha=0.8)
    axes[1].set_ylabel("Avg Time (ms)", fontsize=12, fontweight="bold")
    axes[1].grid(axis="y", alpha=0.3)

    # Average Retrieval Count
    bars3 = axes[2].bar(x, avg_retrieval_counts, width, color="#e74c3c", alpha=0.8)
    axes[2].set_ylabel("Avg Retrieved Nodes", fontsize=12, fontweight="bold")
    axes[2].set_xlabel("Retrieval Strategy", fontsize=12, fontweight="bold")
    axes[2].set_xticks(x)
    axes[2].set_xticklabels(strategy_names, rotation=45, ha="right", fontsize=9)
    axes[2].grid(axis="y", alpha=0.3)

    # Add value labels
    def autolabel(ax, bars, fmt=".2f"):
        for bar in bars:
            height = bar.get_height()
            ax.annotate(
                f"{height:{fmt}}",
                xy=(bar.get_x() + bar.get_width() / 2, height),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=7,
                rotation=0,
            )

    autolabel(axes[0], bars1, ".2%")
    autolabel(axes[1], bars2, ".0f")
    autolabel(axes[2], bars3, ".1f")

    plt.tight_layout()
    plt.savefig(output_dir / "strategy_comparison.png", dpi=300, bbox_inches="tight")
    plt.close()


def create_radar_plot(data: Dict, output_dir: Path):
    """Radar plot for multi-dimensional strategy comparison."""
    strategies = data["strategies"]

    # Select top 5 strategies by success rate
    strategy_metrics = []

    for name, experiments in strategies.items():
        if not isinstance(experiments, list):
            continue

        total = len(experiments)
        successful = sum(1 for exp in experiments if exp.get("success", False))
        success_rate = successful / total if total > 0 else 0

        retrieval_counts = [
            exp.get("retrieval", {}).get("total_retrieved", 0)
            for exp in experiments
            if exp.get("success")
        ]
        avg_retrieval = np.mean(retrieval_counts) if retrieval_counts else 0
        # Normalize retrieval count (assume 10 is ideal)
        norm_retrieval = min(1.0, avg_retrieval / 10.0)

        times = [
            exp.get("retrieval", {}).get("execution_time_ms", 0)
            for exp in experiments
            if exp.get("success")
        ]
        avg_time = np.mean(times) if times else 0
        # Normalize time (lower is better, so invert; assume 500ms is baseline)
        norm_time = max(0, 1 - (avg_time / 500))

        avg_scores = [
            exp.get("retrieval", {}).get("avg_score", 0)
            for exp in experiments
            if exp.get("success")
        ]
        avg_score = np.mean(avg_scores) if avg_scores else 0

        strategy_metrics.append(
            {
                "name": name,
                "success_rate": success_rate,
                "retrieval_quality": norm_retrieval,
                "speed": norm_time,
                "avg_score": avg_score,
            }
        )

    # Sort and take top 5
    strategy_metrics.sort(key=lambda x: x["success_rate"], reverse=True)
    top_strategies = strategy_metrics[:5]

    # Prepare data
    categories = [
        "Success\nRate",
        "Retrieval\nQuality",
        "Speed\n(normalized)",
        "Avg\nScore",
    ]
    num_vars = len(categories)

    angles = np.linspace(0, 2 * np.pi, num_vars, endpoint=False).tolist()
    angles += angles[:1]

    fig, ax = plt.subplots(figsize=(10, 10), subplot_kw=dict(projection="polar"))

    colors = ["#e74c3c", "#3498db", "#2ecc71", "#f39c12", "#9b59b6"]

    for idx, strategy in enumerate(top_strategies):
        values = [
            strategy["success_rate"],
            strategy["retrieval_quality"],
            strategy["speed"],
            strategy["avg_score"],
        ]
        values += values[:1]

        ax.plot(
            angles,
            values,
            "o-",
            linewidth=2,
            label=strategy["name"].replace("_", " "),
            color=colors[idx],
        )
        ax.fill(angles, values, alpha=0.15, color=colors[idx])

    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(categories, fontsize=11)
    ax.set_ylim(0, 1)
    ax.set_yticks([0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_yticklabels(["0.2", "0.4", "0.6", "0.8", "1.0"], fontsize=9)
    ax.grid(True, alpha=0.3)

    ax.set_title(
        "Top 5 Retrieval Strategies - Multi-Dimensional Comparison",
        fontsize=14,
        fontweight="bold",
        pad=30,
    )
    ax.legend(loc="upper right", bbox_to_anchor=(1.3, 1.1), fontsize=10)

    plt.tight_layout()
    plt.savefig(output_dir / "radar_plot.png", dpi=300, bbox_inches="tight")
    plt.close()


def create_modality_breakdown(data: Dict, output_dir: Path):
    """Stacked bar showing success by modality."""
    summary = data["summary"]

    modalities = summary.get("by_modality", {})

    if not modalities:
        print("  ⚠ No modality data found, skipping modality breakdown")
        return

    mod_names = list(modalities.keys())
    counts = list(modalities.values())

    fig, ax = plt.subplots(figsize=(10, 6))

    colors = plt.cm.viridis(np.linspace(0, 1, len(mod_names)))
    bars = ax.bar(
        range(len(mod_names)), counts, color=colors, alpha=0.8, edgecolor="black"
    )

    ax.set_xlabel("Modality", fontsize=12, fontweight="bold")
    ax.set_ylabel("Number of Experiments", fontsize=12, fontweight="bold")
    ax.set_title(
        "Retrieval Experiments by Modality", fontsize=14, fontweight="bold", pad=20
    )
    ax.set_xticks(range(len(mod_names)))
    ax.set_xticklabels(mod_names, rotation=45, ha="right")
    ax.grid(axis="y", alpha=0.3)

    # Add value labels
    for bar in bars:
        height = bar.get_height()
        ax.annotate(
            f"{int(height)}",
            xy=(bar.get_x() + bar.get_width() / 2, height),
            xytext=(0, 3),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=10,
            fontweight="bold",
        )

    plt.tight_layout()
    plt.savefig(output_dir / "modality_breakdown.png", dpi=300, bbox_inches="tight")
    plt.close()


def create_time_distribution(data: Dict, output_dir: Path):
    """Box plot showing time distribution across strategies."""
    strategies = data["strategies"]

    strategy_times = {}

    for name, experiments in strategies.items():
        if not isinstance(experiments, list):
            continue

        times = [
            exp.get("retrieval", {}).get("execution_time_ms", 0)
            for exp in experiments
            if exp.get("success")
        ]

        if times:
            strategy_times[name.replace("_", "\n")] = times

    if not strategy_times:
        print("  ⚠ No timing data found, skipping time distribution")
        return

    fig, ax = plt.subplots(figsize=(16, 8))

    positions = range(len(strategy_times))
    bp = ax.boxplot(
        strategy_times.values(),
        positions=positions,
        patch_artist=True,
        showmeans=True,
        meanline=True,
    )

    # Color the boxes
    colors = plt.cm.Set3(np.linspace(0, 1, len(strategy_times)))
    for patch, color in zip(bp["boxes"], colors):
        patch.set_facecolor(color)
        patch.set_alpha(0.7)

    ax.set_xlabel("Retrieval Strategy", fontsize=12, fontweight="bold")
    ax.set_ylabel("Execution Time (ms)", fontsize=12, fontweight="bold")
    ax.set_title(
        "Retrieval Time Distribution by Strategy",
        fontsize=14,
        fontweight="bold",
        pad=20,
    )
    ax.set_xticks(positions)
    ax.set_xticklabels(strategy_times.keys(), rotation=45, ha="right", fontsize=9)
    ax.grid(axis="y", alpha=0.3)

    plt.tight_layout()
    plt.savefig(output_dir / "time_distribution.png", dpi=300, bbox_inches="tight")
    plt.close()


def create_node_type_distribution(data: Dict, output_dir: Path):
    """Stacked bar chart showing distribution of retrieved node types per strategy."""
    strategies = data["strategies"]

    node_type_data = {}
    strategy_names = []

    for name, experiments in sorted(strategies.items()):
        if not isinstance(experiments, list):
            continue

        node_types_count = {}
        for exp in experiments:
            if not exp.get("success"):
                continue
            types_retrieved = exp.get("retrieval", {}).get("node_types_retrieved", {})
            for node_type, count in types_retrieved.items():
                node_types_count[node_type] = node_types_count.get(node_type, 0) + count

        if node_types_count:
            strategy_names.append(name.replace("_", "\n"))
            node_type_data[name] = node_types_count

    if not node_type_data:
        print("  ⚠ No node type data found, skipping node type distribution")
        return

    # Get all unique node types
    all_node_types = set()
    for counts in node_type_data.values():
        all_node_types.update(counts.keys())
    all_node_types = sorted(all_node_types)

    # Prepare data for stacked bar
    fig, ax = plt.subplots(figsize=(16, 8))

    x = np.arange(len(strategy_names))
    width = 0.6

    colors = plt.cm.tab20(np.linspace(0, 1, len(all_node_types)))
    bottoms = np.zeros(len(strategy_names))

    for idx, node_type in enumerate(all_node_types):
        counts = [
            node_type_data[name].get(node_type, 0)
            for name in sorted(node_type_data.keys())
        ]
        ax.bar(
            x,
            counts,
            width,
            bottom=bottoms,
            label=node_type,
            color=colors[idx],
            alpha=0.8,
        )
        bottoms += counts

    ax.set_xlabel("Retrieval Strategy", fontsize=12, fontweight="bold")
    ax.set_ylabel("Total Retrieved Nodes", fontsize=12, fontweight="bold")
    ax.set_title(
        "Node Type Distribution by Strategy", fontsize=14, fontweight="bold", pad=20
    )
    ax.set_xticks(x)
    ax.set_xticklabels(strategy_names, rotation=45, ha="right", fontsize=9)
    ax.legend(loc="upper left", bbox_to_anchor=(1, 1), fontsize=9)
    ax.grid(axis="y", alpha=0.3)

    plt.tight_layout()
    plt.savefig(output_dir / "node_type_distribution.png", dpi=300, bbox_inches="tight")
    plt.close()


def create_score_vs_time_scatter(data: Dict, output_dir: Path):
    """Scatter plot showing trade-off between retrieval speed and quality."""
    strategies = data["strategies"]

    strategy_points = []

    for name, experiments in strategies.items():
        if not isinstance(experiments, list):
            continue

        for exp in experiments:
            if not exp.get("success"):
                continue

            retrieval = exp.get("retrieval", {})
            time_ms = retrieval.get("execution_time_ms", 0)
            score = retrieval.get("avg_score", 0)
            retrieved = retrieval.get("total_retrieved", 0)

            if time_ms > 0 and score > 0:
                strategy_points.append(
                    {
                        "strategy": name,
                        "time": time_ms,
                        "score": score,
                        "retrieved": retrieved,
                    }
                )

    if not strategy_points:
        print("  ⚠ No score/time data found, skipping scatter plot")
        return

    # Group by strategy for coloring
    unique_strategies = sorted(set(p["strategy"] for p in strategy_points))
    color_map = {
        strategy: plt.cm.tab20(i / len(unique_strategies))
        for i, strategy in enumerate(unique_strategies)
    }

    fig, ax = plt.subplots(figsize=(14, 10))

    for strategy in unique_strategies:
        points = [p for p in strategy_points if p["strategy"] == strategy]
        times = [p["time"] for p in points]
        scores = [p["score"] for p in points]
        sizes = [p["retrieved"] * 10 for p in points]  # Size by retrieval count

        ax.scatter(
            times,
            scores,
            s=sizes,
            alpha=0.6,
            color=color_map[strategy],
            label=strategy.replace("_", " "),
            edgecolors="black",
            linewidth=0.5,
        )

    ax.set_xlabel("Execution Time (ms)", fontsize=12, fontweight="bold")
    ax.set_ylabel("Average Score", fontsize=12, fontweight="bold")
    ax.set_title(
        "Retrieval Quality vs Speed Trade-off", fontsize=14, fontweight="bold", pad=20
    )
    ax.legend(loc="upper left", bbox_to_anchor=(1, 1), fontsize=9)
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(output_dir / "score_vs_time_scatter.png", dpi=300, bbox_inches="tight")
    plt.close()


def create_action_designator_heatmap(data: Dict, output_dir: Path):
    """Heatmap showing success rate for each action designator across strategies."""
    strategies = data["strategies"]

    # Collect success rates per action designator per strategy
    heatmap_data = {}
    action_designators = set()

    for strategy_name, experiments in strategies.items():
        if not isinstance(experiments, list):
            continue

        strategy_data = {}
        for exp in experiments:
            action = exp.get("config", {}).get("action_designator", "Unknown")
            action_designators.add(action)

            if action not in strategy_data:
                strategy_data[action] = {"total": 0, "success": 0}

            strategy_data[action]["total"] += 1
            if exp.get("success", False):
                strategy_data[action]["success"] += 1

        # Calculate success rates
        for action, counts in strategy_data.items():
            rate = counts["success"] / counts["total"] if counts["total"] > 0 else 0
            if strategy_name not in heatmap_data:
                heatmap_data[strategy_name] = {}
            heatmap_data[strategy_name][action] = rate

    if not heatmap_data:
        print("  ⚠ No action designator data found, skipping heatmap")
        return

    # Prepare matrix
    strategies_list = sorted(heatmap_data.keys())
    actions_list = sorted(action_designators)

    matrix = np.zeros((len(strategies_list), len(actions_list)))
    for i, strategy in enumerate(strategies_list):
        for j, action in enumerate(actions_list):
            matrix[i, j] = heatmap_data[strategy].get(action, 0)

    fig, ax = plt.subplots(figsize=(16, 10))

    im = ax.imshow(matrix, cmap="RdYlGn", aspect="auto", vmin=0, vmax=1)

    ax.set_xticks(np.arange(len(actions_list)))
    ax.set_yticks(np.arange(len(strategies_list)))
    ax.set_xticklabels(actions_list, rotation=45, ha="right", fontsize=9)
    ax.set_yticklabels([s.replace("_", " ") for s in strategies_list], fontsize=9)

    # Add colorbar
    cbar = plt.colorbar(im, ax=ax)
    cbar.set_label("Success Rate", fontsize=12, fontweight="bold")

    # Add text annotations
    for i in range(len(strategies_list)):
        for j in range(len(actions_list)):
            text = ax.text(
                j,
                i,
                f"{matrix[i, j]:.0%}",
                ha="center",
                va="center",
                color="black",
                fontsize=7,
            )

    ax.set_title(
        "Success Rate Heatmap: Strategies × Action Designators",
        fontsize=14,
        fontweight="bold",
        pad=20,
    )
    ax.set_xlabel("Action Designator", fontsize=12, fontweight="bold")
    ax.set_ylabel("Retrieval Strategy", fontsize=12, fontweight="bold")

    plt.tight_layout()
    plt.savefig(
        output_dir / "action_designator_heatmap.png", dpi=300, bbox_inches="tight"
    )
    plt.close()


def create_retrieval_effectiveness(data: Dict, output_dir: Path):
    """Combined metric plot: effectiveness = (success_rate × avg_score) / time_factor."""
    strategies = data["strategies"]

    effectiveness_data = []

    for name, experiments in strategies.items():
        if not isinstance(experiments, list):
            continue

        total = len(experiments)
        successful = sum(1 for exp in experiments if exp.get("success", False))
        success_rate = successful / total if total > 0 else 0

        avg_scores = [
            exp.get("retrieval", {}).get("avg_score", 0)
            for exp in experiments
            if exp.get("success")
        ]
        avg_score = np.mean(avg_scores) if avg_scores else 0

        times = [
            exp.get("retrieval", {}).get("execution_time_ms", 0)
            for exp in experiments
            if exp.get("success")
        ]
        avg_time = np.mean(times) if times else 1

        # Effectiveness metric: quality / (time_factor)
        # Higher is better
        time_factor = max(1, avg_time / 100)  # Normalize to ~100ms baseline
        effectiveness = (success_rate * avg_score) / time_factor

        effectiveness_data.append(
            {
                "strategy": name,
                "effectiveness": effectiveness,
                "success_rate": success_rate,
                "avg_score": avg_score,
                "avg_time": avg_time,
            }
        )

    # Sort by effectiveness
    effectiveness_data.sort(key=lambda x: x["effectiveness"], reverse=True)

    fig, ax = plt.subplots(figsize=(14, 8))

    strategies_sorted = [d["strategy"].replace("_", "\n") for d in effectiveness_data]
    effectiveness_vals = [d["effectiveness"] for d in effectiveness_data]

    colors = plt.cm.viridis(np.linspace(0.3, 0.9, len(strategies_sorted)))
    bars = ax.barh(
        strategies_sorted,
        effectiveness_vals,
        color=colors,
        alpha=0.8,
        edgecolor="black",
    )

    ax.set_xlabel("Effectiveness Score", fontsize=12, fontweight="bold")
    ax.set_ylabel("Retrieval Strategy", fontsize=12, fontweight="bold")
    ax.set_title(
        "Retrieval Strategy Effectiveness Ranking\n(Quality × Success / Time)",
        fontsize=14,
        fontweight="bold",
        pad=20,
    )
    ax.grid(axis="x", alpha=0.3)

    # Add value labels
    for i, (bar, val) in enumerate(zip(bars, effectiveness_vals)):
        width = bar.get_width()
        ax.text(
            width,
            bar.get_y() + bar.get_height() / 2,
            f" {val:.3f}",
            ha="left",
            va="center",
            fontsize=9,
            fontweight="bold",
        )

    plt.tight_layout()
    plt.savefig(
        output_dir / "retrieval_effectiveness.png", dpi=300, bbox_inches="tight"
    )
    plt.close()


def generate_latex_table(data: Dict, output_dir: Path):
    """Generate LaTeX-ready table data."""
    strategies = data["strategies"]
    summary = data["summary"]

    table_rows = []

    for name, experiments in sorted(strategies.items()):
        if not isinstance(experiments, list):
            continue

        total = len(experiments)
        successful = sum(1 for exp in experiments if exp.get("success", False))
        success_rate = successful / total if total > 0 else 0

        times = [
            exp.get("retrieval", {}).get("execution_time_ms", 0)
            for exp in experiments
            if exp.get("success")
        ]
        avg_time = np.mean(times) if times else 0

        retrieval_counts = [
            exp.get("retrieval", {}).get("total_retrieved", 0)
            for exp in experiments
            if exp.get("success")
        ]
        avg_retrieval = np.mean(retrieval_counts) if retrieval_counts else 0

        avg_scores = [
            exp.get("retrieval", {}).get("avg_score", 0)
            for exp in experiments
            if exp.get("success")
        ]
        avg_score = np.mean(avg_scores) if avg_scores else 0

        table_rows.append(
            {
                "strategy": name,
                "total": total,
                "successful": successful,
                "success_rate": f"{success_rate:.1%}",
                "avg_time_ms": f"{avg_time:.1f}",
                "avg_retrieval": f"{avg_retrieval:.1f}",
                "avg_score": f"{avg_score:.3f}",
            }
        )

    # Sort by success rate
    table_rows.sort(key=lambda x: float(x["success_rate"].strip("%")), reverse=True)

    table_data = {
        "header": [
            "Strategy",
            "Total",
            "Success",
            "Rate",
            "Avg Time (ms)",
            "Avg Retrieved",
            "Avg Score",
        ],
        "rows": table_rows,
        "summary": summary,
    }

    with open(output_dir / "latex_table.json", "w") as f:
        json.dump(table_data, f, indent=2)

    # Generate LaTeX code
    latex_code = generate_latex_code(table_data)
    with open(output_dir / "retrieval_table.tex", "w") as f:
        f.write(latex_code)


def generate_latex_code(table_data: Dict) -> str:
    """Generate actual LaTeX table code."""
    latex = """\\begin{table}[htbp]
\\centering
\\caption{Retrieval Strategy Experiment Results}
\\label{tab:retrieval_strategies}
\\begin{tabular}{lcccccc}
\\toprule
\\textbf{Strategy} & \\textbf{Total} & \\textbf{Success} & \\textbf{Rate} & \\textbf{Avg Time} & \\textbf{Avg Retr.} & \\textbf{Avg Score} \\\\
\\midrule
"""

    for row in table_data["rows"]:
        strategy_name = row["strategy"].replace("_", r"\_")
        latex += f"{strategy_name} & {row['total']} & {row['successful']} & "
        latex += f"{row['success_rate']} & {row['avg_time_ms']} & {row['avg_retrieval']} & {row['avg_score']} \\\\\n"

    summary = table_data["summary"]
    latex += f"""\\midrule
\\textbf{{Total}} & {summary['total_experiments']} & {summary['successful']} & - & - & - \\\\
\\bottomrule
\\end{{tabular}}
\\end{{table}}
"""
    return latex


def create_comprehensive_summary(data: Dict, output_dir: Path):
    """Create a comprehensive 2x2 summary dashboard of key metrics."""
    strategies = data["strategies"]

    # Prepare data
    strategy_metrics = []
    for name, experiments in strategies.items():
        if not isinstance(experiments, list):
            continue

        total = len(experiments)
        successful = sum(1 for exp in experiments if exp.get("success", False))
        success_rate = successful / total if total > 0 else 0

        times = [
            exp.get("retrieval", {}).get("execution_time_ms", 0)
            for exp in experiments
            if exp.get("success")
        ]
        avg_time = np.mean(times) if times else 0

        scores = [
            exp.get("retrieval", {}).get("avg_score", 0)
            for exp in experiments
            if exp.get("success")
        ]
        avg_score = np.mean(scores) if scores else 0

        retrieval_counts = [
            exp.get("retrieval", {}).get("total_retrieved", 0)
            for exp in experiments
            if exp.get("success")
        ]
        avg_retrieval = np.mean(retrieval_counts) if retrieval_counts else 0

        strategy_metrics.append(
            {
                "name": name,
                "success_rate": success_rate,
                "avg_time": avg_time,
                "avg_score": avg_score,
                "avg_retrieval": avg_retrieval,
                "total": total,
                "successful": successful,
            }
        )

    # Create 2x2 subplot
    fig = plt.figure(figsize=(18, 14))
    gs = fig.add_gridspec(2, 2, hspace=0.3, wspace=0.3)

    # 1. Top-left: Success Rate Comparison
    ax1 = fig.add_subplot(gs[0, 0])
    sorted_by_success = sorted(
        strategy_metrics, key=lambda x: x["success_rate"], reverse=True
    )
    names = [s["name"].replace("_", " ") for s in sorted_by_success[:10]]
    rates = [s["success_rate"] for s in sorted_by_success[:10]]
    colors = plt.cm.RdYlGn(rates)
    bars1 = ax1.barh(names, rates, color=colors, alpha=0.8, edgecolor="black")
    ax1.set_xlabel("Success Rate", fontweight="bold")
    ax1.set_title("Top 10 Strategies by Success Rate", fontweight="bold", fontsize=12)
    ax1.set_xlim([0, 1.05])
    ax1.grid(axis="x", alpha=0.3)
    for i, (bar, rate) in enumerate(zip(bars1, rates)):
        ax1.text(
            rate,
            bar.get_y() + bar.get_height() / 2,
            f" {rate:.1%}",
            va="center",
            fontsize=9,
            fontweight="bold",
        )

    # 2. Top-right: Speed vs Quality
    ax2 = fig.add_subplot(gs[0, 1])
    for strategy in strategy_metrics:
        if strategy["success_rate"] > 0:
            ax2.scatter(
                strategy["avg_time"],
                strategy["avg_score"],
                s=strategy["avg_retrieval"] * 30,
                alpha=0.6,
                edgecolors="black",
                linewidth=1,
            )
    ax2.set_xlabel("Avg Time (ms)", fontweight="bold")
    ax2.set_ylabel("Avg Score", fontweight="bold")
    ax2.set_title(
        "Speed vs Quality Trade-off\n(bubble size = avg retrieved)",
        fontweight="bold",
        fontsize=12,
    )
    ax2.grid(True, alpha=0.3)

    # 3. Bottom-left: Time Distribution (Top 8)
    ax3 = fig.add_subplot(gs[1, 0])
    sorted_by_time = sorted(
        [s for s in strategy_metrics if s["success_rate"] > 0],
        key=lambda x: x["avg_time"],
    )[:8]
    time_names = [s["name"].replace("_", " ") for s in sorted_by_time]
    times = [s["avg_time"] for s in sorted_by_time]
    colors3 = plt.cm.viridis(np.linspace(0.2, 0.9, len(times)))
    bars3 = ax3.barh(time_names, times, color=colors3, alpha=0.8, edgecolor="black")
    ax3.set_xlabel("Avg Time (ms)", fontweight="bold")
    ax3.set_title("Fastest Strategies", fontweight="bold", fontsize=12)
    ax3.grid(axis="x", alpha=0.3)
    for bar, time in zip(bars3, times):
        ax3.text(
            time,
            bar.get_y() + bar.get_height() / 2,
            f" {time:.1f}ms",
            va="center",
            fontsize=9,
            fontweight="bold",
        )

    # 4. Bottom-right: Score Distribution (Top 8)
    ax4 = fig.add_subplot(gs[1, 1])
    sorted_by_score = sorted(
        [s for s in strategy_metrics if s["success_rate"] > 0],
        key=lambda x: x["avg_score"],
        reverse=True,
    )[:8]
    score_names = [s["name"].replace("_", " ") for s in sorted_by_score]
    scores = [s["avg_score"] for s in sorted_by_score]
    colors4 = plt.cm.plasma(np.linspace(0.2, 0.9, len(scores)))
    bars4 = ax4.barh(score_names, scores, color=colors4, alpha=0.8, edgecolor="black")
    ax4.set_xlabel("Avg Score", fontweight="bold")
    ax4.set_title("Highest Quality Strategies", fontweight="bold", fontsize=12)
    ax4.grid(axis="x", alpha=0.3)
    for bar, score in zip(bars4, scores):
        ax4.text(
            score,
            bar.get_y() + bar.get_height() / 2,
            f" {score:.3f}",
            va="center",
            fontsize=9,
            fontweight="bold",
        )

    fig.suptitle(
        "Retrieval Strategy Comprehensive Summary Dashboard",
        fontsize=16,
        fontweight="bold",
        y=0.98,
    )

    plt.savefig(output_dir / "comprehensive_summary.png", dpi=300, bbox_inches="tight")
    plt.close()


def main(run_folder_path: str):
    """Main execution function."""
    run_folder = Path(run_folder_path)

    if not run_folder.exists():
        print(f"Error: Run folder not found: {run_folder}")
        sys.exit(1)

    print("=" * 60)
    print("STEP 2: Retrieval Experiments Visualization")
    print("=" * 60)

    output_dir = run_folder / "artifacts" / "retrieval_experiments"
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"\nLoading data from: {run_folder}")
    data = load_retrieval_data(run_folder)
    print(
        f"✓ Loaded {data['summary']['total_experiments']} experiments across {len(data['strategies'])} strategies"
    )

    print("\nGenerating visualizations...")

    print("  • Creating comprehensive summary dashboard...")
    create_comprehensive_summary(data, output_dir)

    print("  • Creating strategy comparison chart...")
    create_strategy_comparison(data, output_dir)

    print("  • Creating radar plot...")
    create_radar_plot(data, output_dir)

    print("  • Creating modality breakdown...")
    create_modality_breakdown(data, output_dir)

    print("  • Creating time distribution plot...")
    create_time_distribution(data, output_dir)

    print("  • Creating node type distribution...")
    create_node_type_distribution(data, output_dir)

    print("  • Creating score vs time scatter plot...")
    create_score_vs_time_scatter(data, output_dir)

    print("  • Creating action designator heatmap...")
    create_action_designator_heatmap(data, output_dir)

    print("  • Creating retrieval effectiveness plot...")
    create_retrieval_effectiveness(data, output_dir)

    print("  • Generating LaTeX tables...")
    generate_latex_table(data, output_dir)

    print(f"\n✓ All visualizations saved to: {output_dir}")
    print("\nGenerated files:")
    for f in sorted(output_dir.iterdir()):
        print(f"  • {f.name}")

    print("\n" + "=" * 60)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python visualize_retrieval_experiments.py <run_folder_path>")
        sys.exit(1)

    main(sys.argv[1])
