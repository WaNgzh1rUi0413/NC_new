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


CITY_ID = 81
CITY_NAME = "City 81"
ROTATION_ANGLE = 0
GRID_SIZE = 90
GRID_STEP_KM = GRID_SIZE / 1000.0
SMOOTH_SIGMA = 0.9
ALPHA_SURFACE = 0.82
FONT_SIZE = 12
Z_EXAGGERATION_RATIO = 0.42
COLOR_CLIP_QUANTILE = 0.995

ROOT_DIR = Path(__file__).resolve().parents[1]
NODE_FILE_PATH = ROOT_DIR / "flow" / "original" / "traffic_assignment_input" / f"{CITY_ID}-originalnew_node.csv"
LINK_FILE_PATH = ROOT_DIR / "flow" / "original" / "traffic_assignment_input" / f"{CITY_ID}-originalnew_link.csv"
FLOW_FILE_PATH = ROOT_DIR / "carbon_emission_cal" / "output" / "original" / "flow10" / "updated" / f"updated_{CITY_ID}-original_flow.csv"
OUTPUT_PATH = ROOT_DIR / "figures" / f"emission_3d_surface_city{CITY_ID}.png"


def read_nodes(file_path: Path) -> dict[int, tuple[float, float]]:
    nodes_df = pd.read_csv(file_path, header=None, names=["id", "x", "y"])
    return {int(row.id): (float(row.x), float(row.y)) for row in nodes_df.itertuples(index=False)}


def read_network_links(file_path: Path) -> pd.DataFrame:
    links_df = pd.read_csv(
        file_path,
        header=None,
        names=["tail", "head", "length", "capacity", "free_flow_time", "speed_limit", "a", "b"],
    )
    links_df = links_df[["tail", "head"]].dropna()
    links_df["tail"] = links_df["tail"].astype(int)
    links_df["head"] = links_df["head"].astype(int)
    return links_df


def read_flow_emissions(file_path: Path) -> pd.DataFrame:
    links_df = pd.read_csv(file_path)
    required = {"OID", "DID"}
    if not required.issubset(links_df.columns):
        raise ValueError(f"{file_path} must contain OID and DID columns")

    emission_candidates = [
        "路段碳排放（kg）",
        "网络总碳排放（kg）",
        "归一化路段碳排放（kg）",
        "路段碳排放（kg）",
        "Normalized edge carbon emission",
        "edge_emission",
        "emission",
    ]
    emission_col = next((col for col in emission_candidates if col in links_df.columns), None)
    if emission_col is None:
        raise ValueError(f"No emission column found in {file_path}. Columns: {list(links_df.columns)}")

    links = links_df.rename(columns={"OID": "tail", "DID": "head", emission_col: "emission"})
    links = links[["tail", "head", "emission"]].dropna()
    links["tail"] = links["tail"].astype(int)
    links["head"] = links["head"].astype(int)
    links["emission"] = pd.to_numeric(links["emission"], errors="coerce")
    links = links.dropna(subset=["emission"])

    links = links.groupby(["tail", "head"], as_index=False)["emission"].mean()
    return links


def attach_emissions(network_links: pd.DataFrame, flow_emissions: pd.DataFrame) -> pd.DataFrame:
    links = network_links.merge(flow_emissions, on=["tail", "head"], how="left")
    reverse_emissions = flow_emissions.rename(columns={"tail": "head", "head": "tail"})
    links = links.merge(reverse_emissions, on=["tail", "head"], how="left", suffixes=("", "_reverse"))
    matched_count = links["emission"].notna().sum() + (links["emission"].isna() & links["emission_reverse"].notna()).sum()
    links["emission"] = links["emission"].fillna(links["emission_reverse"]).fillna(0)
    print(f"Network links: {len(network_links)}, links with matched emissions: {matched_count}")
    return links[["tail", "head", "emission"]]


def create_network(nodes: dict[int, tuple[float, float]], links: pd.DataFrame) -> nx.Graph:
    graph = nx.Graph()
    graph.add_nodes_from(nodes.keys())
    for row in links.itertuples(index=False):
        if row.tail in nodes and row.head in nodes:
            graph.add_edge(row.tail, row.head, emission=float(row.emission))
    return graph


def remove_outliers(graph: nx.Graph, nodes: dict[int, tuple[float, float]]) -> nx.Graph:
    xs = [xy[0] for xy in nodes.values()]
    ys = [xy[1] for xy in nodes.values()]
    x_min, x_max = min(xs), max(xs)
    y_min, y_max = min(ys), max(ys)
    buffer_x = (x_max - x_min) * 0.05
    buffer_y = (y_max - y_min) * 0.05

    valid_nodes = [
        node for node, (x, y) in nodes.items()
        if (x_min - buffer_x) <= x <= (x_max + buffer_x)
        and (y_min - buffer_y) <= y <= (y_max + buffer_y)
    ]
    subgraph = graph.subgraph(valid_nodes).copy()
    print(f"Filtered graph: {subgraph.number_of_nodes()} nodes, {subgraph.number_of_edges()} edges")
    return subgraph if subgraph.number_of_nodes() and subgraph.number_of_edges() else graph


def rotate(x: float, y: float, angle: float) -> tuple[float, float]:
    theta = np.radians(angle)
    return x * np.cos(theta) + y * np.sin(theta), -x * np.sin(theta) + y * np.cos(theta)


def normalize_node_coordinates(nodes: dict[int, tuple[float, float]]) -> dict[int, tuple[float, float]]:
    x_min = min(x for x, _ in nodes.values())
    y_min = min(y for _, y in nodes.values())
    return {node: ((x - x_min) / 1000.0, (y - y_min) / 1000.0) for node, (x, y) in nodes.items()}


def plot_road_network_3d(ax, graph: nx.Graph, nodes: dict[int, tuple[float, float]], z_base: float = 0.0) -> None:
    pos = {node: rotate(*nodes[node], ROTATION_ANGLE) for node in graph.nodes}
    for u, v in graph.edges:
        x1, y1 = pos[u]
        x2, y2 = pos[v]
        ax.plot([x1, x2], [y1, y2], [z_base, z_base], color="#555555", linewidth=0.45, alpha=0.38)


def plot_combined_3d_map(graph: nx.Graph, nodes: dict[int, tuple[float, float]]) -> None:
    plot_nodes = normalize_node_coordinates(nodes)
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
    heatmap = gaussian_filter(heatmap, sigma=SMOOTH_SIGMA)

    fig = plt.figure(figsize=(12, 10), dpi=150, facecolor="white")
    ax = fig.add_subplot(111, projection="3d")
    ax.set_facecolor("white")

    x_mesh, y_mesh = np.meshgrid(x_grid[:-1], y_grid[:-1])
    intensity = heatmap.T
    xy_span = max(x_mesh.max() - x_mesh.min(), y_mesh.max() - y_mesh.min())
    positive_intensity = intensity[intensity > 0]
    vmax_display = np.quantile(positive_intensity, COLOR_CLIP_QUANTILE) if positive_intensity.size else 1
    vmax_display = max(float(vmax_display), 1e-9)
    color_intensity = np.clip(intensity, 0, vmax_display)
    height_intensity = color_intensity / vmax_display
    z_mesh = np.power(height_intensity, 0.72) * xy_span * Z_EXAGGERATION_RATIO
    norm = Normalize(vmin=0, vmax=vmax_display)
    facecolors = cm.Reds(norm(color_intensity))
    ax.plot_surface(
        x_mesh,
        y_mesh,
        z_mesh,
        facecolors=facecolors,
        alpha=ALPHA_SURFACE,
        edgecolor="none",
        linewidth=0,
        antialiased=True,
        shade=False,
    )
    plot_road_network_3d(ax, graph, plot_nodes, z_base=xy_span * 0.01)

    mappable = cm.ScalarMappable(norm=norm, cmap=cm.Reds)
    mappable.set_array(color_intensity)
    cbar = fig.colorbar(mappable, ax=ax, shrink=0.5, aspect=30, pad=0.01)
    cbar.set_label("Carbon emission (kg)", fontsize=FONT_SIZE)
    cbar.ax.tick_params(labelsize=FONT_SIZE - 2)

    ax.view_init(elev=32, azim=128)
    ax.set_xlim3d(x_mesh.min(), x_mesh.max())
    ax.set_ylim3d(y_mesh.min(), y_mesh.max())
    ax.set_zlim3d(0, max(float(z_mesh.max()) * 1.05, 1e-6))
    try:
        ax.set_box_aspect((x_mesh.max() - x_mesh.min(), y_mesh.max() - y_mesh.min(), xy_span * 0.40))
    except AttributeError:
        pass
    ax.set_axis_off()
    plt.title(CITY_NAME, fontsize=16, pad=20)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(OUTPUT_PATH, bbox_inches="tight", dpi=300, facecolor="white", transparent=False)
    plt.close(fig)


def main() -> None:
    nodes = read_nodes(NODE_FILE_PATH)
    network_links = read_network_links(LINK_FILE_PATH)
    flow_emissions = read_flow_emissions(FLOW_FILE_PATH)
    links = attach_emissions(network_links, flow_emissions)
    graph = create_network(nodes, links)
    graph = remove_outliers(graph, nodes)
    plot_combined_3d_map(graph, nodes)
    print(f"Minimum emission: {links['emission'].min():.6f}")
    print(f"Maximum emission: {links['emission'].max():.6f}")
    print(f"Average emission: {links['emission'].mean():.6f}")
    print(f"Saved to: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
