"""Two-dimensional selected views for the Kunming Figure 1 inset."""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap
import numpy as np
from scipy.ndimage import gaussian_filter

import kunming as source


OUT = source.OUTPUT_DIR
GREEN = LinearSegmentedColormap.from_list("olive", ["#b9c4aa", "#748963", "#465e48"])
STYLES = ("01_olive_gold_ribbons", "03_gold_link_map", "04_hotspot_contours")


def roads(ax, seg, color, width, opacity=1, caps="round"):
    ax.add_collection(LineCollection(seg, colors=color, linewidths=width, alpha=opacity,
                                     capstyle=caps, joinstyle="round"))


def draw(ax, style, seg, kg, box):
    lo, hi = box
    mid = seg.mean(axis=1)
    # The supplement calibrates the absolute scale at P99.5 of positive links.
    scale = np.clip(kg / np.quantile(kg[kg > 0], .995), 0, 1)
    if style == "01_olive_gold_ribbons":
        roads(ax, seg, GREEN(scale ** .55), .65 + 1.25 * scale ** .6)
        cut = np.quantile(kg[kg > 0], .75)
        hot = kg >= cut
        t = scale[hot] ** .65
        roads(ax, seg[hot], source.WARM_GOLD(.28 + .62 * t), 2.1 + 6 * t, .52, "butt")
    elif style == "03_gold_link_map":
        t = scale ** .56
        roads(ax, seg, source.WARM_GOLD(.11 + .83 * t), .42 + 3.5 * t)
    elif style == "04_hotspot_contours":
        roads(ax, seg, "#bcc3b4", .58)
        bins = [np.arange(a, b + 85, 85) for a, b in zip(lo, hi)]
        h, x, y = np.histogram2d(*mid.T, bins=bins, weights=kg)
        field = gaussian_filter(h.T, 1.2, mode="constant")
        x, y = (x[:-1]+x[1:])/2, (y[:-1]+y[1:])/2
        levels = np.array([.12, .25, .4, .6, .8, 1.01]) * field.max()
        colors = ["#f8e9c6", "#f1d295", "#e8b269", "#ce844b", "#a25934"]
        ax.contourf(x, y, field, levels=levels, colors=colors, alpha=.77)
        ax.contour(x, y, field, levels=levels[:-1], colors="#9f7449", linewidths=.42, alpha=.8)
    else:
        raise ValueError(f"Unknown style: {style}")
    ax.set(xlim=(lo[0], hi[0]), ylim=(lo[1], hi[1]), aspect="equal")
    ax.axis("off")


def main():
    nodes = source.read_nodes(source.NODE_FILE_PATH)
    graph = source.remove_outliers(source.create_network(nodes, source.read_links(source.LINK_FILE_PATH)), nodes)
    edges = sorted(graph.edges(data="emission"), key=lambda e: e[2])
    seg = np.array([[nodes[u], nodes[v]] for u, v, _ in edges])
    kg = np.array([v for _, _, v in edges])
    if not (np.isfinite(kg).all() and kg.min() >= 0 and kg.max() > 0):
        raise ValueError("Expected finite nonnegative link emissions.")
    lo, hi = seg.min(axis=(0, 1)), seg.max(axis=(0, 1))
    pad = .04 * (hi-lo)
    box = lo-pad, hi+pad
    OUT.mkdir(parents=True, exist_ok=True)
    for stem in STYLES:
        fig = plt.figure(figsize=(4.5, 4.5*(box[1]-box[0])[1]/(box[1]-box[0])[0]))
        plot = fig.add_axes([0, 0, 1, 1])
        draw(plot, stem, seg, kg, box)
        fig.savefig(OUT / (stem + ".svg"), transparent=True)
        plt.close(fig)


if __name__ == "__main__":
    main()
