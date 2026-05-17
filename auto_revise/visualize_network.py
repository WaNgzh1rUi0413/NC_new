import os
from typing import Dict, Iterable, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection


MAX_EDGES_TO_PLOT = 20000
NODE_SIZE = 6
BASE_EDGE_ALPHA = 0.35
BASE_EDGE_WIDTH = 1.0
EDGE_ALPHA = 0.9
EDGE_WIDTH_MIN = 0.8
EDGE_WIDTH_RANGE = 4.0
EDGE_CMAP = "Reds"
NODE_COLOR = "#111111"


def _read_nodes(path: str) -> pd.DataFrame:
    nodes = pd.read_csv(path, header=None)
    nodes.columns = ["node_id", "x", "y"]
    return nodes


def _read_links(path: str) -> pd.DataFrame:
    links = pd.read_csv(path, header=None)
    links.columns = [
        "from",
        "to",
        "length",
        "capacity",
        "free_flow_time",
        "speed_limit",
        "attr6",
        "attr7",
    ]
    return links


def _read_flow(path: str) -> pd.DataFrame:
    flow = pd.read_csv(path, header=None, skiprows=2)
    flow.columns = [
        "from",
        "to",
        "length",
        "capacity",
        "free_flow_time",
        "speed_limit",
        "attr6",
        "attr7",
        "flow",
        "time",
        "speed",
    ]
    return flow


def _sample_links(links: pd.DataFrame, max_edges: int) -> pd.DataFrame:
    if len(links) <= max_edges:
        return links
    return links.sample(n=max_edges, random_state=42)


def _plot_network(
    ax,
    nodes: pd.DataFrame,
    links: pd.DataFrame,
    ratio_map: Dict[Tuple[int, int], float],
    title: str,
) -> Tuple[LineCollection, np.ndarray]:
    def lookup_ratio(u: int, v: int) -> float:
        if (u, v) in ratio_map:
            return ratio_map[(u, v)]
        if (v, u) in ratio_map:
            return ratio_map[(v, u)]
        # Handle possible 1-based vs 0-based mismatch
        if (u + 1, v + 1) in ratio_map:
            return ratio_map[(u + 1, v + 1)]
        if (u - 1, v - 1) in ratio_map:
            return ratio_map[(u - 1, v - 1)]
        return 0.0

    coord = nodes.set_index("node_id")[["x", "y"]]
    ax.scatter(nodes["x"], nodes["y"], s=NODE_SIZE, color=NODE_COLOR, alpha=0.85)

    links = _sample_links(links, MAX_EDGES_TO_PLOT)
    segments = []
    values = []
    for a, b in links[["from", "to"]].values:
        if a not in coord.index or b not in coord.index:
            continue
        x1, y1 = coord.loc[a]
        x2, y2 = coord.loc[b]
        segments.append([(x1, y1), (x2, y2)])
        values.append(float(lookup_ratio(int(a), int(b))))

    if segments:
        values_arr = np.array(values)

        # Base edges in light gray
        base_lc = LineCollection(
            segments,
            colors=["#b0b0b0"],
            linewidths=BASE_EDGE_WIDTH,
            alpha=BASE_EDGE_ALPHA,
        )
        ax.add_collection(base_lc)

        # Overlay edges with saturation color (clip to [0,1])
        sat_vals = np.clip(values_arr, 0.0, 1.0)
        mask = sat_vals > 0
        if mask.any():
            sat_segments = [seg for seg, keep in zip(segments, mask) if keep]
            sat_values = sat_vals[mask]
            widths = EDGE_WIDTH_MIN + EDGE_WIDTH_RANGE * sat_values
            colors = plt.get_cmap(EDGE_CMAP)(sat_values)
            lc = LineCollection(
                sat_segments,
                colors=colors,
                linewidths=widths,
                alpha=EDGE_ALPHA,
            )
            ax.add_collection(lc)
        else:
            lc = LineCollection([])
    else:
        values_arr = np.array([])
        lc = LineCollection([])

    ax.set_title(title, fontsize=24, fontweight="bold")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_aspect("equal", adjustable="box")
    return lc, values_arr


def visualize_before_after(
    original_node: str,
    original_link: str,
    flow_path: str,
    revised_node: str,
    revised_link: str,
    out_path: str,
    title_prefix: str,
) -> None:
    nodes_old = _read_nodes(original_node)
    links_old = _read_links(original_link)
    flow = _read_flow(flow_path)
    nodes_new = _read_nodes(revised_node)
    links_new = _read_links(revised_link)

    flow["ratio"] = flow["flow"] / flow["capacity"].replace(0, np.nan)
    flow["ratio"] = flow["ratio"].fillna(0.0)
    ratio_map = {}
    for a, b, r in flow[["from", "to", "ratio"]].values:
        ra = float(r)
        ratio_map[(int(a), int(b))] = ra
        ratio_map[(int(b), int(a))] = ra

    fig, axes = plt.subplots(1, 2, figsize=(24, 10))
    lc_before, vals_before = _plot_network(
        axes[0],
        nodes_old,
        links_old,
        ratio_map,
        f"{title_prefix} - before",
    )
    lc_after, vals_after = _plot_network(
        axes[1],
        nodes_new,
        links_new,
        ratio_map,
        f"{title_prefix} - after",
    )

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    fig.tight_layout()
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
