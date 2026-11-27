from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

from style import (
    CATEGORY_COLORS,
    CATEGORY_LABELS,
    GRID,
    NEUTRAL_DARK,
    NEUTRAL_MID,
    WHITE,
    configure_matplotlib,
    save_svg_and_preview,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "figures" / "visualizers_new" / "bubble_2d"

PANEL_SPECS = {
    "operational": {
        "x": "Average speed limit",
        "y": "Average capacity",
        "xlabel": "Average speed limit",
        "ylabel": "Average capacity",
    },
    "topological": {
        "x": "Density",
        "y": "Average degree",
        "xlabel": "Density",
        "ylabel": "Average degree",
    },
}

SIZE_MIN = 42.0
SIZE_MAX = 430.0


def emission_column(od: int) -> str:
    return "Normalized carbon emissions_OD" if od == 1 else f"Normalized carbon emissions_{od}OD"


def parse_od_values(raw: str) -> list[int]:
    if raw.strip().lower() == "all":
        return list(range(1, 11))
    values = sorted({int(value.strip()) for value in raw.split(",") if value.strip()})
    invalid = [value for value in values if value < 1 or value > 10]
    if not values or invalid:
        raise argparse.ArgumentTypeError("OD must be 'all' or a comma-separated subset of 1-10.")
    return values


def load_data(od: int) -> pd.DataFrame:
    data_file = next((PROJECT_ROOT / "data").glob("*0307.xlsx"))
    target = emission_column(od)
    columns = [
        "NO",
        "City",
        "Country",
        "kind",
        "Average capacity",
        "Average speed limit",
        "Average degree",
        "Density",
        target,
    ]
    df = pd.read_excel(data_file, sheet_name="Sheet3", usecols=columns)
    df["kind"] = df["kind"].astype(str).str.strip().str.lower()
    for column in columns[4:]:
        df[column] = pd.to_numeric(df[column], errors="coerce")
    df = df.dropna(subset=["City", "kind", *columns[4:]]).copy()
    df = df[df["kind"].isin(CATEGORY_COLORS)].copy()
    if len(df) != 140:
        raise ValueError(f"Expected 140 classified cities, found {len(df)} for {od}OD.")
    return df


def scale_area(values: pd.Series) -> np.ndarray:
    raw = values.to_numpy(dtype=float)
    low, high = np.nanmin(raw), np.nanmax(raw)
    if np.isclose(low, high):
        return np.full(raw.shape, (SIZE_MIN + SIZE_MAX) / 2)
    normalized = (raw - low) / (high - low)
    return SIZE_MIN + np.sqrt(normalized) * (SIZE_MAX - SIZE_MIN)


def select_labels(df: pd.DataFrame, x_col: str, y_col: str, emission_col: str, count: int) -> pd.DataFrame:
    if count <= 0:
        return df.iloc[0:0]

    coordinates = df[[x_col, y_col]].to_numpy(dtype=float)
    spans = np.ptp(coordinates, axis=0)
    coordinates = (coordinates - np.min(coordinates, axis=0)) / np.where(spans > 0, spans, 1.0)
    emissions = df[emission_col].to_numpy(dtype=float)
    emission_span = np.ptp(emissions)
    emission_score = (emissions - np.min(emissions)) / (emission_span if emission_span > 0 else 1.0)

    selected = [int(np.argmax(emission_score))]
    while len(selected) < min(count, len(df)):
        remaining = np.array([index for index in range(len(df)) if index not in selected])
        distances = np.linalg.norm(
            coordinates[remaining, None, :] - coordinates[np.array(selected)][None, :, :],
            axis=2,
        )
        min_distance = distances.min(axis=1)
        score = min_distance + 0.18 * emission_score[remaining]
        selected.append(int(remaining[np.argmax(score)]))
    return df.iloc[selected]


def add_city_labels(ax, labels: pd.DataFrame, x_col: str, y_col: str) -> None:
    offsets = [(6, 6), (6, -8), (-6, 6), (-6, -8), (9, 0), (-9, 0)]
    for index, (_, row) in enumerate(labels.iterrows()):
        x_value = float(row[x_col])
        y_value = float(row[y_col])
        x_offset, y_offset = offsets[index % len(offsets)]
        ax.annotate(
            str(row["City"]),
            (x_value, y_value),
            xytext=(x_offset, y_offset),
            textcoords="offset points",
            ha="left" if x_offset > 0 else "right",
            va="bottom" if y_offset >= 0 else "top",
            fontsize=6.2,
            color=NEUTRAL_DARK,
            arrowprops={"arrowstyle": "-", "color": NEUTRAL_MID, "lw": 0.45},
            bbox={"facecolor": WHITE, "edgecolor": "none", "alpha": 0.66, "pad": 0.3},
            zorder=4,
        )


def add_legends(ax, emissions: pd.Series) -> None:
    category_handles = [
        Line2D(
            [0],
            [0],
            marker="o",
            linestyle="none",
            markerfacecolor=CATEGORY_COLORS[kind],
            markeredgecolor=NEUTRAL_DARK,
            markeredgewidth=0.55,
            markersize=6.5,
            label=CATEGORY_LABELS[kind],
        )
        for kind in ("sensitive", "resilient")
    ]
    category_legend = ax.legend(
        handles=category_handles,
        loc="upper left",
        bbox_to_anchor=(0.0, 1.015),
        ncol=2,
        handletextpad=0.4,
        columnspacing=0.9,
        borderaxespad=0,
    )
    ax.add_artist(category_legend)

    values = np.quantile(emissions.to_numpy(dtype=float), [0.25, 0.50, 0.75, 1.0])
    areas = scale_area(pd.Series(values))
    size_handles = [
        ax.scatter(
            [],
            [],
            s=area,
            facecolor=WHITE,
            edgecolor=NEUTRAL_DARK,
            linewidth=0.55,
            label=f"{value:.3f}",
        )
        for value, area in zip(values, areas)
    ]
    ax.legend(
        handles=size_handles,
        title="Normalized emissions",
        loc="lower right",
        borderaxespad=0.3,
        labelspacing=0.65,
        handletextpad=0.7,
        fontsize=6.8,
        title_fontsize=7.2,
    )


def draw_panel(df: pd.DataFrame, panel: str, od: int, label_count: int, output_dir: Path) -> Path:
    spec = PANEL_SPECS[panel]
    target = emission_column(od)
    sizes = scale_area(df[target])

    fig, ax = plt.subplots(figsize=(4.8, 4.05))
    for kind in ("sensitive", "resilient"):
        mask = df["kind"] == kind
        ax.scatter(
            df.loc[mask, spec["x"]],
            df.loc[mask, spec["y"]],
            s=sizes[mask.to_numpy()],
            c=CATEGORY_COLORS[kind],
            alpha=0.78,
            edgecolors=NEUTRAL_DARK,
            linewidths=0.55,
            zorder=2,
        )

    labels = select_labels(df, spec["x"], spec["y"], target, label_count)
    add_city_labels(ax, labels, spec["x"], spec["y"])
    add_legends(ax, df[target])

    ax.set_xlabel(spec["xlabel"])
    ax.set_ylabel(spec["ylabel"])
    ax.set_title(f"{od}\u00d7 OD", loc="left", fontweight="bold", pad=8)
    ax.grid(color=GRID, linewidth=0.55, alpha=0.75)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.margins(x=0.08, y=0.10)

    stem = output_dir / f"bubble_{panel}_{od}OD"
    svg_path, _ = save_svg_and_preview(fig, stem)
    plt.close(fig)

    source = df[
        ["NO", "City", "Country", "kind", spec["x"], spec["y"], target]
    ].copy()
    source["bubble_area_pt2"] = sizes
    source.to_csv(stem.with_name(f"{stem.name}_source.csv"), index=False, encoding="utf-8-sig")
    return svg_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Create reference-style 2D city bubble plots.")
    parser.add_argument("--od", default="all", help="'all' or comma-separated OD values, e.g. 1,5,10.")
    parser.add_argument("--labels", type=int, default=10, help="Number of representative city labels per panel.")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()

    configure_matplotlib()
    od_values = parse_od_values(args.od)
    outputs = []
    for od in od_values:
        data = load_data(od)
        for panel in PANEL_SPECS:
            outputs.append(draw_panel(data, panel, od, max(args.labels, 0), args.output_dir))
    print(f"Created {len(outputs)} SVG panels in {args.output_dir}")


if __name__ == "__main__":
    main()
