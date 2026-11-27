from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from mpl_toolkits.mplot3d.art3d import Poly3DCollection


CITY_ID = 38
OD_LEVEL = 10
VIEW_ELEV = 66
VIEW_AZIM = -98
HEIGHT_RATIO = 0.12
TRIANGLE_BASE_FRACTION = 0.30
CLIP_QUANTILE = 0.992

COLORMAP = LinearSegmentedColormap.from_list(
    "localized_emissions",
    ["#feece8", "#fcb9aa", "#fb6a5a", "#ef2b24", "#9e0b16"],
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
    return frame[["tail", "head"]].dropna().astype(int)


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
    for column in ["tail", "head", "raw_emission", "length_m", "flow"]:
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
    links = links.copy()
    links["u"] = links[["tail", "head"]].min(axis=1)
    links["v"] = links[["tail", "head"]].max(axis=1)
    links = links[["u", "v"]].drop_duplicates()
    edges = links.merge(emissions, on=["u", "v"], how="left").fillna(0.0)
    edges = edges[edges["u"].isin(nodes) & edges["v"].isin(nodes)].copy()
    return edges


def centered_coordinates(
    nodes: dict[int, tuple[float, float]],
) -> dict[int, tuple[float, float]]:
    x_values = np.array([xy[0] for xy in nodes.values()])
    y_values = np.array([xy[1] for xy in nodes.values()])
    center_x = (x_values.min() + x_values.max()) / 2.0
    center_y = (y_values.min() + y_values.max()) / 2.0
    return {node: (x - center_x, y - center_y) for node, (x, y) in nodes.items()}


def add_floor(ax, xlim: tuple[float, float], ylim: tuple[float, float], z: float) -> None:
    x0, x1 = xlim
    y0, y1 = ylim
    floor = [[(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]]
    ax.add_collection3d(
        Poly3DCollection(floor, facecolor="#ffffff", edgecolor="none", alpha=1.0)
    )


def add_emission_triangles(
    ax,
    edges: pd.DataFrame,
    nodes: dict[int, tuple[float, float]],
    value_column: str,
    span: float,
) -> tuple[np.ndarray, float, float]:
    values = np.clip(edges[value_column].to_numpy(dtype=float), 0.0, None)
    positive = values[values > 0]
    clip_value = float(np.quantile(positive, CLIP_QUANTILE)) if positive.size else 1.0
    clip_value = max(clip_value, 1e-12)
    clip_min = float(np.quantile(positive, 0.02)) if positive.size else 0.0
    value_span = max(clip_value - clip_min, 1e-12)
    edge_scaled = np.clip((values - clip_min) / value_span, 0.0, 1.0)
    heights = np.power(edge_scaled, 1.75) * span * HEIGHT_RATIO

    faces: list[list[tuple[float, float, float]]] = []
    colors: list[tuple[float, float, float, float]] = []
    for row, scaled, height in zip(
        edges.itertuples(index=False), edge_scaled, heights
    ):
        if height <= 0:
            continue
        x1, y1 = nodes[int(row.u)]
        x2, y2 = nodes[int(row.v)]
        midpoint_x = (x1 + x2) / 2.0
        midpoint_y = (y1 + y2) / 2.0
        half_dx = (x2 - x1) * TRIANGLE_BASE_FRACTION / 2.0
        half_dy = (y2 - y1) * TRIANGLE_BASE_FRACTION / 2.0
        faces.append(
            [
                (midpoint_x - half_dx, midpoint_y - half_dy, 0.0),
                (midpoint_x + half_dx, midpoint_y + half_dy, 0.0),
                (midpoint_x, midpoint_y, float(height)),
            ]
        )
        rgba = COLORMAP(float(scaled))
        alpha = 0.018 + 0.66 * np.power(float(scaled), 2.05)
        colors.append((*rgba[:3], alpha))

    triangles = Poly3DCollection(
        faces,
        facecolors=colors,
        edgecolors="none",
        antialiased=True,
    )
    triangles.set_zsort("average")
    ax.add_collection3d(triangles)
    return heights, clip_min, clip_value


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
            color="#756d69",
            linewidth=0.34,
            alpha=0.48,
            solid_capstyle="round",
        )


def render(
    project_root: Path,
    city_id: int,
    od: int,
    output_dir: Path,
    height_field: str,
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
    plot_nodes = centered_coordinates(nodes)

    x_values = np.array([xy[0] for xy in plot_nodes.values()])
    y_values = np.array([xy[1] for xy in plot_nodes.values()])
    x_span = float(np.ptp(x_values))
    y_span = float(np.ptp(y_values))
    span = max(x_span, y_span)
    pad = span * 0.055
    xlim = (float(x_values.min() - pad), float(x_values.max() + pad))
    ylim = (float(y_values.min() - pad), float(y_values.max() + pad))

    background = "#ffffff"
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
            "svg.fonttype": "none",
            "pdf.fonttype": 42,
        }
    )
    fig = plt.figure(figsize=(3.5, 3.05), dpi=220, facecolor=background)
    ax = fig.add_subplot(111, projection="3d", computed_zorder=False)
    ax.set_proj_type("ortho")
    ax.set_facecolor(background)
    add_floor(ax, xlim, ylim, z=-span * 0.014)
    heights, clip_min, clip_value = add_emission_triangles(
        ax,
        edges,
        plot_nodes,
        "raw_emission" if height_field == "raw" else "emission_intensity",
        span,
    )
    add_network(ax, edges, plot_nodes, z=span * 0.006)

    ax.view_init(elev=VIEW_ELEV, azim=VIEW_AZIM)
    ax.set_xlim3d(*xlim)
    ax.set_ylim3d(*ylim)
    ax.set_zlim3d(-span * 0.02, max(float(np.max(heights)) * 1.06, span * 0.01))
    ax.set_box_aspect(
        (xlim[1] - xlim[0], ylim[1] - ylim[0], span * 0.50),
        zoom=1.17,
    )
    ax.set_axis_off()
    ax.set_position([-0.04, 0.05, 1.08, 1.08])

    output_dir.mkdir(parents=True, exist_ok=True)
    stem = output_dir / f"city{city_id}_{od}OD_emission_spikes"
    png_path = stem.with_suffix(".png")
    svg_path = stem.with_suffix(".svg")
    source_path = stem.with_name(f"{stem.name}_source.csv")
    fig.savefig(png_path, dpi=600, bbox_inches="tight", pad_inches=0.01, facecolor=background)
    fig.savefig(svg_path, bbox_inches="tight", pad_inches=0.01, facecolor=background)
    plt.close(fig)

    source = edges.copy()
    source["height"] = heights
    source["height_field"] = height_field
    source["clip_value"] = clip_value
    source["clip_min"] = clip_min
    source.to_csv(source_path, index=False, encoding="utf-8-sig")
    return png_path, svg_path, source_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Render localized link-level carbon-emission spikes over a city road network."
    )
    parser.add_argument("--city", type=int, default=CITY_ID)
    parser.add_argument("--od", type=int, default=OD_LEVEL)
    parser.add_argument(
        "--height-field",
        choices=["raw", "intensity"],
        default="intensity",
        help="Use raw segment emissions for sharp localized peaks, or per-vehicle-km intensity.",
    )
    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path(__file__).resolve().parents[2],
    )
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args()
    output_dir = args.output_dir or (
        args.project_root / "figures" / "visualizers_new" / "city_emission_spikes"
    )
    outputs = render(
        args.project_root,
        args.city,
        args.od,
        output_dir,
        args.height_field,
    )
    print("Saved:")
    for output in outputs:
        print(output)


if __name__ == "__main__":
    main()
