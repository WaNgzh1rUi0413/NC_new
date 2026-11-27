from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Rectangle


CITY_ID = 38
OD_LEVEL = 10
CLIP_QUANTILE = 0.992
LOW_CLIP_QUANTILE = 0.02
ROAD_CMAP = LinearSegmentedColormap.from_list(
    "road_emissions",
    ["#fee9e5", "#fcbba9", "#fb7765", "#df312b", "#8f0d1b"],
)


def read_nodes(path: Path) -> dict[int, tuple[float, float]]:
    frame = pd.read_csv(path, header=None, names=["id", "x", "y"])
    return {
        int(row.id): (float(row.x) / 1000.0, float(row.y) / 1000.0)
        for row in frame.itertuples(index=False)
    }


def read_links(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(
        path,
        header=None,
        names=[
            "tail",
            "head",
            "length",
            "capacity",
            "free_flow_time",
            "speed_limit",
            "a",
            "b",
        ],
    )
    frame = frame[["tail", "head"]].dropna().astype(int)
    frame["u"] = frame[["tail", "head"]].min(axis=1)
    frame["v"] = frame[["tail", "head"]].max(axis=1)
    return frame[["u", "v"]].drop_duplicates()


def read_emissions(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path)
    raw_col = "路段碳排放（kg）"
    length_col = "d_a长度(m)"
    flow_col = "x_a流量（h/辆）"
    required = {"OID", "DID", raw_col, length_col, flow_col}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Missing columns in {path.name}: {sorted(missing)}")

    out = frame[["OID", "DID", raw_col, length_col, flow_col]].copy()
    out.columns = ["tail", "head", "raw_emission", "length_m", "flow"]
    for column in out.columns:
        out[column] = pd.to_numeric(out[column], errors="coerce")
    out = out.dropna()
    out[["tail", "head"]] = out[["tail", "head"]].astype(int)
    denominator = out["flow"] * out["length_m"] / 1000.0
    out["emission_intensity"] = np.divide(
        out["raw_emission"],
        denominator,
        out=np.zeros(len(out), dtype=float),
        where=denominator.to_numpy() > 0,
    )
    out["u"] = out[["tail", "head"]].min(axis=1)
    out["v"] = out[["tail", "head"]].max(axis=1)
    return (
        out.groupby(["u", "v"], as_index=False)
        .agg(
            raw_emission=("raw_emission", "mean"),
            emission_intensity=("emission_intensity", "mean"),
        )
    )


def prepare_edges(
    nodes: dict[int, tuple[float, float]],
    links: pd.DataFrame,
    emissions: pd.DataFrame,
) -> pd.DataFrame:
    edges = links.merge(emissions, on=["u", "v"], how="left").fillna(0.0)
    return edges[edges["u"].isin(nodes) & edges["v"].isin(nodes)].copy()


def build_segments(
    edges: pd.DataFrame,
    nodes: dict[int, tuple[float, float]],
) -> np.ndarray:
    return np.asarray(
        [
            [nodes[int(row.u)], nodes[int(row.v)]]
            for row in edges.itertuples(index=False)
        ],
        dtype=float,
    )


def style_colors(scaled: np.ndarray) -> np.ndarray:
    colors = ROAD_CMAP(scaled)
    colors[:, 3] = 0.04 + 0.92 * np.power(scaled, 1.55)
    return colors


def add_ppt_safe_colorbar(ax, label: str) -> None:
    # Keep the legend outside the map so no road is hidden at final panel size.
    legend_ax = ax.inset_axes([0.60, -0.115, 0.37, 0.105])
    legend_ax.set_xlim(0.0, 1.0)
    legend_ax.set_ylim(0.0, 1.0)
    legend_ax.axis("off")
    bins = 12
    bar_y, bar_height = 0.34, 0.25
    for index in range(bins):
        legend_ax.add_patch(
            Rectangle(
                (index / bins, bar_y),
                1.0 / bins + 0.002,
                bar_height,
                facecolor=ROAD_CMAP((index + 0.5) / bins),
                edgecolor="none",
                transform=legend_ax.transAxes,
                clip_on=False,
            )
        )
    legend_ax.add_patch(
        Rectangle(
            (0.0, bar_y),
            1.0,
            bar_height,
            facecolor="none",
            edgecolor="#222222",
            linewidth=0.55,
            transform=legend_ax.transAxes,
            clip_on=False,
        )
    )
    legend_ax.text(0.0, 0.16, "Low", ha="left", va="top", fontsize=6.5)
    legend_ax.text(1.0, 0.16, "High", ha="right", va="top", fontsize=6.5)
    legend_ax.text(0.5, 0.78, label, ha="center", va="bottom", fontsize=6.6)


def render(
    project_root: Path,
    city_id: int,
    od: int,
    output_dir: Path,
    value_field: str,
    show_colorbar: bool,
) -> tuple[Path, Path, Path]:
    input_dir = project_root / "flow" / "original" / "traffic_assignment_input"
    flow_dir = (
        project_root
        / "carbon_emission_cal"
        / "output"
        / "original"
        / f"flow{od}"
        / "updated"
    )
    nodes = read_nodes(input_dir / f"{city_id}-originalnew_node.csv")
    links = read_links(input_dir / f"{city_id}-originalnew_link.csv")
    emissions = read_emissions(flow_dir / f"updated_{city_id}-original_flow.csv")
    edges = prepare_edges(nodes, links, emissions)
    segments = build_segments(edges, nodes)

    column = "raw_emission" if value_field == "raw" else "emission_intensity"
    values = np.clip(edges[column].to_numpy(dtype=float), 0.0, None)
    positive = values[values > 0]
    vmax = float(np.quantile(positive, CLIP_QUANTILE)) if positive.size else 1.0
    vmax = max(vmax, 1e-12)
    vmin = (
        float(np.quantile(positive, LOW_CLIP_QUANTILE))
        if value_field == "intensity" and positive.size
        else 0.0
    )
    scaled = np.clip((values - vmin) / max(vmax - vmin, 1e-12), 0.0, 1.0)

    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
            "svg.fonttype": "none",
            "pdf.fonttype": 42,
        }
    )
    fig, ax = plt.subplots(figsize=(3.6, 3.30), dpi=220, facecolor="white")
    ax.set_facecolor("white")

    # Complete network context.
    ax.add_collection(
        LineCollection(
            segments,
            colors="#cbc8c6",
            linewidths=0.56,
            alpha=0.82,
            capstyle="round",
            joinstyle="round",
            zorder=1,
        )
    )

    # A restrained halo is reserved for the highest-emission links.
    hotspot_mask = scaled >= np.quantile(scaled[scaled > 0], 0.88)
    if np.any(hotspot_mask):
        hotspot_widths = 2.4 + 2.5 * np.power(scaled[hotspot_mask], 1.35)
        hotspot_colors = ROAD_CMAP(scaled[hotspot_mask])
        hotspot_colors[:, 3] = 0.09
        ax.add_collection(
            LineCollection(
                segments[hotspot_mask],
                colors=hotspot_colors,
                linewidths=hotspot_widths,
                capstyle="round",
                joinstyle="round",
                zorder=2,
            )
        )

    widths = 0.18 + 2.25 * np.power(scaled, 1.35)
    ax.add_collection(
        LineCollection(
            segments,
            colors=style_colors(scaled),
            linewidths=widths,
            capstyle="round",
            joinstyle="round",
            zorder=3,
        )
    )

    x_values = np.array([xy[0] for xy in nodes.values()])
    y_values = np.array([xy[1] for xy in nodes.values()])
    span = max(float(np.ptp(x_values)), float(np.ptp(y_values)))
    pad = span * 0.035
    ax.set_xlim(float(x_values.min() - pad), float(x_values.max() + pad))
    ax.set_ylim(float(y_values.min() - pad), float(y_values.max() + pad))
    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")

    if show_colorbar:
        label = (
            "Road-segment carbon emissions"
            if value_field == "raw"
            else "Emission intensity (kg/veh/km)"
        )
        add_ppt_safe_colorbar(ax, label)

    fig.subplots_adjust(left=0.01, right=0.99, bottom=0.12, top=0.99)
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = output_dir / f"city{city_id}_{od}OD_emission_roadmap"
    png_path = stem.with_suffix(".png")
    svg_path = stem.with_suffix(".svg")
    source_path = stem.with_name(f"{stem.name}_source.csv")
    fig.savefig(png_path, dpi=600, bbox_inches="tight", pad_inches=0.015, facecolor="white")
    fig.savefig(svg_path, bbox_inches="tight", pad_inches=0.015, facecolor="white")
    plt.close(fig)

    source = edges.copy()
    source["display_value"] = values
    source["display_scaled"] = scaled
    source["display_linewidth_pt"] = widths
    source["value_field"] = value_field
    source["clip_min"] = vmin
    source["clip_value"] = vmax
    source.to_csv(source_path, index=False, encoding="utf-8-sig")
    return png_path, svg_path, source_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Render road-segment emissions as color and line width over a city network."
    )
    parser.add_argument("--city", type=int, default=CITY_ID)
    parser.add_argument("--od", type=int, default=OD_LEVEL)
    parser.add_argument("--value-field", choices=["raw", "intensity"], default="intensity")
    parser.add_argument("--hide-colorbar", action="store_true")
    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path(__file__).resolve().parents[2],
    )
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args()
    output_dir = args.output_dir or (
        args.project_root / "figures" / "visualizers_new" / "city_emission_roadmap"
    )
    outputs = render(
        args.project_root,
        args.city,
        args.od,
        output_dir,
        args.value_field,
        not args.hide_colorbar,
    )
    print("Saved:")
    for output in outputs:
        print(output)


if __name__ == "__main__":
    main()
