from pathlib import Path
import os

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection


CITY_ID = int(os.getenv("URBAN_RECONSTRUCTION_CITY_ID", "68"))
EXPERIMENT_GROUP = os.getenv("URBAN_RECONSTRUCTION_EXPERIMENT_GROUP", "neighbor_seed_01")
ROOT_DIR = Path(__file__).resolve().parents[1]
ORIGINAL_NODE = ROOT_DIR / "network" / f"{CITY_ID}-original_node.csv"
ORIGINAL_LINK = ROOT_DIR / "network" / f"{CITY_ID}-original_link.csv"
OUT_PATH = ROOT_DIR / "figures" / f"urban_reconstruction_principle_{EXPERIMENT_GROUP}_city{CITY_ID}.png"
OUT_SVG_PATH = ROOT_DIR / "figures" / f"urban_reconstruction_principle_{EXPERIMENT_GROUP}_city{CITY_ID}.svg"
AUTO_ROTATE_TO_HORIZONTAL = True

COLORS = {
    "base_edge": "#000000",
    "base_node": "#4B5563",
    "capacity": "#0d898a",
    "speed": "#7b68ee",
    "degree": "#e18283",
    "density": "#f9cc52",
    "new_node": "#202124",
    "text": "#1F2933",
    "muted": "#6B7280",
}

plt.rcParams.update(
    {
        "font.family": "Arial",
        "font.size": 8,
        "axes.linewidth": 0.6,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "svg.fonttype": "none",
    }
)

LINK_COLUMNS = [
    "u",
    "v",
    "length",
    "capacity",
    "free_flow_time",
    "speed_limit",
    "alpha",
    "beta",
]


def read_nodes(path: Path) -> pd.DataFrame:
    nodes = pd.read_csv(path, header=None, names=["node_id", "x", "y"])
    nodes["node_id"] = nodes["node_id"].astype(int)
    return nodes


def read_links(path: Path) -> pd.DataFrame:
    links = pd.read_csv(path, header=None, names=LINK_COLUMNS)
    links["u"] = links["u"].astype(int)
    links["v"] = links["v"].astype(int)
    return links


def normalize_nodes(nodes: pd.DataFrame, x0: float, y0: float) -> pd.DataFrame:
    nodes = nodes.copy()
    nodes["x"] = (nodes["x"] - x0) / 1000.0
    nodes["y"] = (nodes["y"] - y0) / 1000.0
    return nodes


def rotation_angle_to_horizontal(nodes: pd.DataFrame) -> float:
    if not AUTO_ROTATE_TO_HORIZONTAL:
        return 0.0
    coords = nodes[["x", "y"]].to_numpy(dtype=float)
    coords = coords - coords.mean(axis=0)
    covariance = np.cov(coords, rowvar=False)
    eigenvalues, eigenvectors = np.linalg.eigh(covariance)
    principal_axis = eigenvectors[:, np.argmax(eigenvalues)]
    angle = float(np.arctan2(principal_axis[1], principal_axis[0]))
    if angle > np.pi / 2:
        angle -= np.pi
    elif angle < -np.pi / 2:
        angle += np.pi
    pca_rotation = -angle
    coarse_nodes = rotate_nodes(nodes, pca_rotation)
    bottom_angle = bottom_edge_angle(coarse_nodes)
    return pca_rotation - bottom_angle


def bottom_edge_angle(nodes: pd.DataFrame, bin_count: int = 20) -> float:
    x = nodes["x"].to_numpy(dtype=float)
    y = nodes["y"].to_numpy(dtype=float)
    x_min = float(np.nanmin(x))
    x_max = float(np.nanmax(x))
    if not np.isfinite(x_min) or not np.isfinite(x_max) or abs(x_max - x_min) < 1e-9:
        return 0.0

    lower_points = []
    bins = np.linspace(x_min, x_max, bin_count + 1)
    for left, right in zip(bins[:-1], bins[1:]):
        if right == bins[-1]:
            mask = (x >= left) & (x <= right)
        else:
            mask = (x >= left) & (x < right)
        if not np.any(mask):
            continue
        local_idx = np.argmin(y[mask])
        local_x = x[mask][local_idx]
        local_y = y[mask][local_idx]
        lower_points.append((local_x, local_y))

    if len(lower_points) < 3:
        return 0.0

    lower = np.asarray(lower_points, dtype=float)
    central = lower[(lower[:, 0] >= np.quantile(lower[:, 0], 0.10)) & (lower[:, 0] <= np.quantile(lower[:, 0], 0.90))]
    if len(central) >= 3:
        lower = central

    slope, _ = np.polyfit(lower[:, 0], lower[:, 1], 1)
    return float(np.arctan(slope))


def rotate_nodes(nodes: pd.DataFrame, angle: float) -> pd.DataFrame:
    nodes = nodes.copy()
    if abs(angle) < 1e-9:
        return nodes
    center_x = nodes["x"].mean()
    center_y = nodes["y"].mean()
    x = nodes["x"] - center_x
    y = nodes["y"] - center_y
    cos_angle = np.cos(angle)
    sin_angle = np.sin(angle)
    nodes["x"] = x * cos_angle - y * sin_angle + center_x
    nodes["y"] = x * sin_angle + y * cos_angle + center_y
    return nodes


def segments_from_links(nodes: pd.DataFrame, links: pd.DataFrame) -> list[list[tuple[float, float]]]:
    coord = nodes.set_index("node_id")[["x", "y"]]
    segments = []
    for row in links.itertuples(index=False):
        if row.u not in coord.index or row.v not in coord.index:
            continue
        x1, y1 = coord.loc[row.u]
        x2, y2 = coord.loc[row.v]
        segments.append([(x1, y1), (x2, y2)])
    return segments


def add_line_collection(
    ax,
    nodes: pd.DataFrame,
    links: pd.DataFrame,
    color: str,
    linewidth: float,
    alpha: float,
    zorder: int = 1,
) -> None:
    segments = segments_from_links(nodes, links)
    if not segments:
        return
    ax.add_collection(
        LineCollection(
            segments,
            colors=color,
            linewidths=linewidth,
            alpha=alpha,
            capstyle="round",
            joinstyle="round",
            zorder=zorder,
        )
    )


def add_weighted_lines(
    ax,
    nodes: pd.DataFrame,
    links: pd.DataFrame,
    values: np.ndarray,
    color: str,
    linewidth_min: float = 1.70,
    linewidth_range: float = 3.50,
) -> None:
    if links.empty:
        return
    values = np.asarray(values, dtype=float)
    if np.nanmax(values) > np.nanmin(values):
        scaled = (values - np.nanmin(values)) / (np.nanmax(values) - np.nanmin(values))
    else:
        scaled = np.ones_like(values)
    segments = segments_from_links(nodes, links)
    widths = linewidth_min + linewidth_range * scaled[: len(segments)]
    ax.add_collection(
        LineCollection(
            segments,
            colors=color,
            linewidths=widths,
            alpha=1.0,
            capstyle="round",
            joinstyle="round",
            zorder=5,
        )
    )


def style_axis(ax, nodes: pd.DataFrame, title: str) -> None:
    ax.set_aspect("equal", adjustable="box")
    ax.set_anchor("C")
    pad_x = (nodes["x"].max() - nodes["x"].min()) * 0.012
    pad_y = (nodes["y"].max() - nodes["y"].min()) * 0.012
    ax.set_xlim(nodes["x"].min() - pad_x, nodes["x"].max() + pad_x)
    ax.set_ylim(nodes["y"].min() - pad_y, nodes["y"].max() + pad_y)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_facecolor("none")
    ax.set_title(title, fontsize=16.4, color="#000000", fontweight="bold", pad=11)


def plot_attribute_strategy(
    ax,
    nodes: pd.DataFrame,
    original_links: pd.DataFrame,
    revised_links: pd.DataFrame,
    field: str,
    color: str,
    title: str,
) -> None:
    add_line_collection(ax, nodes, original_links, COLORS["base_edge"], 1.24, 1.0)
    n = min(len(original_links), len(revised_links))
    delta = revised_links.iloc[:n][field].to_numpy() - original_links.iloc[:n][field].to_numpy()
    positive = delta > 1e-9
    if not positive.any():
        positive = np.abs(delta) > 1e-9
    if positive.any():
        threshold = np.quantile(np.abs(delta[positive]), 0.90)
        mask = np.abs(delta) >= threshold
        if mask.sum() > 80:
            top_idx = np.argsort(np.abs(delta))[-80:]
            mask = np.zeros_like(delta, dtype=bool)
            mask[top_idx] = True
        changed_links = original_links.iloc[:n].loc[mask].copy()
        add_weighted_lines(ax, nodes, changed_links, np.abs(delta[mask]), color)
    style_axis(ax, nodes, title)


def plot_topology_strategy(
    ax,
    original_nodes: pd.DataFrame,
    original_links: pd.DataFrame,
    revised_nodes: pd.DataFrame,
    revised_links: pd.DataFrame,
    color: str,
    title: str,
) -> None:
    add_line_collection(ax, revised_nodes, original_links, COLORS["base_edge"], 1.24, 1.0)
    added_links = revised_links.iloc[len(original_links) :].copy()
    add_line_collection(ax, revised_nodes, added_links, color, 2.10, 1.0, zorder=5)

    old_ids = set(original_nodes["node_id"].astype(int))
    added_nodes = revised_nodes[~revised_nodes["node_id"].isin(old_ids)]
    if not added_nodes.empty:
        ax.scatter(
            added_nodes["x"],
            added_nodes["y"],
            s=3.8,
            c=COLORS["new_node"],
            alpha=1.0,
            linewidths=0,
            zorder=6,
        )
    style_axis(ax, revised_nodes, title)


def main() -> None:
    original_nodes_raw = read_nodes(ORIGINAL_NODE)
    x0 = original_nodes_raw["x"].min()
    y0 = original_nodes_raw["y"].min()
    original_nodes = normalize_nodes(original_nodes_raw, x0, y0)
    rotate_angle = rotation_angle_to_horizontal(original_nodes)
    original_nodes = rotate_nodes(original_nodes, rotate_angle)
    original_links = read_links(ORIGINAL_LINK)

    scenarios = {}
    for scenario in ["modified_capacity", "modified_speed_limit", "modified_degree", "modified_density"]:
        scenario_dir = ROOT_DIR / "auto_revise" / "output" / "revise_10pct" / "neighbor_seed_01" / scenario
        node_path = scenario_dir / f"{CITY_ID}-{scenario}_node.csv"
        link_path = scenario_dir / f"{CITY_ID}-{scenario}_link.csv"
        nodes = normalize_nodes(read_nodes(node_path), x0, y0)
        nodes = rotate_nodes(nodes, rotate_angle)
        links = read_links(link_path)
        scenarios[scenario] = (nodes, links)

    fig, axes = plt.subplots(2, 2, figsize=(8.25, 5.65), constrained_layout=False)
    fig.subplots_adjust(left=0.020, right=0.980, bottom=0.025, top=0.900, wspace=0.035, hspace=0.340)
    fig.patch.set_alpha(0)

    plot_attribute_strategy(
        axes[0, 0],
        original_nodes,
        original_links,
        scenarios["modified_capacity"][1],
        "capacity",
        COLORS["capacity"],
        "Road capacity",
    )
    plot_attribute_strategy(
        axes[0, 1],
        original_nodes,
        original_links,
        scenarios["modified_speed_limit"][1],
        "speed_limit",
        COLORS["speed"],
        "Speed limit",
    )
    plot_topology_strategy(
        axes[1, 0],
        original_nodes,
        original_links,
        scenarios["modified_degree"][0],
        scenarios["modified_degree"][1],
        COLORS["degree"],
        "Average degree",
    )
    plot_topology_strategy(
        axes[1, 1],
        original_nodes,
        original_links,
        scenarios["modified_density"][0],
        scenarios["modified_density"][1],
        COLORS["density"],
        "Density",
    )

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_PATH, dpi=300, bbox_inches="tight", transparent=True)
    fig.savefig(OUT_SVG_PATH, bbox_inches="tight", transparent=True)
    plt.close(fig)
    print(f"Saved to: {OUT_PATH}")
    print(f"Saved to: {OUT_SVG_PATH}")


if __name__ == "__main__":
    main()
