from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import matplotlib as mpl

mpl.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.lines import Line2D
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from scipy.stats import gaussian_kde, mannwhitneyu


PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_ROOT / "figures" / "visualizers_new" / "figure6_global_north_south"
DATA_DIR = PROJECT_ROOT / "main_figures_2_5_reproducibility" / "data"
COORD_PATH = PROJECT_ROOT / "figures" / "global_maps" / "global_city_coordinates.csv"
WORLD_PATH = (
    PROJECT_ROOT
    / "data"
    / "global_map_assets"
    / "natural_earth"
    / "ne_110m_admin_0_countries.shp"
)
SHAP_PATH = (
    PROJECT_ROOT
    / "figures"
    / "visualizers_new"
    / "shap"
    / "shap_beeswarm_1-10OD_source.csv"
)
INTERVENTION_ROOT = PROJECT_ROOT / "carbon_emission_cal" / "output" / "revise_10pct"
SENSITIVE_PATH = PROJECT_ROOT / "figures" / "global_maps" / "figure5_global_intervention_data.csv"

OD_VALUES = np.arange(1, 11)
GROUP_ORDER = ["Global North", "Global South"]
GROUP_COLORS = {"Global North": "#725A9E", "Global South": "#D9953F"}
GROUP_LIGHT = {"Global North": "#ECE7F3", "Global South": "#FAECD8"}
INK = "#25282B"
MUTED = "#6A6F73"
GRID = "#D9DCDE"
LAND = "#F2F3F3"
COAST = "#B8BDC0"
WHITE = "#FFFFFF"

FEATURES = ["Average capacity", "Average speed limit", "Density", "Average degree"]
TOPOLOGICAL = {"Density", "Average degree"}
STRATEGIES = {
    "modified_capacity": "Road capacity",
    "modified_speed_limit": "Speed limit",
    "modified_degree": "Average degree",
    "modified_density": "Density",
}
STRATEGY_ORDER = ["Road capacity", "Speed limit", "Average degree", "Density"]
STRATEGY_COLORS = {
    "Road capacity": "#86B1DA",
    "Speed limit": "#F2B632",
    "Average degree": "#67C5B7",
    "Density": "#EE8179",
}


def configure_style() -> None:
    mpl.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
            "font.size": 8,
            "axes.labelsize": 9,
            "axes.titlesize": 10,
            "axes.titleweight": "bold",
            "axes.edgecolor": INK,
            "axes.linewidth": 0.8,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8,
            "legend.fontsize": 8,
            "legend.frameon": False,
            "svg.fonttype": "none",
            "pdf.fonttype": 42,
            "axes.unicode_minus": False,
        }
    )


def save_figure(fig: plt.Figure, stem: str) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with mpl.rc_context({"svg.fonttype": "none"}):
        fig.savefig(
            OUTPUT_DIR / f"{stem}_editable.svg",
            bbox_inches="tight",
            pad_inches=0.04,
            transparent=True,
        )
    with mpl.rc_context({"svg.fonttype": "path"}):
        fig.savefig(
            OUTPUT_DIR / f"{stem}.svg",
            bbox_inches="tight",
            pad_inches=0.04,
            transparent=True,
        )
    fig.savefig(
        OUTPUT_DIR / f"{stem}.png",
        dpi=400,
        bbox_inches="tight",
        pad_inches=0.04,
        facecolor=WHITE,
    )
    plt.close(fig)


def scale_figure_text(fig: plt.Figure, axes: list[plt.Axes], factor: float) -> None:
    for axis in axes:
        axis.title.set_fontsize(axis.title.get_fontsize() * factor)
        axis.xaxis.label.set_fontsize(axis.xaxis.label.get_fontsize() * factor)
        axis.yaxis.label.set_fontsize(axis.yaxis.label.get_fontsize() * factor)
        for label in [*axis.get_xticklabels(), *axis.get_yticklabels(), *axis.texts]:
            label.set_fontsize(label.get_fontsize() * factor)
        legend = axis.get_legend()
        if legend is not None:
            for label in legend.get_texts():
                label.set_fontsize(label.get_fontsize() * factor)
            legend.get_title().set_fontsize(legend.get_title().get_fontsize() * factor)
    for legend in fig.legends:
        for label in legend.get_texts():
            label.set_fontsize(label.get_fontsize() * factor)
        legend.get_title().set_fontsize(legend.get_title().get_fontsize() * factor)
    for label in fig.texts:
        label.set_fontsize(label.get_fontsize() * factor)


def metadata_path() -> Path:
    matches = sorted(DATA_DIR.glob("*0307.xlsx"))
    if not matches:
        raise FileNotFoundError(f"No *0307.xlsx file found in {DATA_DIR}")
    return matches[0]


def assign_economic_group(frame: pd.DataFrame) -> pd.Series:
    developed = (frame["Continent"] == "Europe") | frame["Country"].isin(
        [
            "United States",
            "Canada",
            "Japan",
            "South Korea",
            "Australia",
            "New Zealand",
        ]
    )
    return pd.Series(np.where(developed, "Global North", "Global South"), index=frame.index)


def load_metadata() -> tuple[pd.DataFrame, pd.DataFrame]:
    frame = pd.read_excel(metadata_path(), sheet_name="Sheet3")
    coords = pd.read_csv(COORD_PATH, encoding="utf-8-sig")[
        ["NO", "latitude", "longitude", "country_code"]
    ]
    frame = frame.merge(coords, on="NO", how="left", validate="one_to_one")
    frame["Economic group"] = assign_economic_group(frame)
    emission_cols = ["Normalized carbon emissions_OD"] + [
        f"Normalized carbon emissions_{od}OD" for od in range(2, 11)
    ]
    frame["Mean normalized emissions"] = frame[emission_cols].mean(axis=1)
    long = frame.melt(
        id_vars=[
            "NO",
            "City",
            "Country",
            "Continent",
            "latitude",
            "longitude",
            "kind",
            "Economic group",
        ],
        value_vars=emission_cols,
        var_name="source",
        value_name="Normalized emissions",
    )
    long["OD"] = long["source"].str.extract(r"_(\d+)?OD$")[0].fillna("1").astype(int)
    return frame, long


def base_map(ax: plt.Axes, world: gpd.GeoDataFrame) -> None:
    world.plot(ax=ax, color=LAND, edgecolor=COAST, linewidth=0.35, zorder=0)
    ax.set_xlim(-180, 180)
    ax.set_ylim(-60, 85)
    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")


def fdr_bh(values: np.ndarray) -> np.ndarray:
    p = np.asarray(values, dtype=float)
    order = np.argsort(p)
    ranked = p[order]
    adjusted = ranked * len(p) / np.arange(1, len(p) + 1)
    adjusted = np.minimum.accumulate(adjusted[::-1])[::-1]
    result = np.empty_like(adjusted)
    result[order] = np.clip(adjusted, 0, 1)
    return result


def significance_label(p_value: float) -> str:
    if p_value < 0.001:
        return "***"
    if p_value < 0.01:
        return "**"
    if p_value < 0.05:
        return "*"
    return "ns"


def emission_tests(long: pd.DataFrame, bootstrap_iterations: int = 2500) -> pd.DataFrame:
    rng = np.random.default_rng(20260806)
    rows: list[dict[str, float | int]] = []
    for od in OD_VALUES:
        subset = long[long["OD"] == od]
        north = subset.loc[subset["Economic group"] == "Global North", "Normalized emissions"].to_numpy()
        south = subset.loc[subset["Economic group"] == "Global South", "Normalized emissions"].to_numpy()
        test = mannwhitneyu(north, south, alternative="two-sided", method="asymptotic")
        rbc = 2 * float(test.statistic) / (len(north) * len(south)) - 1
        boot = np.empty(bootstrap_iterations)
        for idx in range(bootstrap_iterations):
            a = rng.choice(north, len(north), replace=True)
            b = rng.choice(south, len(south), replace=True)
            u = mannwhitneyu(a, b, alternative="two-sided", method="asymptotic").statistic
            boot[idx] = 2 * float(u) / (len(a) * len(b)) - 1
        low, high = np.quantile(boot, [0.025, 0.975])
        rows.append(
            {
                "OD": int(od),
                "North median": float(np.median(north)),
                "South median": float(np.median(south)),
                "Median difference": float(np.median(north) - np.median(south)),
                "Rank-biserial correlation": rbc,
                "CI low": float(low),
                "CI high": float(high),
                "P value": float(test.pvalue),
            }
        )
    result = pd.DataFrame(rows)
    result["FDR P value"] = fdr_bh(result["P value"].to_numpy())
    result["Significance"] = result["FDR P value"].map(significance_label)
    return result


def plot_6a_global_distribution(frame: pd.DataFrame, world: gpd.GeoDataFrame) -> None:
    fig = plt.figure(figsize=(9.2, 5.18))
    grid = fig.add_gridspec(2, 1, height_ratios=[4.05, 0.95], hspace=0.16)
    ax = fig.add_subplot(grid[0])
    profile_ax = fig.add_subplot(grid[1])

    north_countries = (world["CONTINENT"] == "Europe") | world["ADMIN"].isin(
        [
            "United States of America",
            "Canada",
            "Japan",
            "South Korea",
            "Australia",
            "New Zealand",
        ]
    )
    world.loc[~north_countries].plot(
        ax=ax,
        color=GROUP_LIGHT["Global South"],
        edgecolor=WHITE,
        linewidth=0.42,
        zorder=0,
    )
    world.loc[north_countries].plot(
        ax=ax,
        color=GROUP_LIGHT["Global North"],
        edgecolor=WHITE,
        linewidth=0.42,
        zorder=0,
    )
    world.boundary.plot(ax=ax, color=COAST, linewidth=0.28, zorder=0.5)
    ax.set_xlim(-180, 180)
    ax.set_ylim(-60, 85)
    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")
    values = frame["Mean normalized emissions"].to_numpy()
    lo, hi = np.quantile(values, [0.05, 0.95])
    sizes = 28 + 120 * np.clip((values - lo) / (hi - lo), 0, 1)
    for group in GROUP_ORDER:
        mask = frame["Economic group"] == group
        ax.scatter(
            frame.loc[mask, "longitude"],
            frame.loc[mask, "latitude"],
            s=sizes[mask.to_numpy()],
            color=GROUP_COLORS[group],
            edgecolor=WHITE,
            linewidth=0.7,
            alpha=0.92,
            label=f"{group} (n = {mask.sum()})",
            zorder=3,
        )
    group_legend = ax.legend(
        loc="lower center",
        bbox_to_anchor=(0.5, 0.035),
        ncol=2,
        handletextpad=0.4,
    )
    ax.add_artist(group_legend)
    size_values = np.quantile(values, [0.25, 0.5, 0.75])
    size_handles = []
    for value in size_values:
        marker_size = 28 + 120 * np.clip((value - lo) / (hi - lo), 0, 1)
        size_handles.append(
            Line2D(
                [0],
                [0],
                marker="o",
                linestyle="none",
                markerfacecolor="#C8CDD0",
                markeredgecolor=WHITE,
                markeredgewidth=0.5,
                markersize=np.sqrt(marker_size),
                label=f"{value:.3f}",
            )
        )
    ax.legend(
        handles=size_handles,
        title="Mean normalized emissions",
        loc="upper left",
        bbox_to_anchor=(0.012, 0.84),
        fontsize=6.6,
        title_fontsize=6.6,
        labelspacing=0.7,
        handletextpad=0.5,
    )
    ax.set_title("Global distribution of cities by economic grouping", pad=5)

    share_ax = ax.inset_axes([0.025, 0.085, 0.185, 0.29])
    city_counts = frame["Economic group"].value_counts().reindex(GROUP_ORDER)
    emission_totals = (
        frame.groupby("Economic group")["Mean normalized emissions"].sum().reindex(GROUP_ORDER)
    )
    outer_wedges, _, outer_pct = share_ax.pie(
        city_counts.to_numpy(),
        radius=1.0,
        startangle=90,
        counterclock=False,
        colors=[GROUP_COLORS[group] for group in GROUP_ORDER],
        wedgeprops={"width": 0.28, "edgecolor": WHITE, "linewidth": 1.0},
        autopct="%1.0f%%",
        pctdistance=1.14,
        textprops={"fontsize": 6.0, "fontweight": "bold", "color": INK},
    )
    inner_wedges, _ = share_ax.pie(
        emission_totals.to_numpy(),
        radius=0.68,
        startangle=90,
        counterclock=False,
        colors=[GROUP_COLORS[group] for group in GROUP_ORDER],
        wedgeprops={"width": 0.26, "edgecolor": WHITE, "linewidth": 1.0, "alpha": 0.72},
    )
    emission_shares = emission_totals / emission_totals.sum() * 100
    share_ax.text(0, 0.02, f"n={len(frame)}", ha="center", va="center", fontsize=6.5, fontweight="bold", color=INK)
    share_ax.set_title("Sample and emission shares", fontsize=7.2, pad=0.5)
    share_ax.text(
        0,
        -1.12,
        "Outer: city share",
        ha="center",
        va="top",
        fontsize=5.3,
        color=MUTED,
    )
    share_ax.text(
        0,
        -1.28,
        f"Inner emissions: North {emission_shares.iloc[0]:.0f}% | South {emission_shares.iloc[1]:.0f}%",
        ha="center",
        va="top",
        fontsize=5.1,
        color=MUTED,
        clip_on=False,
    )
    share_ax.set_aspect("equal")
    share_ax.axis("off")

    continent_order = ["North America", "South America", "Europe", "Africa", "Asia", "Oceania"]
    continent_labels = ["North\nAmerica", "South\nAmerica", "Europe", "Africa", "Asia", "Oceania"]
    summary = (
        frame.groupby(["Continent", "Economic group"])["Mean normalized emissions"]
        .agg(
            median="median",
            q25=lambda values: values.quantile(0.25),
            q75=lambda values: values.quantile(0.75),
            n="size",
        )
        .reset_index()
    )
    offsets = {"Global North": -0.12, "Global South": 0.12}
    for group in GROUP_ORDER:
        group_summary = summary[summary["Economic group"] == group].set_index("Continent")
        for index, continent in enumerate(continent_order):
            if continent not in group_summary.index:
                continue
            row = group_summary.loc[continent]
            x_pos = index + offsets[group]
            profile_ax.plot(
                [x_pos, x_pos],
                [row["q25"], row["q75"]],
                color=GROUP_COLORS[group],
                linewidth=4.2,
                alpha=0.34,
                solid_capstyle="round",
                zorder=2,
            )
            profile_ax.scatter(
                x_pos,
                row["median"],
                s=30 + 1.2 * row["n"],
                color=GROUP_COLORS[group],
                edgecolor=WHITE,
                linewidth=0.7,
                zorder=3,
            )
            profile_ax.text(
                x_pos,
                row["q75"] + 0.0025,
                f"n={int(row['n'])}",
                ha="center",
                va="bottom",
                fontsize=5.8,
                color=GROUP_COLORS[group],
            )
    profile_ax.set_xlim(-0.55, len(continent_order) - 0.45)
    profile_ax.set_xticks(range(len(continent_order)))
    profile_ax.set_xticklabels(continent_labels)
    profile_ax.set_ylabel("")
    profile_ax.set_title(
        "Continental emissions by economic group: median and interquartile range",
        loc="left",
        pad=4,
        fontsize=8.2,
    )
    profile_low = float(summary["q25"].min()) - 0.006
    profile_high = float(summary["q75"].max()) + 0.018
    profile_ax.set_ylim(profile_low, profile_high)
    profile_ax.grid(axis="y", color=GRID, linewidth=0.5)
    profile_ax.tick_params(axis="x", length=0)
    profile_ax.spines["left"].set_color(COAST)
    profile_ax.spines["bottom"].set_color(COAST)
    fig.subplots_adjust(left=0.078, right=0.992, top=0.95, bottom=0.08)
    summary.to_csv(OUTPUT_DIR / "figure6a_continental_profile.csv", index=False, encoding="utf-8-sig")
    source = frame[
        [
            "NO",
            "City",
            "Country",
            "Continent",
            "latitude",
            "longitude",
            "Economic group",
            "Mean normalized emissions",
        ]
    ].copy()
    source.to_csv(OUTPUT_DIR / "figure6a_source_data.csv", index=False, encoding="utf-8-sig")
    save_figure(fig, "figure6a_global_economic_groups")


def plot_6b_emission_trajectories(long: pd.DataFrame, tests: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(4.9, 4.5))
    summaries: dict[str, pd.DataFrame] = {}
    for group in GROUP_ORDER:
        subset = long[long["Economic group"] == group]
        pivot = subset.pivot(index="NO", columns="OD", values="Normalized emissions")
        for row in pivot.to_numpy():
            ax.plot(OD_VALUES, row, color=GROUP_COLORS[group], alpha=0.038, linewidth=0.5, zorder=1)
        summary = subset.groupby("OD")["Normalized emissions"].quantile([0.25, 0.5, 0.75]).unstack()
        summaries[group] = summary
        ax.fill_between(
            OD_VALUES,
            summary[0.25].to_numpy(),
            summary[0.75].to_numpy(),
            color=GROUP_COLORS[group],
            alpha=0.14,
            linewidth=0,
            zorder=2,
        )
        ax.plot(
            OD_VALUES,
            summary[0.5].to_numpy(),
            color=GROUP_COLORS[group],
            linewidth=2.7,
            marker="o",
            markersize=4.6,
            markeredgecolor=WHITE,
            markeredgewidth=0.8,
            label=f"{group} (n = {pivot.shape[0]})",
            zorder=4,
        )
    north_median = summaries["Global North"][0.5].to_numpy()
    south_median = summaries["Global South"][0.5].to_numpy()
    ax.fill_between(
        OD_VALUES,
        north_median,
        south_median,
        color="#9FA7AC",
        alpha=0.16,
        linewidth=0,
        zorder=2.5,
    )

    selected_ods = [1, 5, 10]
    y_grid = np.linspace(
        long["Normalized emissions"].quantile(0.005),
        long["Normalized emissions"].quantile(0.995),
        220,
    )
    for od in selected_ods:
        ax.axvspan(od - 0.30, od + 0.30, color="#EEF0F1", alpha=0.55, linewidth=0, zorder=0)
        for group, direction in [("Global North", -1), ("Global South", 1)]:
            values = long.loc[
                (long["OD"] == od) & (long["Economic group"] == group),
                "Normalized emissions",
            ].to_numpy()
            density = gaussian_kde(values)(y_grid)
            density = density / density.max() * 0.27
            ax.fill_betweenx(
                y_grid,
                od,
                od + direction * density,
                color=GROUP_COLORS[group],
                alpha=0.26,
                linewidth=0,
                zorder=3,
            )
            ax.plot(
                od + direction * density,
                y_grid,
                color=GROUP_COLORS[group],
                alpha=0.72,
                linewidth=0.7,
                zorder=3.2,
            )
    y_max = long["Normalized emissions"].quantile(0.995)
    for item in tests.itertuples(index=False):
        if item.Significance != "ns":
            ax.text(item.OD, y_max * 1.025, item.Significance, ha="center", va="bottom", fontsize=8)
    ax.annotate(
        "North-South gap narrows\nunder high demand",
        xy=(9.15, (north_median[8] + south_median[8]) / 2),
        xytext=(6.65, y_max * 0.965),
        fontsize=7.4,
        color=MUTED,
        ha="left",
        arrowprops={"arrowstyle": "-|>", "color": MUTED, "linewidth": 0.8},
    )
    ax.set_xlim(0.58, 10.42)
    ax.set_ylim(long["Normalized emissions"].min() * 0.94, y_max * 1.10)
    ax.set_xticks(OD_VALUES)
    ax.set_xticklabels([f"{od}x" for od in OD_VALUES])
    ax.set_xlabel("OD-demand intensity")
    ax.set_ylabel("Normalized emissions")
    ax.set_title("Demand-dependent carbon-emission trajectories", pad=7)
    ax.grid(axis="y", color=GRID, linewidth=0.6)
    ax.legend(loc="upper left", ncol=2)
    scale_figure_text(fig, [ax], 1.2)
    save_figure(fig, "figure6b_emission_trajectories")


def plot_6c_effect_sizes(tests: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(6.2, 4.5))
    y = tests["OD"].to_numpy()
    effect = tests["Rank-biserial correlation"].to_numpy()
    low = tests["CI low"].to_numpy()
    high = tests["CI high"].to_numpy()
    fdr = tests["FDR P value"].to_numpy()
    colors = [GROUP_COLORS["Global North"] if value >= 0 else GROUP_COLORS["Global South"] for value in effect]
    ax.axvspan(-0.1, 0.1, color="#F1F2F2", zorder=0)
    ax.axvspan(0.1, 0.3, color="#E8F0F7", alpha=0.55, zorder=0)
    ax.axvspan(0.3, 0.62, color="#DCEAF5", alpha=0.68, zorder=0)
    ax.axvline(0, color=INK, linewidth=0.8, zorder=1)
    ax.plot(effect, y, color="#A4ADB3", linewidth=1.0, alpha=0.8, zorder=1.5)
    for yi, center, left, right, color, sig, p_value in zip(
        y, effect, low, high, colors, tests["Significance"], fdr
    ):
        ax.barh(
            yi,
            center,
            left=0,
            height=0.34,
            color=color,
            alpha=0.13,
            edgecolor="none",
            zorder=1.8,
        )
        ax.plot([left, right], [yi, yi], color=color, linewidth=2.0, alpha=0.82, zorder=2)
        ax.plot([left, left], [yi - 0.10, yi + 0.10], color=color, linewidth=0.9, zorder=2)
        ax.plot([right, right], [yi - 0.10, yi + 0.10], color=color, linewidth=0.9, zorder=2)
        marker_size = 48 + 22 * min(-np.log10(max(p_value, 1e-6)), 4)
        ax.scatter(center, yi, s=marker_size, color=color, edgecolor=WHITE, linewidth=1.0, zorder=3)
        ax.text(center, yi, f"{center:.2f}", va="center", ha="center", fontsize=5.7, color=WHITE, fontweight="bold", zorder=4)
        ax.text(0.625, yi, sig, va="center", ha="center", fontsize=8.2, color=INK, fontweight="bold")
        ax.text(0.665, yi, f"{p_value:.3f}", va="center", ha="left", fontsize=6.8, color=MUTED)
    ax.set_yticks(OD_VALUES)
    ax.set_yticklabels([f"{od}x OD" for od in OD_VALUES])
    ax.invert_yaxis()
    ax.set_xlim(-0.11, 0.74)
    ax.set_xlabel("Rank-biserial correlation  (Global South higher  <-  0  ->  Global North higher)")
    ax.set_title("Effect size of the Global North-South contrast")
    ax.grid(axis="x", color=GRID, linewidth=0.6)
    ax.text(0.665, 0.40, "FDR P", fontsize=6.8, color=MUTED, ha="left", va="bottom")
    ax.text(0.05, 0.985, "Negligible", transform=ax.transAxes, fontsize=6.2, color=MUTED, ha="center", va="top")
    ax.text(0.35, 0.985, "Small", transform=ax.transAxes, fontsize=6.2, color=MUTED, ha="center", va="top")
    ax.text(0.67, 0.985, "Moderate", transform=ax.transAxes, fontsize=6.2, color=MUTED, ha="center", va="top")
    tests.to_csv(OUTPUT_DIR / "figure6bc_emission_statistics.csv", index=False, encoding="utf-8-sig")
    save_figure(fig, "figure6c_effect_sizes")


def load_shap_shares(metadata: pd.DataFrame) -> pd.DataFrame:
    raw = pd.read_csv(SHAP_PATH)
    shap_columns = [f"SHAP::{feature}" for feature in FEATURES]
    missing = [column for column in shap_columns if column not in raw.columns]
    if missing:
        raise ValueError(f"Missing SHAP columns: {missing}")
    absolute = raw[shap_columns].abs()
    total = absolute.sum(axis=1).replace(0, np.nan)
    raw["Topological SHAP share"] = absolute[
        [f"SHAP::{feature}" for feature in FEATURES if feature in TOPOLOGICAL]
    ].sum(axis=1) / total * 100
    shares = raw.groupby(["NO", "City", "OD"], as_index=False)["Topological SHAP share"].mean()
    return shares.merge(metadata[["NO", "Economic group"]], on="NO", how="left", validate="many_to_one")


def plot_6d_shap_mechanism(shares: pd.DataFrame) -> None:
    rows = []
    fig = plt.figure(figsize=(7.3, 5.1))
    grid_spec = fig.add_gridspec(3, 1, height_ratios=[1.0, 1.0, 0.62], hspace=0.13)
    axes = [fig.add_subplot(grid_spec[0]), fig.add_subplot(grid_spec[1])]
    gap_ax = fig.add_subplot(grid_spec[2])
    group_summaries: dict[str, pd.DataFrame] = {}
    for group in GROUP_ORDER:
        subset = shares[shares["Economic group"] == group]
        summary = subset.groupby("OD")["Topological SHAP share"].quantile([0.25, 0.5, 0.75]).unstack()
        group_summaries[group] = summary
        ax = axes[GROUP_ORDER.index(group)]
        topological = summary[0.5].to_numpy()
        operational = 100 - topological
        ax.fill_between(
            OD_VALUES,
            0,
            operational,
            color="#2F78B7",
            alpha=0.78,
            linewidth=0,
            zorder=1,
        )
        ax.fill_between(
            OD_VALUES,
            operational,
            100,
            color="#D95F59",
            alpha=0.78,
            linewidth=0,
            zorder=1,
        )
        ax.plot(OD_VALUES, operational, color=WHITE, linewidth=2.0, zorder=3)
        ax.plot(OD_VALUES, operational, color=INK, linewidth=0.65, alpha=0.7, zorder=4)
        q1_operational = 100 - summary[0.75].to_numpy()
        q3_operational = 100 - summary[0.25].to_numpy()
        ax.fill_between(
            OD_VALUES,
            q1_operational,
            q3_operational,
            facecolor="none",
            edgecolor=WHITE,
            linewidth=0.65,
            hatch="////",
            alpha=0.35,
            zorder=2,
        )
        count = subset["NO"].nunique()
        ax.text(
            0.015,
            0.84,
            f"{group}  n = {count}",
            transform=ax.transAxes,
            color=GROUP_COLORS[group],
            fontsize=8.2,
            fontweight="bold",
            ha="left",
            va="center",
            bbox={
                "boxstyle": "round,pad=0.25",
                "facecolor": GROUP_LIGHT[group],
                "edgecolor": GROUP_COLORS[group],
                "linewidth": 0.8,
                "alpha": 0.96,
            },
            zorder=5,
        )
        ax.text(9.92, operational[-1] / 2, "Operational", color=WHITE, fontsize=7.2, fontweight="bold", ha="right", va="center")
        ax.text(9.92, operational[-1] + topological[-1] / 2, "Topological", color=WHITE, fontsize=7.2, fontweight="bold", ha="right", va="center")
        ax.set_ylim(0, 100)
        ax.set_xlim(1, 10)
        ax.set_yticks([0, 50, 100])
        ax.set_ylabel("Share (%)")
        ax.grid(axis="x", color=WHITE, linewidth=0.55, alpha=0.42)
        ax.spines["left"].set_visible(False)
        ax.spines["bottom"].set_visible(False)
        ax.tick_params(axis="y", length=0)
        ax.tick_params(axis="x", length=0, labelbottom=False)
    for od in OD_VALUES:
        subset = shares[shares["OD"] == od]
        north = subset.loc[subset["Economic group"] == "Global North", "Topological SHAP share"].to_numpy()
        south = subset.loc[subset["Economic group"] == "Global South", "Topological SHAP share"].to_numpy()
        p = mannwhitneyu(north, south, alternative="two-sided", method="asymptotic").pvalue
        rows.append({"OD": od, "P value": p})
    stats = pd.DataFrame(rows)
    stats["FDR P value"] = fdr_bh(stats["P value"].to_numpy())
    stats["Significance"] = stats["FDR P value"].map(significance_label)
    north = group_summaries["Global North"][0.5].to_numpy()
    south = group_summaries["Global South"][0.5].to_numpy()
    gap = north - south
    gap_ax.axhline(0, color=INK, linewidth=0.75)
    gap_ax.fill_between(OD_VALUES, 0, gap, color="#7F8FA0", alpha=0.24, linewidth=0)
    gap_ax.plot(OD_VALUES, gap, color="#52697B", linewidth=1.8, marker="o", markersize=4.2, markerfacecolor=WHITE, markeredgewidth=1.1)
    for od, value in zip(OD_VALUES, gap):
        gap_ax.text(od, value + 0.7, f"{value:+.1f}", ha="center", va="bottom", fontsize=6.4, color="#52697B")
    gap_ax.set_xlim(1, 10)
    gap_ax.set_xticks(OD_VALUES)
    gap_ax.set_xticklabels([f"{od}x" for od in OD_VALUES])
    gap_ax.set_xlabel("OD-demand intensity")
    gap_ax.set_ylabel("North-South\ngap (pp)")
    gap_ax.grid(axis="y", color=GRID, linewidth=0.55)
    gap_ax.text(0.02, 0.08, "All FDR-adjusted P > 0.05", transform=gap_ax.transAxes, ha="left", va="bottom", color=MUTED, fontsize=6.8)
    fig.suptitle("Demand shifts the balance from operational to topological control", y=0.99, fontsize=10.5, fontweight="bold")
    shares.to_csv(OUTPUT_DIR / "figure6d_source_data.csv", index=False, encoding="utf-8-sig")
    stats.to_csv(OUTPUT_DIR / "figure6d_statistics.csv", index=False, encoding="utf-8-sig")
    scale_figure_text(fig, [*axes, gap_ax], 1.2)
    save_figure(fig, "figure6d_shap_mechanism")


def workbook_ids(frame: pd.DataFrame) -> pd.Series:
    return frame["City"].astype(str).str.extract(r"^(\d+)")[0].astype(int)


def load_interventions(metadata: pd.DataFrame) -> pd.DataFrame:
    original = pd.read_excel(INTERVENTION_ROOT / "analysis_original.xlsx", sheet_name="Sheet1")
    original["NO"] = workbook_ids(original)
    sensitive_ids = set(pd.read_csv(SENSITIVE_PATH)["NO"].astype(int))
    rows: list[pd.DataFrame] = []
    for code, label in STRATEGIES.items():
        modified = pd.read_excel(
            INTERVENTION_ROOT / "neighbor_seed_01" / f"analysis_{code}.xlsx",
            sheet_name="Sheet1",
        )
        modified["NO"] = workbook_ids(modified)
        merged = original.merge(modified, on="NO", suffixes=("_original", "_modified"), validate="one_to_one")
        for od in [1, 5, 10]:
            base = merged[f"Normalized_{od}OD_original"]
            changed = merged[f"Normalized_{od}OD_modified"]
            rows.append(
                pd.DataFrame(
                    {
                        "NO": merged["NO"],
                        "OD": od,
                        "Strategy": label,
                        "Reduction (%)": (base - changed) / base * 100,
                    }
                )
            )
    result = pd.concat(rows, ignore_index=True)
    result = result[result["NO"].isin(sensitive_ids)].copy()
    return result.merge(
        metadata[
            ["NO", "City", "Country", "Continent", "latitude", "longitude", "Economic group"]
        ],
        on="NO",
        how="left",
        validate="many_to_one",
    )


def intervention_tests(data: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (od, strategy), subset in data.groupby(["OD", "Strategy"], sort=False):
        north = subset.loc[subset["Economic group"] == "Global North", "Reduction (%)"].to_numpy()
        south = subset.loc[subset["Economic group"] == "Global South", "Reduction (%)"].to_numpy()
        test = mannwhitneyu(north, south, alternative="two-sided", method="asymptotic")
        rows.append(
            {
                "OD": od,
                "Strategy": strategy,
                "North n": len(north),
                "South n": len(south),
                "North median": np.median(north),
                "South median": np.median(south),
                "P value": test.pvalue,
            }
        )
    result = pd.DataFrame(rows)
    result["FDR P value"] = fdr_bh(result["P value"].to_numpy())
    result["Significance"] = result["FDR P value"].map(significance_label)
    return result


def plot_6e_intervention_distributions(data: pd.DataFrame, tests: pd.DataFrame) -> None:
    fig = plt.figure(figsize=(16.5, 5.3))
    grid = fig.add_gridspec(
        1,
        5,
        width_ratios=[1.0, 1.0, 1.0, 0.16, 0.72],
        wspace=0.055,
    )
    axes = [fig.add_subplot(grid[0])]
    axes.extend(fig.add_subplot(grid[index], sharex=axes[0], sharey=axes[0]) for index in [1, 2])
    summary_ax = fig.add_subplot(grid[4])
    global_low = float(data["Reduction (%)"].quantile(0.01))
    global_high = float(data["Reduction (%)"].quantile(0.99))
    x_grid = np.linspace(global_low, global_high, 260)
    y_positions = np.arange(len(STRATEGY_ORDER))[::-1]
    for ax, od in zip(axes, [1, 5, 10]):
        subset = data[data["OD"] == od]
        rng = np.random.default_rng(20260806 + od)
        for y_pos, strategy in zip(y_positions, STRATEGY_ORDER):
            ax.axhspan(
                y_pos - 0.46,
                y_pos + 0.46,
                color=STRATEGY_COLORS[strategy],
                alpha=0.055,
                linewidth=0,
                zorder=0,
            )
            strategy_data = subset[subset["Strategy"] == strategy]
            medians = {}
            for group, direction in [("Global North", 1), ("Global South", -1)]:
                values = strategy_data.loc[strategy_data["Economic group"] == group, "Reduction (%)"].to_numpy()
                density = gaussian_kde(values)(x_grid)
                density = density / density.max() * 0.31
                ax.fill_between(
                    x_grid,
                    y_pos,
                    y_pos + direction * density,
                    color=GROUP_COLORS[group],
                    alpha=0.46,
                    linewidth=0,
                    zorder=2,
                )
                ax.plot(
                    x_grid,
                    y_pos + direction * density,
                    color=GROUP_COLORS[group],
                    linewidth=1.0,
                    alpha=0.9,
                    zorder=3,
                )
                jitter = rng.uniform(0.045, 0.19, size=len(values)) * direction
                ax.scatter(
                    values,
                    y_pos + jitter,
                    s=8,
                    color=GROUP_COLORS[group],
                    alpha=0.25,
                    edgecolor="none",
                    zorder=2.5,
                )
                median = float(np.median(values))
                medians[group] = median
                ax.scatter(
                    median,
                    y_pos + direction * 0.10,
                    s=35,
                    color=GROUP_COLORS[group],
                    edgecolor=WHITE,
                    linewidth=0.8,
                    zorder=5,
                )
            ax.plot(
                [medians["Global North"], medians["Global South"]],
                [y_pos + 0.10, y_pos - 0.10],
                color=INK,
                linewidth=1.0,
                alpha=0.78,
                zorder=4,
            )
            ax.scatter(
                global_low + 0.20,
                y_pos,
                s=42,
                marker="s",
                color=STRATEGY_COLORS[strategy],
                edgecolor=WHITE,
                linewidth=0.5,
                zorder=5,
            )
        local_tests = tests[tests["OD"] == od].set_index("Strategy")
        for y_pos, strategy in zip(y_positions, STRATEGY_ORDER):
            sig = local_tests.loc[strategy, "Significance"]
            delta = local_tests.loc[strategy, "North median"] - local_tests.loc[strategy, "South median"]
            ax.text(
                global_high - 0.12,
                y_pos,
                f"Delta {delta:+.1f}",
                ha="right",
                va="center",
                fontsize=6.8,
                fontweight="bold",
                color=INK,
                bbox={"boxstyle": "round,pad=0.18", "facecolor": WHITE, "edgecolor": "none", "alpha": 0.82},
                zorder=7,
            )
            if sig != "ns":
                ax.text(global_high + 0.02, y_pos, sig, ha="left", va="center", fontsize=8, fontweight="bold")
        ax.axvline(0, color=INK, linewidth=0.75)
        ax.set_title(f"{od}x OD")
        ax.set_xlim(global_low - 0.10, global_high + 0.10)
        ax.set_ylim(-0.54, 3.54)
        ax.set_yticks(y_positions)
        ax.set_xlabel("Emission reduction (%)")
        ax.grid(axis="x", color=GRID, linewidth=0.55)
        ax.spines["left"].set_visible(False)
        ax.tick_params(axis="y", length=0)
    axes[0].set_yticklabels(STRATEGY_ORDER)
    for ax in axes[1:]:
        ax.tick_params(axis="y", labelleft=False)

    selected_ods = [1, 5, 10]
    gap_matrix = np.array(
        [
            [
                tests.loc[(tests["OD"] == od) & (tests["Strategy"] == strategy), "North median"].iloc[0]
                - tests.loc[(tests["OD"] == od) & (tests["Strategy"] == strategy), "South median"].iloc[0]
                for od in selected_ods
            ]
            for strategy in STRATEGY_ORDER
        ]
    )
    limit = max(float(np.abs(gap_matrix).max()), 0.5)
    gap_cmap = LinearSegmentedColormap.from_list(
        "economic_gap",
        [GROUP_COLORS["Global South"], WHITE, GROUP_COLORS["Global North"]],
    )
    image = summary_ax.imshow(
        gap_matrix,
        cmap=gap_cmap,
        norm=TwoSlopeNorm(vmin=-limit, vcenter=0, vmax=limit),
        aspect="auto",
        interpolation="nearest",
    )
    summary_ax.set_xticks(range(len(selected_ods)))
    summary_ax.set_xticklabels([f"{od}x" for od in selected_ods])
    summary_ax.set_yticks(range(len(STRATEGY_ORDER)))
    summary_ax.set_yticklabels(["Road\ncapacity", "Speed\nlimit", "Average\ndegree", "Density"])
    summary_ax.tick_params(axis="both", length=0)
    for label, strategy in zip(summary_ax.get_yticklabels(), STRATEGY_ORDER):
        label.set_color(STRATEGY_COLORS[strategy])
        label.set_fontweight("bold")
    for row in range(gap_matrix.shape[0]):
        for column in range(gap_matrix.shape[1]):
            value = gap_matrix[row, column]
            text_color = WHITE if abs(value) > limit * 0.48 else INK
            summary_ax.text(
                column,
                row,
                f"{value:+.1f}",
                ha="center",
                va="center",
                fontsize=7.4,
                fontweight="bold",
                color=text_color,
            )
    summary_ax.set_title("Median gap\nNorth - South", pad=8)
    summary_ax.set_xlabel("OD intensity")
    for spine in summary_ax.spines.values():
        spine.set_visible(False)
    summary_ax.set_xticks(np.arange(-0.5, len(selected_ods), 1), minor=True)
    summary_ax.set_yticks(np.arange(-0.5, len(STRATEGY_ORDER), 1), minor=True)
    summary_ax.grid(which="minor", color=WHITE, linewidth=2.0)
    summary_ax.tick_params(which="minor", bottom=False, left=False)
    colorbar = fig.colorbar(image, ax=summary_ax, orientation="horizontal", fraction=0.055, pad=0.17, aspect=16)
    colorbar.set_ticks([-limit, 0, limit])
    colorbar.set_ticklabels(["South higher", "Equal", "North higher"])
    colorbar.ax.tick_params(labelsize=6.2, length=0)
    colorbar.outline.set_visible(False)
    group_counts = data[["NO", "Economic group"]].drop_duplicates()["Economic group"].value_counts()
    handles = [
        Line2D([0], [0], marker="o", color="none", markerfacecolor=GROUP_COLORS[group], markeredgecolor=WHITE, markersize=6, label=group)
        for group in GROUP_ORDER
    ]
    for handle, group in zip(handles, GROUP_ORDER):
        handle.set_label(f"{group} (n = {int(group_counts[group])})")
    group_legend = fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, 0.945), ncol=2)
    fig.suptitle("Intervention benefits across economic groups", y=0.995, fontsize=10.3, fontweight="bold")
    fig.text(0.985, 0.925, "All FDR-adjusted P > 0.05", ha="right", va="center", fontsize=6.8, color=INK)
    fig.subplots_adjust(top=0.83, bottom=0.15, left=0.07, right=0.985)
    text_scale = 1.2
    for axis in [*axes, summary_ax, colorbar.ax]:
        axis.title.set_fontsize(axis.title.get_fontsize() * text_scale)
        axis.xaxis.label.set_fontsize(axis.xaxis.label.get_fontsize() * text_scale)
        axis.yaxis.label.set_fontsize(axis.yaxis.label.get_fontsize() * text_scale)
        for label in [*axis.get_xticklabels(), *axis.get_yticklabels(), *axis.texts]:
            label.set_fontsize(label.get_fontsize() * text_scale)
    for label in group_legend.get_texts():
        label.set_fontsize(label.get_fontsize() * text_scale)
    for label in fig.texts:
        label.set_fontsize(label.get_fontsize() * text_scale)
    if fig._suptitle is not None:
        fig._suptitle.set_fontsize(fig._suptitle.get_fontsize() * 1.2)
    data.to_csv(OUTPUT_DIR / "figure6e_source_data.csv", index=False, encoding="utf-8-sig")
    tests.to_csv(OUTPUT_DIR / "figure6e_statistics.csv", index=False, encoding="utf-8-sig")
    save_figure(fig, "figure6e_intervention_distributions")


def plot_6f_global_best_intervention(data: pd.DataFrame, world: gpd.GeoDataFrame) -> None:
    subset = data[data["OD"] == 10].copy()
    best_idx = subset.groupby("NO")["Reduction (%)"].idxmax()
    best = subset.loc[best_idx].copy().sort_values("NO")
    values = best["Reduction (%)"].clip(lower=0).to_numpy()
    lo, hi = np.quantile(values, [0.05, 0.95])
    sizes = 24 + 105 * np.clip((values - lo) / max(hi - lo, 1e-9), 0, 1)

    fig = plt.figure(figsize=(10.2, 4.7))
    grid_spec = fig.add_gridspec(1, 2, width_ratios=[4.7, 1.25], wspace=0.015)
    ax = fig.add_subplot(grid_spec[0])
    summary_ax = fig.add_subplot(grid_spec[1])
    base_map(ax, world)
    for strategy in STRATEGY_ORDER:
        mask = best["Strategy"] == strategy
        group_edges = best.loc[mask, "Economic group"].map(GROUP_COLORS).to_numpy()
        ax.scatter(
            best.loc[mask, "longitude"],
            best.loc[mask, "latitude"],
            s=sizes[mask.to_numpy()] + 30,
            color=group_edges,
            edgecolor=WHITE,
            linewidth=0.5,
            alpha=0.95,
            zorder=2.8,
        )
        ax.scatter(
            best.loc[mask, "longitude"],
            best.loc[mask, "latitude"],
            s=sizes[mask.to_numpy()],
            color=STRATEGY_COLORS[strategy],
            edgecolor=WHITE,
            linewidth=0.65,
            alpha=0.94,
            label=strategy,
            zorder=3,
        )
    ax.set_title("Preferred intervention and decarbonization potential at 10x OD", pad=5)

    counts = pd.crosstab(best["Economic group"], best["Strategy"]).reindex(index=GROUP_ORDER, columns=STRATEGY_ORDER, fill_value=0)
    shares_count = counts.div(counts.sum(axis=1), axis=0) * 100
    shares_count.to_csv(
        OUTPUT_DIR / "figure6f_strategy_shares.csv",
        encoding="utf-8-sig",
    )
    strategy_handles = [
        Line2D(
            [0],
            [0],
            marker="o",
            linestyle="none",
            markerfacecolor=STRATEGY_COLORS[strategy],
            markeredgecolor=WHITE,
            markeredgewidth=0.5,
            markersize=6.5,
            label=strategy,
        )
        for strategy in STRATEGY_ORDER
    ]
    if ax.legend_ is not None:
        ax.legend_.remove()
    strategy_legend = ax.legend(
        handles=strategy_handles,
        loc="lower center",
        bbox_to_anchor=(0.5, -0.03),
        ncol=4,
        fontsize=7.3,
        handletextpad=0.35,
        columnspacing=0.9,
    )
    ax.add_artist(strategy_legend)
    reduction_values = np.quantile(values, [0.25, 0.5, 0.75])
    reduction_handles = []
    for value in reduction_values:
        marker_size = 24 + 105 * np.clip((value - lo) / max(hi - lo, 1e-9), 0, 1)
        reduction_handles.append(
            Line2D(
                [0],
                [0],
                marker="o",
                linestyle="none",
                markerfacecolor="#C8CDD0",
                markeredgecolor=WHITE,
                markeredgewidth=0.5,
                markersize=np.sqrt(marker_size),
                label=f"{value:.1f}%",
            )
        )
    summary_ax.axis("off")
    summary_ax.text(0.5, 0.98, "Strategy mix", ha="center", va="top", fontsize=9, fontweight="bold", color=INK)
    donut_centers = [0.73, 0.39]
    for center_y, group in zip(donut_centers, GROUP_ORDER):
        inset = summary_ax.inset_axes([0.18, center_y - 0.14, 0.64, 0.28])
        group_shares = shares_count.loc[group, STRATEGY_ORDER].to_numpy(dtype=float)
        inset.pie(
            group_shares,
            colors=[STRATEGY_COLORS[item] for item in STRATEGY_ORDER],
            startangle=90,
            counterclock=False,
            wedgeprops={"width": 0.34, "edgecolor": WHITE, "linewidth": 0.8},
        )
        count = int(counts.loc[group].sum())
        inset.text(0, 0.08, group.replace("Global ", ""), ha="center", va="center", fontsize=7.2, fontweight="bold", color=GROUP_COLORS[group])
        inset.text(0, -0.18, f"n = {count}", ha="center", va="center", fontsize=6.3, color=MUTED)
        inset.set_aspect("equal")

    ax.legend(
        handles=reduction_handles,
        title="Maximum reduction",
        loc="upper left",
        bbox_to_anchor=(0.01, 0.84),
        fontsize=6.6,
        title_fontsize=6.8,
        labelspacing=0.7,
        handletextpad=0.5,
    )
    ring_handles = [
        Line2D([0], [0], marker="o", linestyle="none", markerfacecolor=WHITE, markeredgecolor=GROUP_COLORS[group], markeredgewidth=1.7, markersize=6.5, label=group)
        for group in GROUP_ORDER
    ]
    summary_ax.legend(
        handles=ring_handles,
        title="Outer ring",
        loc="center",
        bbox_to_anchor=(0.5, 0.19),
        fontsize=6.2,
        title_fontsize=6.5,
        labelspacing=0.45,
        handletextpad=0.4,
    )
    best.to_csv(OUTPUT_DIR / "figure6f_source_data.csv", index=False, encoding="utf-8-sig")
    save_figure(fig, "figure6f_global_best_intervention")


def main() -> None:
    configure_style()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    metadata, emission_long = load_metadata()
    world = gpd.read_file(WORLD_PATH)

    tests = emission_tests(emission_long)
    plot_6a_global_distribution(metadata, world)
    plot_6b_emission_trajectories(emission_long, tests)
    plot_6c_effect_sizes(tests)

    shap_shares = load_shap_shares(metadata)
    plot_6d_shap_mechanism(shap_shares)

    interventions = load_interventions(metadata)
    intervention_stats = intervention_tests(interventions)
    plot_6e_intervention_distributions(interventions, intervention_stats)
    plot_6f_global_best_intervention(interventions, world)

    print(f"Saved Figure 6 panels and source data to {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
