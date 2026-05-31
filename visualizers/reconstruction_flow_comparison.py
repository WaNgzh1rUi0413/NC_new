from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, Normalize


plt.rcParams["font.family"] = "Arial"
plt.rcParams["font.sans-serif"] = ["Arial"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["mathtext.fontset"] = "custom"
plt.rcParams["mathtext.rm"] = "Arial"
plt.rcParams["mathtext.it"] = "Arial:italic"
plt.rcParams["mathtext.bf"] = "Arial:bold"

PROJECT_ROOT = Path(__file__).resolve().parents[1]
NETWORK_DIR = PROJECT_ROOT / "network"
REVISED_DIR = PROJECT_ROOT / "auto_revise" / "output"
FLOW_DIR = PROJECT_ROOT / "flow"
OUTPUT_DIR = PROJECT_ROOT / "figures" / "reconstruction_comparison"
OFFSET_GROUP = "offset_05_00pct"

OD_LEVELS = [1, 5, 10]
SCENARIOS = [
    ("original", "Original"),
    ("modified_capacity", "Road capacity"),
    ("modified_speed_limit", "Speed limit"),
    ("modified_degree", "Average degree"),
    ("modified_density", "Density"),
]
METRIC = "vc_ratio"
MAX_SEGMENTS = 8000
FONT_SCALE = 1.2

FLOW_CMAP = LinearSegmentedColormap.from_list(
    "soft_congestion",
    ["#FFF7BC", "#FEC44F", "#FB6A4A", "#C51B7D", "#542788"],
)


def fs(size: float) -> float:
    return size * FONT_SCALE


def node_path(city_id: int, scenario: str) -> Path:
    if scenario == "original":
        return NETWORK_DIR / f"{city_id}-original_node.csv"
    return REVISED_DIR / OFFSET_GROUP / scenario / f"{city_id}-{scenario}_node.csv"


def flow_path(city_id: int, scenario: str, od: int) -> Path:
    if scenario == "original":
        return FLOW_DIR / f"flow{od}" / f"{city_id}-original_flow.csv"
    return FLOW_DIR / OFFSET_GROUP / f"flow{od}_{scenario}" / f"{city_id}-{scenario}_flow.csv"


def read_nodes(path: Path) -> pd.DataFrame:
    nodes = pd.read_csv(path, header=None, names=["node_id", "x", "y"])
    nodes["node_id"] = nodes["node_id"].astype(int)
    return nodes


def read_flow(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, skiprows=2, header=None)
    if df.shape[1] < 9:
        raise ValueError(f"Unexpected flow file format: {path}")

    flow = pd.DataFrame(
        {
            "src": pd.to_numeric(df.iloc[:, 0], errors="coerce").astype("Int64") - 1,
            "dst": pd.to_numeric(df.iloc[:, 1], errors="coerce").astype("Int64") - 1,
            "capacity": pd.to_numeric(df.iloc[:, 3], errors="coerce"),
            "flow": pd.to_numeric(df.iloc[:, -3], errors="coerce"),
        }
    )
    flow = flow.dropna(subset=["src", "dst", "capacity", "flow"]).copy()
    flow["src"] = flow["src"].astype(int)
    flow["dst"] = flow["dst"].astype(int)
    flow["vc_ratio"] = flow["flow"] / flow["capacity"].replace(0, np.nan)
    return flow.dropna(subset=["vc_ratio"]).copy()


def make_segments(
    nodes: pd.DataFrame,
    flow: pd.DataFrame,
) -> tuple[list[list[tuple[float, float]]], np.ndarray]:
    coord = nodes.set_index("node_id")[["x", "y"]].to_dict("index")
    segments = []
    values = []
    for row in flow.itertuples(index=False):
        src = int(row.src)
        dst = int(row.dst)
        if src not in coord or dst not in coord:
            continue
        segments.append([(coord[src]["x"], coord[src]["y"]), (coord[dst]["x"], coord[dst]["y"])])
        values.append(float(getattr(row, METRIC)))

    if len(segments) > MAX_SEGMENTS:
        values_arr = np.asarray(values)
        keep = np.argsort(values_arr)[-MAX_SEGMENTS:]
        segments = [segments[i] for i in keep]
        values = values_arr[keep].tolist()
    return segments, np.asarray(values, dtype=float)


def add_panel(
    ax,
    nodes: pd.DataFrame,
    flow: pd.DataFrame,
    norm: Normalize,
) -> LineCollection | None:
    segments, values = make_segments(nodes, flow)
    if not segments:
        ax.text(0.5, 0.5, "No segments", transform=ax.transAxes, ha="center", va="center")
        ax.axis("off")
        return None

    widths = 0.16 + 2.6 * np.sqrt(np.clip(values / max(float(norm.vmax), 1e-9), 0, 1))
    collection = LineCollection(
        segments,
        array=values,
        cmap=FLOW_CMAP,
        norm=norm,
        linewidths=widths,
        alpha=0.9,
    )
    ax.add_collection(collection)
    ax.autoscale()
    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")
    return collection


def validate_city(city_id: int) -> None:
    required = []
    for od in OD_LEVELS:
        for scenario, _ in SCENARIOS:
            required.extend([node_path(city_id, scenario), flow_path(city_id, scenario, od)])
    missing = sorted({path for path in required if not path.exists()})
    if missing:
        raise FileNotFoundError("Missing required files:\n" + "\n".join(str(path) for path in missing))


def main() -> None:
    global OFFSET_GROUP
    parser = argparse.ArgumentParser(
        description="Plot 3x5 original and reconstructed traffic-assignment V/C ratio panels."
    )
    parser.add_argument("--city-id", type=int, default=1, help="City number, default: 1")
    parser.add_argument("--offset-group", default=OFFSET_GROUP, help="Offset experiment group")
    args = parser.parse_args()
    OFFSET_GROUP = args.offset_group

    city_id = args.city_id
    validate_city(city_id)

    panel_data = {}
    all_values = []
    for od in OD_LEVELS:
        for scenario, _ in SCENARIOS:
            nodes = read_nodes(node_path(city_id, scenario))
            flow = read_flow(flow_path(city_id, scenario, od))
            panel_data[(od, scenario)] = (nodes, flow)
            all_values.extend(flow[METRIC].replace([np.inf, -np.inf], np.nan).dropna().tolist())

    vmax = max(float(np.nanpercentile(all_values, 98)), 1e-9)
    norm = Normalize(vmin=0, vmax=vmax)
    fig, axes = plt.subplots(
        len(OD_LEVELS),
        len(SCENARIOS),
        figsize=(3.0 * len(SCENARIOS), 2.0 * len(OD_LEVELS)),
        dpi=180,
    )
    last_collection = None
    for row_idx, od in enumerate(OD_LEVELS):
        for col_idx, (scenario, label) in enumerate(SCENARIOS):
            ax = axes[row_idx, col_idx]
            nodes, flow = panel_data[(od, scenario)]
            last_collection = add_panel(ax, nodes, flow, norm) or last_collection
            mean_vc = float(flow[METRIC].mean())
            original_mean_vc = float(panel_data[(od, "original")][1][METRIC].mean())
            if scenario == "original":
                annotation = f"Mean V/C: {mean_vc:.2f}"
            else:
                relative_change = (mean_vc / original_mean_vc - 1.0) * 100.0
                annotation = f"Mean V/C: {mean_vc:.2f}\nChange: {relative_change:+.1f}%"
            ax.text(
                0.02,
                0.02,
                annotation,
                transform=ax.transAxes,
                ha="left",
                va="bottom",
                fontsize=fs(7.5),
                color="#000000",
                bbox={"facecolor": "#FFFFFF", "edgecolor": "none", "alpha": 0.76, "pad": 1.6},
            )
            if row_idx == 0:
                ax.set_title(label, fontsize=fs(12), weight="bold", pad=5)
            if col_idx == 0:
                ax.text(
                    -0.06,
                    0.5,
                    f"{od}OD",
                    transform=ax.transAxes,
                    ha="right",
                    va="center",
                    fontsize=fs(11),
                    weight="bold",
                )

    if last_collection is not None:
        cax = fig.add_axes([0.935, 0.18, 0.012, 0.64])
        cbar = fig.colorbar(
            last_collection,
            cax=cax,
        )
        cbar.set_label("V/C ratio", fontsize=fs(10))
        cbar.ax.tick_params(labelsize=fs(8))

    fig.subplots_adjust(left=0.06, right=0.89, bottom=0.025, top=0.95, wspace=0.015, hspace=-0.42)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_png = OUTPUT_DIR / OFFSET_GROUP / f"reconstruction_flow_comparison_city{city_id}.png"
    output_svg = OUTPUT_DIR / OFFSET_GROUP / f"reconstruction_flow_comparison_city{city_id}.svg"
    fig.savefig(output_png, bbox_inches="tight", transparent=True)
    fig.savefig(output_svg, bbox_inches="tight", transparent=True)
    plt.close(fig)
    print(f"Saved: {output_png}")
    print(f"Saved: {output_svg}")


if __name__ == "__main__":
    main()
