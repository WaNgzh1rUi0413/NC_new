from __future__ import annotations

import argparse
import os
import re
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
OUTPUT_GROUP = "neighbor_seed_summary"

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
AUTO_ROTATE_TO_HORIZONTAL = True

FLOW_CMAP = LinearSegmentedColormap.from_list(
    "soft_congestion",
    ["#FFF7BC", "#FEC44F", "#FB6A4A", "#C51B7D", "#542788"],
)


def fs(size: float) -> float:
    return size * FONT_SCALE


def discover_experiment_groups(flow_root: Path) -> list[str]:
    groups = [
        path.name
        for path in sorted(flow_root.glob("neighbor_seed_*"))
        if path.is_dir() and re.match(r"^neighbor_seed_\d+$", path.name)
    ]
    if not groups:
        raise FileNotFoundError(f"No neighbor_seed_* directories found in: {flow_root}")
    return groups


def parse_experiment_groups(value: str | None) -> list[str]:
    if not value:
        value = os.getenv("RECONSTRUCTION_EXPERIMENT_GROUPS", "").strip()
    if not value:
        value = os.getenv("RECONSTRUCTION_EXPERIMENT_GROUP", "").strip()
    if not value:
        return discover_experiment_groups(FLOW_DIR)
    groups = [item.strip() for item in value.split(",") if item.strip()]
    return groups or discover_experiment_groups(FLOW_DIR)


def experiment_label(groups: list[str]) -> str:
    return groups[0] if len(groups) == 1 else "neighbor_seed_summary"


def revised_root(display_group: str | None) -> Path:
    if display_group:
        return REVISED_DIR / display_group
    return REVISED_DIR


def node_path(city_id: int, scenario: str, display_group: str | None = None) -> Path:
    if scenario == "original":
        return NETWORK_DIR / f"{city_id}-original_node.csv"
    return revised_root(display_group) / scenario / f"{city_id}-{scenario}_node.csv"


def flow_path(city_id: int, scenario: str, od: int, experiment_group: str | None = None) -> Path:
    if scenario == "original":
        return FLOW_DIR / f"flow{od}" / f"{city_id}-original_flow.csv"
    if experiment_group:
        return FLOW_DIR / experiment_group / f"flow{od}_{scenario}" / f"{city_id}-{scenario}_flow.csv"
    return FLOW_DIR / f"flow{od}_{scenario}" / f"{city_id}-{scenario}_flow.csv"


def read_nodes(path: Path) -> pd.DataFrame:
    nodes = pd.read_csv(path, header=None, names=["node_id", "x", "y"])
    nodes["node_id"] = nodes["node_id"].astype(int)
    return nodes


def read_flow(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, header=None)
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


def read_mean_flow(city_id: int, scenario: str, od: int, experiment_groups: list[str]) -> pd.DataFrame:
    if scenario == "original":
        return read_flow(flow_path(city_id, scenario, od))

    frames = []
    missing = []
    for group in experiment_groups:
        path = flow_path(city_id, scenario, od, group)
        if path.exists():
            frames.append(read_flow(path))
        else:
            missing.append(path)
    if not frames:
        raise FileNotFoundError("Missing all grouped flow files:\n" + "\n".join(str(path) for path in missing))

    combined = pd.concat(frames, ignore_index=True)
    return (
        combined.groupby(["src", "dst"], as_index=False)
        .agg(capacity=("capacity", "mean"), flow=("flow", "mean"), vc_ratio=("vc_ratio", "mean"))
    )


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
    return pca_rotation - bottom_edge_angle(coarse_nodes)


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
        lower_points.append((x[mask][local_idx], y[mask][local_idx]))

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


def validate_city(city_id: int, experiment_groups: list[str], display_group: str | None) -> None:
    required = []
    for od in OD_LEVELS:
        for scenario, _ in SCENARIOS:
            required.append(node_path(city_id, scenario, display_group))
            if scenario == "original":
                required.append(flow_path(city_id, scenario, od))
            else:
                required.extend(flow_path(city_id, scenario, od, group) for group in experiment_groups)
    missing = sorted({path for path in required if not path.exists()})
    if missing:
        raise FileNotFoundError("Missing required files:\n" + "\n".join(str(path) for path in missing))


def main() -> None:
    global OUTPUT_GROUP
    parser = argparse.ArgumentParser(
        description="Plot 3x5 original and reconstructed traffic-assignment V/C ratio panels."
    )
    parser.add_argument("--city-id", type=int, default=1, help="City number, default: 1")
    parser.add_argument(
        "--output-group",
        default=None,
        help="Output subdirectory label. Defaults to neighbor_seed_summary for multiple groups.",
    )
    parser.add_argument(
        "--experiment-groups",
        default=None,
        help="Comma-separated neighbor_seed groups. Defaults to all neighbor_seed_* groups.",
    )
    parser.add_argument(
        "--display-group",
        default=None,
        help="Network geometry group for modified scenarios. Defaults to the first experiment group.",
    )
    args = parser.parse_args()

    city_id = args.city_id
    experiment_groups = parse_experiment_groups(args.experiment_groups)
    display_group = args.display_group or experiment_groups[0]
    OUTPUT_GROUP = args.output_group or experiment_label(experiment_groups)
    validate_city(city_id, experiment_groups, display_group)
    rotation_angle = rotation_angle_to_horizontal(read_nodes(node_path(city_id, "original", display_group)))

    panel_data = {}
    all_values = []
    for od in OD_LEVELS:
        for scenario, _ in SCENARIOS:
            nodes = rotate_nodes(read_nodes(node_path(city_id, scenario, display_group)), rotation_angle)
            flow = read_mean_flow(city_id, scenario, od, experiment_groups)
            node_ids = set(nodes["node_id"].astype(int))
            flow = flow[flow["src"].isin(node_ids) & flow["dst"].isin(node_ids)].copy()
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
                annotation = f"Mean V/C: {mean_vc:.2f} | Change: {relative_change:+.1f}%"
            ax.text(
                0.5,
                -0.055,
                annotation,
                transform=ax.transAxes,
                ha="center",
                va="top",
                fontsize=fs(7.5),
                color="#000000",
                clip_on=False,
                bbox={"facecolor": "none", "edgecolor": "none", "alpha": 0.0, "pad": 0.0},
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

    fig.subplots_adjust(left=0.06, right=0.89, bottom=0.070, top=0.95, wspace=0.040, hspace=0.260)
    output_png = OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_flow_comparison_city{city_id}.png"
    output_svg = OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_flow_comparison_city{city_id}.svg"
    output_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_png, bbox_inches="tight", transparent=True)
    fig.savefig(output_svg, bbox_inches="tight", transparent=True)
    plt.close(fig)
    print(f"Saved: {output_png}")
    print(f"Saved: {output_svg}")

    # --- additional 1xN figure: 10OD only ---
    od_only = 10
    fig2, axes2 = plt.subplots(1, len(SCENARIOS), figsize=(3.0 * len(SCENARIOS), 2.4), dpi=180)
    last_collection2 = None
    for col_idx, (scenario, label) in enumerate(SCENARIOS):
        ax = axes2[col_idx]
        nodes, flow = panel_data[(od_only, scenario)]
        last_collection2 = add_panel(ax, nodes, flow, norm) or last_collection2
        mean_vc = float(flow[METRIC].mean())
        original_mean_vc = float(panel_data[(od_only, "original")][1][METRIC].mean())
        if scenario == "original":
            annotation = f"Mean V/C: {mean_vc:.2f}"
        else:
            relative_change = (mean_vc / original_mean_vc - 1.0) * 100.0
            annotation = f"Mean V/C: {mean_vc:.2f} | Change: {relative_change:+.1f}%"
        ax.text(
            0.5, -0.055, annotation, transform=ax.transAxes,
            ha="center", va="top", fontsize=fs(7.5), color="#000000", clip_on=False,
            bbox={"facecolor": "none", "edgecolor": "none", "alpha": 0.0, "pad": 0.0},
        )
        ax.set_title(label, fontsize=fs(12), weight="bold", pad=5)
        if col_idx == 0:
            ax.text(
                -0.06, 0.5, f"{od_only}OD", transform=ax.transAxes,
                ha="right", va="center", fontsize=fs(11), weight="bold",
            )

    if last_collection2 is not None:
        cax2 = fig2.add_axes([0.935, 0.18, 0.012, 0.64])
        cbar2 = fig2.colorbar(last_collection2, cax=cax2)
        cbar2.set_label("V/C ratio", fontsize=fs(10))
        cbar2.ax.tick_params(labelsize=fs(8))

    fig2.subplots_adjust(left=0.06, right=0.89, bottom=0.10, top=0.90, wspace=0.040)
    output_png_10 = OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_flow_comparison_city{city_id}_10OD.png"
    output_svg_10 = OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_flow_comparison_city{city_id}_10OD.svg"
    fig2.savefig(output_png_10, bbox_inches="tight", transparent=True)
    fig2.savefig(output_svg_10, bbox_inches="tight", transparent=True)
    plt.close(fig2)
    print(f"Saved: {output_png_10}")
    print(f"Saved: {output_svg_10}")


if __name__ == "__main__":
    main()
