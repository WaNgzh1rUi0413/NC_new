from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Rectangle


CITY_ID = 38
OD_LEVEL = 10
RIDGE_QUANTILE = 0.90
CLIP_QUANTILE = 0.992
VIEW_ELEV = 66
VIEW_AZIM = -98
RIDGE_MIN_HEIGHT_RATIO = 0.003
RIDGE_MAX_HEIGHT_RATIO = 0.026

RIDGE_CMAP = LinearSegmentedColormap.from_list(
    "emission_ridges",
    ["#f7b5a8", "#f36d5d", "#d92e2b", "#8f1020"],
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


def add_network(
    ax,
    edges: pd.DataFrame,
    nodes: dict[int, tuple[float, float]],
    z: float,
) -> None:
    for row in edges.itertuples(index=False):
        x1, y1 = nodes[int(row.u)]
        x2, y2 = nodes[int(row.v)]
        ax.plot(
            [x1, x2],
            [y1, y2],
            [z, z],
            color="#aaa8a6",
            linewidth=0.42,
            alpha=0.62,
            solid_capstyle="round",
            zorder=1,
        )


def add_ridges(
    ax,
    selected: pd.DataFrame,
    nodes: dict[int, tuple[float, float]],
    heights: np.ndarray,
    scaled: np.ndarray,
    span: float,
) -> None:
    for row, height, relative in zip(selected.itertuples(index=False), heights, scaled):
        x1, y1 = nodes[int(row.u)]
        x2, y2 = nodes[int(row.v)]
        color = RIDGE_CMAP(float(relative))
        line_width = 1.25 + 1.65 * float(relative)
        ax.plot(
            [x1, x2],
            [y1, y2],
            [span * 0.0015, span * 0.0015],
            color=(0.72, 0.13, 0.15, 0.10),
            linewidth=line_width + 3.0,
            solid_capstyle="round",
            zorder=2,
        )
        ax.plot(
            [x1, x2],
            [y1, y2],
            [float(height), float(height)],
            color=color,
            linewidth=line_width,
            alpha=0.96,
            solid_capstyle="round",
            zorder=4,
        )
        stem_color = (*np.asarray(color[:3]) * 0.72, 0.34)
        for x, y in ((x1, y1), (x2, y2)):
            ax.plot(
                [x, x],
                [y, y],
                [0.0, float(height)],
                color=stem_color,
                linewidth=0.38,
                zorder=3,
            )


def add_ppt_safe_colorbar(fig) -> None:
    legend_ax = fig.add_axes([0.59, 0.052, 0.29, 0.065])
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
                facecolor=RIDGE_CMAP((index + 0.5) / bins),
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
    legend_ax.text(0.0, 0.16, "90th pct.", ha="left", va="top", fontsize=6.3)
    legend_ax.text(1.0, 0.16, "High", ha="right", va="top", fontsize=6.3)
    legend_ax.text(
        0.5,
        0.78,
        "Raised high-emission roads",
        ha="center",
        va="bottom",
        fontsize=6.6,
    )


def render(
    project_root: Path,
    city_id: int,
    od: int,
    output_dir: Path,
    ridge_quantile: float,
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

    values = np.clip(edges["emission_intensity"].to_numpy(dtype=float), 0.0, None)
    positive = values[values > 0]
    threshold = float(np.quantile(positive, ridge_quantile))
    vmax = float(np.quantile(positive, CLIP_QUANTILE))
    vmax = max(vmax, threshold + 1e-12)
    selected_mask = values >= threshold
    selected = edges.loc[selected_mask].copy()
    selected_values = values[selected_mask]
    scaled = np.clip((selected_values - threshold) / (vmax - threshold), 0.0, 1.0)

    x_values = np.array([xy[0] for xy in nodes.values()])
    y_values = np.array([xy[1] for xy in nodes.values()])
    x_span = float(np.ptp(x_values))
    y_span = float(np.ptp(y_values))
    span = max(x_span, y_span)
    heights = span * (
        RIDGE_MIN_HEIGHT_RATIO
        + (RIDGE_MAX_HEIGHT_RATIO - RIDGE_MIN_HEIGHT_RATIO) * np.power(scaled, 0.72)
    )
    pad = span * 0.045
    xlim = (float(x_values.min() - pad), float(x_values.max() + pad))
    ylim = (float(y_values.min() - pad), float(y_values.max() + pad))

    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
            "svg.fonttype": "none",
            "pdf.fonttype": 42,
        }
    )
    fig = plt.figure(figsize=(3.6, 3.15), dpi=220, facecolor="white")
    ax = fig.add_subplot(111, projection="3d", computed_zorder=False)
    ax.set_proj_type("ortho")
    ax.set_facecolor("white")
    add_network(ax, edges, nodes, z=0.0)
    add_ridges(ax, selected, nodes, heights, scaled, span)

    ax.view_init(elev=VIEW_ELEV, azim=VIEW_AZIM)
    ax.set_xlim3d(*xlim)
    ax.set_ylim3d(*ylim)
    ax.set_zlim3d(-span * 0.008, span * (RIDGE_MAX_HEIGHT_RATIO + 0.010))
    ax.set_box_aspect(
        (xlim[1] - xlim[0], ylim[1] - ylim[0], span * 0.16),
        zoom=1.22,
    )
    ax.set_axis_off()
    ax.set_position([-0.04, 0.06, 1.08, 1.08])

    add_ppt_safe_colorbar(fig)

    output_dir.mkdir(parents=True, exist_ok=True)
    stem = output_dir / f"city{city_id}_{od}OD_emission_ridges"
    png_path = stem.with_suffix(".png")
    svg_path = stem.with_suffix(".svg")
    source_path = stem.with_name(f"{stem.name}_source.csv")
    fig.savefig(png_path, dpi=600, bbox_inches="tight", pad_inches=0.015, facecolor="white")
    fig.savefig(svg_path, bbox_inches="tight", pad_inches=0.015, facecolor="white")
    plt.close(fig)

    source = edges.copy()
    source["selected_as_ridge"] = selected_mask
    source["ridge_height"] = 0.0
    source.loc[selected_mask, "ridge_height"] = heights
    source["selection_quantile"] = ridge_quantile
    source["selection_threshold"] = threshold
    source["clip_value"] = vmax
    source.to_csv(source_path, index=False, encoding="utf-8-sig")
    return png_path, svg_path, source_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Render only the highest-emission roads as sparse raised ribbons."
    )
    parser.add_argument("--city", type=int, default=CITY_ID)
    parser.add_argument("--od", type=int, default=OD_LEVEL)
    parser.add_argument("--ridge-quantile", type=float, default=RIDGE_QUANTILE)
    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path(__file__).resolve().parents[2],
    )
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args()
    if not 0.0 < args.ridge_quantile < 1.0:
        raise ValueError("--ridge-quantile must be between 0 and 1.")
    output_dir = args.output_dir or (
        args.project_root / "figures" / "visualizers_new" / "city_emission_ridges"
    )
    outputs = render(
        args.project_root,
        args.city,
        args.od,
        output_dir,
        args.ridge_quantile,
    )
    print("Saved:")
    for output in outputs:
        print(output)


if __name__ == "__main__":
    main()
