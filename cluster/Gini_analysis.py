"""
Analyze whether city clusters differ significantly on Gini coefficients across OD levels.

Inputs:
1. Cluster assignment file (default: kmeans 2 clusters).
2. Gini result files under VE/Gini_coefficient/results named as:
   city_flow_gini_flow_1OD.csv ... city_flow_gini_flow_10OD.csv

Outputs are written to cluster/cluster_result/gini_analysis by default.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Dict, List, Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

# Cluster display names for legends and optional reporting.
CLUSTER_LABEL_MAP = {
    0: "Demand-resilient Cities",
    1: "Demand-sensitive Cities",
}

# Keep colors fixed across all figures.
CLUSTER_COLOR_MAP = {
    0: "#1f77b4",
    1: "#d62728",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Test cluster-wise Gini differences and visualize OD trends with confidence intervals."
    )
    parser.add_argument(
        "--cluster-file",
        type=str,
        default=r"E:\PycharmProjects\NC_new\cluster\cluster_result\clustered_data_kmeans_2_clusters_ALL_SCENARIOS.xlsx",
        help="Path to cluster assignment xlsx file.",
    )
    parser.add_argument(
        "--gini-dir",
        type=str,
        default=r"E:\PycharmProjects\NC_new\VE\Gini_coefficient\results",
        help="Directory containing city_flow_gini_flow_<n>OD.csv files.",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=r"E:\PycharmProjects\NC_new\cluster\cluster_result\gini_analysis",
        help="Directory for output tables and figures.",
    )
    parser.add_argument(
        "--alpha",
        type=float,
        default=0.05,
        help="Significance level for hypothesis testing.",
    )
    return parser.parse_args()


def benjamini_hochberg(p_values: List[float]) -> List[float]:
    """Benjamini-Hochberg FDR correction."""
    p = np.asarray(p_values, dtype=float)
    n = p.size
    if n == 0:
        return []

    order = np.argsort(p)
    ranked = p[order]
    adjusted = np.empty(n, dtype=float)

    prev = 1.0
    for i in range(n - 1, -1, -1):
        rank = i + 1
        value = ranked[i] * n / rank
        prev = min(prev, value)
        adjusted[i] = prev

    out = np.empty(n, dtype=float)
    out[order] = np.clip(adjusted, 0.0, 1.0)
    return out.tolist()


def load_cluster_data(cluster_file: Path) -> pd.DataFrame:
    df = pd.read_excel(cluster_file)
    required = {"NO", "Cluster"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns in cluster file: {sorted(missing)}")

    cluster_df = df.copy()
    cluster_df = cluster_df.rename(columns={"NO": "city_id", "Cluster": "cluster"})
    cluster_df["city_id"] = pd.to_numeric(cluster_df["city_id"], errors="coerce").astype("Int64")
    cluster_df["cluster"] = pd.to_numeric(cluster_df["cluster"], errors="coerce").astype("Int64")
    cluster_df = cluster_df.dropna(subset=["city_id", "cluster"]).copy()
    cluster_df["city_id"] = cluster_df["city_id"].astype(int)
    cluster_df["cluster"] = cluster_df["cluster"].astype(int)
    return cluster_df


def load_emissions_long(cluster_df: pd.DataFrame) -> pd.DataFrame:
    """Extract OD-wise normalized emissions from the cluster table into long format."""
    rows: List[pd.DataFrame] = []

    for od in range(1, 11):
        col = "Normalized carbon emissions_OD" if od == 1 else f"Normalized carbon emissions_{od}OD"
        if col not in cluster_df.columns:
            raise ValueError(f"Missing emissions column in cluster file: {col}")

        cur = cluster_df[["city_id", col]].copy()
        cur = cur.rename(columns={col: "normalized_emissions"})
        cur["od"] = od
        rows.append(cur)

    out = pd.concat(rows, ignore_index=True)
    out["normalized_emissions"] = pd.to_numeric(out["normalized_emissions"], errors="coerce")
    out = out.dropna(subset=["normalized_emissions"]).copy()
    return out


def load_gini_long(gini_dir: Path) -> pd.DataFrame:
    rows: List[pd.DataFrame] = []
    for od in range(1, 11):
        file_path = gini_dir / f"city_flow_gini_flow_{od}OD.csv"
        if not file_path.exists():
            raise FileNotFoundError(f"Gini file not found: {file_path}")

        df = pd.read_csv(file_path)
        if "city_id" not in df.columns or "gini" not in df.columns:
            raise ValueError(f"Invalid gini file columns in {file_path}")

        cur = df[["city_id", "gini"]].copy()
        cur["od"] = od
        rows.append(cur)

    out = pd.concat(rows, ignore_index=True)
    out["city_id"] = pd.to_numeric(out["city_id"], errors="coerce")
    out["gini"] = pd.to_numeric(out["gini"], errors="coerce")
    out = out.dropna(subset=["city_id", "gini"]).copy()
    out["city_id"] = out["city_id"].astype(int)
    return out


def compute_summary_stats(data: pd.DataFrame) -> pd.DataFrame:
    grouped = data.groupby(["od", "cluster"])["gini"]
    summary = grouped.agg(["count", "mean", "std"]).reset_index()
    summary["se"] = summary["std"] / np.sqrt(summary["count"])
    z = 1.96
    summary["ci_low"] = summary["mean"] - z * summary["se"]
    summary["ci_high"] = summary["mean"] + z * summary["se"]
    return summary


def cohen_d(x: np.ndarray, y: np.ndarray) -> float:
    """Cohen's d for two independent samples."""
    nx, ny = len(x), len(y)
    if nx < 2 or ny < 2:
        return np.nan

    sx = np.var(x, ddof=1)
    sy = np.var(y, ddof=1)
    pooled = ((nx - 1) * sx + (ny - 1) * sy) / (nx + ny - 2)
    if pooled <= 0:
        return np.nan
    return (np.mean(x) - np.mean(y)) / np.sqrt(pooled)


def run_hypothesis_tests(data: pd.DataFrame, alpha: float) -> pd.DataFrame:
    clusters = sorted(data["cluster"].unique().tolist())
    if len(clusters) != 2:
        raise ValueError(
            f"Current script expects exactly 2 clusters for pairwise testing, got {len(clusters)} clusters: {clusters}"
        )

    c0, c1 = clusters[0], clusters[1]
    test_rows: List[Dict[str, float]] = []

    for od in sorted(data["od"].unique().tolist()):
        subset = data[data["od"] == od]
        x = subset[subset["cluster"] == c0]["gini"].dropna().to_numpy(dtype=float)
        y = subset[subset["cluster"] == c1]["gini"].dropna().to_numpy(dtype=float)

        if len(x) < 2 or len(y) < 2:
            test_rows.append(
                {
                    "od": od,
                    "cluster_a": c0,
                    "cluster_b": c1,
                    "n_a": len(x),
                    "n_b": len(y),
                    "mean_a": np.mean(x) if len(x) else np.nan,
                    "mean_b": np.mean(y) if len(y) else np.nan,
                    "diff_mean_a_minus_b": np.mean(x) - np.mean(y) if len(x) and len(y) else np.nan,
                    "welch_t_stat": np.nan,
                    "welch_t_p": np.nan,
                    "mannwhitney_u_stat": np.nan,
                    "mannwhitney_u_p": np.nan,
                    "cohen_d": np.nan,
                }
            )
            continue

        welch = stats.ttest_ind(x, y, equal_var=False, nan_policy="omit")
        mwu = stats.mannwhitneyu(x, y, alternative="two-sided")

        test_rows.append(
            {
                "od": od,
                "cluster_a": c0,
                "cluster_b": c1,
                "n_a": len(x),
                "n_b": len(y),
                "mean_a": float(np.mean(x)),
                "mean_b": float(np.mean(y)),
                "diff_mean_a_minus_b": float(np.mean(x) - np.mean(y)),
                "welch_t_stat": float(welch.statistic),
                "welch_t_p": float(welch.pvalue),
                "mannwhitney_u_stat": float(mwu.statistic),
                "mannwhitney_u_p": float(mwu.pvalue),
                "cohen_d": float(cohen_d(x, y)),
            }
        )

    test_df = pd.DataFrame(test_rows).sort_values("od").reset_index(drop=True)
    test_df["welch_t_p_fdr_bh"] = benjamini_hochberg(test_df["welch_t_p"].fillna(1.0).tolist())
    test_df["mannwhitney_u_p_fdr_bh"] = benjamini_hochberg(test_df["mannwhitney_u_p"].fillna(1.0).tolist())
    test_df["welch_significant"] = test_df["welch_t_p_fdr_bh"] < alpha
    test_df["mannwhitney_significant"] = test_df["mannwhitney_u_p_fdr_bh"] < alpha
    return test_df


def plot_od_trends(summary: pd.DataFrame, output_path: Path) -> None:
    plt.figure(figsize=(10, 6), dpi=140)

    for cluster_id in sorted(summary["cluster"].unique().tolist()):
        sub = summary[summary["cluster"] == cluster_id].sort_values("od")
        x = sub["od"].to_numpy(dtype=float)
        y = sub["mean"].to_numpy(dtype=float)
        y_low = sub["ci_low"].to_numpy(dtype=float)
        y_high = sub["ci_high"].to_numpy(dtype=float)
        label = CLUSTER_LABEL_MAP.get(cluster_id, f"Cluster {cluster_id}")
        color = CLUSTER_COLOR_MAP.get(cluster_id, None)

        plt.plot(x, y, marker="o", linewidth=2, label=label, color=color)
        plt.fill_between(x, y_low, y_high, alpha=0.2, color=color)

    plt.xticks(range(1, 11), [f"{i}OD" for i in range(1, 11)])
    plt.xlabel("OD Intensity")
    plt.ylabel("Gini Coefficient")
    plt.title("Cluster-wise Gini Trends Across OD Levels (95% CI)")
    plt.grid(alpha=0.25, linestyle="--")
    plt.legend()
    plt.tight_layout()
    plt.savefig(output_path, bbox_inches="tight")
    plt.close()


def plot_simple_scatter_by_od(data: pd.DataFrame, output_dir: Path) -> None:
    """Create 10 simple scatter plots: x=gini, y=normalized emissions, one plot per OD."""
    for od in range(1, 11):
        sub = data[data["od"] == od].copy()
        if sub.empty:
            continue

        plt.figure(figsize=(7, 5), dpi=140)
        for cluster_id in sorted(sub["cluster"].unique().tolist()):
            cur = sub[sub["cluster"] == cluster_id]
            label = CLUSTER_LABEL_MAP.get(cluster_id, f"Cluster {cluster_id}")
            color = CLUSTER_COLOR_MAP.get(cluster_id, None)
            plt.scatter(
                cur["gini"],
                cur["normalized_emissions"],
                s=36,
                alpha=0.8,
                color=color,
                edgecolors="white",
                linewidths=0.5,
                label=label,
            )

        plt.xlabel("Gini Coefficient")
        plt.ylabel("Normalized emissions")
        plt.title(f"Gini vs Normalized Emissions ({od}OD)")
        plt.grid(alpha=0.25, linestyle="--")
        plt.legend(frameon=True)
        plt.tight_layout()
        plt.savefig(output_dir / f"gini_vs_normalized_emissions_{od}OD.png", bbox_inches="tight")
        plt.close()


def main() -> None:
    args = parse_args()

    cluster_file = Path(args.cluster_file)
    gini_dir = Path(args.gini_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    cluster_df = load_cluster_data(cluster_file)
    gini_df = load_gini_long(gini_dir)
    emission_df = load_emissions_long(cluster_df)

    cluster_meta = cluster_df[["city_id", "City", "Country", "cluster"]].copy()
    merged = cluster_meta.merge(gini_df, on="city_id", how="inner")
    merged = merged.merge(emission_df, on=["city_id", "od"], how="left")
    merged = merged.dropna(subset=["normalized_emissions", "gini"]).copy()

    merged.to_csv(output_dir / "merged_cluster_gini_long.csv", index=False, encoding="utf-8-sig")

    summary = compute_summary_stats(merged)
    summary.to_csv(output_dir / "gini_summary_by_cluster_od.csv", index=False, encoding="utf-8-sig")

    test_df = run_hypothesis_tests(merged, alpha=args.alpha)
    test_df.to_csv(output_dir / "gini_hypothesis_tests_by_od.csv", index=False, encoding="utf-8-sig")

    plot_od_trends(summary, output_dir / "gini_trend_with_ci.png")
    plot_simple_scatter_by_od(merged, output_dir)

    significant_welch = int(test_df["welch_significant"].sum())
    significant_mwu = int(test_df["mannwhitney_significant"].sum())
    print(f"Done. Rows analyzed: {len(merged)}")
    print(f"Welch significant ODs (FDR<{args.alpha}): {significant_welch}/10")
    print(f"Mann-Whitney significant ODs (FDR<{args.alpha}): {significant_mwu}/10")
    print(f"Output directory: {output_dir}")


if __name__ == "__main__":
    main()
