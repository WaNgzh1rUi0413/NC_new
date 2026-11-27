from __future__ import annotations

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

ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_FILE_PATH = next((ROOT_DIR / "data").glob("*0307.xlsx"))
NETWORK_DIR = ROOT_DIR / "network"
EMISSION_OUTPUT_DIR = ROOT_DIR / "carbon_emission_cal" / "output" / "original"
TRAFFIC_ASSIGNMENT_INPUT_DIR = ROOT_DIR / "flow" / "original" / "traffic_assignment_input"
OUTPUT_DIR = ROOT_DIR / "figures" / "emission_visualization"

# Match visualizers/flow_evolution_network.py for side-by-side comparison.
# City selection:
#   "auto"   - choose by kind, city size, and carbon-emission rank.
#   "manual" - use MANUAL_CITY_IDS, useful for focused two-city panels.
CITY_SELECTION_MODE = "manual"
MANUAL_CITY_IDS: list[int] = [69, 136]
CITY_KIND_COUNTS = {"resilient": 2, "sensitive": 2}
SELECTION_EMISSION_OD = 10
LARGE_CITY_NODE_QUANTILE = 0.5
OD_LEVELS = [1, 5, 10]
FONT_SCALE = 1.5

GRID_SIZE = 90
GRID_STEP_KM = GRID_SIZE / 1000.0
SMOOTH_SIGMA = 0.9
ALPHA_SURFACE = 0.84
COLOR_CLIP_QUANTILE = 0.995
Z_EXAGGERATION_RATIO = 0.42
ROTATION_ANGLE = 0
ROAD_LINE_WIDTH = 0.55
ROAD_ALPHA = 0.48
ROAD_COLOR = "#4A4A4A"
VIEW_ELEV = 32
VIEW_AZIM = 128

# Use city-level normalized carbon emissions to scale each 3D surface.
# The road-level emissions still determine the spatial shape.
SCALE_TO_CITY_NORMALIZED_EMISSIONS = True
COLORBAR_MAX_OD = 10


def env_int_list(name: str, default: list[int]) -> list[int]:
    value = __import__("os").environ.get(name, "").strip()
    return [int(item.strip()) for item in value.split(",") if item.strip()] if value else default


def output_stem() -> str:
    return __import__("os").environ.get("NC_MONTAGE_OUTPUT_STEM", "emission_visualization_montage").strip()


def fs(size: float) -> float:
    return size * FONT_SCALE


def load_city_meta() -> pd.DataFrame:
    df = pd.read_excel(DATA_FILE_PATH, sheet_name="Sheet3")
    columns = ["NO", "City"]
    if "Country" in df.columns:
        columns.append("Country")
    for optional_col in ["Node Num", "Edge Num"]:
        if optional_col in df.columns:
            columns.append(optional_col)
    if "kind" in df.columns:
        columns.append("kind")
    if "cluster" in df.columns:
        columns.append("cluster")
    return df[columns].copy()


def format_kind_label(city_row: pd.DataFrame) -> str:
    if city_row.empty:
        return "Unknown"
    if "kind" in city_row.columns and pd.notna(city_row.iloc[0]["kind"]):
        kind = str(city_row.iloc[0]["kind"]).strip().lower()
        if kind == "resilient":
            return "Resilient"
        if kind == "sensitive":
            return "Sensitive"
        if kind:
            return kind.replace("_", " ").title()
    if "cluster" in city_row.columns and pd.notna(city_row.iloc[0]["cluster"]):
        return f"Cluster {int(city_row.iloc[0]['cluster'])}"
    return "Unknown"


def has_required_files(city_id: int) -> bool:
    node_file = TRAFFIC_ASSIGNMENT_INPUT_DIR / f"{city_id}-originalnew_node.csv"
    link_file = TRAFFIC_ASSIGNMENT_INPUT_DIR / f"{city_id}-originalnew_link.csv"
    if not node_file.exists() or not link_file.exists():
        return False
    return all(
        (EMISSION_OUTPUT_DIR / f"flow{od}" / "updated" / f"updated_{city_id}-original_flow.csv").exists()
        for od in OD_LEVELS
    )


def load_selection_emissions() -> pd.DataFrame:
    emission_col = f"Normalized_{SELECTION_EMISSION_OD}OD"
    path = EMISSION_OUTPUT_DIR / "analysis_original.xlsx"
    df = pd.read_excel(path)
    if "City" not in df.columns or emission_col not in df.columns:
        raise ValueError(
            f"{path} must contain City and {emission_col} columns "
            "for emission-based city selection."
        )
    out = pd.DataFrame(
        {
            "NO": df["City"].astype(str).str.split("-").str[0].astype(int),
            "selection_emission": pd.to_numeric(df[emission_col], errors="coerce"),
        }
    )
    return out.dropna(subset=["selection_emission"])


def filter_large_candidates(candidates: pd.DataFrame, count: int) -> pd.DataFrame:
    if "Node Num" not in candidates.columns or not candidates["Node Num"].notna().any():
        return candidates
    node_threshold = candidates["Node Num"].quantile(LARGE_CITY_NODE_QUANTILE)
    large_candidates = candidates[candidates["Node Num"] >= node_threshold]
    if len(large_candidates) >= count:
        return large_candidates
    return candidates


def sort_by_selection_emission(candidates: pd.DataFrame, kind: str) -> pd.DataFrame:
    return candidates.sort_values(
        ["selection_emission", "NO"],
        ascending=[kind != "sensitive", True],
    )


def select_resilient_city_ids(candidates: pd.DataFrame, count: int) -> list[int]:
    if count != 2 or "Country" not in candidates.columns:
        return [int(row.NO) for row in sort_by_selection_emission(candidates, "resilient").head(count).itertuples(index=False)]

    candidates = candidates.copy()
    candidates["country_normalized"] = candidates["Country"].astype(str).str.strip().str.lower()
    selected_parts = []
    for is_china in [True, False]:
        country_candidates = candidates[candidates["country_normalized"].eq("china") == is_china]
        if country_candidates.empty:
            return [int(row.NO) for row in sort_by_selection_emission(candidates, "resilient").head(count).itertuples(index=False)]
        selected_parts.append(sort_by_selection_emission(country_candidates, "resilient").head(1))
    selected = pd.concat(selected_parts)
    return [int(row.NO) for row in sort_by_selection_emission(selected, "resilient").itertuples(index=False)]


def select_city_ids(meta: pd.DataFrame) -> list[int]:
    if CITY_SELECTION_MODE == "manual":
        return MANUAL_CITY_IDS
    if CITY_SELECTION_MODE != "auto":
        raise ValueError('CITY_SELECTION_MODE must be "auto" or "manual".')
    if "kind" not in meta.columns:
        raise ValueError("Automatic selection requires Sheet3 to contain a kind column.")

    selected: list[int] = []
    meta = meta.copy()
    meta["kind_normalized"] = meta["kind"].astype(str).str.strip().str.lower()
    meta = meta.merge(load_selection_emissions(), on="NO", how="left")
    for kind, count in CITY_KIND_COUNTS.items():
        candidates = meta[
            (meta["kind_normalized"] == kind) & meta["selection_emission"].notna()
        ].copy()
        candidates = candidates[candidates["NO"].apply(lambda city_id: has_required_files(int(city_id)))]
        candidates = filter_large_candidates(candidates, count)
        if kind == "resilient":
            city_ids = select_resilient_city_ids(candidates, count)
        else:
            city_ids = [int(row.NO) for row in sort_by_selection_emission(candidates, kind).itertuples(index=False)]
        if len(city_ids) < count:
            raise ValueError(f"Only found {len(city_ids)} available {kind} cities, need {count}.")
        selected.extend(city_ids[:count])
    return selected


def load_city_normalized_emissions() -> pd.DataFrame:
    path = EMISSION_OUTPUT_DIR / "analysis_original.xlsx"
    df = pd.read_excel(path)
    rows = []
    for _, row in df.iterrows():
        city_id = int(str(row["City"]).split("-")[0])
        for od in OD_LEVELS:
            rows.append(
                {
                    "city_id": city_id,
                    "od": od,
                    "normalized_emission": float(row[f"Normalized_{od}OD"]),
                }
            )
    return pd.DataFrame(rows)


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
        "褰掍竴鍖栬矾娈电⒊鎺掓斁锛坘g锛?",
        "归一化路段碳排放（kg）",
        "Normalized edge carbon emission",
        "edge_emission",
        "emission",
    ]
    emission_col = next((col for col in emission_candidates if col in links_df.columns), None)
    if emission_col is None:
        raise ValueError(f"No emission column found in {file_path}. Columns: {list(links_df.columns)}")

    length_candidates = ["d_a长度(m)", "d_a闀垮害(m)", "length", "len", "distance", "Distance"]
    flow_candidates = ["x_a流量（h/辆）", "x_a娴侀噺锛坔/杈嗭級", "flow", "volume", "Flow"]
    length_col = next((col for col in length_candidates if col in links_df.columns), None)
    flow_col = next((col for col in flow_candidates if col in links_df.columns), None)

    links = links_df.rename(
        columns={
            "OID": "tail",
            "DID": "head",
            emission_col: "emission_raw",
            length_col: "length_raw" if length_col else "length_raw",
            flow_col: "flow_raw" if flow_col else "flow_raw",
        }
    )

    needed = ["tail", "head", "emission_raw"]
    if length_col is not None and flow_col is not None and emission_col == "路段碳排放（kg）":
        needed.extend(["length_raw", "flow_raw"])
    links = links[needed].dropna()
    links["tail"] = links["tail"].astype(int)
    links["head"] = links["head"].astype(int)
    links["emission_raw"] = pd.to_numeric(links["emission_raw"], errors="coerce")
    links = links.dropna(subset=["emission_raw"])

    if length_col is not None and flow_col is not None and emission_col == "路段碳排放（kg）":
        links["length_raw"] = pd.to_numeric(links["length_raw"], errors="coerce")
        links["flow_raw"] = pd.to_numeric(links["flow_raw"], errors="coerce")
        links = links.dropna(subset=["length_raw", "flow_raw"])
        length_km = links["length_raw"] / 1000.0 if "(m)" in length_col or "长度" in length_col or "闀垮害" in length_col else links["length_raw"]
        denom = links["flow_raw"] * length_km
        links["emission"] = np.where(denom > 0, links["emission_raw"] / denom, 0.0)
    else:
        links["emission"] = links["emission_raw"]

    links = links.dropna(subset=["emission"])
    return links.groupby(["tail", "head"], as_index=False)["emission"].mean()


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
) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[int, tuple[float, float]], float]:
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


def load_panel(city_id: int, od: int, normalized_lookup: dict[tuple[int, int], float]) -> dict[str, object] | None:
    node_file = TRAFFIC_ASSIGNMENT_INPUT_DIR / f"{city_id}-originalnew_node.csv"
    link_file = TRAFFIC_ASSIGNMENT_INPUT_DIR / f"{city_id}-originalnew_link.csv"
    flow_file = EMISSION_OUTPUT_DIR / f"flow{od}" / "updated" / f"updated_{city_id}-original_flow.csv"
    if not node_file.exists() or not link_file.exists() or not flow_file.exists():
        return None

    nodes = read_nodes(node_file)
    network_links = read_network_links(link_file)
    flow_emissions = read_flow_emissions(flow_file)
    links = attach_emissions(network_links, flow_emissions)
    graph = create_network(nodes, links)
    x_mesh, y_mesh, intensity, plot_nodes, xy_span = build_surface_data(graph, nodes)
    city_normalized = normalized_lookup.get((city_id, od), np.nan)
    if SCALE_TO_CITY_NORMALIZED_EMISSIONS and np.isfinite(city_normalized):
        max_intensity = float(np.nanmax(intensity))
        if max_intensity > 0:
            intensity = intensity / max_intensity * city_normalized
    return {
        "graph": graph,
        "plot_nodes": plot_nodes,
        "x_mesh": x_mesh,
        "y_mesh": y_mesh,
        "intensity": intensity,
        "xy_span": xy_span,
        "city_normalized": city_normalized,
    }


def style_3d_axes(ax, x_mesh: np.ndarray, y_mesh: np.ndarray, z_mesh: np.ndarray, xy_span: float) -> None:
    ax.view_init(elev=VIEW_ELEV, azim=VIEW_AZIM)
    ax.set_xlim3d(x_mesh.min(), x_mesh.max())
    ax.set_ylim3d(y_mesh.min(), y_mesh.max())
    ax.set_zlim3d(0, max(float(z_mesh.max()) * 1.05, 1e-6))
    try:
        ax.set_box_aspect((x_mesh.max() - x_mesh.min(), y_mesh.max() - y_mesh.min(), xy_span * 0.42))
    except AttributeError:
        pass
    ax.set_axis_off()
    ax.set_facecolor("none")
    for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
        axis.pane.set_facecolor((1, 1, 1, 0))
        axis.pane.set_edgecolor((1, 1, 1, 0))


def main() -> None:
    global MANUAL_CITY_IDS, OD_LEVELS
    MANUAL_CITY_IDS = env_int_list("NC_MONTAGE_CITY_IDS", MANUAL_CITY_IDS)
    OD_LEVELS = env_int_list("NC_MONTAGE_OD_LEVELS", OD_LEVELS)
    meta = load_city_meta()
    city_ids = select_city_ids(meta)
    selected_names = meta[meta["NO"].isin(city_ids)][["NO", "City", "kind"]]
    print("Selected cities:")
    print(selected_names.to_string(index=False))
    normalized_df = load_city_normalized_emissions()
    normalized_lookup = {
        (int(row.city_id), int(row.od)): float(row.normalized_emission)
        for row in normalized_df.itertuples(index=False)
    }
    panel_data: dict[tuple[int, int], dict[str, object]] = {}
    positive_samples = []
    for city_id in city_ids:
        for od in OD_LEVELS:
            data = load_panel(city_id, od, normalized_lookup)
            if data is None:
                continue
            panel_data[(city_id, od)] = data
            positive = data["intensity"][data["intensity"] > 0]
            if positive.size:
                positive_samples.append(positive)

    if not panel_data:
        raise RuntimeError("No emission panels could be loaded.")

    if SCALE_TO_CITY_NORMALIZED_EMISSIONS:
        vmax_display = max(
            normalized_lookup.get((city_id, COLORBAR_MAX_OD), np.nan)
            for city_id in city_ids
        )
        vmax_display = max(float(vmax_display), 1e-9)
    else:
        all_positive = np.concatenate(positive_samples) if positive_samples else np.array([0.0])
        vmax_display = max(float(np.quantile(all_positive, COLOR_CLIP_QUANTILE)), 1e-9)
    norm = Normalize(vmin=0, vmax=vmax_display)

    grid_columns = int(__import__("os").environ.get("NC_MONTAGE_GRID_COLUMNS", "0") or 0)
    use_city_grid = len(OD_LEVELS) == 1 and grid_columns > 0
    n_plot_cols = min(grid_columns, len(city_ids)) if use_city_grid else len(OD_LEVELS)
    n_plot_rows = int(np.ceil(len(city_ids) / n_plot_cols)) if use_city_grid else len(city_ids)
    fig = plt.figure(figsize=(3.5 * n_plot_cols, 3.0 * n_plot_rows), dpi=180)
    fig.patch.set_alpha(0)
    axes = []
    for row_idx, city_id in enumerate(city_ids):
        row_axes = []
        city_row = meta[meta["NO"] == city_id]
        city_name = str(city_row.iloc[0]["City"]) if not city_row.empty else f"City {city_id}"
        cluster_label = format_kind_label(city_row)

        for col_idx, od in enumerate(OD_LEVELS):
            subplot_index = row_idx + 1 if use_city_grid else row_idx * len(OD_LEVELS) + col_idx + 1
            ax = fig.add_subplot(n_plot_rows, n_plot_cols, subplot_index, projection="3d")
            row_axes.append(ax)
            data = panel_data.get((city_id, od))
            if data is None:
                ax.set_axis_off()
                continue

            x_mesh = data["x_mesh"]
            y_mesh = data["y_mesh"]
            intensity = data["intensity"]
            xy_span = data["xy_span"]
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
            plot_road_network_3d(ax, data["graph"], data["plot_nodes"], z_base=xy_span * 0.015)
            style_3d_axes(ax, x_mesh, y_mesh, z_mesh, xy_span)

            if len(OD_LEVELS) == 1:
                ax.text2D(
                    0.5,
                    0.98,
                    f"{city_name}\n{cluster_label}",
                    transform=ax.transAxes,
                    ha="center",
                    va="top",
                    fontsize=fs(8.5),
                    weight="bold",
                )
            elif col_idx == 0:
                ax.text2D(
                    -0.08,
                    0.5,
                    f"{city_name}\n{cluster_label}",
                    transform=ax.transAxes,
                    ha="right",
                    va="center",
                    fontsize=fs(10),
                    weight="bold",
                )
        axes.extend(row_axes)

    mappable = cm.ScalarMappable(norm=norm, cmap=cm.Reds)
    mappable.set_array([])
    cbar_ax = fig.add_axes([0.915, 0.20, 0.014, 0.60])
    cbar = fig.colorbar(mappable, cax=cbar_ax, aspect=34)
    cbar_label = (
        "Normalized emissions"
        if SCALE_TO_CITY_NORMALIZED_EMISSIONS
        else "Carbon emission intensity (kg/veh/km)"
    )
    cbar.set_label(cbar_label, fontsize=fs(11))
    cbar.ax.tick_params(labelsize=fs(9))

    if use_city_grid:
        fig.text(0.47, 0.045, f"{OD_LEVELS[0]}OD", ha="center", va="top", fontsize=fs(12), weight="bold")
    else:
        for col_idx, od in enumerate(OD_LEVELS):
            x = 0.055 + (0.885 - 0.055) * (col_idx + 0.5) / len(OD_LEVELS)
            fig.text(x, 0.055, f"{od}OD", ha="center", va="top", fontsize=fs(12), weight="bold")
    fig.subplots_adjust(left=0.055, right=0.885, bottom=0.10, top=0.96, wspace=0.03, hspace=0.02)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    stem = output_stem()
    output_png = OUTPUT_DIR / f"{stem}.png"
    output_svg = OUTPUT_DIR / f"{stem}.svg"
    fig.savefig(output_png, bbox_inches=None, facecolor="white", transparent=False)
    fig.savefig(output_svg, bbox_inches=None, facecolor="white", transparent=False)
    plt.close(fig)
    print(f"Saved: {output_png}")
    print(f"Saved: {output_svg}")


if __name__ == "__main__":
    main()
