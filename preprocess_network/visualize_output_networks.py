import os

import matplotlib
matplotlib.use("Agg")
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection


def load_nodes(node_path):
    return pd.read_csv(node_path, header=None, names=["node_id", "x", "y"])


def load_edges(link_path):
    return pd.read_csv(
        link_path,
        header=None,
        names=[
            "source",
            "target",
            "weight",
            "capacity",
            "fft",
            "max_speed",
            "constant_1",
            "constant_2",
        ],
    )


def build_edge_segments(edges_df, nodes_df):
    nodes = nodes_df.set_index("node_id")[["x", "y"]]
    edges = edges_df.join(nodes, on="source").rename(columns={"x": "x1", "y": "y1"})
    edges = edges.join(nodes, on="target").rename(columns={"x": "x2", "y": "y2"})
    edges = edges.dropna(subset=["x1", "y1", "x2", "y2"])
    return list(zip(edges[["x1", "y1"]].to_numpy(), edges[["x2", "y2"]].to_numpy()))


def visualize_city(node_path, link_path, out_path):
    nodes_df = load_nodes(node_path)
    edges_df = load_edges(link_path)
    segments = build_edge_segments(edges_df, nodes_df)

    fig, ax = plt.subplots(figsize=(8, 8))
    if segments:
        edge_collection = LineCollection(segments, colors="black", linewidths=2.0)
        ax.add_collection(edge_collection)

    ax.scatter(nodes_df["x"], nodes_df["y"], s=3, c="red")
    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")
    fig.tight_layout(pad=0)
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def main():
    root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    nodes_dir = os.path.join(root_dir, "output nodes")
    links_dir = os.path.join(root_dir, "output links")
    out_dir = os.path.join(root_dir, "visualizations", "output_networks")
    os.makedirs(out_dir, exist_ok=True)

    for i in range(1, 141):
        node_path = os.path.join(nodes_dir, f"{i}-original_node.csv")
        link_path = os.path.join(links_dir, f"{i}-original_link.csv")
        if not os.path.exists(node_path) or not os.path.exists(link_path):
            print(f"Skip {i}: missing input file(s)")
            continue
        out_path = os.path.join(out_dir, f"{i}-network.png")
        visualize_city(node_path, link_path, out_path)
        print(f"Saved {out_path}")


if __name__ == "__main__":
    main()
