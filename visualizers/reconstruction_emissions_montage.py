from __future__ import annotations

import argparse
import os
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
from matplotlib import cm
from matplotlib.colors import Normalize
from scipy.ndimage import gaussian_filter


plt.rcParams["font.family"] = "Arial"
plt.rcParams["font.sans-serif"] = ["Arial"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["mathtext.fontset"] = "custom"
plt.rcParams["mathtext.rm"] = "Arial"
plt.rcParams["mathtext.it"] = "Arial:italic"
plt.rcParams["mathtext.bf"] = "Arial:bold"

ROOT_DIR = Path(__file__).resolve().parents[1]
NETWORK_DIR = ROOT_DIR / "network"
REVISED_DIR = ROOT_DIR / "auto_revise" / "output"
EMISSION_OUTPUT_DIR = ROOT_DIR / "carbon_emission_cal" / "output"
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


def fs(size: float) -> float:
    return size * FONT_SCALE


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


def revised_root(display_group: str | None) -> Path:
    if display_group:
        return REVISED_DIR / display_group
    return REVISED_DIR


def node_path(city_id: int, scenario: str, display_group: str | None = None) -> tuple[Path, bool]:
    if scenario == "original":
        traffic_assignment_node = NETWORK_DIR / "traffic_assignment_input" / f"{city_id}-originalnew_node.csv"
        if traffic_assignment_node.exists():
            return traffic_assignment_node, False
        return NETWORK_DIR / f"{city_id}-original_node.csv", False
    return revised_root(display_group) / scenario / f"{city_id}-{scenario}_node.csv", True


def link_path(city_id: int, scenario: str, display_group: str | None = None) -> tuple[Path, bool]:
    if scenario == "original":
        traffic_assignment_link = NETWORK_DIR / "traffic_assignment_input" / f"{city_id}-originalnew_link.csv"
        if traffic_assignment_link.exists():
            return traffic_assignment_link, False
        return NETWORK_DIR / f"{city_id}-original_link.csv", False
    return revised_root(display_group) / scenario / f"{city_id}-{scenario}_link.csv", True


def emission_path(city_id: int, scenario: str, od: int, experiment_group: str | None = None) -> Path:
    if scenario == "original":
        return EMISSION_OUTPUT_DIR / f"flow{od}" / "updated" / f"updated_{city_id}-original_flow.csv"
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
        return EMISSION_OUTPUT_DIR / "analysis_original.xlsx"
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
            "emission_raw": pd.to_numeric(links[emission_col], errors="coerce"),
        }
    )
    if length_col is not None and flow_col is not None:
        out["length"] = pd.to_numeric(links[length_col], errors="coerce")
        out["flow"] = pd.to_numeric(links[flow_col], errors="coerce")
        denom = out["flow"] * out["length"] / 1000.0
        out["emission"] = np.where(denom > 0, out["emission_raw"] / denom, 0.0)
    else:
        out["emission"] = out["emission_raw"]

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


def normalize_node_coordinates(
    nodes: dict[int, tuple[float, float]],
    origin: tuple[float, float],
) -> dict[int, tuple[float, float]]:
    x_min, y_min = origin
    return {node: ((x - x_min) / 1000.0, (y - y_min) / 1000.0) for node, (x, y) in nodes.items()}


def plot_road_network_3d(ax, graph: nx.Graph, nodes: dict[int, tuple[float, float]], z_base: float) -> None:
    pos = {node: rotate(*nodes[node], ROTATION_ANGLE) for node in graph.nodes}
    for u, v in graph.edges:
        x1, y1 = pos[u]
        x2, y2 = pos[v]
        ax.plot(
            [x1, x2],
            [y1, y2],
            [z_base, z_base],
            color=ROAD_COLOR,
            linewidth=ROAD_LINE_WIDTH,
            alpha=ROAD_ALPHA,
        )


def build_surface_data(
    graph: nx.Graph,
    nodes: dict[int, tuple[float, float]],
    coordinate_origin: tuple[float, float],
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
) -> dict[str, object]:
    nodes_file, nodes_add_one = node_path(city_id, scenario, display_group)
    links_file, links_add_one = link_path(city_id, scenario, display_group)
    nodes = read_nodes(nodes_file, nodes_add_one)
    network_links = read_network_links(links_file, links_add_one)
    flow_emissions = read_mean_flow_emissions(city_id, scenario, od, experiment_groups)
    links = attach_emissions(network_links, flow_emissions)
    graph = create_network(nodes, links)
    x_mesh, y_mesh, intensity, plot_nodes, xy_span = build_surface_data(graph, nodes, coordinate_origin)
    max_intensity = float(np.nanmax(intensity))
    if max_intensity > 0:
        intensity = intensity / max_intensity * normalized_emission
    return {
        "graph": graph,
        "plot_nodes": plot_nodes,
        "x_mesh": x_mesh,
        "y_mesh": y_mesh,
        "intensity": intensity,
        "xy_span": xy_span,
        "normalized_emission": normalized_emission,
    }


def style_3d_axes(
    ax,
    x_mesh: np.ndarray,
    y_mesh: np.ndarray,
    xy_span: float,
    z_limit: float,
) -> None:
    ax.view_init(elev=VIEW_ELEV, azim=VIEW_AZIM)
    ax.set_xlim3d(x_mesh.min(), x_mesh.max())
    ax.set_ylim3d(y_mesh.min(), y_mesh.max())
    ax.set_zlim3d(0, z_limit)
    try:
        ax.set_box_aspect((x_mesh.max() - x_mesh.min(), y_mesh.max() - y_mesh.min(), xy_span * 0.42))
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
                required.extend(emission_path(city_id, scenario, od, group) for group in experiment_groups)
    missing = sorted({path for path in required if not path.exists()})
    if missing:
        raise FileNotFoundError("Missing required files:\n" + "\n".join(str(path) for path in missing))


def main() -> None:
    global OUTPUT_GROUP
    parser = argparse.ArgumentParser(
        description="Plot 3x5 original and reconstructed carbon-emission intensity surfaces."
    )
    parser.add_argument("--city-id", type=int, default=1, help="City number, default: 1")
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
    args = parser.parse_args()

    city_id = args.city_id
    experiment_groups = parse_experiment_groups(args.experiment_groups)
    display_group = args.display_group or experiment_groups[0]
    OUTPUT_GROUP = args.output_group or experiment_label(experiment_groups)
    validate_city(city_id, experiment_groups, display_group)

    normalized_lookup = load_city_normalized_emissions(city_id, experiment_groups)
    original_nodes_file, original_add_one = node_path(city_id, "original", display_group)
    original_nodes = read_nodes(original_nodes_file, original_add_one)
    coordinate_origin = (
        min(x for x, _ in original_nodes.values()),
        min(y for _, y in original_nodes.values()),
    )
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


if __name__ == "__main__":
    main()
