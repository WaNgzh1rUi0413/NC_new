# venv\Scripts\python.exe visualizers\reconstruction_emissions_montage.py --revision-label revise_10pct --shared-edges-only
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
from matplotlib import cm
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, Normalize, TwoSlopeNorm
from scipy.ndimage import gaussian_filter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from reconstruction_city_selection import choose_cities_by_continent_top_effects, choose_city_from_top_effects


plt.rcParams["font.family"] = "Arial"
plt.rcParams["font.sans-serif"] = ["Arial"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["mathtext.fontset"] = "custom"
plt.rcParams["mathtext.rm"] = "Arial"
plt.rcParams["mathtext.it"] = "Arial:italic"
plt.rcParams["mathtext.bf"] = "Arial:bold"
plt.rcParams["svg.fonttype"] = "none"
plt.rcParams["pdf.fonttype"] = 42

ROOT_DIR = Path(__file__).resolve().parents[2]
SCRIPT_PATH = Path(__file__).resolve()
CITY_META_PATH = next((ROOT_DIR / "data").glob("*0307.xlsx"))
NETWORK_DIR = ROOT_DIR / "network"
REVISED_DIR = ROOT_DIR / "auto_revise" / "output"
EMISSION_OUTPUT_DIR = ROOT_DIR / "carbon_emission_cal" / "output"
ORIGINAL_EMISSION_OUTPUT_DIR = ROOT_DIR / "carbon_emission_cal" / "output" / "original"
OUTPUT_DIR = ROOT_DIR / "figures" / "reconstruction_comparison"
OUTPUT_GROUP = "neighbor_seed_summary"

OD_LEVELS = [1, 5, 10]
SCENARIOS = [
    ("original", "Original"),
    ("modified_capacity", "Road capacity"),
    ("modified_speed_limit", "Speed limit"),
    ("modified_degree", "Average degree"),
    ("modified_density", "Density"),
]
FONT_SCALE = 1.2

GRID_SIZE = 90
GRID_STEP_KM = GRID_SIZE / 1000.0
SMOOTH_SIGMA = 0.9
ALPHA_SURFACE = 0.84
COLOR_CLIP_QUANTILE = 0.995
Z_EXAGGERATION_RATIO = 0.42
ROTATION_ANGLE = 0
ROAD_LINE_WIDTH = 0.5
ROAD_ALPHA = 0.5
ROAD_COLOR = "#4A4A4A"
VIEW_ELEV = 32
VIEW_AZIM = 128

# Difference-map display settings. The underlying relative differences and
# panel means are unchanged; these settings only regularize the rendered field.
DIFF_ABS_LIMIT = 0.50
DIFF_DISPLAY_SMOOTH_SIGMA = 0.35
DIFF_DISPLAY_MIN_SUPPORT = 0.22
DIFF_Z_ASPECT_RATIO = 0.12
DIFF_SURFACE_ALPHA = 0.78
DIFF_CMAP = LinearSegmentedColormap.from_list(
    "soft_emission_difference",
    [
        (0.00, "#5F83A3"),
        (0.24, "#A8C2D3"),
        (0.50, "#F7F6F2"),
        (0.76, "#E7AEA4"),
        (1.00, "#C96F67"),
    ],
)
DIFF_CMAP.set_bad((1, 1, 1, 0))


def fs(size: float) -> float:
    return size * FONT_SCALE


def smooth_difference_for_display(values: np.ndarray) -> np.ndarray:
    """Return a masked, softly smoothed field for plotting only."""
    valid = np.isfinite(values)
    clipped = np.zeros_like(values, dtype=float)
    clipped[valid] = np.clip(values[valid], -DIFF_ABS_LIMIT, DIFF_ABS_LIMIT)
    weights = valid.astype(float)
    numerator = gaussian_filter(
        clipped * weights,
        sigma=DIFF_DISPLAY_SMOOTH_SIGMA,
        mode="nearest",
    )
    denominator = gaussian_filter(
        weights,
        sigma=DIFF_DISPLAY_SMOOTH_SIGMA,
        mode="nearest",
    )
    display = np.full_like(values, np.nan, dtype=float)
    supported = denominator >= DIFF_DISPLAY_MIN_SUPPORT
    display[supported] = numerator[supported] / denominator[supported]
    return display


def discover_experiment_groups(output_dir: Path) -> list[str]:
    groups = [
        path.name
        for path in sorted(output_dir.glob("neighbor_seed_*"))
        if path.is_dir() and re.match(r"^neighbor_seed_\d+$", path.name)
    ]
    if not groups:
        raise FileNotFoundError(f"No neighbor_seed_* directories found in: {output_dir}")
    return groups


def parse_experiment_groups(value: str | None) -> list[str]:
    if not value:
        value = os.getenv("RECONSTRUCTION_EXPERIMENT_GROUPS", "").strip()
    if not value:
        value = os.getenv("RECONSTRUCTION_EXPERIMENT_GROUP", "").strip()
    if not value:
        return discover_experiment_groups(EMISSION_OUTPUT_DIR)
    groups = [item.strip() for item in value.split(",") if item.strip()]
    return groups or discover_experiment_groups(EMISSION_OUTPUT_DIR)


def experiment_label(groups: list[str]) -> str:
    return groups[0] if len(groups) == 1 else "neighbor_seed_summary"


def ratio_to_revision_label(value: str | None) -> str | None:
    if not value:
        return None
    text = value.strip()
    if not text:
        return None
    if text.startswith("revise_"):
        return text
    try:
        ratio = float(text)
    except ValueError:
        return text
    if ratio <= 1:
        ratio *= 100.0
    ratio_text = f"{ratio:g}".replace(".", "_")
    return f"revise_{ratio_text}pct"


def default_revision_label() -> str | None:
    return (
        ratio_to_revision_label(os.getenv("RECONSTRUCTION_REVISION_LABEL"))
        or ratio_to_revision_label(os.getenv("RECONSTRUCTION_RATIO"))
        or "revise_10pct"
    )


def revised_root(display_group: str | None) -> Path:
    if display_group:
        return REVISED_DIR / display_group
    return REVISED_DIR


def node_path(city_id: int, scenario: str, display_group: str | None = None) -> tuple[Path, bool]:
    if scenario == "original":
        traffic_assignment_node = ROOT_DIR / "flow" / "original" / "traffic_assignment_input" / f"{city_id}-originalnew_node.csv"
        return traffic_assignment_node, False
    return revised_root(display_group) / scenario / f"{city_id}-{scenario}_node.csv", True


def link_path(city_id: int, scenario: str, display_group: str | None = None) -> tuple[Path, bool]:
    if scenario == "original":
        traffic_assignment_link = ROOT_DIR / "flow" / "original" / "traffic_assignment_input" / f"{city_id}-originalnew_link.csv"
        return traffic_assignment_link, False
    return revised_root(display_group) / scenario / f"{city_id}-{scenario}_link.csv", True


def emission_path(city_id: int, scenario: str, od: int, experiment_group: str | None = None) -> Path:
    if scenario == "original":
        return ORIGINAL_EMISSION_OUTPUT_DIR / f"flow{od}" / "updated" / f"updated_{city_id}-original_flow.csv"
    if experiment_group:
        return (
            EMISSION_OUTPUT_DIR
            / experiment_group
            / f"flow{od}_{scenario}"
            / "updated"
            / f"updated_{city_id}-{scenario}_flow.csv"
        )
    return (
        EMISSION_OUTPUT_DIR
        / f"flow{od}_{scenario}"
        / "updated"
        / f"updated_{city_id}-{scenario}_flow.csv"
    )


def analysis_path(scenario: str, experiment_group: str | None = None) -> Path:
    if scenario == "original":
        return ORIGINAL_EMISSION_OUTPUT_DIR / "analysis_original.xlsx"
    if experiment_group:
        return EMISSION_OUTPUT_DIR / experiment_group / f"analysis_{scenario}.xlsx"
    return EMISSION_OUTPUT_DIR / f"analysis_{scenario}.xlsx"


def select_city_row(df: pd.DataFrame, city_id: int, source: Path) -> pd.Series:
    city = df["City"].astype(str)
    selected = df[city.str.startswith(f"{city_id}-") | city.eq(str(city_id))]
    if selected.empty:
        raise ValueError(f"City {city_id} not found in {source}")
    return selected.iloc[0]


def load_city_normalized_emissions(city_id: int, experiment_groups: list[str]) -> dict[tuple[str, int], float]:
    lookup = {}
    for scenario, _ in SCENARIOS:
        if scenario == "original":
            path = analysis_path(scenario)
            row = select_city_row(pd.read_excel(path), city_id, path)
            for od in OD_LEVELS:
                lookup[(scenario, od)] = float(row[f"Normalized_{od}OD"])
            continue

        values_by_od = {od: [] for od in OD_LEVELS}
        for group in experiment_groups:
            path = analysis_path(scenario, group)
            row = select_city_row(pd.read_excel(path), city_id, path)
            for od in OD_LEVELS:
                values_by_od[od].append(float(row[f"Normalized_{od}OD"]))
        for od, values in values_by_od.items():
            lookup[(scenario, od)] = float(np.nanmean(values))
    return lookup


def read_nodes(path: Path, add_one: bool) -> dict[int, tuple[float, float]]:
    nodes = pd.read_csv(path, header=None, names=["id", "x", "y"])
    if add_one:
        nodes["id"] = nodes["id"] + 1
    return {int(row.id): (float(row.x), float(row.y)) for row in nodes.itertuples(index=False)}


def read_network_links(path: Path, add_one: bool) -> pd.DataFrame:
    links = pd.read_csv(
        path,
        header=None,
        names=["tail", "head", "length", "capacity", "free_flow_time", "speed_limit", "a", "b"],
    )
    links = links[["tail", "head"]].dropna()
    if add_one:
        links[["tail", "head"]] = links[["tail", "head"]] + 1
    links["tail"] = links["tail"].astype(int)
    links["head"] = links["head"].astype(int)
    return links


def find_column(columns: list[str], candidates: list[str]) -> str | None:
    return next((candidate for candidate in candidates if candidate in columns), None)


def read_flow_emissions(path: Path) -> pd.DataFrame:
    links = pd.read_csv(path)
    columns = list(links.columns)
    if not {"OID", "DID"}.issubset(columns):
        raise ValueError(f"{path} must contain OID and DID columns")

    emission_col = find_column(columns, ["路段碳排放（kg）", "Normalized edge carbon emission", "edge_emission", "emission"])
    length_col = find_column(columns, ["d_a长度(m)", "length", "len", "distance", "Distance"])
    flow_col = find_column(columns, ["x_a流量（h/辆）", "flow", "volume", "Flow"])
    if emission_col is None:
        raise ValueError(f"No emission column found in {path}")

    out = pd.DataFrame(
        {
            "tail": pd.to_numeric(links["OID"], errors="coerce"),
            "head": pd.to_numeric(links["DID"], errors="coerce"),
            "emission": pd.to_numeric(links[emission_col], errors="coerce"),
        }
    )

    out = out.dropna(subset=["tail", "head", "emission"]).copy()
    out["tail"] = out["tail"].astype(int)
    out["head"] = out["head"].astype(int)
    return out.groupby(["tail", "head"], as_index=False)["emission"].mean()


def read_mean_flow_emissions(
    city_id: int,
    scenario: str,
    od: int,
    experiment_groups: list[str],
) -> pd.DataFrame:
    if scenario == "original":
        return read_flow_emissions(emission_path(city_id, scenario, od))

    frames = []
    missing = []
    for group in experiment_groups:
        path = emission_path(city_id, scenario, od, group)
        if path.exists():
            frames.append(read_flow_emissions(path))
        else:
            missing.append(path)
    if not frames:
        raise FileNotFoundError("Missing all grouped emission files:\n" + "\n".join(str(path) for path in missing))

    combined = pd.concat(frames, ignore_index=True)
    return combined.groupby(["tail", "head"], as_index=False)["emission"].mean()


def attach_emissions(network_links: pd.DataFrame, flow_emissions: pd.DataFrame) -> pd.DataFrame:
    links = network_links.merge(flow_emissions, on=["tail", "head"], how="left")
    reverse = flow_emissions.rename(columns={"tail": "head", "head": "tail"})
    links = links.merge(reverse, on=["tail", "head"], how="left", suffixes=("", "_reverse"))
    links["emission"] = links["emission"].fillna(links["emission_reverse"]).fillna(0.0)
    return links[["tail", "head", "emission"]]


def create_network(nodes: dict[int, tuple[float, float]], links: pd.DataFrame) -> nx.Graph:
    graph = nx.Graph()
    graph.add_nodes_from(nodes)
    for row in links.itertuples(index=False):
        if row.tail in nodes and row.head in nodes:
            graph.add_edge(row.tail, row.head, emission=float(row.emission))
    return graph


def rotate(x: float, y: float, angle: float) -> tuple[float, float]:
    theta = np.radians(angle)
    return x * np.cos(theta) + y * np.sin(theta), -x * np.sin(theta) + y * np.cos(theta)


def rotate_node_dict(nodes_dict: dict[int, tuple[float, float]], angle_rad: float) -> dict[int, tuple[float, float]]:
    if abs(angle_rad) < 1e-12:
        return nodes_dict
    cx = np.mean([p[0] for p in nodes_dict.values()])
    cy = np.mean([p[1] for p in nodes_dict.values()])
    cos_a, sin_a = np.cos(angle_rad), np.sin(angle_rad)
    return {
        nid: ((x - cx) * cos_a - (y - cy) * sin_a + cx, (x - cx) * sin_a + (y - cy) * cos_a + cy)
        for nid, (x, y) in nodes_dict.items()
    }


def compute_rotation_angle_to_horizontal(nodes_dict: dict[int, tuple[float, float]]) -> float:
    coords = np.array(list(nodes_dict.values()), dtype=float)
    if coords.shape[0] < 3:
        return 0.0
    coords = coords - coords.mean(axis=0)
    cov = np.cov(coords, rowvar=False)
    eigvals, eigvecs = np.linalg.eigh(cov)
    principal = eigvecs[:, np.argmax(eigvals)]
    angle = float(np.arctan2(principal[1], principal[0]))
    if angle > np.pi / 2:
        angle -= np.pi
    elif angle < -np.pi / 2:
        angle += np.pi
    return -angle


def normalize_node_coordinates(
    nodes: dict[int, tuple[float, float]],
    origin: tuple[float, float],
) -> dict[int, tuple[float, float]]:
    x_min, y_min = origin
    return {node: ((x - x_min) / 1000.0, (y - y_min) / 1000.0) for node, (x, y) in nodes.items()}


def plot_road_network_3d(
    ax,
    graph: nx.Graph,
    nodes: dict[int, tuple[float, float]],
    z_base: float,
    *,
    color: str = ROAD_COLOR,
    linewidth: float = ROAD_LINE_WIDTH,
    alpha: float = ROAD_ALPHA,
) -> None:
    pos = {node: rotate(*nodes[node], ROTATION_ANGLE) for node in graph.nodes}
    for u, v in graph.edges:
        x1, y1 = pos[u]
        x2, y2 = pos[v]
        ax.plot(
            [x1, x2],
            [y1, y2],
            [z_base, z_base],
            color=color,
            linewidth=linewidth,
            alpha=alpha,
        )


def plot_relative_change_network(
    ax,
    original_data: dict[str, object],
    modified_data: dict[str, object],
    cmap,
    norm,
    abs_limit: float,
) -> None:
    """Draw shared roads colored by edge-level relative emission change."""
    original_graph = original_data["graph"]
    modified_graph = modified_data["graph"]
    nodes = modified_data["plot_nodes"]

    base_segments = []
    for u, v in original_graph.edges:
        if u in nodes and v in nodes:
            base_segments.append([nodes[u], nodes[v]])
    if base_segments:
        ax.add_collection(
            LineCollection(base_segments, colors="#D9DEDD", linewidths=0.34, alpha=0.76, zorder=1)
        )

    positive_original = [
        float(data.get("emission", 0.0))
        for _, _, data in original_graph.edges(data=True)
        if float(data.get("emission", 0.0)) > 0
    ]
    denominator_floor = np.quantile(positive_original, 0.10) * 0.35 if positive_original else 1e-12
    denominator_floor = max(float(denominator_floor), 1e-12)

    segments, values, widths = [], [], []
    for u, v, data in modified_graph.edges(data=True):
        if u not in nodes or v not in nodes or not original_graph.has_edge(u, v):
            continue
        original_emission = float(original_graph[u][v].get("emission", 0.0))
        modified_emission = float(data.get("emission", 0.0))
        relative_change = (modified_emission - original_emission) / max(original_emission, denominator_floor)
        relative_change = float(np.clip(relative_change, -abs_limit, abs_limit))
        segments.append([nodes[u], nodes[v]])
        values.append(relative_change)
        widths.append(0.38 + 1.18 * (abs(relative_change) / abs_limit) ** 0.72)

    if segments:
        collection = LineCollection(
            segments,
            cmap=cmap,
            norm=norm,
            linewidths=widths,
            alpha=0.88,
            capstyle="round",
            joinstyle="round",
            zorder=2,
        )
        collection.set_array(np.asarray(values))
        ax.add_collection(collection)

    all_xy = np.asarray(list(nodes.values()), dtype=float)
    if all_xy.size:
        x_pad = max(np.ptp(all_xy[:, 0]) * 0.025, 0.05)
        y_pad = max(np.ptp(all_xy[:, 1]) * 0.025, 0.05)
        ax.set_xlim(all_xy[:, 0].min() - x_pad, all_xy[:, 0].max() + x_pad)
        ax.set_ylim(all_xy[:, 1].min() - y_pad, all_xy[:, 1].max() + y_pad)
    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")


def _set_network_extent(ax, nodes: dict[int, tuple[float, float]]) -> None:
    all_xy = np.asarray(list(nodes.values()), dtype=float)
    if all_xy.size:
        x_pad = max(np.ptp(all_xy[:, 0]) * 0.025, 0.05)
        y_pad = max(np.ptp(all_xy[:, 1]) * 0.025, 0.05)
        ax.set_xlim(all_xy[:, 0].min() - x_pad, all_xy[:, 0].max() + x_pad)
        ax.set_ylim(all_xy[:, 1].min() - y_pad, all_xy[:, 1].max() + y_pad)
    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")


def plot_absolute_emission_network(ax, data, cmap, norm, scale_max: float) -> None:
    """Draw crisp network links colored and weighted by absolute emissions."""
    graph = data["graph"]
    nodes = data["plot_nodes"]
    segments, values, widths = [], [], []
    for u, v, edge_data in graph.edges(data=True):
        if u not in nodes or v not in nodes:
            continue
        emission = max(float(edge_data.get("emission", 0.0)), 0.0)
        scaled = np.clip(emission / max(scale_max, 1e-12), 0.0, 1.0)
        segments.append([nodes[u], nodes[v]])
        values.append(emission)
        widths.append(0.34 + 1.30 * scaled ** 0.58)

    if segments:
        collection = LineCollection(
            segments,
            cmap=cmap,
            norm=norm,
            linewidths=widths,
            alpha=0.92,
            capstyle="round",
            joinstyle="round",
            zorder=2,
        )
        collection.set_array(np.asarray(values))
        ax.add_collection(collection)
    _set_network_extent(ax, nodes)


def plot_absolute_change_network(ax, original_data, modified_data, cmap, norm, abs_limit: float) -> float:
    """Draw retained links colored by their signed absolute emission change."""
    original_graph = original_data["graph"]
    modified_graph = modified_data["graph"]
    nodes = modified_data["plot_nodes"]

    base_segments = [
        [nodes[u], nodes[v]]
        for u, v in original_graph.edges
        if u in nodes and v in nodes
    ]
    if base_segments:
        ax.add_collection(
            LineCollection(base_segments, colors="#D9DEDD", linewidths=0.30, alpha=0.72, zorder=1)
        )

    segments, values, widths = [], [], []
    for u, v, edge_data in modified_graph.edges(data=True):
        if u not in nodes or v not in nodes or not original_graph.has_edge(u, v):
            continue
        delta = float(edge_data.get("emission", 0.0)) - float(original_graph[u][v].get("emission", 0.0))
        scaled = np.clip(abs(delta) / max(abs_limit, 1e-12), 0.0, 1.0)
        segments.append([nodes[u], nodes[v]])
        values.append(float(np.clip(delta, -abs_limit, abs_limit)))
        widths.append(0.36 + 1.24 * scaled ** 0.62)

    if segments:
        collection = LineCollection(
            segments,
            cmap=cmap,
            norm=norm,
            linewidths=widths,
            alpha=0.90,
            capstyle="round",
            joinstyle="round",
            zorder=2,
        )
        collection.set_array(np.asarray(values))
        ax.add_collection(collection)
    _set_network_extent(ax, nodes)
    return float(np.mean(values)) if values else float("nan")


def build_surface_data(
    graph: nx.Graph,
    nodes: dict[int, tuple[float, float]],
    coordinate_origin: tuple[float, float],
    fixed_grid: tuple[np.ndarray, np.ndarray] | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[int, tuple[float, float]], float]:
    plot_nodes = normalize_node_coordinates(nodes, coordinate_origin)
    sample_points, sample_weights = [], []
    for u, v in graph.edges:
        x1, y1 = plot_nodes[u]
        x2, y2 = plot_nodes[v]
        emission = graph[u][v]["emission"]
        length = np.hypot(x2 - x1, y2 - y1)
        n_samples = max(2, int(np.ceil(length / GRID_STEP_KM)))
        for t in np.linspace(0, 1, n_samples):
            sample_points.append([x1 + (x2 - x1) * t, y1 + (y2 - y1) * t])
            sample_weights.append(emission / n_samples)

    sample_points = np.asarray(sample_points)
    sample_weights = np.asarray(sample_weights)
    if fixed_grid is not None:
        x_grid, y_grid = fixed_grid
    else:
        x_grid = np.arange(sample_points[:, 0].min() - GRID_STEP_KM, sample_points[:, 0].max() + GRID_STEP_KM, GRID_STEP_KM)
        y_grid = np.arange(sample_points[:, 1].min() - GRID_STEP_KM, sample_points[:, 1].max() + GRID_STEP_KM, GRID_STEP_KM)
    heatmap, _, _ = np.histogram2d(
        sample_points[:, 0],
        sample_points[:, 1],
        bins=(x_grid, y_grid),
        weights=sample_weights,
    )
    x_mesh, y_mesh = np.meshgrid(x_grid[:-1], y_grid[:-1])
    intensity = gaussian_filter(heatmap, sigma=SMOOTH_SIGMA).T
    xy_span = max(x_mesh.max() - x_mesh.min(), y_mesh.max() - y_mesh.min())
    return x_mesh, y_mesh, intensity, plot_nodes, xy_span


def load_panel(
    city_id: int,
    scenario: str,
    od: int,
    normalized_emission: float,
    coordinate_origin: tuple[float, float],
    experiment_groups: list[str],
    display_group: str | None,
    fixed_grid: tuple[np.ndarray, np.ndarray] | None = None,
    restrict_edges: set[tuple[int, int]] | None = None,
    rotation_angle: float = 0.0,
) -> dict[str, object]:
    nodes_file, nodes_add_one = node_path(city_id, scenario, display_group)
    links_file, links_add_one = link_path(city_id, scenario, display_group)
    nodes = read_nodes(nodes_file, nodes_add_one)
    nodes = rotate_node_dict(nodes, rotation_angle)
    network_links = read_network_links(links_file, links_add_one)
    flow_emissions = read_mean_flow_emissions(city_id, scenario, od, experiment_groups)
    links = attach_emissions(network_links, flow_emissions)
    graph = create_network(nodes, links)
    x_mesh, y_mesh, intensity, plot_nodes, xy_span = build_surface_data(
        graph, nodes, coordinate_origin, fixed_grid=fixed_grid
    )
    intensity_shared = intensity
    if restrict_edges is not None:
        mask_links = links.apply(
            lambda r: (min(int(r["tail"]), int(r["head"])), max(int(r["tail"]), int(r["head"]))) in restrict_edges,
            axis=1,
        )
        links_shared = links[mask_links].reset_index(drop=True)
        graph_shared = create_network(nodes, links_shared)
        _, _, intensity_shared, _, _ = build_surface_data(
            graph_shared, nodes, coordinate_origin, fixed_grid=fixed_grid
        )
    return {
        "graph": graph,
        "plot_nodes": plot_nodes,
        "x_mesh": x_mesh,
        "y_mesh": y_mesh,
        "intensity": intensity,
        "intensity_shared": intensity_shared,
        "xy_span": xy_span,
        "normalized_emission": normalized_emission,
    }


def style_3d_axes(
    ax,
    x_mesh: np.ndarray,
    y_mesh: np.ndarray,
    xy_span: float,
    z_limit: float,
    z_aspect_ratio: float = 0.42,
) -> None:
    ax.view_init(elev=VIEW_ELEV, azim=VIEW_AZIM)
    ax.set_xlim3d(x_mesh.min(), x_mesh.max())
    ax.set_ylim3d(y_mesh.min(), y_mesh.max())
    ax.set_zlim3d(0, z_limit)
    try:
        ax.set_box_aspect(
            (
                x_mesh.max() - x_mesh.min(),
                y_mesh.max() - y_mesh.min(),
                xy_span * z_aspect_ratio,
            )
        )
    except AttributeError:
        pass
    ax.set_axis_off()
    ax.set_facecolor("none")
    for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
        axis.pane.set_facecolor((1, 1, 1, 0))
        axis.pane.set_edgecolor((1, 1, 1, 0))


def validate_city(city_id: int, experiment_groups: list[str], display_group: str | None) -> None:
    required = []
    for od in OD_LEVELS:
        for scenario, _ in SCENARIOS:
            nodes_file, _ = node_path(city_id, scenario, display_group)
            links_file, _ = link_path(city_id, scenario, display_group)
            required.extend([nodes_file, links_file])
            if scenario == "original":
                required.append(emission_path(city_id, scenario, od))
            else:
                for group in experiment_groups:
                    path = emission_path(city_id, scenario, od, group)
                    required.append(path)
    missing = sorted({path for path in required if not path.exists()})
    if missing:
        raise FileNotFoundError("Missing required files:\n" + "\n".join(str(path) for path in missing))


def rerun_for_selected_cities(args: argparse.Namespace, revision_label: str | None, city_ids: list[int]) -> None:
    base_cmd = [sys.executable, str(SCRIPT_PATH)]
    if revision_label:
        base_cmd += ["--revision-label", revision_label]
    if args.output_group:
        base_cmd += ["--output-group", args.output_group]
    if args.experiment_groups:
        base_cmd += ["--experiment-groups", args.experiment_groups]
    if args.display_group:
        base_cmd += ["--display-group", args.display_group]
    if args.run_dir is not None:
        base_cmd += ["--run-dir", str(args.run_dir)]
    if args.revised_dir is not None:
        base_cmd += ["--revised-dir", str(args.revised_dir)]
    if args.emission_output_dir is not None:
        base_cmd += ["--emission-output-dir", str(args.emission_output_dir)]
    if args.output_dir is not None:
        base_cmd += ["--output-dir", str(args.output_dir)]
    if args.shared_edges_only:
        base_cmd += ["--shared-edges-only"]

    for city_id in city_ids:
        subprocess.run(base_cmd + ["--city-id", str(city_id)], check=True)


def main() -> None:
    global OUTPUT_GROUP, REVISED_DIR, EMISSION_OUTPUT_DIR, OUTPUT_DIR
    parser = argparse.ArgumentParser(
        description="Plot 3x5 original and reconstructed carbon-emission intensity surfaces."
    )
    parser.add_argument(
        "--city-id",
        type=int,
        default=None,
        help="City number. If omitted, choose one top-effect city per continent.",
    )
    parser.add_argument(
        "--output-group",
        default=None,
        help="Output subdirectory label. Defaults to neighbor_seed_summary for multiple groups.",
    )
    parser.add_argument(
        "--experiment-groups",
        default=None,
        help="Comma-separated neighbor_seed groups. Defaults to all neighbor_seed_* groups.",
    )
    parser.add_argument(
        "--display-group",
        default=None,
        help="Network geometry group for modified scenarios. Defaults to the first experiment group.",
    )
    parser.add_argument("--run-dir", type=Path, default=None, help="Legacy run directory, e.g. runs/revision_20pct.")
    parser.add_argument(
        "--revision-label",
        default=None,
        help="Ratio label, e.g. revise_20pct. Defaults to RECONSTRUCTION_REVISION_LABEL or RECONSTRUCTION_RATIO.",
    )
    parser.add_argument("--revised-dir", type=Path, default=None, help="Directory containing generated revised networks.")
    parser.add_argument("--emission-output-dir", type=Path, default=None, help="Directory containing carbon analysis outputs.")
    parser.add_argument("--output-dir", type=Path, default=None, help="Figure output root.")
    parser.add_argument(
        "--shared-edges-only",
        action="store_true",
        help="For diff/transfer maps, exclude newly added edges and compare only roads present in the original network.",
    )
    args = parser.parse_args()

    revision_label = args.revision_label or default_revision_label()
    if revision_label:
        REVISED_DIR = ROOT_DIR / "auto_revise" / "output" / revision_label
        EMISSION_OUTPUT_DIR = ROOT_DIR / "carbon_emission_cal" / "output" / revision_label
        OUTPUT_DIR = ROOT_DIR / "figures" / "reconstruction_comparison" / revision_label

    run_dir = args.run_dir
    if run_dir is not None:
        run_dir = run_dir if run_dir.is_absolute() else ROOT_DIR / run_dir
        REVISED_DIR = run_dir / "auto_revise_output"
        EMISSION_OUTPUT_DIR = run_dir / "carbon_emission_output"
        OUTPUT_DIR = ROOT_DIR / "figures" / "reconstruction_comparison" / run_dir.name
    if args.revised_dir is not None:
        REVISED_DIR = args.revised_dir if args.revised_dir.is_absolute() else ROOT_DIR / args.revised_dir
    if args.emission_output_dir is not None:
        EMISSION_OUTPUT_DIR = (
            args.emission_output_dir
            if args.emission_output_dir.is_absolute()
            else ROOT_DIR / args.emission_output_dir
        )
    if args.output_dir is not None:
        OUTPUT_DIR = args.output_dir if args.output_dir.is_absolute() else ROOT_DIR / args.output_dir

    experiment_groups = parse_experiment_groups(args.experiment_groups)
    if args.city_id is None:
        city_ids = choose_cities_by_continent_top_effects(
            EMISSION_OUTPUT_DIR,
            experiment_groups,
            [scenario for scenario, _ in SCENARIOS],
            CITY_META_PATH,
        )
        rerun_for_selected_cities(args, revision_label, city_ids)
        return

    city_id = choose_city_from_top_effects(
        args.city_id,
        EMISSION_OUTPUT_DIR,
        experiment_groups,
        [scenario for scenario, _ in SCENARIOS],
    )
    print(f"Selected city: {city_id}")
    display_group = args.display_group or experiment_groups[0]
    OUTPUT_GROUP = args.output_group or experiment_label(experiment_groups)
    validate_city(city_id, experiment_groups, display_group)

    normalized_lookup = load_city_normalized_emissions(city_id, experiment_groups)
    original_nodes_file, original_add_one = node_path(city_id, "original", display_group)
    original_nodes_raw = read_nodes(original_nodes_file, original_add_one)
    rotation_angle = compute_rotation_angle_to_horizontal(original_nodes_raw)
    original_nodes = rotate_node_dict(original_nodes_raw, rotation_angle)
    coordinate_origin = (
        min(x for x, _ in original_nodes.values()),
        min(y for _, y in original_nodes.values()),
    )

    # --- shared grid covering all scenario node bounds (avoids dropping new-node edges) ---
    x_min_all, x_max_all = np.inf, -np.inf
    y_min_all, y_max_all = np.inf, -np.inf
    for scenario, _ in SCENARIOS:
        nf, add_one = node_path(city_id, scenario, display_group)
        nodes_dict = rotate_node_dict(read_nodes(nf, add_one), rotation_angle)
        plot_nodes = normalize_node_coordinates(nodes_dict, coordinate_origin)
        xs = [p[0] for p in plot_nodes.values()]
        ys = [p[1] for p in plot_nodes.values()]
        x_min_all = min(x_min_all, min(xs)); x_max_all = max(x_max_all, max(xs))
        y_min_all = min(y_min_all, min(ys)); y_max_all = max(y_max_all, max(ys))
    x_grid = np.arange(x_min_all - GRID_STEP_KM, x_max_all + GRID_STEP_KM, GRID_STEP_KM)
    y_grid = np.arange(y_min_all - GRID_STEP_KM, y_max_all + GRID_STEP_KM, GRID_STEP_KM)
    fixed_grid = (x_grid, y_grid)

    # Build original edge set (undirected keys) to restrict diff to shared roads
    orig_links_file, orig_add_one = link_path(city_id, "original", display_group)
    orig_network_links = read_network_links(orig_links_file, orig_add_one)
    original_edge_set: set[tuple[int, int]] = set()
    for r in orig_network_links.itertuples(index=False):
        u, v = int(r.tail), int(r.head)
        original_edge_set.add((min(u, v), max(u, v)))

    panel_data = {}
    intensity_samples = []
    for od in OD_LEVELS:
        for scenario, _ in SCENARIOS:
            data = load_panel(
                city_id,
                scenario,
                od,
                normalized_lookup[(scenario, od)],
                coordinate_origin,
                experiment_groups,
                display_group,
                fixed_grid=fixed_grid,
                restrict_edges=original_edge_set if scenario != "original" else None,
                rotation_angle=rotation_angle,
            )
            panel_data[(od, scenario)] = data
            positive = data["intensity"][data["intensity"] > 0]
            if positive.size:
                intensity_samples.append(positive)

    all_positive = np.concatenate(intensity_samples) if intensity_samples else np.array([0.0])
    vmax = max(float(np.quantile(all_positive, COLOR_CLIP_QUANTILE)), 1e-12)
    color_norm = Normalize(vmin=0, vmax=vmax)
    height_maxima = []
    for data in panel_data.values():
        intensity = np.clip(data["intensity"], 0, vmax)
        height = np.power(intensity / vmax, 0.72) * data["xy_span"] * Z_EXAGGERATION_RATIO
        data["intensity_clipped"] = intensity
        data["height"] = height
        height_maxima.append(float(np.nanmax(height)))
    shared_z_limit = max(max(height_maxima) * 1.05, 1e-6)

    fig = plt.figure(figsize=(3.0 * len(SCENARIOS), 2.25 * len(OD_LEVELS)), dpi=180)
    fig.patch.set_alpha(0)
    axes = []
    for row_idx, od in enumerate(OD_LEVELS):
        for col_idx, (scenario, label) in enumerate(SCENARIOS):
            ax = fig.add_subplot(
                len(OD_LEVELS),
                len(SCENARIOS),
                row_idx * len(SCENARIOS) + col_idx + 1,
                projection="3d",
            )
            axes.append(ax)
            data = panel_data[(od, scenario)]
            x_mesh = data["x_mesh"]
            y_mesh = data["y_mesh"]
            intensity = data["intensity_clipped"]
            xy_span = data["xy_span"]
            height = data["height"]
            ax.plot_surface(
                x_mesh,
                y_mesh,
                height,
                facecolors=cm.Reds(color_norm(intensity)),
                alpha=ALPHA_SURFACE,
                edgecolor="none",
                linewidth=0,
                antialiased=True,
                shade=False,
            )
            plot_road_network_3d(ax, data["graph"], data["plot_nodes"], z_base=xy_span * 0.012)
            style_3d_axes(ax, x_mesh, y_mesh, xy_span, shared_z_limit)

            normalized_emission = float(data["normalized_emission"])
            original_emission = normalized_lookup[("original", od)]
            if scenario == "original":
                annotation = f"Emissions: {normalized_emission:.3f}"
            else:
                relative_change = (normalized_emission / original_emission - 1.0) * 100.0
                annotation = f"Emissions: {normalized_emission:.3f}\nChange: {relative_change:+.1f}%"
            ax.text2D(
                0.02,
                0.02,
                annotation,
                transform=ax.transAxes,
                ha="left",
                va="bottom",
                fontsize=fs(7.5),
                color="#000000",
                bbox={"facecolor": "none", "edgecolor": "none", "alpha": 0.0, "pad": 0.0},
            )
            if row_idx == 0:
                ax.set_title(label, fontsize=fs(12), weight="bold", pad=5)
            if col_idx == 0:
                ax.text2D(
                    -0.06,
                    0.5,
                    f"{od}OD",
                    transform=ax.transAxes,
                    ha="right",
                    va="center",
                    fontsize=fs(11),
                    weight="bold",
                )

    mappable = cm.ScalarMappable(norm=color_norm, cmap=cm.Reds)
    mappable.set_array([])
    cax = fig.add_axes([0.935, 0.18, 0.012, 0.64])
    cbar = fig.colorbar(
        mappable,
        cax=cax,
    )
    cbar.set_label("Emissions", fontsize=fs(10))
    cbar.ax.tick_params(labelsize=fs(8))

    fig.subplots_adjust(left=0.052, right=0.89, bottom=0.03, top=0.95, wspace=0.01, hspace=-0.05)
    output_png = OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_emissions_montage_city{city_id}.png"
    output_svg = OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_emissions_montage_city{city_id}.svg"
    output_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_png, bbox_inches="tight", transparent=True)
    fig.savefig(output_svg, bbox_inches="tight", transparent=True)
    plt.close(fig)
    print(f"Saved: {output_png}")
    print(f"Saved: {output_svg}")

    # --- additional 1xN figure: 10OD only ---
    od_only = 10
    fig2 = plt.figure(figsize=(3.0 * len(SCENARIOS), 2.6), dpi=180)
    fig2.patch.set_alpha(0)
    for col_idx, (scenario, label) in enumerate(SCENARIOS):
        ax = fig2.add_subplot(1, len(SCENARIOS), col_idx + 1, projection="3d")
        data = panel_data[(od_only, scenario)]
        x_mesh = data["x_mesh"]
        y_mesh = data["y_mesh"]
        intensity = data["intensity_clipped"]
        xy_span = data["xy_span"]
        height = data["height"]
        ax.plot_surface(
            x_mesh, y_mesh, height,
            facecolors=cm.Reds(color_norm(intensity)),
            alpha=ALPHA_SURFACE, edgecolor="none", linewidth=0,
            antialiased=True, shade=False,
        )
        plot_road_network_3d(ax, data["graph"], data["plot_nodes"], z_base=xy_span * 0.012)
        style_3d_axes(ax, x_mesh, y_mesh, xy_span, shared_z_limit)
        normalized_emission = float(data["normalized_emission"])
        original_emission = normalized_lookup[("original", od_only)]
        if scenario == "original":
            annotation = f"Emissions: {normalized_emission:.3f}"
        else:
            relative_change = (normalized_emission / original_emission - 1.0) * 100.0
            annotation = f"Emissions: {normalized_emission:.3f}\nChange: {relative_change:+.1f}%"
        ax.text2D(
            0.02, 0.02, annotation, transform=ax.transAxes,
            ha="left", va="bottom", fontsize=fs(7.5), color="#000000",
            bbox={"facecolor": "none", "edgecolor": "none", "alpha": 0.0, "pad": 0.0},
        )
        ax.set_title(label, fontsize=fs(12), weight="bold", pad=5)
        if col_idx == 0:
            ax.text2D(
                -0.06, 0.5, f"{od_only}OD", transform=ax.transAxes,
                ha="right", va="center", fontsize=fs(11), weight="bold",
            )

    mappable2 = cm.ScalarMappable(norm=color_norm, cmap=cm.Reds)
    mappable2.set_array([])
    cax2 = fig2.add_axes([0.935, 0.18, 0.012, 0.64])
    cbar2 = fig2.colorbar(mappable2, cax=cax2)
    cbar2.set_label("Emissions", fontsize=fs(10))
    cbar2.ax.tick_params(labelsize=fs(8))

    fig2.subplots_adjust(left=0.052, right=0.89, bottom=0.03, top=0.92, wspace=0.01)
    output_png_10 = OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_emissions_montage_city{city_id}_10OD.png"
    output_svg_10 = OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_emissions_montage_city{city_id}_10OD.svg"
    fig2.savefig(output_png_10, bbox_inches="tight", transparent=True)
    fig2.savefig(output_svg_10, bbox_inches="tight", transparent=True)
    plt.close(fig2)
    print(f"Saved: {output_png_10}")
    print(f"Saved: {output_svg_10}")

    # --- difference maps: (mod - orig) / orig (positive = increase, red), 2D top-down ---
    modified_scenarios = [(s, l) for s, l in SCENARIOS if s != "original"]
    diff_name_suffix = "_shared_edges" if args.shared_edges_only else ""
    comparison_intensity_key = "intensity_shared" if args.shared_edges_only else "intensity"
    rel_panels: dict[tuple[int, str], np.ndarray] = {}
    valid_thresh_fraction = 0.05
    REL_SMOOTH_SIGMA = 0.65
    for od in OD_LEVELS:
        orig_intensity = panel_data[(od, "original")]["intensity"]
        orig_max = float(np.nanmax(orig_intensity))
        thresh = orig_max * valid_thresh_fraction if orig_max > 0 else 0.0
        valid = orig_intensity > thresh
        for scenario, _ in modified_scenarios:
            mod_intensity = panel_data[(od, scenario)][comparison_intensity_key]
            rel_filled = np.zeros_like(orig_intensity, dtype=float)
            rel_filled[valid] = (mod_intensity[valid] - orig_intensity[valid]) / orig_intensity[valid]
            weight = valid.astype(float)
            rel_smoothed = gaussian_filter(rel_filled * weight, sigma=REL_SMOOTH_SIGMA)
            weight_smoothed = gaussian_filter(weight, sigma=REL_SMOOTH_SIGMA)
            rel = np.full_like(orig_intensity, np.nan, dtype=float)
            ok = weight_smoothed > 0.05
            rel[ok] = rel_smoothed[ok] / weight_smoothed[ok]
            rel_panels[(od, scenario)] = rel
    abs_lim = DIFF_ABS_LIMIT
    diff_norm = TwoSlopeNorm(vmin=-abs_lim, vcenter=0.0, vmax=abs_lim)
    cmap_diff = DIFF_CMAP  # coral = increase, steel blue = reduction

    fig3, axes3 = plt.subplots(
        len(OD_LEVELS), len(modified_scenarios),
        figsize=(3.0 * len(modified_scenarios), 2.0 * len(OD_LEVELS)),
        dpi=180,
    )
    if len(OD_LEVELS) == 1:
        axes3 = np.array([axes3])
    last_im = None
    for row_idx, od in enumerate(OD_LEVELS):
        for col_idx, (scenario, label) in enumerate(modified_scenarios):
            ax = axes3[row_idx, col_idx]
            rel = rel_panels[(od, scenario)]
            x_mesh = panel_data[(od, scenario)]["x_mesh"]
            y_mesh = panel_data[(od, scenario)]["y_mesh"]
            display_rel = smooth_difference_for_display(rel)
            rel_masked = np.ma.masked_invalid(display_rel)
            last_im = ax.pcolormesh(
                x_mesh,
                y_mesh,
                rel_masked,
                cmap=cmap_diff,
                norm=diff_norm,
                shading="nearest",
                rasterized=True,
            )
            ax.set_aspect("equal", adjustable="box")
            ax.axis("off")
            valid_rel = rel[np.isfinite(rel)]
            mean_rel = float(np.mean(valid_rel)) if valid_rel.size else float("nan")
            ax.text(
                0.5, -0.02, f"Mean ΔE/E: {mean_rel*100:+.1f}%", transform=ax.transAxes,
                ha="center", va="top", fontsize=fs(7.5), color="#000000", clip_on=False,
            )
            if row_idx == 0:
                ax.set_title(label, fontsize=fs(12), weight="bold", pad=5)
            if col_idx == 0:
                ax.text(
                    -0.06, 0.5, f"{od}OD", transform=ax.transAxes,
                    ha="right", va="center", fontsize=fs(11), weight="bold",
                )
    if last_im is not None:
        cax3 = fig3.add_axes([0.935, 0.18, 0.012, 0.64])
        cbar3 = fig3.colorbar(last_im, cax=cax3)
        cbar3.set_label(r"$(E_\mathrm{modified} - E_\mathrm{original}) / E_\mathrm{original}$", fontsize=fs(10))
        cbar3.ax.tick_params(labelsize=fs(8))
        cbar3.formatter.set_useOffset(False)
        cbar3.update_ticks()
    fig3.subplots_adjust(left=0.06, right=0.89, bottom=0.070, top=0.95, wspace=0.040, hspace=0.260)
    output_png_d = OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_emissions_diff_city{city_id}{diff_name_suffix}.png"
    output_svg_d = OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_emissions_diff_city{city_id}{diff_name_suffix}.svg"
    fig3.savefig(output_png_d, bbox_inches="tight", transparent=True)
    fig3.savefig(output_svg_d, dpi=450, bbox_inches="tight", transparent=True)
    plt.close(fig3)
    print(f"Saved: {output_png_d}")
    print(f"Saved: {output_svg_d}")

    # --- network-level relative-change maps: shared roads colored by edge response ---
    fig_network, axes_network = plt.subplots(
        len(OD_LEVELS),
        len(modified_scenarios),
        figsize=(3.0 * len(modified_scenarios), 2.0 * len(OD_LEVELS)),
        dpi=180,
        facecolor="white",
    )
    if len(OD_LEVELS) == 1:
        axes_network = np.array([axes_network])
    for row_idx, od in enumerate(OD_LEVELS):
        for col_idx, (scenario, label) in enumerate(modified_scenarios):
            ax = axes_network[row_idx, col_idx]
            plot_relative_change_network(
                ax,
                panel_data[(od, "original")],
                panel_data[(od, scenario)],
                cmap_diff,
                diff_norm,
                abs_lim,
            )
            rel = rel_panels[(od, scenario)]
            valid_rel = rel[np.isfinite(rel)]
            mean_rel = float(np.mean(valid_rel)) if valid_rel.size else float("nan")
            ax.text(
                0.5,
                -0.025,
                f"Mean ΔE/E: {mean_rel*100:+.1f}%",
                transform=ax.transAxes,
                ha="center",
                va="top",
                fontsize=fs(7.5),
                color="#000000",
                clip_on=False,
            )
            if row_idx == 0:
                ax.set_title(label, fontsize=fs(12), weight="bold", pad=5)
            if col_idx == 0:
                ax.text(
                    -0.06,
                    0.5,
                    f"{od}OD",
                    transform=ax.transAxes,
                    ha="right",
                    va="center",
                    fontsize=fs(11),
                    weight="bold",
                )
    network_mappable = cm.ScalarMappable(norm=diff_norm, cmap=cmap_diff)
    network_mappable.set_array([])
    network_cax = fig_network.add_axes([0.935, 0.18, 0.012, 0.64])
    network_cbar = fig_network.colorbar(network_mappable, cax=network_cax)
    network_cbar.set_label(
        r"$(E_\mathrm{modified} - E_\mathrm{original}) / E_\mathrm{original}$",
        fontsize=fs(10),
    )
    network_cbar.ax.tick_params(labelsize=fs(8))
    fig_network.subplots_adjust(
        left=0.06,
        right=0.89,
        bottom=0.07,
        top=0.95,
        wspace=0.04,
        hspace=0.26,
    )
    output_png_network = (
        OUTPUT_DIR
        / OUTPUT_GROUP
        / f"reconstruction_emissions_diffnetwork_city{city_id}{diff_name_suffix}.png"
    )
    output_svg_network = (
        OUTPUT_DIR
        / OUTPUT_GROUP
        / f"reconstruction_emissions_diffnetwork_city{city_id}{diff_name_suffix}.svg"
    )
    fig_network.savefig(output_png_network, bbox_inches="tight", facecolor="white")
    fig_network.savefig(output_svg_network, bbox_inches="tight", facecolor="white")
    plt.close(fig_network)
    print(f"Saved: {output_png_network}")
    print(f"Saved: {output_svg_network}")

    # --- journal plate: link-level response and spatial field with one shared scale ---
    fig_plate = plt.figure(figsize=(9.2, 10.0), dpi=300, facecolor="white")
    grid = fig_plate.add_gridspec(
        7,
        len(modified_scenarios),
        height_ratios=[1, 1, 1, 0.22, 1, 1, 1],
        left=0.085,
        right=0.895,
        bottom=0.055,
        top=0.925,
        wspace=0.055,
        hspace=0.18,
    )
    top_axes = np.empty((len(OD_LEVELS), len(modified_scenarios)), dtype=object)
    bottom_axes = np.empty((len(OD_LEVELS), len(modified_scenarios)), dtype=object)

    for row_idx, od in enumerate(OD_LEVELS):
        for col_idx, (scenario, label) in enumerate(modified_scenarios):
            ax_top = fig_plate.add_subplot(grid[row_idx, col_idx])
            top_axes[row_idx, col_idx] = ax_top
            plot_relative_change_network(
                ax_top,
                panel_data[(od, "original")],
                panel_data[(od, scenario)],
                cmap_diff,
                diff_norm,
                abs_lim,
            )
            if row_idx == 0:
                ax_top.set_title(label, fontsize=fs(9.0), weight="bold", pad=7, color="#202525")
            if col_idx == 0:
                ax_top.text(
                    -0.10,
                    0.50,
                    f"{od}D",
                    transform=ax_top.transAxes,
                    ha="right",
                    va="center",
                    fontsize=fs(8.0),
                    weight="bold",
                    color="#303535",
                )
            rel = rel_panels[(od, scenario)]
            valid_rel = rel[np.isfinite(rel)]
            mean_rel = float(np.mean(valid_rel)) if valid_rel.size else float("nan")
            ax_top.text(
                0.50,
                -0.055,
                f"mean {mean_rel*100:+.1f}%",
                transform=ax_top.transAxes,
                ha="center",
                va="top",
                fontsize=fs(6.6),
                color="#606868",
                clip_on=False,
            )

            ax_bottom = fig_plate.add_subplot(grid[row_idx + 4, col_idx])
            bottom_axes[row_idx, col_idx] = ax_bottom
            display_rel = smooth_difference_for_display(rel)
            rel_masked = np.ma.masked_invalid(display_rel)
            x_mesh = panel_data[(od, scenario)]["x_mesh"]
            y_mesh = panel_data[(od, scenario)]["y_mesh"]
            ax_bottom.pcolormesh(
                x_mesh,
                y_mesh,
                rel_masked,
                cmap=cmap_diff,
                norm=diff_norm,
                shading="nearest",
                rasterized=True,
            )
            ax_bottom.set_aspect("equal", adjustable="box")
            ax_bottom.axis("off")
            if col_idx == 0:
                ax_bottom.text(
                    -0.10,
                    0.50,
                    f"{od}D",
                    transform=ax_bottom.transAxes,
                    ha="right",
                    va="center",
                    fontsize=fs(8.0),
                    weight="bold",
                    color="#303535",
                )

    fig_plate.text(
        0.035, 0.965, "a", ha="left", va="top", fontsize=fs(10.5), weight="bold", color="#1D2222"
    )
    fig_plate.text(
        0.070,
        0.965,
        "Link-level response",
        ha="left",
        va="top",
        fontsize=fs(9.2),
        weight="bold",
        color="#1D2222",
    )
    fig_plate.text(
        0.035, 0.492, "b", ha="left", va="top", fontsize=fs(10.5), weight="bold", color="#1D2222"
    )
    fig_plate.text(
        0.070,
        0.492,
        "Spatial response field",
        ha="left",
        va="top",
        fontsize=fs(9.2),
        weight="bold",
        color="#1D2222",
    )
    separator = plt.Line2D(
        [0.07, 0.895], [0.505, 0.505], transform=fig_plate.transFigure,
        color="#D8DDDC", linewidth=0.7,
    )
    fig_plate.add_artist(separator)

    plate_mappable = cm.ScalarMappable(norm=diff_norm, cmap=cmap_diff)
    plate_mappable.set_array([])
    plate_cax = fig_plate.add_axes([0.918, 0.25, 0.018, 0.50])
    plate_cbar = fig_plate.colorbar(plate_mappable, cax=plate_cax)
    plate_cbar.set_ticks([-0.5, -0.25, 0.0, 0.25, 0.5])
    plate_cbar.set_ticklabels(["-50", "-25", "0", "+25", "+50"])
    plate_cbar.ax.tick_params(labelsize=fs(6.8), length=2.5, width=0.6, colors="#3E4645")
    plate_cbar.outline.set_linewidth(0.6)
    plate_cbar.set_label("Relative emission change (%)", fontsize=fs(7.4), labelpad=7)
    output_png_plate = (
        OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_emissions_journalplate_city{city_id}{diff_name_suffix}.png"
    )
    output_svg_plate = (
        OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_emissions_journalplate_city{city_id}{diff_name_suffix}.svg"
    )
    fig_plate.savefig(output_png_plate, dpi=300, facecolor="white")
    fig_plate.savefig(output_svg_plate, facecolor="white")
    plt.close(fig_plate)
    print(f"Saved: {output_png_plate}")
    print(f"Saved: {output_svg_plate}")

    # 10OD-only diff
    fig4, axes4 = plt.subplots(1, len(modified_scenarios), figsize=(3.0 * len(modified_scenarios), 2.4), dpi=180)
    last_im4 = None
    for col_idx, (scenario, label) in enumerate(modified_scenarios):
        ax = axes4[col_idx]
        rel = rel_panels[(10, scenario)]
        x_mesh = panel_data[(10, scenario)]["x_mesh"]
        y_mesh = panel_data[(10, scenario)]["y_mesh"]
        display_rel = smooth_difference_for_display(rel)
        rel_masked = np.ma.masked_invalid(display_rel)
        last_im4 = ax.pcolormesh(
            x_mesh,
            y_mesh,
            rel_masked,
            cmap=cmap_diff,
            norm=diff_norm,
            shading="nearest",
            rasterized=True,
        )
        ax.set_aspect("equal", adjustable="box")
        ax.axis("off")
        valid_rel = rel[np.isfinite(rel)]
        mean_rel = float(np.mean(valid_rel)) if valid_rel.size else float("nan")
        ax.text(
            0.5, -0.02, f"Mean ΔE/E: {mean_rel*100:+.1f}%", transform=ax.transAxes,
            ha="center", va="top", fontsize=fs(7.5), color="#000000", clip_on=False,
        )
        ax.set_title(label, fontsize=fs(12), weight="bold", pad=5)
        if col_idx == 0:
            ax.text(
                -0.06, 0.5, "10OD", transform=ax.transAxes,
                ha="right", va="center", fontsize=fs(11), weight="bold",
            )
    if last_im4 is not None:
        cax4 = fig4.add_axes([0.935, 0.18, 0.012, 0.64])
        cbar4 = fig4.colorbar(last_im4, cax=cax4)
        cbar4.set_label(r"$(E_\mathrm{modified} - E_\mathrm{original}) / E_\mathrm{original}$", fontsize=fs(10))
        cbar4.ax.tick_params(labelsize=fs(8))
    fig4.subplots_adjust(left=0.06, right=0.89, bottom=0.10, top=0.90, wspace=0.040)
    output_png_d10 = OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_emissions_diff_city{city_id}_10OD{diff_name_suffix}.png"
    output_svg_d10 = OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_emissions_diff_city{city_id}_10OD{diff_name_suffix}.svg"
    fig4.savefig(output_png_d10, bbox_inches="tight", transparent=True)
    fig4.savefig(output_svg_d10, dpi=450, bbox_inches="tight", transparent=True)
    plt.close(fig4)
    print(f"Saved: {output_png_d10}")
    print(f"Saved: {output_svg_d10}")

    # --- 3D diff surfaces: height = |rel|, color = signed rel ---
    sample_data = next(iter(panel_data.values()))
    diff_xy_span = sample_data["xy_span"]
    height_scale = diff_xy_span * DIFF_Z_ASPECT_RATIO
    diff_z_limit = abs_lim * height_scale * 1.05

    def render_diff_3d(fig_obj, od_levels: list[int], n_rows: int, fname_suffix: str) -> None:
        ncols = len(modified_scenarios)
        for row_idx, od in enumerate(od_levels):
            orig_intensity = panel_data[(od, "original")]["intensity"]
            for col_idx, (scenario, label) in enumerate(modified_scenarios):
                ax = fig_obj.add_subplot(
                    n_rows, ncols, row_idx * ncols + col_idx + 1, projection="3d"
                )
                rel = rel_panels[(od, scenario)]
                display_rel = smooth_difference_for_display(rel)
                rel_filled = np.where(np.isfinite(display_rel), display_rel, 0.0)
                rel_clipped = np.clip(rel_filled, -abs_lim, abs_lim)
                height_signal = abs_lim * np.tanh(np.abs(rel_filled) / abs_lim)
                height = height_signal * height_scale
                height[~np.isfinite(display_rel)] = np.nan
                color = cmap_diff(diff_norm(rel_clipped))
                # Transparent outside adequately supported parts of the city.
                invalid = ~np.isfinite(display_rel)
                color[invalid] = (1, 1, 1, 0)
                x_mesh = panel_data[(od, scenario)]["x_mesh"]
                y_mesh = panel_data[(od, scenario)]["y_mesh"]
                ax.plot_surface(
                    x_mesh, y_mesh, height,
                    facecolors=color,
                    alpha=DIFF_SURFACE_ALPHA,
                    edgecolor="none",
                    linewidth=0,
                    antialiased=True,
                    shade=False,
                    rcount=height.shape[0],
                    ccount=height.shape[1],
                )
                plot_road_network_3d(
                    ax,
                    panel_data[(od, scenario)]["graph"],
                    panel_data[(od, scenario)]["plot_nodes"],
                    z_base=diff_xy_span * 0.003,
                    color="#778187",
                    linewidth=0.34,
                    alpha=0.34,
                )
                style_3d_axes(
                    ax,
                    x_mesh,
                    y_mesh,
                    diff_xy_span,
                    diff_z_limit,
                    z_aspect_ratio=DIFF_Z_ASPECT_RATIO,
                )
                valid_rel = rel[np.isfinite(rel)]
                mean_rel = float(np.mean(valid_rel)) if valid_rel.size else float("nan")
                ax.text2D(
                    0.02, 0.02, f"Mean ΔE/E: {mean_rel*100:+.1f}%",
                    transform=ax.transAxes, ha="left", va="bottom",
                    fontsize=fs(7.5), color="#000000",
                )
                if row_idx == 0:
                    ax.set_title(label, fontsize=fs(12), weight="bold", pad=5)
                if col_idx == 0:
                    ax.text2D(
                        -0.06, 0.5, f"{od}OD", transform=ax.transAxes,
                        ha="right", va="center", fontsize=fs(11), weight="bold",
                    )
        m = cm.ScalarMappable(norm=diff_norm, cmap=cmap_diff)
        m.set_array([])
        cax = fig_obj.add_axes([0.935, 0.18, 0.012, 0.64])
        cb = fig_obj.colorbar(m, cax=cax)
        cb.set_label(r"$(E_\mathrm{modified} - E_\mathrm{original}) / E_\mathrm{original}$", fontsize=fs(10))
        cb.ax.tick_params(labelsize=fs(8))
        fig_obj.subplots_adjust(left=0.052, right=0.89, bottom=0.03, top=0.95, wspace=0.01, hspace=-0.05)
        png = OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_emissions_diff3d_city{city_id}{fname_suffix}{diff_name_suffix}.png"
        svg = OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_emissions_diff3d_city{city_id}{fname_suffix}{diff_name_suffix}.svg"
        fig_obj.savefig(png, bbox_inches="tight", transparent=True)
        fig_obj.savefig(svg, bbox_inches="tight", transparent=True)
        plt.close(fig_obj)
        print(f"Saved: {png}")
        print(f"Saved: {svg}")

    fig5 = plt.figure(figsize=(3.0 * len(modified_scenarios), 2.25 * len(OD_LEVELS)), dpi=180)
    fig5.patch.set_alpha(0)
    render_diff_3d(fig5, OD_LEVELS, len(OD_LEVELS), "")

    fig6 = plt.figure(figsize=(3.0 * len(modified_scenarios), 2.6), dpi=180)
    fig6.patch.set_alpha(0)
    render_diff_3d(fig6, [10], 1, "_10OD")

    # --- signed kg transfer maps: orig - mod (positive blue = decrease, negative red = increase) ---
    transfer_panels: dict[tuple[int, str], np.ndarray] = {}
    abs_samples: list[float] = []
    for od in OD_LEVELS:
        orig_kg = panel_data[(od, "original")]["intensity"]
        for scenario, _ in modified_scenarios:
            mod_kg = panel_data[(od, scenario)][comparison_intensity_key]
            diff_kg = mod_kg - orig_kg  # signed: positive = increase
            transfer_panels[(od, scenario)] = diff_kg
            abs_samples.append(np.abs(diff_kg))
    all_abs = np.concatenate([a.ravel() for a in abs_samples])
    all_abs = all_abs[np.isfinite(all_abs) & (all_abs > 0)]
    transfer_lim = 170.0
    transfer_norm = Normalize(vmin=-transfer_lim, vmax=transfer_lim)
    cmap_transfer = LinearSegmentedColormap.from_list(
        "muted_transfer_diverging",
        [
            (0.00, "#5F83A3"),
            (0.24, "#A8C2D3"),
            (0.50, "#F7F6F2"),
            (0.76, "#E7AEA4"),
            (1.00, "#C96F67"),
        ],
    )
    cmap_transfer.set_bad((1, 1, 1, 0))

    def draw_transfer_panel(ax, diff_kg, x_mesh, y_mesh):
        masked = np.ma.masked_where(np.abs(diff_kg) <= transfer_lim * 0.01, diff_kg)
        im = ax.pcolormesh(x_mesh, y_mesh, masked, cmap=cmap_transfer, norm=transfer_norm, shading="auto")
        ax.set_aspect("equal", adjustable="box"); ax.axis("off")
        return im

    fig7, axes7 = plt.subplots(
        len(OD_LEVELS), len(modified_scenarios),
        figsize=(3.0 * len(modified_scenarios), 2.0 * len(OD_LEVELS)),
        dpi=180,
    )
    if len(OD_LEVELS) == 1:
        axes7 = np.array([axes7])
    last_t = None
    for row_idx, od in enumerate(OD_LEVELS):
        orig_kg = panel_data[(od, "original")]["intensity"]
        for col_idx, (scenario, label) in enumerate(modified_scenarios):
            ax = axes7[row_idx, col_idx]
            diff_kg = transfer_panels[(od, scenario)]
            x_mesh = panel_data[(od, scenario)]["x_mesh"]
            y_mesh = panel_data[(od, scenario)]["y_mesh"]
            last_t = draw_transfer_panel(ax, diff_kg, x_mesh, y_mesh)
            mean_delta_e = float(np.nanmean(diff_kg)) if diff_kg.size else float("nan")
            ax.text(
                0.5, -0.02, f"Mean ΔE: {mean_delta_e:+.2f} kg", transform=ax.transAxes,
                ha="center", va="top", fontsize=fs(7.5), color="#000000", clip_on=False,
            )
            if row_idx == 0:
                ax.set_title(label, fontsize=fs(12), weight="bold", pad=5)
            if col_idx == 0:
                ax.text(
                    -0.06, 0.5, f"{od}OD", transform=ax.transAxes,
                    ha="right", va="center", fontsize=fs(11), weight="bold",
                )
    if last_t is not None:
        cax_t = fig7.add_axes([0.935, 0.18, 0.012, 0.64])
        cb_t = fig7.colorbar(last_t, cax=cax_t)
        cb_t.set_label(r"$E_\mathrm{modified} - E_\mathrm{original}$ (kg)", fontsize=fs(10))
        cb_t.ax.tick_params(labelsize=fs(8))
    fig7.subplots_adjust(left=0.06, right=0.89, bottom=0.070, top=0.95, wspace=0.040, hspace=0.260)
    out_png = OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_emissions_transfer_city{city_id}{diff_name_suffix}.png"
    out_svg = OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_emissions_transfer_city{city_id}{diff_name_suffix}.svg"
    fig7.savefig(out_png, bbox_inches="tight", transparent=True)
    fig7.savefig(out_svg, bbox_inches="tight", transparent=True)
    plt.close(fig7)
    print(f"Saved: {out_png}")
    print(f"Saved: {out_svg}")

    # --- journal plate 2: crisp link-level emissions and signed changes ---
    original_link_emissions = np.asarray([
        float(edge_data.get("emission", 0.0))
        for od in OD_LEVELS
        for _, _, edge_data in panel_data[(od, "original")]["graph"].edges(data=True)
        if float(edge_data.get("emission", 0.0)) > 0
    ])
    intensity_max = float(np.quantile(original_link_emissions, 0.995)) if original_link_emissions.size else 1.0
    intensity_norm = Normalize(vmin=0.0, vmax=intensity_max)
    intensity_cmap = LinearSegmentedColormap.from_list(
        "muted_emission_sequential",
        ["#FCFAF7", "#F1E1DB", "#E7BDB2", "#D68F80", "#A85F58"],
    )
    intensity_cmap.set_bad((1, 1, 1, 0))
    link_change_limit = max(intensity_max * 0.50, 1e-6)
    link_change_norm = Normalize(vmin=-link_change_limit, vmax=link_change_limit)

    fig_plate2 = plt.figure(figsize=(10.1, 10.0), dpi=300, facecolor="white")
    grid2 = fig_plate2.add_gridspec(
        7,
        20,
        height_ratios=[1, 1, 1, 0.22, 1, 1, 1],
        left=0.075,
        right=0.895,
        bottom=0.055,
        top=0.925,
        wspace=0.03,
        hspace=0.18,
    )

    for row_idx, od in enumerate(OD_LEVELS):
        original_emission = normalized_lookup[("original", od)]
        for col_idx, (scenario, label) in enumerate(SCENARIOS):
            ax = fig_plate2.add_subplot(grid2[row_idx, col_idx * 4:(col_idx + 1) * 4])
            data = panel_data[(od, scenario)]
            plot_absolute_emission_network(ax, data, intensity_cmap, intensity_norm, intensity_max)
            if row_idx == 0:
                ax.set_title(label, fontsize=fs(8.2), weight="bold", pad=7, color="#202525")
            if col_idx == 0:
                ax.text(
                    -0.12, 0.50, f"{od}D", transform=ax.transAxes,
                    ha="right", va="center", fontsize=fs(8.0), weight="bold", color="#303535",
                )
            emission = float(data["normalized_emission"])
            if scenario == "original":
                annotation = f"E {emission:.3f}"
            else:
                change = (emission / original_emission - 1.0) * 100.0
                annotation = f"E {emission:.3f}  ({change:+.1f}%)"
            ax.text(
                0.50, -0.055, annotation, transform=ax.transAxes,
                ha="center", va="top", fontsize=fs(6.0), color="#606868", clip_on=False,
            )

        for col_idx, (scenario, label) in enumerate(modified_scenarios):
            start = col_idx * 5
            ax = fig_plate2.add_subplot(grid2[row_idx + 4, start:start + 4])
            data = panel_data[(od, scenario)]
            mean_delta_e = plot_absolute_change_network(
                ax,
                panel_data[(od, "original")],
                data,
                cmap_transfer,
                link_change_norm,
                link_change_limit,
            )
            if row_idx == 0:
                ax.set_title(label, fontsize=fs(8.2), weight="bold", pad=7, color="#202525")
            if col_idx == 0:
                ax.text(
                    -0.12, 0.50, f"{od}D", transform=ax.transAxes,
                    ha="right", va="center", fontsize=fs(8.0), weight="bold", color="#303535",
                )
            ax.text(
                0.50, -0.055, f"mean link ΔE {mean_delta_e:+.2f} kg", transform=ax.transAxes,
                ha="center", va="top", fontsize=fs(6.0), color="#606868", clip_on=False,
            )

    fig_plate2.text(
        0.035, 0.965, "c", ha="left", va="top", fontsize=fs(10.5), weight="bold", color="#1D2222"
    )
    fig_plate2.text(
        0.070, 0.965, "Link-level emissions", ha="left", va="top",
        fontsize=fs(9.2), weight="bold", color="#1D2222",
    )
    fig_plate2.text(
        0.035, 0.492, "d", ha="left", va="top", fontsize=fs(10.5), weight="bold", color="#1D2222"
    )
    fig_plate2.text(
        0.070, 0.492, "Link-level emission changes", ha="left", va="top",
        fontsize=fs(9.2), weight="bold", color="#1D2222",
    )
    fig_plate2.add_artist(
        plt.Line2D([0.07, 0.895], [0.505, 0.505], transform=fig_plate2.transFigure,
                   color="#D8DDDC", linewidth=0.7)
    )

    absolute_mappable = cm.ScalarMappable(norm=intensity_norm, cmap=intensity_cmap)
    absolute_mappable.set_array([])
    absolute_cax = fig_plate2.add_axes([0.918, 0.61, 0.018, 0.25])
    absolute_cbar = fig_plate2.colorbar(absolute_mappable, cax=absolute_cax)
    absolute_cbar.ax.tick_params(labelsize=fs(6.5), length=2.5, width=0.6, colors="#3E4645")
    absolute_cbar.outline.set_linewidth(0.6)
    absolute_cbar.set_label("Link emissions (kg)", fontsize=fs(7.2), labelpad=7)

    transfer_mappable = cm.ScalarMappable(norm=link_change_norm, cmap=cmap_transfer)
    transfer_mappable.set_array([])
    transfer_cax = fig_plate2.add_axes([0.918, 0.15, 0.018, 0.25])
    transfer_cbar = fig_plate2.colorbar(transfer_mappable, cax=transfer_cax)
    transfer_cbar.ax.tick_params(labelsize=fs(6.5), length=2.5, width=0.6, colors="#3E4645")
    transfer_cbar.outline.set_linewidth(0.6)
    transfer_cbar.set_label("Link emission change (kg)", fontsize=fs(7.2), labelpad=7)

    output_png_plate2 = (
        OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_emissions_journalplate2_city{city_id}{diff_name_suffix}.png"
    )
    output_svg_plate2 = (
        OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_emissions_journalplate2_city{city_id}{diff_name_suffix}.svg"
    )
    fig_plate2.savefig(output_png_plate2, dpi=300, facecolor="white")
    fig_plate2.savefig(output_svg_plate2, facecolor="white")
    plt.close(fig_plate2)
    print(f"Saved: {output_png_plate2}")
    print(f"Saved: {output_svg_plate2}")

    # 10OD-only transfer
    fig8, axes8 = plt.subplots(1, len(modified_scenarios), figsize=(3.0 * len(modified_scenarios), 2.4), dpi=180)
    last_t8 = None
    orig_kg_10 = panel_data[(10, "original")]["intensity"]
    for col_idx, (scenario, label) in enumerate(modified_scenarios):
        ax = axes8[col_idx]
        diff_kg = transfer_panels[(10, scenario)]
        x_mesh = panel_data[(10, scenario)]["x_mesh"]
        y_mesh = panel_data[(10, scenario)]["y_mesh"]
        last_t8 = draw_transfer_panel(ax, diff_kg, x_mesh, y_mesh)
        mean_delta_e = float(np.nanmean(diff_kg)) if diff_kg.size else float("nan")
        ax.text(
            0.5, -0.02, f"Mean ΔE: {mean_delta_e:+.2f} kg", transform=ax.transAxes,
            ha="center", va="top", fontsize=fs(7.5), color="#000000", clip_on=False,
        )
        ax.set_title(label, fontsize=fs(12), weight="bold", pad=5)
        if col_idx == 0:
            ax.text(
                -0.06, 0.5, "10OD", transform=ax.transAxes,
                ha="right", va="center", fontsize=fs(11), weight="bold",
            )
    if last_t8 is not None:
        cax_t8 = fig8.add_axes([0.935, 0.18, 0.012, 0.64])
        cb_t8 = fig8.colorbar(last_t8, cax=cax_t8); cb_t8.set_label(r"$E_\mathrm{modified} - E_\mathrm{original}$ (kg)", fontsize=fs(10)); cb_t8.ax.tick_params(labelsize=fs(8))
    fig8.subplots_adjust(left=0.06, right=0.89, bottom=0.10, top=0.90, wspace=0.040)
    out_png10 = OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_emissions_transfer_city{city_id}_10OD{diff_name_suffix}.png"
    out_svg10 = OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_emissions_transfer_city{city_id}_10OD{diff_name_suffix}.svg"
    fig8.savefig(out_png10, bbox_inches="tight", transparent=True)
    fig8.savefig(out_svg10, bbox_inches="tight", transparent=True)
    plt.close(fig8)
    print(f"Saved: {out_png10}")
    print(f"Saved: {out_svg10}")


if __name__ == "__main__":
    main()
