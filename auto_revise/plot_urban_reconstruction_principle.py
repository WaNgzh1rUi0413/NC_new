from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection


CITY_ID = 13
ROOT_DIR = Path(__file__).resolve().parents[1]
ORIGINAL_NODE = ROOT_DIR / "network" / f"{CITY_ID}-original_node.csv"
ORIGINAL_LINK = ROOT_DIR / "network" / f"{CITY_ID}-original_link.csv"
REVISE_DIR = ROOT_DIR / "auto_revise" / "output"
OUT_PATH = ROOT_DIR / "figures" / f"urban_reconstruction_principle_city{CITY_ID}.png"
OUT_SVG_PATH = ROOT_DIR / "figures" / f"urban_reconstruction_principle_city{CITY_ID}.svg"

COLORS = {
    "base_edge": "#000000",
    "base_node": "#4B5563",
    "capacity": "#3B6FB6",
    "speed": "#55A868",
    "degree": "#8E6BBE",
    "density": "#C44E52",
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


def style_axis(ax, nodes: pd.DataFrame, title: str, label: str) -> None:
    ax.set_aspect("equal", adjustable="box")
    ax.set_anchor("N")
    pad_x = (nodes["x"].max() - nodes["x"].min()) * 0.045
    pad_y = (nodes["y"].max() - nodes["y"].min()) * 0.045
    ax.set_xlim(nodes["x"].min() - pad_x, nodes["x"].max() + pad_x)
    ax.set_ylim(nodes["y"].min() - pad_y, nodes["y"].max() + pad_y)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_facecolor("white")
    ax.text(
        -0.015,
        1.035,
        label,
        transform=ax.transAxes,
        ha="left",
        va="bottom",
        fontsize=8.2,
        fontweight="bold",
        color=COLORS["text"],
    )
    ax.text(
        0.055,
        1.035,
        title,
        transform=ax.transAxes,
        ha="left",
        va="bottom",
        fontsize=8.2,
        color=COLORS["text"],
    )


def plot_attribute_strategy(
    ax,
    nodes: pd.DataFrame,
    original_links: pd.DataFrame,
    revised_links: pd.DataFrame,
    field: str,
    color: str,
    title: str,
    label: str,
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
    style_axis(ax, nodes, title, label)


def plot_topology_strategy(
    ax,
    original_nodes: pd.DataFrame,
    original_links: pd.DataFrame,
    revised_nodes: pd.DataFrame,
    revised_links: pd.DataFrame,
    color: str,
    title: str,
    label: str,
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
    style_axis(ax, revised_nodes, title, label)


def main() -> None:
    original_nodes_raw = read_nodes(ORIGINAL_NODE)
    x0 = original_nodes_raw["x"].min()
    y0 = original_nodes_raw["y"].min()
    original_nodes = normalize_nodes(original_nodes_raw, x0, y0)
    original_links = read_links(ORIGINAL_LINK)

    scenarios = {}
    for scenario in ["modified_capacity", "modified_speed_limit", "modified_degree", "modified_density"]:
        node_path = REVISE_DIR / scenario / f"{CITY_ID}-{scenario}_node.csv"
        link_path = REVISE_DIR / scenario / f"{CITY_ID}-{scenario}_link.csv"
        nodes = normalize_nodes(read_nodes(node_path), x0, y0)
        links = read_links(link_path)
        scenarios[scenario] = (nodes, links)

    fig, axes = plt.subplots(2, 2, figsize=(7.2, 6.1), constrained_layout=True)
    fig.set_constrained_layout_pads(w_pad=0.025, h_pad=0.025, wspace=0.035, hspace=0.045)
    fig.patch.set_facecolor("white")

    plot_attribute_strategy(
        axes[0, 0],
        original_nodes,
        original_links,
        scenarios["modified_capacity"][1],
        "capacity",
        COLORS["capacity"],
        "Capacity",
        "a",
    )
    plot_attribute_strategy(
        axes[0, 1],
        original_nodes,
        original_links,
        scenarios["modified_speed_limit"][1],
        "speed_limit",
        COLORS["speed"],
        "Speed limit",
        "b",
    )
    plot_topology_strategy(
        axes[1, 0],
        original_nodes,
        original_links,
        scenarios["modified_degree"][0],
        scenarios["modified_degree"][1],
        COLORS["degree"],
        "Degree",
        "c",
    )
    plot_topology_strategy(
        axes[1, 1],
        original_nodes,
        original_links,
        scenarios["modified_density"][0],
        scenarios["modified_density"][1],
        COLORS["density"],
        "Density",
        "d",
    )

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_PATH, dpi=300, bbox_inches="tight", facecolor="white")
    fig.savefig(OUT_SVG_PATH, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved to: {OUT_PATH}")
    print(f"Saved to: {OUT_SVG_PATH}")


if __name__ == "__main__":
    main()
