"""Georeferenced Kunming emission overlays; see README.md for cache sources."""
import argparse
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
import numpy as np
import pandas as pd
from PIL import Image, ImageEnhance
from pyproj import Transformer
from scipy.spatial import cKDTree

import kunming as k


ROOT = k.HERE.parents[1]
CACHE = ROOT / "cache"
OUT = k.OUTPUT_DIR
FULL = (266600, 2769500, 271400, 2773700)
BINS = np.array([100, 500, 1500, 3000])
COLORS = ["#a5cbd0", "#79c3b7", "#ffda76", "#ff9b44", "#f45c38"]
WIDTHS = np.array([.45, .85, 1.55, 2.35, 3.25])
LABELS = ["<100", "100–<500", "500–<1,500", "1,500–<3,000", "≥3,000"]
DEFAULT_MAP_ANNOTATIONS = "both"


def annotation_option():
    parser = argparse.ArgumentParser(description="Choose which versions of the two Kunming maps to export.")
    parser.add_argument("--map-annotations", choices=("off", "on", "both"), default=DEFAULT_MAP_ANNOTATIONS,
                        help="off: clean; on: annotated; both: export separate SVGs (default)")
    return parser.parse_args().map_annotations


def registered_links():
    nodes = k.read_nodes(k.NODE_FILE_PATH)
    local = np.asarray(list(nodes.values()))
    ref = pd.read_csv(ROOT / "network/17-original_node.csv", header=None).iloc[:, 1:].to_numpy()
    # Translation-only fit: vote on 10 m bins, refine with close reference intersections.
    differences = (ref[:, None, :] - local).reshape(-1, 2)
    shifts, counts = np.unique(np.rint(differences / 10), axis=0, return_counts=True)
    shift = 10 * shifts[np.argmax(counts)]
    tree = cKDTree(local)
    dist, match = tree.query(ref - shift)
    shift = np.median((ref - local[match])[dist < 10], axis=0)
    dist = tree.query(ref - shift)[0]
    if np.median(dist) > 2 or np.mean(dist < 25) < .85:
        raise ValueError("Insufficient location agreement: refusing to overlay emissions.")
    g = k.remove_outliers(k.create_network(nodes, k.read_links(k.LINK_FILE_PATH)), nodes)
    edges = sorted(g.edges(data="emission"), key=lambda e: e[2])
    seg = np.array([[nodes[u], nodes[v]] for u, v, _ in edges]) + shift
    print(f"Translation E/N {shift}; median reference residual {np.median(dist):.2f} m; "
          f"{sum(dist < 25)}/{len(ref)} reference nodes within 25 m.")
    return seg, np.array([e[2] for e in edges])


def osm_streets():
    data = json.loads((CACHE / "3d6ffe21e867e9eb539fdc5cf4b6751bf2b20b14.json").read_bytes())
    nodes = {v["id"]: (v["lon"], v["lat"]) for v in data["elements"] if v["type"] == "node"}
    proj = Transformer.from_crs(4326, 32648, always_xy=True)
    streets = []
    for way in data["elements"]:
        tag = way.get("tags", {}).get("highway")
        if way["type"] == "way" and tag:
            coords = np.array([nodes[i] for i in way["nodes"]])
            streets.append((tag, np.column_stack(proj.transform(*coords.T))))
    return streets


def annotate(fig, ax, photo):
    west, south, east, north = FULL
    if photo:
        # Preserve the locator from the original annotated satellite map.
        ax.add_patch(Rectangle((268650,2770850),1300,1100,fill=False,ec="white",lw=1.2,ls="--",zorder=11))
    x, y = west+.045*(east-west), south+.045*(north-south)
    ink = "white" if photo else "#384752"
    ax.plot([x,x+500],[y,y],color=ink,lw=2.2,zorder=12)
    ax.annotate("500 m",(x+250,y),xytext=(0,4),textcoords="offset points",
                color=ink,ha="center",weight="bold",fontsize=8,zorder=12)
    ax.text(.965,.965,"N ↑",transform=ax.transAxes,ha="right",va="top",color=ink,fontsize=10,
            weight="bold",zorder=12,bbox=dict(facecolor="#152630" if photo else "white",
                                               alpha=.65,edgecolor="none",pad=3))
    title = "Emissions on satellite imagery" if photo else "Emissions on the street network"
    fig.text(.04,.945,"Kunming  /  "+title,fontsize=17,weight="bold",color="#243b40")
    fig.text(.04,.103,"Modelled link emissions (kg)",fontsize=9,weight="bold")
    samples = [Line2D([],[],color=c,lw=w) for c,w in zip(COLORS,WIDTHS)]
    fig.legend(samples,LABELS,loc="lower left",bbox_to_anchor=(.03,.048),ncol=5,
               frameon=False,fontsize=8,handlelength=2,columnspacing=2.6)
    credit = "Imagery: Esri World Imagery, Vantor" if photo else "Street geometry: © OpenStreetMap contributors (ODbL)"
    fig.text(.04,.026,credit+"   |   Emissions: Kunming model, city 17",fontsize=7,color="#535d61")


def plot(stem, seg, kg, streets, mode, photo=None):
    west, south, east, north = FULL
    fig = plt.figure(figsize=(8, 7.7), facecolor="#ffffff")
    ax = fig.add_axes([.04, .14, .92, .77], aspect="equal", facecolor="#eeeeE7")
    ax.set(xlim=(west, east), ylim=(south, north), xticks=[], yticks=[])
    for spine in ax.spines.values():
        spine.set_visible(False)
    if photo:
        with Image.open(CACHE / photo) as im:
            assert im.width/im.height == (east-west)/(north-south)
            im = ImageEnhance.Color(im.convert("RGB")).enhance(.74)
            ax.imshow(im, extent=(west, east, south, north), origin="upper", interpolation="nearest")
        ax.add_patch(Rectangle((west,south), east-west,north-south, color="#152630", alpha=.16, lw=0))
    else:
        for major in (False, True):
            lines = [s for tag, s in streets if (tag in ("primary","secondary","trunk")) == major]
            ax.add_collection(LineCollection(lines, colors="#cecbbf", linewidths=3.9 if major else 1.8))
            ax.add_collection(LineCollection(lines, colors="#fffef9", linewidths=2.8 if major else 1.0))
    bins = np.digitize(kg, BINS)
    for i, (color, width) in enumerate(zip(COLORS, WIDTHS)):
        paths = seg[bins == i]
        if not len(paths):
            continue
        if i >= 2:
            ax.add_collection(LineCollection(paths, colors="#392d27" if photo else "#ffffff",
                              linewidths=width+.65, alpha=.74, capstyle="round", zorder=3+i))
        ax.add_collection(LineCollection(paths, colors=color, linewidths=width,
                          capstyle="round", alpha=.79 if i < 2 else .98, zorder=3+i+.1))
    OUT.mkdir(parents=True, exist_ok=True)
    if mode in ("off", "both"):
        ax.apply_aspect()
        bounds = ax.get_window_extent().transformed(fig.dpi_scale_trans.inverted())
        fig.savefig(OUT / f"{stem}.svg", bbox_inches=bounds, pad_inches=0, dpi=220)
    if mode in ("on", "both"):
        annotate(fig, ax, photo)
        fig.savefig(OUT / f"{stem}_annotated.svg", dpi=220)
    plt.close(fig)


def main(mode=DEFAULT_MAP_ANNOTATIONS):
    seg, kg = registered_links()
    streets = osm_streets()
    plot("01_satellite_overview", seg, kg, streets, mode, photo="kunming_world_imagery_32648.jpg")
    plot("street_map版本", seg, kg, streets, mode)


if __name__ == "__main__":
    main(annotation_option())
