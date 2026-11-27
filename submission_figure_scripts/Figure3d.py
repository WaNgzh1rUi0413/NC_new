from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.patheffects as path_effects
import numpy as np
import pandas as pd
from scipy.interpolate import PchipInterpolator
from scipy.stats import wilcoxon


PROJECT_ROOT = Path(__file__).resolve().parents[1]
VISUALIZER_DIR = Path(__file__).resolve().parent
if str(VISUALIZER_DIR) not in sys.path:
    sys.path.insert(0, str(VISUALIZER_DIR))

from style import (  # noqa: E402
    COOL_MAIN,
    GRID,
    NEUTRAL_DARK,
    NEUTRAL_LIGHT,
    NEUTRAL_MID,
    WARM_DARK,
    WHITE,
    configure_matplotlib,
    save_svg_and_preview,
)


OD_VALUES = np.arange(1, 11)
FEATURES = [
    "Average capacity",
    "Average speed limit",
    "Density",
    "Average degree",
]
DISPLAY_NAMES = {
    "Average capacity": "Road capacity",
    "Average speed limit": "Speed limit",
}
OPERATIONAL_FEATURES = {"Average capacity", "Average speed limit"}
OUTPUT_DIR = PROJECT_ROOT / "figures" / "submission_check" / "Figure3d"
CITY_SHAP_SOURCE = PROJECT_ROOT / "figures" / "submission_check" / "Figure3b" / "shap_beeswarm_1-10OD_source.csv"
FEATURE_COLORS = {"Average capacity": "#6A95C6", "Average speed limit": "#7A68B2",
                  "Density": "#DC8274", "Average degree": "#C584BC"}
FIGURE_D_OPERATIONAL = "#769BC7"
FIGURE_D_TOPOLOGICAL = "#DA7D88"
FIGURE_D_BAR_ALPHA = 1.0


def shap_path(od: int) -> Path:
    suffix = "OD" if od == 1 else f"{od}OD"
    return PROJECT_ROOT / "output" / f"shap_values_{suffix}.csv"


def load_source() -> pd.DataFrame:
    rows: list[dict[str, float | int | str]] = []
    for od in OD_VALUES:
        frame = pd.read_csv(shap_path(int(od)))
        required = {"feature", "mean_abs_shap"}
        if not required.issubset(frame.columns):
            raise ValueError(f"Missing columns {sorted(required)} in {shap_path(int(od))}")

        total = float(frame["mean_abs_shap"].sum())
        if total <= 0:
            raise ValueError(f"Non-positive total SHAP importance in {shap_path(int(od))}")

        for item in frame.itertuples(index=False):
            rows.append(
                {
                    "od": int(od),
                    "feature": str(item.feature),
                    "mean_abs_shap": float(item.mean_abs_shap),
                    "importance_pct": float(item.mean_abs_shap) / total * 100.0,
                    "family": (
                        "Operational"
                        if str(item.feature) in OPERATIONAL_FEATURES
                        else "Topological"
                    ),
                }
            )
    return pd.DataFrame(rows)


def smooth_curve(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    dense_x = np.linspace(float(x.min()), float(x.max()), 360)
    dense_y = PchipInterpolator(x, y)(dense_x)
    return dense_x, dense_y


def draw_main_trends(ax: plt.Axes, source: pd.DataFrame) -> None:
    ax.set_xlim(0.72, 10.72)
    ax.set_ylim(0, 50)

    for start, end in [(0.72, 1.35), (4.70, 5.30), (9.70, 10.30)]:
        ax.axvspan(start, end, color=NEUTRAL_LIGHT, alpha=0.72, linewidth=0, zorder=0)

    end_label_positions = {
        "Average capacity": 25.1,
        "Density": 23.1,
        "Average degree": 20.8,
        "Average speed limit": 14.7,
    }
    middle_label_positions = {
        "Average capacity": (5.12, 27.0, "left"),
        "Density": (5.16, 21.0, "left"),
        "Average degree": (4.82, 18.0, "right"),
        "Average speed limit": (5.16, 14.5, "left"),
    }
    start_label_positions = {
        "Average capacity": (1.22, 45.8),
        "Average speed limit": (1.22, 18.4),
        "Average degree": (1.22, 10.0),
        "Density": (1.22, 6.1),
    }
    numeric_effects = [path_effects.withStroke(linewidth=2.0, foreground=WHITE)]

    for feature in FEATURES:
        subset = source[source["feature"] == feature].sort_values("od")
        x = subset["od"].to_numpy(dtype=float)
        y = subset["importance_pct"].to_numpy(dtype=float)
        dense_x, dense_y = smooth_curve(x, y)
        color = FEATURE_COLORS[feature]

        ax.plot(
            dense_x,
            dense_y,
            color=WHITE,
            linewidth=5.3,
            solid_capstyle="round",
            zorder=2,
        )
        ax.plot(
            dense_x,
            dense_y,
            color=color,
            linewidth=2.8,
            solid_capstyle="round",
            label=DISPLAY_NAMES.get(feature, feature),
            zorder=3,
        )
        ax.scatter(
            x,
            y,
            s=22,
            facecolor=WHITE,
            edgecolor=color,
            linewidth=1.25,
            zorder=4,
        )
        key_mask = np.isin(x, [1, 5, 10])
        ax.scatter(
            x[key_mask],
            y[key_mask],
            s=46,
            facecolor=color,
            edgecolor=WHITE,
            linewidth=1.2,
            zorder=5,
        )

        start_x, start_y = start_label_positions[feature]
        ax.text(
            start_x,
            start_y,
            f"{y[0]:.1f}",
            color=color,
            fontsize=7.4,
            fontweight="bold",
            va="bottom",
            ha="left",
            path_effects=numeric_effects,
            zorder=7,
        )
        middle_index = int(np.flatnonzero(np.isclose(x, 5.0))[0])
        middle_value = y[middle_index]
        middle_x, middle_y, middle_ha = middle_label_positions[feature]
        ax.plot(
            [5.0, middle_x],
            [middle_value, middle_y],
            color=color,
            linewidth=0.65,
            alpha=0.9,
            zorder=5,
        )
        ax.text(
            middle_x,
            middle_y,
            f"{middle_value:.1f}",
            color=color,
            fontsize=7.4,
            fontweight="bold",
            va="center",
            ha=middle_ha,
            path_effects=numeric_effects,
            zorder=6,
        )
        ax.text(
            10.13,
            end_label_positions[feature],
            f"{y[-1]:.1f}",
            color=color,
            fontsize=7.4,
            fontweight="bold",
            va="center",
            ha="left",
            path_effects=numeric_effects,
            zorder=7,
        )

    ax.annotate(
        "Topology gains influence as demand intensifies",
        xy=(7.4, 21.0),
        xytext=(4.15, 39.2),
        color=NEUTRAL_DARK,
        fontsize=8.5,
        fontweight="bold",
        arrowprops={
            "arrowstyle": "-|>",
            "color": NEUTRAL_MID,
            "linewidth": 1.0,
            "shrinkA": 3,
            "shrinkB": 3,
        },
    )

    ax.set_ylabel("SHAP importance (%)", fontsize=9.5, fontweight="bold")
    ax.set_xticks(OD_VALUES)
    ax.set_xticklabels([f"{od}×" for od in OD_VALUES])
    ax.tick_params(axis="x", labelbottom=True, length=3, pad=2)
    ax.set_yticks(np.arange(0, 51, 10))
    ax.grid(axis="y", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["bottom"].set_visible(True)
    ax.spines["bottom"].set_color(NEUTRAL_DARK)
    ax.spines["bottom"].set_linewidth(0.8)
    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.53, 1.02),
        ncol=4,
        fontsize=6.7,
        handlelength=1.8,
        columnspacing=0.8,
        frameon=False,
    )


def load_city_shift_distribution() -> tuple[pd.DataFrame, pd.DataFrame]:
    if not CITY_SHAP_SOURCE.exists():
        raise FileNotFoundError(
            f"Missing {CITY_SHAP_SOURCE}. Run shap_reference_style.py first."
        )

    raw = pd.read_csv(CITY_SHAP_SOURCE)
    shap_columns = [column for column in raw.columns if column.startswith("SHAP::")]
    if not shap_columns:
        raise ValueError(f"No sample-level SHAP columns found in {CITY_SHAP_SOURCE}")

    absolute = raw[shap_columns].abs()
    row_totals = absolute.sum(axis=1).replace(0, np.nan)
    shares = absolute.div(row_totals, axis=0) * 100.0
    rows: list[pd.DataFrame] = []
    stats_rows: list[dict[str, float | int | str]] = []

    for feature in FEATURES:
        column = f"SHAP::{feature}"
        frame = raw[["NO", "City", "OD"]].copy()
        frame["share_pct"] = shares[column]
        city_od = (
            frame.groupby(["NO", "City", "OD"], as_index=False)["share_pct"].mean()
        )
        low = (
            city_od[city_od["OD"] == 1]
            .set_index(["NO", "City"])["share_pct"]
            .rename("od1_share")
        )
        high = (
            city_od[city_od["OD"] == 10]
            .set_index(["NO", "City"])["share_pct"]
            .rename("od10_share")
        )
        paired = pd.concat([low, high], axis=1).dropna().reset_index()
        paired["change_pp"] = paired["od10_share"] - paired["od1_share"]
        paired["feature"] = feature
        rows.append(paired)

        statistic, p_value = wilcoxon(
            paired["od10_share"],
            paired["od1_share"],
            alternative="two-sided",
        )
        stats_rows.append(
            {
                "feature": feature,
                "n_cities": len(paired),
                "median_change_pp": paired["change_pp"].median(),
                "q1_change_pp": paired["change_pp"].quantile(0.25),
                "q3_change_pp": paired["change_pp"].quantile(0.75),
                "wilcoxon_statistic": statistic,
                "p_value_two_sided": p_value,
            }
        )

    return pd.concat(rows, ignore_index=True), pd.DataFrame(stats_rows)


def significance_stars(p_value: float) -> str:
    if p_value < 0.001:
        return "***"
    if p_value < 0.01:
        return "**"
    if p_value < 0.05:
        return "*"
    return "ns"


def adjacent_pairwise_statistics(shifts: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, float | int | str]] = []
    for first, second in zip(FEATURES[:-1], FEATURES[1:]):
        first_values = (
            shifts.loc[shifts["feature"] == first]
            .set_index("NO")["change_pp"]
        )
        second_values = (
            shifts.loc[shifts["feature"] == second]
            .set_index("NO")["change_pp"]
        )
        shared_ids = first_values.index.intersection(second_values.index)
        statistic, p_value = wilcoxon(
            first_values.loc[shared_ids],
            second_values.loc[shared_ids],
            alternative="two-sided",
        )
        rows.append(
            {
                "first_feature": first,
                "second_feature": second,
                "n_cities": len(shared_ids),
                "wilcoxon_statistic": statistic,
                "p_value_two_sided": p_value,
                "significance": significance_stars(p_value),
            }
        )
    return pd.DataFrame(rows)


def draw_city_shift_distribution(
    ax: plt.Axes,
    shifts: pd.DataFrame,
    adjacent_stats: pd.DataFrame,
) -> None:
    rng = np.random.default_rng(42)
    positions = np.arange(len(FEATURES))
    ax.axvspan(-48, 0, color="#EDF4FA", alpha=0.95, linewidth=0, zorder=0)
    ax.axvspan(0, 60, color="#FBEDEC", alpha=0.95, linewidth=0, zorder=0)
    ax.axvline(0, color=NEUTRAL_DARK, linewidth=0.85, zorder=2)

    for row, feature in enumerate(FEATURES):
        values = shifts.loc[shifts["feature"] == feature, "change_pp"].to_numpy()
        color = FEATURE_COLORS[feature]
        violin = ax.violinplot(
            values,
            positions=[row],
            vert=False,
            widths=0.70,
            showmeans=False,
            showmedians=False,
            showextrema=False,
            points=120,
        )
        for body in violin["bodies"]:
            vertices = body.get_paths()[0].vertices
            vertices[:, 1] = np.minimum(vertices[:, 1], row)
            body.set_facecolor(color)
            body.set_edgecolor(color)
            body.set_linewidth(0.8)
            body.set_alpha(0.34)
            body.set_zorder(1)

        jitter = rng.uniform(0.06, 0.30, size=len(values))
        ax.scatter(
            values,
            row + jitter,
            s=5.0,
            color=color,
            alpha=0.28,
            edgecolors="none",
            rasterized=False,
            zorder=2,
        )
        q1, median, q3 = np.quantile(values, [0.25, 0.50, 0.75])
        ax.plot([q1, q3], [row, row], color=color, linewidth=4.0, zorder=4)
        ax.scatter(
            median,
            row,
            s=32,
            color=WHITE,
            edgecolor=color,
            linewidth=1.3,
            zorder=5,
        )
        ax.text(
            median + (1.0 if median >= 0 else -1.0),
            row - 0.29,
            f"{median:+.1f}",
            color=color,
            fontsize=7.2,
            fontweight="bold",
            ha="left" if median >= 0 else "right",
            va="center",
        )
    bracket_x = 54.5
    bracket_inner_x = 53.1
    ax.plot(
        [bracket_x, bracket_x],
        [positions[0], positions[-1]],
        color=NEUTRAL_DARK,
        linewidth=0.9,
        zorder=5,
    )
    for row in positions:
        ax.plot(
            [bracket_inner_x, bracket_x],
            [row, row],
            color=NEUTRAL_DARK,
            linewidth=0.9,
            solid_capstyle="round",
            zorder=5,
        )
    for pair_index, result in adjacent_stats.reset_index(drop=True).iterrows():
        ax.text(
            57.3,
            pair_index + 0.5,
            str(result["significance"]),
            color=NEUTRAL_DARK,
            fontsize=8.0,
            fontweight="bold",
            ha="center",
            va="center",
        )

    ax.set_yticks(positions)
    ax.set_yticklabels([DISPLAY_NAMES.get(feature, feature) for feature in FEATURES])
    ax.invert_yaxis()
    ax.set_xlim(-48, 60)
    ax.set_xticks([-40, -20, 0, 20, 40])
    ax.set_xlabel(
        "10× − 1× OD change in |SHAP| share (pp)",
        fontsize=7.5,
        fontweight="bold",
    )
    ax.set_title(
        "City-level SHAP shifts",
        fontsize=9.2,
        fontweight="bold",
        pad=7,
    )
    ax.text(
        0.80,
        0.985,
        "Adjacent paired Wilcoxon\n*** P < 0.001; * P < 0.05",
        transform=ax.transAxes,
        fontsize=6.7,
        color=NEUTRAL_DARK,
        ha="right",
        va="top",
        linespacing=1.12,
    )
    ax.tick_params(axis="y", length=0, labelsize=6.7, pad=3)
    ax.tick_params(axis="x", labelsize=6.5, pad=2)
    ax.grid(axis="x", color=WHITE, linewidth=0.8)
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_visible(False)


def draw_family_transition(ax: plt.Axes, source: pd.DataFrame) -> None:
    source = source[source["feature"].isin(FEATURES)].copy()
    family = (
        source.groupby(["od", "family"], as_index=False)["importance_pct"]
        .sum()
        .pivot(index="od", columns="family", values="importance_pct")
        .reindex(OD_VALUES)
    )
    family_total = family.sum(axis=1).to_numpy(dtype=float)
    operational = family["Operational"].to_numpy(dtype=float) / family_total * 100.0
    topological = family["Topological"].to_numpy(dtype=float) / family_total * 100.0
    dense_x, dense_operational = smooth_curve(OD_VALUES.astype(float), operational)
    _, dense_topological = smooth_curve(OD_VALUES.astype(float), topological)

    ax.fill_between(
        dense_x,
        0,
        dense_operational,
        color=FIGURE_D_OPERATIONAL,
        alpha=FIGURE_D_BAR_ALPHA,
        linewidth=0,
        label="Operational metrics",
    )
    ax.fill_between(
        dense_x,
        dense_operational,
        dense_operational + dense_topological,
        color=FIGURE_D_TOPOLOGICAL,
        alpha=FIGURE_D_BAR_ALPHA,
        linewidth=0,
        label="Topological metrics",
    )
    ax.plot(dense_x, dense_operational, color=WHITE, linewidth=1.6, zorder=3)
    ax.axhline(50, color=WHITE, linewidth=0.65, linestyle=(0, (3, 3)), alpha=0.9)

    delta = topological - operational
    crossing = None
    for index in range(len(delta) - 1):
        if delta[index] <= 0 < delta[index + 1]:
            fraction = -delta[index] / (delta[index + 1] - delta[index])
            crossing = OD_VALUES[index] + fraction
            break
    if crossing is not None:
        ax.axvline(crossing, color=NEUTRAL_DARK, linewidth=0.8, linestyle=(0, (2, 2)))
        ax.text(
            crossing + 0.10,
            82,
            "Topology becomes dominant",
            fontsize=7.5,
            fontweight="bold",
            color=WHITE,
            ha="left",
            va="center",
        )

    ax.text(
        1.1,
        operational[0] / 2,
        f"Operational  {operational[0]:.0f}%",
        color=WHITE,
        fontsize=7.3,
        fontweight="bold",
        va="center",
    )
    ax.text(
        9.9,
        operational[-1] + topological[-1] / 2,
        f"Topological  {topological[-1]:.0f}%",
        color=WHITE,
        fontsize=7.3,
        fontweight="bold",
        va="center",
        ha="right",
    )

    ax.set_xlim(0.72, 10.30)
    ax.set_ylim(0, 111)
    ax.set_xticks(OD_VALUES)
    ax.set_xticklabels([f"{od}\u00d7" for od in OD_VALUES])
    ax.set_yticks([])
    ax.set_xlabel("OD-demand intensity", fontsize=9.5, fontweight="bold")
    ax.tick_params(axis="x", length=3, pad=2)
    for spine in ax.spines.values():
        spine.set_visible(False)


def main() -> None:
    configure_matplotlib()
    plt.rcParams["font.family"] = "Arial"
    plt.rcParams["font.sans-serif"] = ["Arial"]
    source = load_source()
    city_shifts, shift_stats = load_city_shift_distribution()
    adjacent_stats = adjacent_pairwise_statistics(city_shifts)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    source.to_csv(
        OUTPUT_DIR / "shap_demand_transition_source.csv",
        index=False,
        encoding="utf-8-sig",
    )
    city_shifts.to_csv(
        OUTPUT_DIR / "shap_city_shift_distribution_source.csv",
        index=False,
        encoding="utf-8-sig",
    )
    shift_stats.to_csv(
        OUTPUT_DIR / "shap_city_shift_wilcoxon_statistics.csv",
        index=False,
        encoding="utf-8-sig",
    )
    adjacent_stats.to_csv(
        OUTPUT_DIR / "shap_city_shift_adjacent_wilcoxon_statistics.csv",
        index=False,
        encoding="utf-8-sig",
    )

    figure = plt.figure(figsize=(10.0, 3.80))
    grid = figure.add_gridspec(
        2,
        2,
        height_ratios=[3.55, 0.592],
        width_ratios=[1.35, 1.00],
        hspace=0.24,
        wspace=0.25,
        left=0.055,
        right=0.980,
        top=0.965,
        bottom=0.12,
    )
    main_ax = figure.add_subplot(grid[0, 0])
    shift_ax = figure.add_subplot(grid[0, 1])
    family_ax = figure.add_subplot(grid[1, :])
    draw_main_trends(main_ax, source)
    draw_city_shift_distribution(shift_ax, city_shifts, adjacent_stats)
    draw_family_transition(family_ax, source)

    save_svg_and_preview(
        figure,
        OUTPUT_DIR / "shap_demand_transition_fancy",
        dpi=450,
    )
    plt.close(figure)
    print(f"Saved redesigned Figure c assets in {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
