from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.lines import Line2D
from scipy.stats import fisher_exact, mannwhitneyu


GROUPS = ["Global North", "Global South"]
GROUP_COLORS = {"Global North": "#725A9E", "Global South": "#D9953F"}
GROUP_LIGHT = {"Global North": "#E8E2F0", "Global South": "#F7E3C7"}
SENSITIVE_COLOR = "#C87973"
RESILIENT_COLOR = "#86AFC7"
INK = "#25282B"
MUTED = "#6A6F73"
GRID = "#D9DCDE"
WHITE = "#FFFFFF"
OD_VALUES = np.arange(1, 11)
STRATEGIES = {
    "modified_capacity": "Road capacity",
    "modified_speed_limit": "Speed limit",
    "modified_degree": "Average degree",
    "modified_density": "Density",
}
STRATEGY_ORDER = ["Road capacity", "Speed limit", "Average degree", "Density"]


def configure_style() -> None:
    mpl.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
            "font.size": 8.5,
            "axes.labelsize": 9,
            "axes.titlesize": 10,
            "xtick.labelsize": 7.5,
            "ytick.labelsize": 7.5,
            "axes.edgecolor": INK,
            "axes.linewidth": 0.8,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "svg.fonttype": "none",
            "pdf.fonttype": 42,
        }
    )


def fdr_bh(values: np.ndarray) -> np.ndarray:
    p = np.asarray(values, dtype=float)
    order = np.argsort(p)
    ranked = p[order]
    adjusted = ranked * len(p) / np.arange(1, len(p) + 1)
    adjusted = np.minimum.accumulate(adjusted[::-1])[::-1]
    result = np.empty_like(adjusted)
    result[order] = np.clip(adjusted, 0, 1)
    return result


def rank_biserial(north: np.ndarray, south: np.ndarray) -> tuple[float, float]:
    test = mannwhitneyu(north, south, alternative="two-sided", method="asymptotic")
    effect = 2 * float(test.statistic) / (len(north) * len(south)) - 1
    return effect, float(test.pvalue)


def bootstrap_rank_biserial(
    north: np.ndarray,
    south: np.ndarray,
    rng: np.random.Generator,
    iterations: int = 2500,
) -> tuple[float, float]:
    estimates = np.empty(iterations)
    for index in range(iterations):
        a = rng.choice(north, len(north), replace=True)
        b = rng.choice(south, len(south), replace=True)
        estimates[index], _ = rank_biserial(a, b)
    low, high = np.quantile(estimates, [0.025, 0.975])
    return float(low), float(high)


def wilson_interval(successes: int, total: int, z: float = 1.959964) -> tuple[float, float]:
    proportion = successes / total
    denominator = 1 + z * z / total
    centre = (proportion + z * z / (2 * total)) / denominator
    half = z * np.sqrt(proportion * (1 - proportion) / total + z * z / (4 * total * total)) / denominator
    return 100 * (centre - half), 100 * (centre + half)


def metadata_path(project_root: Path) -> Path:
    matches = sorted((project_root / "figures_2_to_5_archive" / "data").glob("*0307.xlsx"))
    if not matches:
        raise FileNotFoundError("No *0307.xlsx metadata file found")
    return matches[0]


def assign_economic_group(frame: pd.DataFrame) -> pd.Series:
    developed = (frame["Continent"] == "Europe") | frame["Country"].isin(
        ["United States", "Canada", "Japan", "South Korea", "Australia", "New Zealand"]
    )
    return pd.Series(np.where(developed, "Global North", "Global South"), index=frame.index)


def load_metadata(project_root: Path) -> pd.DataFrame:
    frame = pd.read_excel(metadata_path(project_root), sheet_name="Sheet3")
    frame["Economic group"] = assign_economic_group(frame)
    frame["Response class"] = frame["kind"].astype(str).str.strip().str.lower().map(
        {"sensitive": "Demand-sensitive", "resilient": "Demand-resilient"}
    )
    return frame


def load_emission_statistics(project_root: Path) -> pd.DataFrame:
    path = (
        project_root
        / "figures"
        / "visualizers_new"
        / "figure6_global_north_south"
        / "figure6bc_emission_statistics.csv"
    )
    return pd.read_csv(path)


def load_shap_shares(project_root: Path, metadata: pd.DataFrame) -> pd.DataFrame:
    path = (
        project_root
        / "figures"
        / "visualizers_new"
        / "shap"
        / "shap_beeswarm_1-10OD_source.csv"
    )
    raw = pd.read_csv(path)
    features = ["Average capacity", "Average speed limit", "Density", "Average degree"]
    columns = [f"SHAP::{feature}" for feature in features]
    absolute = raw[columns].abs()
    total = absolute.sum(axis=1).replace(0, np.nan)
    raw["Topological SHAP share"] = absolute[["SHAP::Density", "SHAP::Average degree"]].sum(axis=1) / total * 100
    shares = raw.groupby(["NO", "City", "OD"], as_index=False)["Topological SHAP share"].mean()
    return shares.merge(
        metadata[["NO", "Economic group"]], on="NO", how="left", validate="many_to_one"
    )


def shap_statistics(shares: pd.DataFrame) -> pd.DataFrame:
    rng = np.random.default_rng(20260913)
    rows = []
    for od in OD_VALUES:
        subset = shares[shares["OD"] == od]
        north = subset.loc[subset["Economic group"] == "Global North", "Topological SHAP share"].to_numpy()
        south = subset.loc[subset["Economic group"] == "Global South", "Topological SHAP share"].to_numpy()
        effect, p_value = rank_biserial(north, south)
        low, high = bootstrap_rank_biserial(north, south, rng)
        rows.append(
            {
                "OD": od,
                "North median": np.median(north),
                "South median": np.median(south),
                "Median gap (pp)": np.median(north) - np.median(south),
                "Rank-biserial correlation": effect,
                "CI low": low,
                "CI high": high,
                "P value": p_value,
            }
        )
    result = pd.DataFrame(rows)
    result["FDR P value"] = fdr_bh(result["P value"].to_numpy())
    return result


def panel_label(ax: plt.Axes, label: str) -> None:
    ax.text(-0.14, 1.08, label, transform=ax.transAxes, fontsize=12, fontweight="bold", va="top")


def draw_forest(ax: plt.Axes, stats: pd.DataFrame, title: str) -> None:
    y = np.arange(len(stats))[::-1]
    effect = stats["Rank-biserial correlation"].to_numpy()
    low = stats["CI low"].to_numpy()
    high = stats["CI high"].to_numpy()
    colors = [GROUP_COLORS["Global North"] if value >= 0 else GROUP_COLORS["Global South"] for value in effect]
    ax.axvline(0, color=INK, linewidth=0.9)
    for yi, value, lo, hi, color in zip(y, effect, low, high, colors):
        ax.plot([lo, hi], [yi, yi], color=color, linewidth=1.5)
        ax.scatter(value, yi, s=28, color=color, edgecolor=WHITE, linewidth=0.7, zorder=3)
    ax.set_yticks(y)
    ax.set_yticklabels([f"{int(value)}x" for value in stats["OD"]])
    ax.set_xlim(-0.35, 0.70)
    ax.set_xlabel("Rank-biserial correlation  (South higher  <-  0  ->  North higher)")
    ax.set_title(title, loc="left", fontweight="bold")
    ax.grid(axis="x", color=GRID, linewidth=0.6)
    for yi, q_value in zip(y, stats["FDR P value"]):
        ax.text(0.68, yi, f"q={q_value:.3f}", ha="right", va="center", fontsize=6.6, color=MUTED)


def plot_fragility_and_attribution(
    metadata: pd.DataFrame,
    emission_stats: pd.DataFrame,
    shares: pd.DataFrame,
    shap_stats: pd.DataFrame,
    output_dir: Path,
) -> None:
    fig = plt.figure(figsize=(11.5, 7.2))
    grid = fig.add_gridspec(2, 2, width_ratios=[0.92, 1.08], hspace=0.34, wspace=0.30)
    ax_a = fig.add_subplot(grid[0, 0])
    ax_b = fig.add_subplot(grid[0, 1])
    ax_c = fig.add_subplot(grid[1, 0])
    ax_d = fig.add_subplot(grid[1, 1])

    rows = []
    selections = [
        ("All cities", metadata),
        ("Global North", metadata[metadata["Economic group"] == "Global North"]),
        ("Global South", metadata[metadata["Economic group"] == "Global South"]),
    ]
    for label, subset in selections:
        sensitive = int((subset["Response class"] == "Demand-sensitive").sum())
        total = len(subset)
        low, high = wilson_interval(sensitive, total)
        rows.append({"Group": label, "Sensitive": sensitive, "Resilient": total - sensitive, "Total": total, "Percent": sensitive / total * 100, "CI low": low, "CI high": high})
    fragility = pd.DataFrame(rows)
    y = np.arange(len(fragility))[::-1]
    ax_a.barh(y, fragility["Percent"], color=SENSITIVE_COLOR, height=0.54, label="Demand-sensitive")
    ax_a.barh(y, 100 - fragility["Percent"], left=fragility["Percent"], color=RESILIENT_COLOR, height=0.54, label="Demand-resilient")
    ax_a.errorbar(fragility["Percent"], y, xerr=[fragility["Percent"] - fragility["CI low"], fragility["CI high"] - fragility["Percent"]], fmt="none", ecolor=INK, elinewidth=1.0, capsize=3)
    for yi, row in zip(y, fragility.itertuples(index=False)):
        ax_a.text(row.Percent / 2, yi, f"{row.Sensitive}/{row.Total}\n{row.Percent:.1f}%", ha="center", va="center", color=WHITE, fontsize=7.5, fontweight="bold")
        ax_a.text(row.Percent + (100 - row.Percent) / 2, yi, f"{row.Resilient}/{row.Total}", ha="center", va="center", color=INK, fontsize=7.2)
    table = [[76, 12], [28, 24]]
    odds_ratio, fisher_p = fisher_exact(table, alternative="two-sided")
    ax_a.set_yticks(y)
    ax_a.set_yticklabels(fragility["Group"])
    ax_a.set_xlim(0, 100)
    ax_a.set_ylim(-0.6, 2.85)
    ax_a.set_xlabel("Share of cities (%)")
    ax_a.set_title("Prevalence of transportation fragility", loc="left", fontweight="bold")
    ax_a.grid(axis="x", color=GRID, linewidth=0.6)
    ax_a.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, 0.995), ncol=2, fontsize=7.2)
    ax_a.text(0.0, -0.23, f"North-South odds ratio = {odds_ratio:.2f}; Fisher's exact P = {fisher_p:.2e}", transform=ax_a.transAxes, fontsize=7.2, color=MUTED)

    draw_forest(ax_b, emission_stats, "Demand-dependent emissions contrast")

    selected_ods = [1, 5, 10]
    positions = []
    tick_positions = []
    for od_index, od in enumerate(selected_ods):
        centre = od_index * 3.0
        tick_positions.append(centre)
        for group_index, group in enumerate(GROUPS):
            values = shares.loc[(shares["OD"] == od) & (shares["Economic group"] == group), "Topological SHAP share"].dropna().to_numpy()
            position = centre + (-0.38 if group_index == 0 else 0.38)
            positions.append(position)
            violin = ax_c.violinplot(values, positions=[position], widths=0.62, showextrema=False)
            for body in violin["bodies"]:
                body.set_facecolor(GROUP_COLORS[group])
                body.set_edgecolor(GROUP_COLORS[group])
                body.set_alpha(0.34)
            q1, median, q3 = np.quantile(values, [0.25, 0.5, 0.75])
            ax_c.plot([position, position], [q1, q3], color=GROUP_COLORS[group], linewidth=3.2, solid_capstyle="round")
            ax_c.scatter(position, median, s=28, color=WHITE, edgecolor=GROUP_COLORS[group], linewidth=1.2, zorder=3)
    ax_c.set_xticks(tick_positions)
    ax_c.set_xticklabels([f"{od}x" for od in selected_ods])
    ax_c.set_ylabel("Topological SHAP share (%)")
    ax_c.set_xlabel("OD-demand intensity")
    ax_c.set_title("City-level attribution distributions", loc="left", fontweight="bold")
    ax_c.grid(axis="y", color=GRID, linewidth=0.6)
    ax_c.legend(
        handles=[Line2D([0], [0], marker="o", color="none", markerfacecolor=GROUP_COLORS[group], markeredgecolor="none", label=group) for group in GROUPS],
        frameon=False,
        loc="upper left",
        ncol=2,
        fontsize=7.2,
    )

    draw_forest(ax_d, shap_stats, "Topological-attribution contrast")
    panel_label(ax_a, "a")
    panel_label(ax_b, "b")
    panel_label(ax_c, "c")
    panel_label(ax_d, "d")
    fig.suptitle("Global North-South transportation fragility and attribution robustness", y=0.995, fontsize=13, fontweight="bold")
    fig.subplots_adjust(left=0.09, right=0.985, top=0.90, bottom=0.10)

    output_dir.mkdir(parents=True, exist_ok=True)
    fragility.to_csv(output_dir / "S12_fragility_source.csv", index=False, encoding="utf-8-sig")
    shap_stats.to_csv(output_dir / "S12_shap_statistics.csv", index=False, encoding="utf-8-sig")
    shares.to_csv(output_dir / "S12_shap_source.csv", index=False, encoding="utf-8-sig")
    for suffix, kwargs in [("png", {"dpi": 320}), ("svg", {})]:
        fig.savefig(output_dir / f"Supplementary_Figure_12.{suffix}", bbox_inches="tight", facecolor="white", **kwargs)
    plt.close(fig)


def workbook_ids(frame: pd.DataFrame) -> pd.Series:
    return frame["City"].astype(str).str.extract(r"^(\d+)")[0].astype(int)


def load_interventions(project_root: Path, metadata: pd.DataFrame) -> pd.DataFrame:
    sensitive_ids = set(metadata.loc[metadata["Response class"] == "Demand-sensitive", "NO"].astype(int))
    rows = []
    for magnitude in (10, 20):
        root = project_root / "carbon_emission_cal" / "output" / f"revise_{magnitude}pct"
        original = pd.read_excel(root / "analysis_original.xlsx", sheet_name="Sheet1")
        original["NO"] = workbook_ids(original)
        for seed in range(1, 11):
            seed_name = f"neighbor_seed_{seed:02d}"
            for code, label in STRATEGIES.items():
                modified = pd.read_excel(root / seed_name / f"analysis_{code}.xlsx", sheet_name="Sheet1")
                modified["NO"] = workbook_ids(modified)
                merged = original.merge(modified, on="NO", suffixes=("_original", "_modified"), validate="one_to_one")
                for od in OD_VALUES:
                    base = merged[f"Normalized_{od}OD_original"]
                    changed = merged[f"Normalized_{od}OD_modified"]
                    rows.append(pd.DataFrame({"NO": merged["NO"], "Magnitude": magnitude, "Seed": seed, "OD": od, "Strategy": label, "Reduction (%)": (base - changed) / base * 100}))
    raw = pd.concat(rows, ignore_index=True)
    raw = raw[raw["NO"].isin(sensitive_ids)]
    city_medians = raw.groupby(["NO", "Magnitude", "OD", "Strategy"], as_index=False)["Reduction (%)"].median()
    return city_medians.merge(metadata[["NO", "Economic group"]], on="NO", how="left", validate="many_to_one")


def intervention_statistics(data: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (magnitude, strategy, od), subset in data.groupby(["Magnitude", "Strategy", "OD"], sort=False):
        north = subset.loc[subset["Economic group"] == "Global North", "Reduction (%)"].to_numpy()
        south = subset.loc[subset["Economic group"] == "Global South", "Reduction (%)"].to_numpy()
        effect, p_value = rank_biserial(north, south)
        rows.append({"Magnitude": magnitude, "Strategy": strategy, "OD": od, "North median": np.median(north), "South median": np.median(south), "Median gap (%)": np.median(north) - np.median(south), "Rank-biserial correlation": effect, "P value": p_value})
    result = pd.DataFrame(rows)
    result["FDR P value"] = np.nan
    for magnitude in (10, 20):
        mask = result["Magnitude"] == magnitude
        result.loc[mask, "FDR P value"] = fdr_bh(result.loc[mask, "P value"].to_numpy())
    return result


def plot_intervention_robustness(data: pd.DataFrame, stats: pd.DataFrame, output_dir: Path) -> None:
    fig = plt.figure(figsize=(12.2, 8.1))
    grid = fig.add_gridspec(3, 4, height_ratios=[1.0, 1.0, 0.78], hspace=0.38, wspace=0.18)
    axes = {}
    for row, magnitude in enumerate((10, 20)):
        for column, strategy in enumerate(STRATEGY_ORDER):
            ax = fig.add_subplot(grid[row, column])
            axes[(magnitude, strategy)] = ax
            subset = data[(data["Magnitude"] == magnitude) & (data["Strategy"] == strategy)]
            for group in GROUPS:
                group_data = subset[subset["Economic group"] == group]
                summary = group_data.groupby("OD")["Reduction (%)"].quantile([0.25, 0.5, 0.75]).unstack()
                x = summary.index.to_numpy()
                ax.fill_between(x, summary[0.25].to_numpy(), summary[0.75].to_numpy(), color=GROUP_LIGHT[group], alpha=0.72, linewidth=0)
                ax.plot(x, summary[0.5].to_numpy(), color=GROUP_COLORS[group], linewidth=1.8, marker="o", markersize=3.0)
            ax.axhline(0, color=INK, linewidth=0.75)
            ax.set_xlim(1, 10)
            ax.set_xticks([1, 5, 10])
            ax.set_xticklabels(["1x", "5x", "10x"])
            ax.grid(axis="y", color=GRID, linewidth=0.55)
            if row == 1:
                ax.set_xlabel("OD-demand intensity")
            if column == 0:
                ax.set_ylabel(f"{magnitude}% intervention\nEmission reduction (%)")
            else:
                ax.set_ylabel("")
            if row == 0:
                ax.set_title(strategy, fontweight="bold")
    panel_label(axes[(10, "Road capacity")], "a")
    panel_label(axes[(20, "Road capacity")], "b")

    cmap = LinearSegmentedColormap.from_list("north_south", [GROUP_COLORS["Global South"], "#F7F6F2", GROUP_COLORS["Global North"]])
    norm = TwoSlopeNorm(vmin=-0.45, vcenter=0, vmax=0.45)
    heat_axes = []
    for index, magnitude in enumerate((10, 20)):
        ax = fig.add_subplot(grid[2, index * 2 : index * 2 + 2])
        heat_axes.append(ax)
        subset = stats[stats["Magnitude"] == magnitude]
        matrix = subset.pivot(index="Strategy", columns="OD", values="Rank-biserial correlation").reindex(STRATEGY_ORDER)
        q_matrix = subset.pivot(index="Strategy", columns="OD", values="FDR P value").reindex(STRATEGY_ORDER)
        image = ax.imshow(matrix.to_numpy(), cmap=cmap, norm=norm, aspect="auto")
        ax.set_xticks(range(10))
        ax.set_xticklabels([f"{od}x" for od in OD_VALUES])
        ax.set_yticks(range(4))
        ax.set_yticklabels(STRATEGY_ORDER if index == 0 else [])
        if index == 1:
            ax.tick_params(axis="y", length=0)
        ax.set_xlabel("OD-demand intensity")
        ax.set_title(f"{magnitude}%: North-South effect size", loc="left", fontweight="bold")
        for row in range(4):
            for column in range(10):
                value = matrix.iloc[row, column]
                label = f"{value:+.2f}"
                if q_matrix.iloc[row, column] < 0.05:
                    label += "*"
                ax.text(column, row, label, ha="center", va="center", fontsize=5.8, color=INK)
        ax.set_xticks(np.arange(-0.5, 10, 1), minor=True)
        ax.set_yticks(np.arange(-0.5, 4, 1), minor=True)
        ax.grid(which="minor", color=WHITE, linewidth=1.0)
        ax.tick_params(which="minor", bottom=False, left=False)
        for spine in ax.spines.values():
            spine.set_visible(False)
    panel_label(heat_axes[0], "c")
    panel_label(heat_axes[1], "d")
    colorbar_ax = fig.add_axes([0.91, 0.085, 0.012, 0.19])
    colorbar = fig.colorbar(image, cax=colorbar_ax)
    colorbar.set_label("Rank-biserial correlation", fontsize=8)
    colorbar.ax.text(0.5, 1.04, "North higher", transform=colorbar.ax.transAxes, ha="center", va="bottom", fontsize=6.2, color=GROUP_COLORS["Global North"])
    colorbar.ax.text(0.5, -0.08, "South higher", transform=colorbar.ax.transAxes, ha="center", va="top", fontsize=6.2, color=GROUP_COLORS["Global South"])

    fig.legend(
        handles=[Line2D([0], [0], color=GROUP_COLORS[group], marker="o", markersize=4, linewidth=1.8, label=group) for group in GROUPS],
        frameon=False,
        loc="upper center",
        bbox_to_anchor=(0.52, 0.955),
        ncol=2,
    )
    fig.suptitle("Intervention benefits across economic groups and reconstruction magnitudes", y=0.995, fontsize=13, fontweight="bold")
    fig.subplots_adjust(left=0.09, right=0.89, top=0.89, bottom=0.075)

    data.to_csv(output_dir / "S13_intervention_source.csv", index=False, encoding="utf-8-sig")
    stats.to_csv(output_dir / "S13_intervention_statistics.csv", index=False, encoding="utf-8-sig")
    for suffix, kwargs in [("png", {"dpi": 320}), ("svg", {})]:
        fig.savefig(output_dir / f"Supplementary_Figure_13.{suffix}", bbox_inches="tight", facecolor="white", **kwargs)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--figure", choices=("S12", "S13", "both"), default="both")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    configure_style()
    metadata = load_metadata(args.project_root)
    if args.figure in ("S12", "both"):
        emission_stats = load_emission_statistics(args.project_root)
        shares = load_shap_shares(args.project_root, metadata)
        shap_stats = shap_statistics(shares)
        plot_fragility_and_attribution(metadata, emission_stats, shares, shap_stats, args.output_dir)
    if args.figure in ("S13", "both"):
        interventions = load_interventions(args.project_root, metadata)
        intervention_stats = intervention_statistics(interventions)
        plot_intervention_robustness(interventions, intervention_stats, args.output_dir)
    print(args.output_dir)


if __name__ == "__main__":
    main()
