"""
Metrics Visualization Module

Provides comprehensive visualization capabilities for pipeline metrics.
Creates plots, charts, and visual analyses for generation results.
"""

__author__ = ["Janne Elias Gorsolke"]

import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
import pandas as pd
from pathlib import Path
from typing import List, Dict, Any, Optional
from matplotlib.patches import Rectangle

# Configure style
sns.set_style("whitegrid")
plt.rcParams["figure.figsize"] = (12, 8)
plt.rcParams["font.size"] = 10


def create_all_visualizations(
    collector,  # PipelineMetricsCollector
    output_dir: Path,
) -> None:
    """
    Create comprehensive visualization suite for pipeline metrics.

    Args:
        collector: PipelineMetricsCollector with results
        output_dir: Directory to save visualizations
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f" Creating visualizations in {output_dir}")

    # Get data
    df = collector.to_dataframe()
    aggregate = collector.compute_aggregate_metrics()
    per_target = collector.compute_per_target_metrics()
    per_strategy = collector.compute_per_strategy_metrics()

    # Create plots
    plot_similarity_distribution(df, output_dir)
    plot_similarity_boxplots(df, output_dir)
    plot_per_target_performance(per_target, output_dir)
    plot_per_strategy_performance(per_strategy, output_dir)
    plot_correlation_heatmap(df, output_dir)
    plot_time_performance(df, output_dir)
    plot_quality_vs_speed_scatter(df, output_dir)

    if "source_name" in df.columns and df["source_name"].notna().any():
        plot_pairwise_heatmap(df, output_dir)

    # Create summary dashboard
    create_summary_dashboard(collector, output_dir)

    print(f" Visualizations saved to {output_dir}")


def plot_similarity_distribution(
    df: pd.DataFrame, output_dir: Path, figsize: tuple = (14, 10)
) -> None:
    """Plot distribution of similarity metrics."""
    fig, axes = plt.subplots(2, 2, figsize=figsize)

    # AST similarity histogram
    if "ast_similarity" in df.columns:
        axes[0, 0].hist(
            df["ast_similarity"],
            bins=30,
            alpha=0.7,
            color="steelblue",
            edgecolor="black",
        )
        axes[0, 0].axvline(
            df["ast_similarity"].mean(),
            color="red",
            linestyle="--",
            label=f'Mean: {df["ast_similarity"].mean():.3f}',
        )
        axes[0, 0].set_xlabel("AST Similarity")
        axes[0, 0].set_ylabel("Frequency")
        axes[0, 0].set_title("AST Similarity Distribution")
        axes[0, 0].legend()
        axes[0, 0].grid(True, alpha=0.3)

    # Character similarity histogram
    if "char_similarity" in df.columns:
        axes[0, 1].hist(
            df["char_similarity"],
            bins=30,
            alpha=0.7,
            color="forestgreen",
            edgecolor="black",
        )
        axes[0, 1].axvline(
            df["char_similarity"].mean(),
            color="red",
            linestyle="--",
            label=f'Mean: {df["char_similarity"].mean():.3f}',
        )
        axes[0, 1].set_xlabel("Character Similarity")
        axes[0, 1].set_ylabel("Frequency")
        axes[0, 1].set_title("Character Similarity Distribution")
        axes[0, 1].legend()
        axes[0, 1].grid(True, alpha=0.3)

    # Line match ratio histogram
    if "line_match_ratio" in df.columns:
        axes[1, 0].hist(
            df["line_match_ratio"], bins=30, alpha=0.7, color="coral", edgecolor="black"
        )
        axes[1, 0].axvline(
            df["line_match_ratio"].mean(),
            color="red",
            linestyle="--",
            label=f'Mean: {df["line_match_ratio"].mean():.3f}',
        )
        axes[1, 0].set_xlabel("Line Match Ratio")
        axes[1, 0].set_ylabel("Frequency")
        axes[1, 0].set_title("Line Match Ratio Distribution")
        axes[1, 0].legend()
        axes[1, 0].grid(True, alpha=0.3)

    # Syntactic correctness pie chart
    if "syntactically_correct" in df.columns:
        correct = df["syntactically_correct"].sum()
        incorrect = len(df) - correct
        colors = ["lightgreen", "lightcoral"]
        axes[1, 1].pie(
            [correct, incorrect],
            labels=["Correct", "Incorrect"],
            autopct="%1.1f%%",
            colors=colors,
            startangle=90,
        )
        axes[1, 1].set_title(f"Syntactic Correctness\n({correct}/{len(df)} correct)")

    plt.tight_layout()
    plt.savefig(
        output_dir / "similarity_distributions.png", dpi=300, bbox_inches="tight"
    )
    plt.close()


def plot_similarity_boxplots(
    df: pd.DataFrame, output_dir: Path, figsize: tuple = (12, 6)
) -> None:
    """Create boxplots for similarity metrics."""
    fig, axes = plt.subplots(1, 3, figsize=figsize)

    metrics = ["ast_similarity", "char_similarity", "line_match_ratio"]
    titles = ["AST Similarity", "Character Similarity", "Line Match Ratio"]
    colors = ["steelblue", "forestgreen", "coral"]

    for ax, metric, title, color in zip(axes, metrics, titles, colors):
        if metric in df.columns:
            bp = ax.boxplot(
                df[metric].dropna(),
                patch_artist=True,
                medianprops=dict(color="red", linewidth=2),
            )
            bp["boxes"][0].set_facecolor(color)
            bp["boxes"][0].set_alpha(0.7)

            ax.set_ylabel("Score")
            ax.set_title(title)
            ax.grid(True, alpha=0.3)
            ax.set_ylim([0, 1])

            # Add statistics text
            stats_text = f"Mean: {df[metric].mean():.3f}\n"
            stats_text += f"Median: {df[metric].median():.3f}\n"
            stats_text += f"Std: {df[metric].std():.3f}"
            ax.text(
                1.15,
                0.5,
                stats_text,
                transform=ax.transAxes,
                fontsize=9,
                verticalalignment="center",
                bbox=dict(boxstyle="round", facecolor="wheat", alpha=0.5),
            )

    plt.tight_layout()
    plt.savefig(output_dir / "similarity_boxplots.png", dpi=300, bbox_inches="tight")
    plt.close()


def plot_per_target_performance(
    per_target: Dict[str, Any],
    output_dir: Path,
    top_n: int = 15,
    figsize: tuple = (14, 8),
) -> None:
    """Plot performance by target ActionDesignator."""
    if not per_target:
        return

    # Sort by AST similarity
    sorted_targets = sorted(
        per_target.items(), key=lambda x: x[1].avg_ast_similarity, reverse=True
    )[:top_n]

    names = [name for name, _ in sorted_targets]
    ast_sims = [metrics.avg_ast_similarity for _, metrics in sorted_targets]
    char_sims = [metrics.avg_char_similarity for _, metrics in sorted_targets]
    syntax_rates = [metrics.syntactic_success_rate for _, metrics in sorted_targets]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=figsize)

    # Similarity comparison
    x = np.arange(len(names))
    width = 0.35

    ax1.bar(
        x - width / 2,
        ast_sims,
        width,
        label="AST Similarity",
        alpha=0.8,
        color="steelblue",
    )
    ax1.bar(
        x + width / 2,
        char_sims,
        width,
        label="Char Similarity",
        alpha=0.8,
        color="forestgreen",
    )

    ax1.set_ylabel("Similarity Score")
    ax1.set_title(f"Top {top_n} Targets by Performance")
    ax1.set_xticks(x)
    ax1.set_xticklabels(names, rotation=45, ha="right")
    ax1.legend()
    ax1.grid(True, alpha=0.3, axis="y")
    ax1.set_ylim([0, 1])

    # Syntactic success rate
    bars = ax2.bar(names, syntax_rates, color="coral", alpha=0.8)
    ax2.set_ylabel("Syntactic Success Rate")
    ax2.set_xlabel("Target ActionDesignator")
    ax2.set_title("Syntactic Correctness by Target")
    ax2.set_xticklabels(names, rotation=45, ha="right")
    ax2.grid(True, alpha=0.3, axis="y")
    ax2.set_ylim([0, 1])

    # Color bars by performance
    for bar, rate in zip(bars, syntax_rates):
        if rate >= 0.9:
            bar.set_color("lightgreen")
        elif rate >= 0.7:
            bar.set_color("gold")
        else:
            bar.set_color("lightcoral")

    plt.tight_layout()
    plt.savefig(output_dir / "per_target_performance.png", dpi=300, bbox_inches="tight")
    plt.close()


def plot_per_strategy_performance(
    per_strategy: Dict[str, Any], output_dir: Path, figsize: tuple = (12, 6)
) -> None:
    """Plot performance comparison across strategies."""
    if not per_strategy or len(per_strategy) < 2:
        return

    strategies = list(per_strategy.keys())
    ast_sims = [metrics.avg_ast_similarity for metrics in per_strategy.values()]
    char_sims = [metrics.avg_char_similarity for metrics in per_strategy.values()]
    syntax_rates = [metrics.syntactic_success_rate for metrics in per_strategy.values()]
    gen_times = [metrics.avg_generation_time_ms for metrics in per_strategy.values()]

    fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=figsize)

    # AST similarity
    ax1.bar(strategies, ast_sims, color="steelblue", alpha=0.8)
    ax1.set_ylabel("AST Similarity")
    ax1.set_title("AST Similarity by Strategy")
    ax1.set_ylim([0, 1])
    ax1.grid(True, alpha=0.3, axis="y")
    ax1.tick_params(axis="x", rotation=45)

    # Character similarity
    ax2.bar(strategies, char_sims, color="forestgreen", alpha=0.8)
    ax2.set_ylabel("Character Similarity")
    ax2.set_title("Character Similarity by Strategy")
    ax2.set_ylim([0, 1])
    ax2.grid(True, alpha=0.3, axis="y")
    ax2.tick_params(axis="x", rotation=45)

    # Syntactic correctness
    ax3.bar(strategies, syntax_rates, color="coral", alpha=0.8)
    ax3.set_ylabel("Syntactic Success Rate")
    ax3.set_title("Syntactic Correctness by Strategy")
    ax3.set_ylim([0, 1])
    ax3.grid(True, alpha=0.3, axis="y")
    ax3.tick_params(axis="x", rotation=45)

    # Generation time
    ax4.bar(strategies, gen_times, color="mediumpurple", alpha=0.8)
    ax4.set_ylabel("Time (ms)")
    ax4.set_title("Average Generation Time by Strategy")
    ax4.grid(True, alpha=0.3, axis="y")
    ax4.tick_params(axis="x", rotation=45)

    plt.tight_layout()
    plt.savefig(
        output_dir / "per_strategy_performance.png", dpi=300, bbox_inches="tight"
    )
    plt.close()


def plot_correlation_heatmap(
    df: pd.DataFrame, output_dir: Path, figsize: tuple = (10, 8)
) -> None:
    """Plot correlation heatmap of numeric metrics."""
    # Select numeric columns
    numeric_cols = df.select_dtypes(include=[np.number]).columns
    if len(numeric_cols) < 2:
        return

    corr_matrix = df[numeric_cols].corr()

    plt.figure(figsize=figsize)
    sns.heatmap(
        corr_matrix,
        annot=True,
        fmt=".2f",
        cmap="coolwarm",
        center=0,
        square=True,
        linewidths=1,
        cbar_kws={"shrink": 0.8},
    )
    plt.title("Correlation Matrix of Metrics")
    plt.tight_layout()
    plt.savefig(output_dir / "correlation_heatmap.png", dpi=300, bbox_inches="tight")
    plt.close()


def plot_time_performance(
    df: pd.DataFrame, output_dir: Path, figsize: tuple = (14, 6)
) -> None:
    """Plot time performance metrics."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=figsize)

    # Generation time distribution
    if "generation_time_ms" in df.columns:
        gen_times = df["generation_time_ms"].dropna()
        ax1.hist(gen_times, bins=30, alpha=0.7, color="mediumpurple", edgecolor="black")
        ax1.axvline(
            gen_times.mean(),
            color="red",
            linestyle="--",
            label=f"Mean: {gen_times.mean():.1f}ms",
        )
        ax1.set_xlabel("Generation Time (ms)")
        ax1.set_ylabel("Frequency")
        ax1.set_title("Generation Time Distribution")
        ax1.legend()
        ax1.grid(True, alpha=0.3)

    # Cumulative time
    if "generation_time_ms" in df.columns:
        cumulative_time = df["generation_time_ms"].cumsum() / 1000  # Convert to seconds
        ax2.plot(
            range(len(cumulative_time)),
            cumulative_time,
            color="mediumpurple",
            linewidth=2,
        )
        ax2.set_xlabel("Number of Generations")
        ax2.set_ylabel("Cumulative Time (s)")
        ax2.set_title("Cumulative Generation Time")
        ax2.grid(True, alpha=0.3)

        # Add total time annotation
        total_time = cumulative_time.iloc[-1]
        ax2.text(
            0.05,
            0.95,
            f"Total: {total_time:.1f}s",
            transform=ax2.transAxes,
            fontsize=12,
            verticalalignment="top",
            bbox=dict(boxstyle="round", facecolor="wheat", alpha=0.8),
        )

    plt.tight_layout()
    plt.savefig(output_dir / "time_performance.png", dpi=300, bbox_inches="tight")
    plt.close()


def plot_quality_vs_speed_scatter(
    df: pd.DataFrame, output_dir: Path, figsize: tuple = (10, 8)
) -> None:
    """Plot quality vs speed tradeoff."""
    if "ast_similarity" not in df.columns or "generation_time_ms" not in df.columns:
        return

    plt.figure(figsize=figsize)

    # Create scatter plot
    scatter = plt.scatter(
        df["generation_time_ms"],
        df["ast_similarity"],
        c=(
            df["syntactically_correct"]
            if "syntactically_correct" in df.columns
            else "steelblue"
        ),
        cmap="RdYlGn",
        alpha=0.6,
        s=100,
        edgecolors="black",
        linewidth=0.5,
    )

    plt.xlabel("Generation Time (ms)")
    plt.ylabel("AST Similarity")
    plt.title("Quality vs Speed Tradeoff")
    plt.grid(True, alpha=0.3)

    if "syntactically_correct" in df.columns:
        plt.colorbar(scatter, label="Syntactically Correct")

    # Add ideal region annotation
    ax = plt.gca()
    ideal_rect = Rectangle(
        (0, 0.8),
        df["generation_time_ms"].quantile(0.5),
        0.2,
        alpha=0.2,
        color="green",
        label="Ideal (Fast & Accurate)",
    )
    ax.add_patch(ideal_rect)
    plt.legend()

    plt.tight_layout()
    plt.savefig(output_dir / "quality_vs_speed.png", dpi=300, bbox_inches="tight")
    plt.close()


def plot_pairwise_heatmap(
    df: pd.DataFrame, output_dir: Path, figsize: tuple = (14, 12)
) -> None:
    """Plot pairwise source-target performance heatmap."""
    if "source_name" not in df.columns or "target_name" not in df.columns:
        return

    # Create pivot table
    pivot = df.pivot_table(
        values="ast_similarity",
        index="target_name",
        columns="source_name",
        aggfunc="mean",
    )

    plt.figure(figsize=figsize)
    sns.heatmap(
        pivot,
        annot=True,
        fmt=".2f",
        cmap="RdYlGn",
        center=0.5,
        vmin=0,
        vmax=1,
        linewidths=0.5,
        cbar_kws={"label": "AST Similarity"},
    )
    plt.title("OneShot Source-Target Performance")
    plt.xlabel("Source ActionDesignator")
    plt.ylabel("Target ActionDesignator")
    plt.tight_layout()
    plt.savefig(output_dir / "pairwise_heatmap.png", dpi=300, bbox_inches="tight")
    plt.close()


def create_summary_dashboard(
    collector, output_dir: Path, figsize: tuple = (16, 12)  # PipelineMetricsCollector
) -> None:
    """Create comprehensive summary dashboard."""
    aggregate = collector.compute_aggregate_metrics()
    df = collector.to_dataframe()

    fig = plt.figure(figsize=figsize)
    gs = fig.add_gridspec(3, 3, hspace=0.4, wspace=0.4)

    # Title
    fig.suptitle(
        f"{collector.pipeline_name} - Metrics Dashboard", fontsize=16, fontweight="bold"
    )

    # 1. Summary statistics (top left)
    ax1 = fig.add_subplot(gs[0, 0])
    ax1.axis("off")
    summary_text = f"""
    Total Generations: {aggregate.total_generations}
    Successful: {aggregate.successful_generations}
    Failed: {aggregate.failed_generations}

    Avg AST Similarity: {aggregate.avg_ast_similarity:.3f}
    Median AST Similarity: {aggregate.median_ast_similarity:.3f}
    Std AST Similarity: {aggregate.std_ast_similarity:.3f}

    Syntactic Success: {aggregate.syntactic_success_rate:.1%}
    Avg Gen Time: {aggregate.avg_generation_time_ms:.1f}ms
    Total Cost: ${aggregate.total_cost_usd:.4f}
    """
    ax1.text(
        0.1,
        0.5,
        summary_text,
        fontsize=10,
        family="monospace",
        verticalalignment="center",
        bbox=dict(boxstyle="round", facecolor="lightblue", alpha=0.5),
    )

    # 2. AST similarity distribution
    ax2 = fig.add_subplot(gs[0, 1:])
    if "ast_similarity" in df.columns:
        ax2.hist(
            df["ast_similarity"],
            bins=25,
            alpha=0.7,
            color="steelblue",
            edgecolor="black",
        )
        ax2.axvline(
            aggregate.avg_ast_similarity, color="red", linestyle="--", linewidth=2
        )
        ax2.set_xlabel("AST Similarity")
        ax2.set_ylabel("Count")
        ax2.set_title("AST Similarity Distribution")
        ax2.grid(True, alpha=0.3)

    # 3. Metric comparison bars
    ax3 = fig.add_subplot(gs[1, :])
    metrics_names = [
        "AST\nSimilarity",
        "Char\nSimilarity",
        "Line\nMatch",
        "Syntactic\nSuccess",
    ]
    metrics_values = [
        aggregate.avg_ast_similarity,
        aggregate.avg_char_similarity,
        aggregate.avg_line_match_ratio,
        aggregate.syntactic_success_rate,
    ]
    colors_bar = ["steelblue", "forestgreen", "coral", "mediumpurple"]
    bars = ax3.bar(metrics_names, metrics_values, color=colors_bar, alpha=0.8)
    ax3.set_ylabel("Score")
    ax3.set_title("Key Metrics Overview")
    ax3.set_ylim([0, 1])
    ax3.grid(True, alpha=0.3, axis="y")

    # Add value labels on bars
    for bar, value in zip(bars, metrics_values):
        height = bar.get_height()
        ax3.text(
            bar.get_x() + bar.get_width() / 2.0,
            height,
            f"{value:.3f}",
            ha="center",
            va="bottom",
            fontweight="bold",
        )

    # 4. Time performance
    ax4 = fig.add_subplot(gs[2, 0])
    if "generation_time_ms" in df.columns:
        ax4.boxplot(df["generation_time_ms"].dropna(), patch_artist=True)
        ax4.set_ylabel("Time (ms)")
        ax4.set_title("Generation Time")
        ax4.grid(True, alpha=0.3, axis="y")

    # 5. Quality distribution pie
    ax5 = fig.add_subplot(gs[2, 1])
    if "ast_similarity" in df.columns:
        excellent = (df["ast_similarity"] >= 0.9).sum()
        good = ((df["ast_similarity"] >= 0.7) & (df["ast_similarity"] < 0.9)).sum()
        moderate = ((df["ast_similarity"] >= 0.5) & (df["ast_similarity"] < 0.7)).sum()
        poor = (df["ast_similarity"] < 0.5).sum()

        sizes = [excellent, good, moderate, poor]
        labels = [
            f"Excellent\n(≥0.9)\n{excellent}",
            f"Good\n(0.7-0.9)\n{good}",
            f"Moderate\n(0.5-0.7)\n{moderate}",
            f"Poor\n(<0.5)\n{poor}",
        ]
        colors_pie = ["darkgreen", "lightgreen", "gold", "lightcoral"]

        ax5.pie(
            sizes, labels=labels, colors=colors_pie, autopct="%1.1f%%", startangle=90
        )
        ax5.set_title("Quality Distribution")

    # 6. Quartile ranges
    ax6 = fig.add_subplot(gs[2, 2])
    if aggregate.ast_similarity_quartiles:
        quartiles = [
            0,
            aggregate.ast_similarity_quartiles["q1"],
            aggregate.ast_similarity_quartiles["q2_median"],
            aggregate.ast_similarity_quartiles["q3"],
            aggregate.max_ast_similarity,
        ]
        ax6.barh(
            ["Min-Q1", "Q1-Q2", "Q2-Q3", "Q3-Max"],
            [q2 - q1 for q1, q2 in zip(quartiles[:-1], quartiles[1:])],
            left=quartiles[:-1],
            color=["lightcoral", "gold", "lightgreen", "darkgreen"],
            alpha=0.8,
        )
        ax6.set_xlabel("AST Similarity")
        ax6.set_title("Quartile Distribution")
        ax6.set_xlim([0, 1])
        ax6.grid(True, alpha=0.3, axis="x")

    plt.savefig(output_dir / "summary_dashboard.png", dpi=300, bbox_inches="tight")
    plt.close()


def compare_pipelines_visualization(
    comparison_data: Dict[str, Any], output_dir: Path, figsize: tuple = (14, 10)
) -> None:
    """Create comparison visualization for multiple pipelines."""
    output_dir.mkdir(parents=True, exist_ok=True)

    pipelines = list(comparison_data.keys())

    fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=figsize)

    # Extract metrics
    ast_sims = [data["avg_ast_similarity"] for data in comparison_data.values()]
    char_sims = [data["avg_char_similarity"] for data in comparison_data.values()]
    syntax_rates = [data["syntactic_success_rate"] for data in comparison_data.values()]
    gen_times = [data["avg_generation_time_ms"] for data in comparison_data.values()]

    # AST similarity comparison
    bars1 = ax1.bar(pipelines, ast_sims, color="steelblue", alpha=0.8)
    ax1.set_ylabel("AST Similarity")
    ax1.set_title("AST Similarity Comparison")
    ax1.set_ylim([0, 1])
    ax1.grid(True, alpha=0.3, axis="y")
    ax1.tick_params(axis="x", rotation=45)

    # Highlight best
    best_idx = ast_sims.index(max(ast_sims))
    bars1[best_idx].set_color("gold")

    # Character similarity comparison
    ax2.bar(pipelines, char_sims, color="forestgreen", alpha=0.8)
    ax2.set_ylabel("Character Similarity")
    ax2.set_title("Character Similarity Comparison")
    ax2.set_ylim([0, 1])
    ax2.grid(True, alpha=0.3, axis="y")
    ax2.tick_params(axis="x", rotation=45)

    # Syntactic success comparison
    ax3.bar(pipelines, syntax_rates, color="coral", alpha=0.8)
    ax3.set_ylabel("Syntactic Success Rate")
    ax3.set_title("Syntactic Correctness Comparison")
    ax3.set_ylim([0, 1])
    ax3.grid(True, alpha=0.3, axis="y")
    ax3.tick_params(axis="x", rotation=45)

    # Generation time comparison
    bars4 = ax4.bar(pipelines, gen_times, color="mediumpurple", alpha=0.8)
    ax4.set_ylabel("Time (ms)")
    ax4.set_title("Generation Time Comparison")
    ax4.grid(True, alpha=0.3, axis="y")
    ax4.tick_params(axis="x", rotation=45)

    # Highlight fastest
    fastest_idx = gen_times.index(min(gen_times))
    bars4[fastest_idx].set_color("lightgreen")

    plt.tight_layout()
    plt.savefig(output_dir / "pipeline_comparison.png", dpi=300, bbox_inches="tight")
    plt.close()

    print(f" Pipeline comparison visualization saved to {output_dir}")
