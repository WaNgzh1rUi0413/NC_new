from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.cm import ScalarMappable

from style import (
    COOL_BRIGHT,
    COOL_DARK,
    COOL_LIGHT,
    COOL_PALE,
    FEATURE_COLORS,
    GRID,
    NEUTRAL_DARK,
    NEUTRAL_LIGHT,
    NEUTRAL_MID,
    WARM_DARK,
    WARM_LIGHT,
    WARM_MAIN,
    WARM_PALE,
    WHITE,
    configure_matplotlib,
    save_svg_and_preview,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ORIGINAL_VISUALIZERS = Path(__file__).resolve().parent
if str(ORIGINAL_VISUALIZERS) not in sys.path:
    sys.path.insert(0, str(ORIGINAL_VISUALIZERS))

from shap_interaction_utils import (  # noqa: E402
    DISPLAY_NAMES,
    FEATURE_COLUMNS,
    best_model_type,
    load_model_bundle,
    shap_values,
)


DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "figures" / "submission_check" / "Figure3b"
OD_VALUES = list(range(1, 11))
OPERATIONAL_FEATURES = {"Average capacity", "Average speed limit"}
KEY_FEATURES = ["Average capacity", "Average speed limit", "Average degree", "Density"]
COMPACT_FONT_MULTIPLIER = 1.5
DISPLAY_NAME_OVERRIDES = {
    "Average capacity": "Road capacity",
    "Average speed limit": "Speed limit",
}
COMPACT_DISPLAY_NAME_OVERRIDES = {
    "Clustering coefficient": "Clustering\ncoefficient",
    "Average node strength": "Average node\nstrength",
    "Characteristic path length": "Characteristic\npath length",
    "Pearson degree correlation": "Pearson degree\ncorrelation",
}


def od_kind(od: int) -> str:
    return "OD" if od == 1 else f"{od}OD"


def shap_csv(od: int) -> Path:
    return PROJECT_ROOT / "output" / f"shap_values_{od_kind(od)}.csv"


def load_importance_across_demand() -> tuple[pd.DataFrame, pd.DataFrame]:
    frames = []
    for od in OD_VALUES:
        frame = pd.read_csv(shap_csv(od))
        required = {"feature", "mean_abs_shap"}
        if not required.issubset(frame.columns):
            raise ValueError(f"Missing columns {sorted(required)} in {shap_csv(od)}")
        frame = frame[["feature", "mean_abs_shap"]].copy()
        total = frame["mean_abs_shap"].sum()
        frame["importance_pct"] = frame["mean_abs_shap"] / total * 100.0
        frame["od"] = od
        frames.append(frame)

    long = pd.concat(frames, ignore_index=True)
    summary = (
        long.groupby("feature", as_index=False)
        .agg(
            mean_abs_shap=("mean_abs_shap", "mean"),
            sd_abs_shap=("mean_abs_shap", "std"),
            p95_abs_shap=("mean_abs_shap", lambda values: values.quantile(0.95)),
            max_abs_shap=("mean_abs_shap", "max"),
            mean_importance_pct=("importance_pct", "mean"),
        )
        .fillna(0.0)
        .sort_values("mean_abs_shap", ascending=False)
        .reset_index(drop=True)
    )
    return summary, long


def feature_family(feature: str) -> str:
    return "Operational" if feature in OPERATIONAL_FEATURES else "Topological"


def display_name(feature: str) -> str:
    return DISPLAY_NAME_OVERRIDES.get(feature, feature)


def compact_font(size: float) -> float:
    return size * COMPACT_FONT_MULTIPLIER


def compact_display_name(feature: str) -> str:
    return COMPACT_DISPLAY_NAME_OVERRIDES.get(feature, display_name(feature))


def load_shap_across_demand(
    model_choice: str,
    max_models: int | None,
    reused_od: str,
    reused_bundle: dict,
    reused_values: np.ndarray,
) -> tuple[np.ndarray, pd.DataFrame, pd.DataFrame, dict[str, str]]:
    values_by_od = []
    features_by_od = []
    source_frames = []
    model_types = {}

    for od in OD_VALUES:
        kind = od_kind(od)
        model_type = best_model_type(kind) if model_choice == "best" else model_choice
        if kind == reused_od and model_type == reused_bundle["model_type"]:
            bundle = reused_bundle
            values = reused_values
        else:
            bundle = load_model_bundle(model_type, kind, max_models)
            values = shap_values(bundle)

        raw_features = bundle["raw_df"][FEATURE_COLUMNS].reset_index(drop=True)
        raw_meta = bundle["raw_df"][["NO", "City"]].reset_index(drop=True)
        values_by_od.append(values)
        features_by_od.append(raw_features)
        model_types[kind] = bundle["model_type"]

        source = raw_meta.copy()
        source["OD"] = od
        source["Model"] = bundle["model_type"]
        for index, feature in enumerate(FEATURE_COLUMNS):
            source[f"Feature::{feature}"] = raw_features[feature]
            source[f"SHAP::{feature}"] = values[:, index]
        source_frames.append(source)

    return (
        np.vstack(values_by_od),
        pd.concat(features_by_od, ignore_index=True),
        pd.concat(source_frames, ignore_index=True),
        model_types,
    )


def add_row_bands(ax, count: int) -> None:
    for index in range(count):
        if index % 2 == 0:
            ax.axhspan(index - 0.5, index + 0.5, color=NEUTRAL_LIGHT, zorder=0)


def draw_importance(
    ax,
    summary: pd.DataFrame,
    compact: bool = False,
    show_ylabels: bool = True,
) -> None:
    ordered = summary.sort_values("mean_abs_shap", ascending=False).reset_index(drop=True)
    y = np.arange(len(ordered))
    means = ordered["mean_abs_shap"].to_numpy(dtype=float)
    errors = ordered["sd_abs_shap"].to_numpy(dtype=float)
    p95 = ordered["p95_abs_shap"].to_numpy(dtype=float)
    maxima = ordered["max_abs_shap"].to_numpy(dtype=float)

    add_row_bands(ax, len(ordered))
    ax.barh(y, -maxima, height=0.78, color="#6D9DCE", edgecolor="none", zorder=2)
    ax.barh(y, -p95, height=0.44, color="#E9BFC1", edgecolor="none", zorder=3)
    ax.barh(y, -means, height=0.20, color="#D98B3E", edgecolor="none", zorder=4)
    ax.axvline(0, color=NEUTRAL_DARK, linewidth=0.9, zorder=5)
    ax.set_yticks(y)
    ax.set_yticklabels(
        [display_name(feature) for feature in ordered["feature"]] if show_ylabels else []
    )
    ax.invert_yaxis()
    axis_max = max(maxima) * 1.08
    ax.set_xlim(-axis_max, 0)
    ticks = np.linspace(-axis_max, 0, 5)
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{abs(value):.02f}" for value in ticks])
    ax.xaxis.tick_top()
    ax.xaxis.set_label_position("top")
    ax.set_xlabel(
        "|SHAP value| across demand regimes",
        labelpad=7 if compact else 8,
        fontsize=compact_font(7.4) if compact else 10,
    )
    ax.xaxis.label.set_x(0.54)
    ax.yaxis.tick_right()
    if compact:
        ax.tick_params(axis="x", labelsize=compact_font(6.3))
    ax.tick_params(
        axis="y",
        length=0,
        pad=3 if compact else 5,
        labelsize=compact_font(6.3) if compact else 7.5,
    )
    ax.grid(axis="x", color=GRID, linewidth=0.55)
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_visible(False)

    statistic_handles = [
        plt.Rectangle((0, 0), 1, 1, color="#D98B3E", label="Mean"),
        plt.Rectangle((0, 0), 1, 1, color="#E9BFC1", label="95th percentile"),
        plt.Rectangle((0, 0), 1, 1, color="#6D9DCE", label="Maximum"),
    ]
    draw_importance_donut(ax, ordered, statistic_handles, compact=compact)


def draw_importance_donut(
    ax,
    ordered: pd.DataFrame,
    statistic_handles: list,
    compact: bool = False,
) -> None:
    inset = ax.inset_axes(
        [0.005, 0.018, 0.75, 0.40] if compact else [0.018, 0.018, 0.69, 0.42],
        zorder=15,
    )
    inset.set_facecolor("none")
    for spine in inset.spines.values():
        spine.set_visible(False)
    inset.set_xticks([])
    inset.set_yticks([])
    inset.set_title(
        "SHAP importance distribution",
        fontsize=compact_font(5.9) if compact else 7.4,
        pad=2 if compact else 4,
        loc="left",
    )

    top_features = ordered["feature"].head(4).tolist()
    category_labels = [*[display_name(feature) for feature in top_features], "Other metrics"]
    donut_colors = {"Average capacity": "#CC4049", "Average degree": "#E78676",
                    "Density": "#CB87C2", "Average speed limit": "#7F6CBD"}
    category_colors = [donut_colors[feature] for feature in top_features] + ["#6C9DCD"]

    mean_lookup = ordered.set_index("feature")["mean_abs_shap"]
    max_lookup = ordered.set_index("feature")["max_abs_shap"]
    mean_values = np.array(
        [mean_lookup[feature] for feature in top_features]
        + [mean_lookup.drop(index=top_features).sum()],
        dtype=float,
    )
    max_values = np.array(
        [max_lookup[feature] for feature in top_features]
        + [max_lookup.drop(index=top_features).sum()],
        dtype=float,
    )

    inset.pie(
        max_values,
        radius=0.80 if compact else 0.92,
        center=(-0.67, -0.06) if compact else (-0.56, -0.03),
        startangle=90,
        counterclock=False,
        colors=category_colors,
        wedgeprops={"width": 0.22, "edgecolor": WHITE, "linewidth": 0.7},
    )
    inner_wedges, _ = inset.pie(
        mean_values,
        radius=0.56 if compact else 0.64,
        center=(-0.67, -0.06) if compact else (-0.56, -0.03),
        startangle=90,
        counterclock=False,
        colors=category_colors,
        wedgeprops={"width": 0.24, "edgecolor": WHITE, "linewidth": 0.8},
    )
    mean_total = max(mean_values.sum(), 1e-12)
    for index, (wedge, value) in enumerate(zip(inner_wedges, mean_values)):
        angle = np.deg2rad((wedge.theta1 + wedge.theta2) / 2)
        percentage = value / mean_total * 100
        if percentage < 7:
            continue
        text_color = WHITE if index in {1, 4} else NEUTRAL_DARK
        inset.text(
            (-0.67 if compact else -0.56) + (0.45 if compact else 0.52) * np.cos(angle),
            (-0.06 if compact else -0.03) + (0.45 if compact else 0.52) * np.sin(angle),
            f"{percentage:.0f}%",
            ha="center",
            va="center",
            fontsize=compact_font(4.8) if compact else 6.3,
            color=text_color,
            fontweight="bold",
        )
    inset.annotate(
        "Maximum",
        xy=(-0.34, 0.58) if compact else (-0.18, 0.72),
        xytext=(-0.36, 0.78) if compact else (-0.08, 0.94),
        fontsize=compact_font(4.2) if compact else 5.5,
        ha="left",
        arrowprops={"arrowstyle": "-", "lw": 0.5, "color": NEUTRAL_DARK},
    )
    inset.annotate(
        "Mean",
        xy=(-0.36, 0.27) if compact else (-0.22, 0.35),
        xytext=(-0.18, 0.36) if compact else (-0.08, 0.47),
        fontsize=compact_font(4.2) if compact else 5.5,
        ha="left",
        arrowprops={"arrowstyle": "-", "lw": 0.5, "color": NEUTRAL_DARK},
    )
    category_legend = inset.legend(
        handles=[
            plt.Rectangle((0, 0), 1, 1, color=color, label=label)
            for label, color in zip(category_labels, category_colors)
        ],
        loc="center left",
        bbox_to_anchor=(0.62, 0.23) if compact else (0.58, 0.23),
        ncol=1,
        frameon=False,
        fontsize=compact_font(4.1) if compact else 5.2,
        handlelength=1.15,
        handleheight=0.75,
        labelspacing=0.35,
        borderaxespad=0,
    )
    inset.add_artist(category_legend)
    inset.legend(
        handles=statistic_handles,
        title="Summary statistic",
        loc="center left",
        bbox_to_anchor=(0.62, 0.70) if compact else (0.58, 0.70),
        ncol=1,
        frameon=False,
        fontsize=compact_font(4.1) if compact else 5.2,
        title_fontsize=compact_font(4.6) if compact else 5.8,
        handlelength=1.15,
        handleheight=0.75,
        labelspacing=0.35,
        borderaxespad=0,
    )
    inset.set_xlim(-1.52, 1.45)
    inset.set_ylim(-1.08, 1.08)


def draw_beeswarm(
    ax,
    values: np.ndarray,
    x_scaled: pd.DataFrame,
    ordered_features: list[str],
    rng: np.random.Generator,
    show_ylabels: bool = True,
    compact: bool = False,
    invert_y: bool = True,
    x_label: str = "SHAP value",
    point_size: float | None = None,
    point_alpha: float = 0.82,
) -> None:
    cmap = LinearSegmentedColormap.from_list("reference_warm_cool", ["#2E3C6D", "#6FCED8", "#E0D995", "#B65F3D"])
    max_abs = max(np.max(np.abs(values)), 1e-12)

    for row, feature in enumerate(ordered_features):
        index = FEATURE_COLUMNS.index(feature)
        feature_values = x_scaled[feature].to_numpy(dtype=float)
        shap_feature = values[:, index]
        order = np.argsort(shap_feature)
        feature_values = feature_values[order]
        shap_feature = shap_feature[order]
        normalized = (feature_values - np.min(feature_values)) / max(np.ptp(feature_values), 1e-12)
        jitter = rng.normal(0, 0.105, size=len(shap_feature))
        ax.scatter(
            shap_feature,
            row + jitter,
            c=normalized,
            cmap=cmap,
            vmin=0,
            vmax=1,
            s=point_size if point_size is not None else (9 if compact else 15),
            alpha=point_alpha,
            edgecolors=WHITE,
            linewidths=0.22,
            zorder=2,
        )

    ax.axvline(0, color=NEUTRAL_MID, linewidth=0.9, zorder=1)
    ax.set_yticks(np.arange(len(ordered_features)))
    if show_ylabels:
        ax.set_yticklabels([display_name(feature) for feature in ordered_features])
    else:
        ax.tick_params(axis="y", labelleft=False, labelright=False)
    ax.tick_params(axis="y", length=0)
    if compact:
        ax.tick_params(axis="x", labelsize=compact_font(6.3))
    if invert_y:
        ax.invert_yaxis()
    ax.set_xlabel(x_label, fontsize=compact_font(7.4) if compact else None)
    ax.grid(axis="x", color=GRID, linewidth=0.55)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    colorbar = ax.figure.colorbar(
        ScalarMappable(norm=Normalize(0, 1), cmap=cmap),
        ax=ax,
        pad=0.025,
        fraction=0.04,
        aspect=24,
    )
    colorbar.set_ticks([0, 1])
    colorbar.set_ticklabels(["Low", "High"])
    colorbar.set_label(
        "Feature value",
        labelpad=3,
        fontsize=compact_font(6.2) if compact else 9,
    )
    colorbar.ax.tick_params(
        labelsize=compact_font(5.7) if compact else 7.5,
        length=2,
    )
    colorbar.outline.set_linewidth(0.6)


def draw_demand_trends(ax, long: pd.DataFrame) -> None:
    for feature in KEY_FEATURES:
        subset = long[long["feature"] == feature].sort_values("od")
        ax.plot(
            subset["od"],
            subset["importance_pct"],
            color=FEATURE_COLORS[feature],
            linewidth=1.9,
            marker="o",
            markersize=4.0,
            markeredgecolor=NEUTRAL_DARK,
            markeredgewidth=0.35,
            label=display_name(feature),
            zorder=3,
        )

    ax.set_xticks(OD_VALUES)
    ax.set_xticklabels([f"{od}\u00d7" for od in OD_VALUES])
    ax.set_xlabel("OD-demand intensity")
    ax.set_ylabel("SHAP importance (%)")
    ax.grid(axis="y", color=GRID, linewidth=0.55)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="best", ncol=2, columnspacing=0.9, handlelength=1.7)


def parse_max_models(raw: str) -> int | None:
    if raw.strip().lower() == "all":
        return None
    value = int(raw)
    if value < 1:
        raise argparse.ArgumentTypeError("--max-models must be 'all' or a positive integer.")
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description="Create reference-palette SHAP panels.")
    parser.add_argument("--od", type=int, default=10, choices=OD_VALUES)
    parser.add_argument("--model", default="best", choices=["best", "xgboost", "random_forest"])
    parser.add_argument("--max-models", default="all")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()

    configure_matplotlib()
    summary, long = load_importance_across_demand()
    order = summary["feature"].tolist()
    max_models = parse_max_models(args.max_models)
    selected_od = od_kind(args.od)
    model_type = best_model_type(selected_od) if args.model == "best" else args.model
    bundle = load_model_bundle(model_type, selected_od, max_models)
    values = shap_values(bundle)
    overall_values, overall_features, overall_source, overall_model_types = load_shap_across_demand(
        args.model,
        max_models,
        selected_od,
        bundle,
        values,
    )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    summary.assign(family=summary["feature"].map(feature_family)).to_csv(
        args.output_dir / "shap_global_importance_source.csv",
        index=False,
        encoding="utf-8-sig",
    )
    long.to_csv(args.output_dir / "shap_demand_trends_source.csv", index=False, encoding="utf-8-sig")
    overall_source.to_csv(
        args.output_dir / "shap_beeswarm_1-10OD_source.csv",
        index=False,
        encoding="utf-8-sig",
    )

    fig_bar, ax_bar = plt.subplots(figsize=(5.35, 4.25))
    draw_importance(ax_bar, summary)
    fig_bar.subplots_adjust(left=0.055, right=0.72, top=0.86, bottom=0.06)
    save_svg_and_preview(fig_bar, args.output_dir / "shap_global_importance")
    plt.close(fig_bar)

    fig_swarm_all, ax_swarm_all = plt.subplots(figsize=(5.0, 4.0))
    draw_beeswarm(
        ax_swarm_all,
        overall_values,
        overall_features,
        order,
        np.random.default_rng(42),
        x_label="SHAP value across 1×–10× OD",
        point_size=5.0,
        point_alpha=0.58,
    )
    save_svg_and_preview(fig_swarm_all, args.output_dir / "shap_beeswarm_1-10OD")
    plt.close(fig_swarm_all)

    fig_combined = plt.figure(figsize=(5.55, 4.30))
    combined_grid = fig_combined.add_gridspec(
        1,
        3,
        width_ratios=[1.31, 0.70, 1.04],
        wspace=0.00,
        left=0.040,
        right=0.970,
        top=0.88,
        bottom=0.07,
    )
    ax_importance = fig_combined.add_subplot(combined_grid[0, 0])
    ax_labels = fig_combined.add_subplot(combined_grid[0, 1], sharey=ax_importance)
    ax_beeswarm = fig_combined.add_subplot(combined_grid[0, 2], sharey=ax_importance)
    draw_importance(ax_importance, summary, compact=True, show_ylabels=False)
    ax_labels.set_xlim(0, 1)
    ax_labels.set_ylim(ax_importance.get_ylim())
    ax_labels.axis("off")
    for row, feature in enumerate(order):
        ax_labels.text(
            0.50,
            row,
            compact_display_name(feature),
            fontsize=compact_font(5.7),
            ha="center",
            va="center",
            color=NEUTRAL_DARK,
            linespacing=1.18,
        )
    draw_beeswarm(
        ax_beeswarm,
        overall_values,
        overall_features,
        order,
        np.random.default_rng(42),
        show_ylabels=False,
        compact=True,
        invert_y=False,
        x_label="SHAP value across 1×–10× OD",
        point_size=4.2,
        point_alpha=0.56,
    )
    save_svg_and_preview(
        fig_combined,
        args.output_dir / "shap_global_importance_with_beeswarm_1-10OD",
    )
    plt.close(fig_combined)

    fig_trend, ax_trend = plt.subplots(figsize=(5.2, 3.4))
    draw_demand_trends(ax_trend, long)
    save_svg_and_preview(fig_trend, args.output_dir / "shap_key_feature_demand_trends")
    plt.close(fig_trend)

    print(f"Selected-OD model: {model_type}; models averaged: {len(bundle['models'])}")
    print(f"Overall beeswarm models by OD: {overall_model_types}")
    print(f"Saved individual SVG panels and one compact 1-10OD combined panel in {args.output_dir}")


if __name__ == "__main__":
    main()
