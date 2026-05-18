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


GRID_SIZE = 90
GRID_STEP_KM = GRID_SIZE / 1000.0
SMOOTH_SIGMA = 0.9
ALPHA_SURFACE = 0.82
COLOR_CLIP_QUANTILE = 0.995
Z_EXAGGERATION_RATIO = 0.42
ROAD_LINE_WIDTH = 0.9
ROAD_ALPHA = 0.75
ROAD_COLOR = "#222222"
ROTATION_ANGLE = 0

LABEL_FONT_SIZE = 12
COLORBAR_FONT_SIZE = 14
METRIC_FONT_SIZE = 10

ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_FILE_PATH = ROOT_DIR / "data" / "数据_0307.xlsx"
FLOW_DIR = ROOT_DIR / "carbon_emission_cal" / "output" / "flow10" / "updated"
NETWORK_DIR = ROOT_DIR / "network"
OUTPUT_PATH = ROOT_DIR / "figures" / "emission_visualization" / "sensitive" / "sensitive_montage_2x4.svg"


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
        "归一化路段碳排放（kg）",
        "路段碳排放（kg）",
        "Normalized edge carbon emission",
        "edge_emission",
        "emission",
    ]
    emission_col = next((col for col in emission_candidates if col in links_df.columns), None)
    if emission_col is None:
        raise ValueError(f"No emission column found in {file_path}. Columns: {list(links_df.columns)}")

    length_candidates = ["d_a长度(m)", "length", "len", "distance", "Distance"]
    flow_candidates = ["x_a流量（h/辆）", "flow", "volume", "Flow"]
    length_col = next((col for col in length_candidates if col in links_df.columns), None)
    flow_col = next((col for col in flow_candidates if col in links_df.columns), None)
    if length_col is None or flow_col is None:
        raise ValueError(
            "Missing length or flow columns needed for normalization in "
            f"{file_path}. Found columns: {list(links_df.columns)}"
        )

    links = links_df.rename(
        columns={
            "OID": "tail",
            "DID": "head",
            emission_col: "emission_raw",
            length_col: "length_raw",
            flow_col: "flow_raw",
        }
    )
    links = links[["tail", "head", "emission_raw", "length_raw", "flow_raw"]].dropna()
    links["tail"] = links["tail"].astype(int)
    links["head"] = links["head"].astype(int)
    links["emission_raw"] = pd.to_numeric(links["emission_raw"], errors="coerce")
    links["length_raw"] = pd.to_numeric(links["length_raw"], errors="coerce")
    links["flow_raw"] = pd.to_numeric(links["flow_raw"], errors="coerce")
    links = links.dropna(subset=["emission_raw", "length_raw", "flow_raw"])

    length_km = links["length_raw"].copy()
    if "(m)" in length_col or "长度" in length_col:
        length_km = length_km / 1000.0

    denom = links["flow_raw"] * length_km
    links["emission"] = np.where(denom > 0, links["emission_raw"] / denom, 0.0)

    links = links.groupby(["tail", "head"], as_index=False)["emission"].mean()
    return links


def attach_emissions(network_links: pd.DataFrame, flow_emissions: pd.DataFrame) -> pd.DataFrame:
    links = network_links.merge(flow_emissions, on=["tail", "head"], how="left")
    reverse_emissions = flow_emissions.rename(columns={"tail": "head", "head": "tail"})
    links = links.merge(reverse_emissions, on=["tail", "head"], how="left", suffixes=("", "_reverse"))
    links["emission"] = links["emission"].fillna(links["emission_reverse"]).fillna(0)
    return links[["tail", "head", "emission"]]


def create_network(nodes: dict[int, tuple[float, float]], links: pd.DataFrame) -> nx.Graph:
    graph = nx.Graph()
    graph.add_nodes_from(nodes.keys())
    for row in links.itertuples(index=False):
        if row.tail in nodes and row.head in nodes:
            graph.add_edge(row.tail, row.head, emission=float(row.emission))
    return graph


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
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, float]:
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

    x_mesh, y_mesh = np.meshgrid(x_grid[:-1], y_grid[:-1])
    intensity = heatmap.T
    xy_span = max(x_mesh.max() - x_mesh.min(), y_mesh.max() - y_mesh.min())
    return x_mesh, y_mesh, intensity, plot_nodes, xy_span


def load_sensitive_cities(data_path: Path) -> pd.DataFrame:
    df = pd.read_excel(data_path, sheet_name="Sheet3")
    df.columns = df.columns.str.strip()
    df["kind"] = df["kind"].astype(str).str.strip().str.lower()
    sensitive = df[df["kind"] == "sensitive"].copy()
    required = {
        "NO",
        "City",
        "Density",
        "Average degree",
        "Average speed limit",
        "Average capacity",
        "Normalized carbon emissions_10OD",
    }
    missing = required - set(sensitive.columns)
    if missing:
        raise ValueError(f"Missing columns in data_0307.xlsx: {sorted(missing)}")
    return sensitive.sort_values("NO").head(8)


def build_annotation(row: pd.Series) -> str:
    return "\n".join(
        [
            f"Density: {row['Density']:.6f}",
            f"Average degree: {row['Average degree']:.4f}",
            f"Average speed limit: {row['Average speed limit']:.2f}",
            f"Average capacity: {row['Average capacity']:.2f}",
            f"Normalized carbon emission: {row['Normalized carbon emissions_10OD']:.6f}",
        ]
    )


def main() -> None:
    cities = load_sensitive_cities(DATA_FILE_PATH)
    if cities.empty:
        return

    fig = plt.figure(figsize=(16, 8), dpi=150, facecolor="none")
    axes = [fig.add_subplot(2, 4, idx + 1, projection="3d") for idx in range(len(cities))]

    surface_data = []
    intensity_samples = []
    for (_, row), ax in zip(cities.iterrows(), axes):
        city_id = int(row["NO"])
        city_name = str(row["City"])
        node_file = NETWORK_DIR / f"{city_id}-originalnew_node.csv"
        link_file = NETWORK_DIR / f"{city_id}-originalnew_link.csv"
        flow_file = FLOW_DIR / f"updated_{city_id}-original_flow.csv"

        if not node_file.exists() or not link_file.exists() or not flow_file.exists():
            ax.set_axis_off()
            continue

        nodes = read_nodes(node_file)
        network_links = read_network_links(link_file)
        flow_emissions = read_flow_emissions(flow_file)
        links = attach_emissions(network_links, flow_emissions)
        graph = create_network(nodes, links)

        x_mesh, y_mesh, intensity, plot_nodes, xy_span = build_surface_data(graph, nodes)
        surface_data.append((x_mesh, y_mesh, intensity, plot_nodes, xy_span, graph, city_name))
        positive = intensity[intensity > 0]
        if positive.size:
            intensity_samples.append(positive)

    if not surface_data:
        return

    all_positive = np.concatenate(intensity_samples) if intensity_samples else np.array([0.0])
    vmax_display = np.quantile(all_positive, COLOR_CLIP_QUANTILE)
    vmax_display = max(float(vmax_display), 1e-9)
    norm = Normalize(vmin=0, vmax=vmax_display)

    for ax, (x_mesh, y_mesh, intensity, plot_nodes, xy_span, graph, city_name) in zip(axes, surface_data):
        color_intensity = np.clip(intensity, 0, vmax_display)
        height_intensity = color_intensity / vmax_display
        z_mesh = np.power(height_intensity, 0.72) * xy_span * Z_EXAGGERATION_RATIO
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
        plot_road_network_3d(ax, graph, plot_nodes, z_base=xy_span * 0.015)

        ax.view_init(elev=32, azim=128)
        ax.set_xlim3d(x_mesh.min(), x_mesh.max())
        ax.set_ylim3d(y_mesh.min(), y_mesh.max())
        ax.set_zlim3d(0, max(float(z_mesh.max()) * 1.05, 1e-6))
        ax.set_axis_off()
        ax.xaxis.pane.set_facecolor((1, 1, 1, 0))
        ax.yaxis.pane.set_facecolor((1, 1, 1, 0))
        ax.zaxis.pane.set_facecolor((1, 1, 1, 0))
        ax.xaxis.pane.set_edgecolor((1, 1, 1, 0))
        ax.yaxis.pane.set_edgecolor((1, 1, 1, 0))
        ax.zaxis.pane.set_edgecolor((1, 1, 1, 0))
        full_annotation = f"{city_name}\n{build_annotation(row)}"
        ax.text2D(
            0.02,
            0.02,
            full_annotation,
            transform=ax.transAxes,
            fontsize=METRIC_FONT_SIZE,
            fontweight="normal",
            ha="left",
            va="bottom",
            linespacing=1.2,
        )

    mappable = cm.ScalarMappable(norm=norm, cmap=cm.Reds)
    mappable.set_array([])
    fig.colorbar(mappable, ax=axes, shrink=0.6, aspect=30, pad=0.02).set_label(
        "Carbon emission (kg/veh/km)", fontsize=COLORBAR_FONT_SIZE
    )

    fig.subplots_adjust(left=0.02, right=0.95, bottom=0.02, top=0.98, wspace=0.02, hspace=0.02)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(OUTPUT_PATH, bbox_inches="tight", dpi=300, facecolor="none", transparent=True)
    plt.close(fig)


if __name__ == "__main__":
    main()