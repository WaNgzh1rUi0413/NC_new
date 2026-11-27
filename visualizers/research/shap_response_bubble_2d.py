from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.cm import ScalarMappable
from matplotlib.colors import LinearSegmentedColormap, Normalize
from style import (
    COOL_BRIGHT,
    COOL_DARK,
    COOL_LIGHT,
    COOL_MAIN,
    COOL_PALE,
    GRID,
    NEUTRAL_DARK,
    NEUTRAL_MID,
    WARM_DARK,
    WARM_LIGHT,
    WARM_MAIN,
    WARM_PALE,
    WHITE,
    configure_matplotlib,
    save_svg_and_preview,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
ORIGINAL_VISUALIZERS = PROJECT_ROOT / "visualizers"
if str(ORIGINAL_VISUALIZERS) not in sys.path:
    sys.path.insert(0, str(ORIGINAL_VISUALIZERS))

from shap_interaction_utils import (  # noqa: E402
    FEATURE_COLUMNS,
    best_model_type,
    load_model_bundle,
    predict_original_units,
)


DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "figures" / "visualizers_new" / "shap_response_bubble_2d"
PANEL_SPECS = {
    "operational": {
        "x": "Average speed limit",
        "y": "Average capacity",
        "xlabel": "Speed limit",
        "ylabel": "Road capacity",
        "title": "Operational metrics",
    },
    "topological": {
        "x": "Density",
        "y": "Average degree",
        "xlabel": "Density",
        "ylabel": "Average degree",
        "title": "Topological metrics",
    },
}

PANEL_CMAPS = {
    "operational": LinearSegmentedColormap.from_list(
        "operational_response",
        [WARM_PALE, WARM_LIGHT, WARM_MAIN, WARM_DARK],
    ),
    "topological": LinearSegmentedColormap.from_list(
        "topological_response",
        [COOL_PALE, COOL_LIGHT, COOL_BRIGHT, COOL_MAIN, COOL_DARK],
    ),
}
SIZE_MIN = 34.0
SIZE_MAX = 360.0
GRID_POINTS = 90
FONT_SCALE = 1.8


def od_kind(od: int) -> str:
    return "OD" if od == 1 else f"{od}OD"


def emission_column(od: int) -> str:
    return "Normalized carbon emissions_OD" if od == 1 else f"Normalized carbon emissions_{od}OD"


def load_city_data(bundle: dict, od: int) -> pd.DataFrame:
    target = emission_column(od)
    columns = ["NO", "City", "Country", *FEATURE_COLUMNS, target]
    data = bundle["raw_df"].copy()
    source = pd.read_excel(
        next((PROJECT_ROOT / "data").glob("*0307.xlsx")),
        sheet_name="Sheet3",
        usecols=columns,
    )
    source = source.dropna(subset=[*FEATURE_COLUMNS, target])
    if len(source) != len(data):
        raise ValueError(
            f"Expected {len(data)} rows matching the model data, found {len(source)}."
        )
    return source.reset_index(drop=True)


def scale_area(
    values: pd.Series,
    *,
    low: float | None = None,
    high: float | None = None,
) -> np.ndarray:
    raw = values.to_numpy(dtype=float)
    low = float(np.nanmin(raw)) if low is None else float(low)
    high = float(np.nanmax(raw)) if high is None else float(high)
    if np.isclose(low, high):
        return np.full(raw.shape, (SIZE_MIN + SIZE_MAX) / 2)
    normalized = np.clip((raw - low) / (high - low), 0.0, 1.0)
    return SIZE_MIN + np.sqrt(normalized) * (SIZE_MAX - SIZE_MIN)


def response_surface(
    bundle: dict,
    data: pd.DataFrame,
    x_feature: str,
    y_feature: str,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    x_low, x_high = data[x_feature].quantile([0.01, 0.99])
    y_low, y_high = data[y_feature].quantile([0.01, 0.99])
    x_grid = np.linspace(float(x_low), float(x_high), GRID_POINTS)
    y_grid = np.linspace(float(y_low), float(y_high), GRID_POINTS)
    xx, yy = np.meshgrid(x_grid, y_grid)

    reference = data[FEATURE_COLUMNS].median(numeric_only=True)
    grid = pd.DataFrame(
        np.tile(reference.to_numpy(dtype=float), (xx.size, 1)),
        columns=FEATURE_COLUMNS,
    )
    grid[x_feature] = xx.ravel()
    grid[y_feature] = yy.ravel()
    predictions = predict_original_units(bundle, grid).reshape(xx.shape)
    return xx, yy, predictions


def select_labels(
    data: pd.DataFrame,
    x_feature: str,
    y_feature: str,
    target: str,
    count: int,
) -> pd.DataFrame:
    if count <= 0:
        return data.iloc[0:0]
    coordinates = data[[x_feature, y_feature]].to_numpy(dtype=float)
    spans = np.ptp(coordinates, axis=0)
    coordinates = (coordinates - np.min(coordinates, axis=0)) / np.where(spans > 0, spans, 1.0)
    emissions = data[target].to_numpy(dtype=float)
    emission_span = np.ptp(emissions)
    emission_score = (emissions - np.min(emissions)) / (emission_span if emission_span > 0 else 1.0)

    selected = [int(np.argmax(emission_score))]
    while len(selected) < min(count, len(data)):
        remaining = np.array([index for index in range(len(data)) if index not in selected])
        distances = np.linalg.norm(
            coordinates[remaining, None, :] - coordinates[np.array(selected)][None, :, :],
            axis=2,
        )
        score = distances.min(axis=1) + 0.18 * emission_score[remaining]
        selected.append(int(remaining[np.argmax(score)]))
    return data.iloc[selected]


def add_city_labels(ax, labels: pd.DataFrame, x_feature: str, y_feature: str) -> None:
    offsets = [(6, 6), (6, -8), (-6, 6), (-6, -8), (9, 0), (-9, 0)]
    x_min, x_max = ax.get_xlim()
    y_min, y_max = ax.get_ylim()
    x_span = max(x_max - x_min, 1e-12)
    y_span = max(y_max - y_min, 1e-12)
    for index, (_, row) in enumerate(labels.iterrows()):
        x_offset, y_offset = offsets[index % len(offsets)]
        x_value = float(row[x_feature])
        y_value = float(row[y_feature])
        if x_value > x_min + 0.82 * x_span:
            x_offset = -8
        elif x_value < x_min + 0.18 * x_span:
            x_offset = 8
        if y_value > y_min + 0.88 * y_span:
            y_offset = -8
        if (
            x_value > x_min + 0.62 * x_span
            and y_value < y_min + 0.30 * y_span
        ):
            continue
        ax.annotate(
            str(row["City"]),
            (x_value, y_value),
            xytext=(x_offset, y_offset),
            textcoords="offset points",
            ha="left" if x_offset > 0 else "right",
            va="bottom" if y_offset >= 0 else "top",
            fontsize=6.0 * FONT_SCALE,
            color=NEUTRAL_DARK,
            arrowprops={"arrowstyle": "-", "color": NEUTRAL_MID, "lw": 0.45},
            bbox={"facecolor": WHITE, "edgecolor": "none", "alpha": 0.70, "pad": 0.3},
            zorder=6,
        )


def size_legend(ax, emissions: pd.Series) -> None:
    emission_values = emissions.to_numpy(dtype=float)
    values = np.quantile(emission_values, [0.25, 0.50, 0.75, 1.0])
    areas = scale_area(
        pd.Series(values),
        low=float(np.nanmin(emission_values)),
        high=float(np.nanmax(emission_values)),
    )
    legend_ax = ax.inset_axes([0.62, 0.018, 0.36, 0.27], zorder=8)
    legend_ax.set_xlim(0, 1)
    legend_ax.set_ylim(0, 1)
    legend_ax.set_aspect("equal", adjustable="box")
    legend_ax.axis("off")
    legend_ax.text(
        0.0,
        0.97,
        "Normalized\nemissions",
        ha="left",
        va="top",
        fontsize=7.0 * FONT_SCALE,
        linespacing=1.15,
        color=NEUTRAL_DARK,
    )

    # Use scatter markers here as well so legend and panel bubbles share the
    # same physical area in points squared at every export size.
    ax.figure.canvas.draw()
    bbox = legend_ax.get_window_extent()
    width_pt = bbox.width * 72.0 / ax.figure.dpi
    height_pt = bbox.height * 72.0 / ax.figure.dpi
    radii_x = np.sqrt(areas) / (2.0 * width_pt)
    radii_y = np.sqrt(areas) / (2.0 * height_pt)
    center_x = 0.28
    bottom = 0.055
    entries = sorted(
        zip(values, areas, radii_x, radii_y),
        key=lambda item: item[1],
    )
    for _, area, _, radius_y in reversed(entries):
        legend_ax.scatter(
            [center_x],
            [bottom + radius_y],
            s=[area],
            facecolor=WHITE,
            edgecolor=NEUTRAL_DARK,
            linewidth=0.65,
            zorder=2,
        )
    label_positions = np.linspace(0.18, 0.62, len(entries))
    for (value, _, radius_x, radius_y), label_y in zip(entries, label_positions):
        center_y = bottom + radius_y
        legend_ax.plot(
            [center_x + radius_x, 0.59],
            [center_y, label_y],
            color=NEUTRAL_MID,
            linewidth=0.45,
        )
        legend_ax.text(
            0.62,
            label_y,
            f"{value:.3f}",
            ha="left",
            va="center",
            fontsize=6.5 * FONT_SCALE,
            color=NEUTRAL_DARK,
        )


def draw_panel(
    panel: str,
    data: pd.DataFrame,
    bundle: dict,
    od: int,
    norm: Normalize,
    label_count: int,
    output_dir: Path,
) -> Path:
    spec = PANEL_SPECS[panel]
    cmap = PANEL_CMAPS[panel]
    target = emission_column(od)
    xx, yy, response = response_surface(bundle, data, spec["x"], spec["y"])
    sizes = scale_area(data[target])
    predicted = data["Predicted normalized emissions"].to_numpy(dtype=float)

    fig, ax = plt.subplots(figsize=(6.4, 5.0))
    ax.contourf(
        xx,
        yy,
        response,
        levels=np.linspace(norm.vmin, norm.vmax, 15),
        cmap=cmap,
        norm=norm,
        alpha=0.58,
        antialiased=True,
        zorder=0,
    )
    ax.contour(
        xx,
        yy,
        response,
        levels=np.linspace(norm.vmin, norm.vmax, 7),
        colors=NEUTRAL_MID,
        linewidths=0.35,
        alpha=0.48,
        zorder=1,
    )

    ax.scatter(
        data[spec["x"]],
        data[spec["y"]],
        s=sizes,
        c=predicted,
        cmap=cmap,
        norm=norm,
        alpha=0.88,
        edgecolors=NEUTRAL_DARK,
        linewidths=0.55,
        zorder=4,
    )

    add_city_labels(
        ax,
        select_labels(data, spec["x"], spec["y"], target, label_count),
        spec["x"],
        spec["y"],
    )
    size_legend(ax, data[target])

    colorbar = fig.colorbar(
        ScalarMappable(norm=norm, cmap=cmap),
        ax=ax,
        pad=0.025,
        fraction=0.045,
        aspect=24,
    )
    colorbar.set_label("Predicted normalized emissions", labelpad=5)
    colorbar.outline.set_linewidth(0.6)

    ax.set_xlabel(spec["xlabel"])
    ax.set_ylabel(spec["ylabel"])
    ax.set_title(f"{spec['title']} | {od}× OD", loc="left", fontweight="bold", pad=8)
    ax.grid(color=GRID, linewidth=0.50, alpha=0.72)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.margins(x=0.07, y=0.08)

    stem = output_dir / f"shap_response_bubble_{panel}_{od}OD"
    svg_path, _ = save_svg_and_preview(fig, stem)
    plt.close(fig)

    source = data[
        [
            "NO",
            "City",
            "Country",
            spec["x"],
            spec["y"],
            target,
            "Predicted normalized emissions",
        ]
    ].copy()
    source["bubble_area_pt2"] = sizes
    source.to_csv(
        stem.with_name(f"{stem.name}_cities.csv"),
        index=False,
        encoding="utf-8-sig",
    )
    pd.DataFrame(
        {
            spec["x"]: xx.ravel(),
            spec["y"]: yy.ravel(),
            "Predicted normalized emissions": response.ravel(),
        }
    ).to_csv(
        stem.with_name(f"{stem.name}_surface.csv"),
        index=False,
        encoding="utf-8-sig",
    )
    return svg_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create matched operational and topological 2D SHAP-response bubble panels."
    )
    parser.add_argument("--od", type=int, default=10, choices=range(1, 11))
    parser.add_argument(
        "--model",
        default="best",
        choices=["best", "xgboost", "random_forest"],
    )
    parser.add_argument("--max-models", default="all")
    parser.add_argument("--labels", type=int, default=8)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()

    configure_matplotlib()
    for key in (
        "font.size",
        "axes.labelsize",
        "axes.titlesize",
        "xtick.labelsize",
        "ytick.labelsize",
        "legend.fontsize",
    ):
        matplotlib.rcParams[key] = float(matplotlib.rcParams[key]) * FONT_SCALE
    max_models = None if str(args.max_models).lower() == "all" else int(args.max_models)
    kind = od_kind(args.od)
    model_type = best_model_type(kind) if args.model == "best" else args.model
    bundle = load_model_bundle(model_type, kind, max_models)
    data = load_city_data(bundle, args.od)
    data["Predicted normalized emissions"] = predict_original_units(
        bundle,
        data[FEATURE_COLUMNS],
    )

    surfaces = {
        panel: response_surface(bundle, data, spec["x"], spec["y"])[2]
        for panel, spec in PANEL_SPECS.items()
    }
    all_response = np.concatenate(
        [
            *(surface.ravel() for surface in surfaces.values()),
            data["Predicted normalized emissions"].to_numpy(dtype=float),
        ]
    )
    low, high = np.quantile(all_response, [0.01, 0.99])
    norm = Normalize(float(low), float(high))

    args.output_dir.mkdir(parents=True, exist_ok=True)
    outputs = [
        draw_panel(
            panel,
            data,
            bundle,
            args.od,
            norm,
            max(args.labels, 0),
            args.output_dir,
        )
        for panel in PANEL_SPECS
    ]
    print(f"Model: {model_type}; models averaged: {len(bundle['models'])}")
    print("Saved:")
    for output in outputs:
        print(output)


if __name__ == "__main__":
    main()
