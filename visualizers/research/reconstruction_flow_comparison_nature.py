# venv\Scripts\python.exe visualizers\reconstruction_flow_comparison.py --revision-label revise_10pct --shared-edges-only
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, Normalize

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from reconstruction_city_selection import choose_cities_by_continent_top_effects, choose_city_from_top_effects


plt.rcParams["font.family"] = "Arial"
plt.rcParams["font.sans-serif"] = ["Arial"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["mathtext.fontset"] = "custom"
plt.rcParams["mathtext.rm"] = "Arial"
plt.rcParams["mathtext.it"] = "Arial:italic"
plt.rcParams["mathtext.bf"] = "Arial:bold"
plt.rcParams["svg.fonttype"] = "none"
plt.rcParams["pdf.fonttype"] = 42

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = Path(__file__).resolve()
CITY_META_PATH = next((PROJECT_ROOT / "data").glob("*0307.xlsx"))
NETWORK_DIR = PROJECT_ROOT / "network"
REVISED_DIR = PROJECT_ROOT / "auto_revise" / "output"
FLOW_DIR = PROJECT_ROOT / "flow"
ORIGINAL_FLOW_DIR = PROJECT_ROOT / "flow" / "original"
EMISSION_OUTPUT_DIR = PROJECT_ROOT / "carbon_emission_cal" / "output"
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
    ["#FAF9F6", "#F2E4E0", "#E9C6BE", "#D99487", "#B76760"],
)

CHANGE_CMAP = LinearSegmentedColormap.from_list(
    "soft_change",
    ["#5F83A3", "#A8C2D3", "#F7F6F2", "#E7AEA4", "#C96F67"],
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


def ratio_to_revision_label(value: str | None) -> str | None:
    if not value:
        return None
    text = value.strip()
    if not text:
        return None
    if text.startswith("revise_"):
        return text
    try:
        ratio = float(text)
    except ValueError:
        return text
    if ratio <= 1:
        ratio *= 100.0
    ratio_text = f"{ratio:g}".replace(".", "_")
    return f"revise_{ratio_text}pct"


def default_revision_label() -> str | None:
    return (
        ratio_to_revision_label(os.getenv("RECONSTRUCTION_REVISION_LABEL"))
        or ratio_to_revision_label(os.getenv("RECONSTRUCTION_RATIO"))
        or "revise_10pct"
    )


def revised_root(display_group: str | None) -> Path:
    if display_group:
        return REVISED_DIR / display_group
    return REVISED_DIR


def node_path(city_id: int, scenario: str, display_group: str | None = None) -> Path:
    if scenario == "original":
        return NETWORK_DIR / f"{city_id}-original_node.csv"
    return revised_root(display_group) / scenario / f"{city_id}-{scenario}_node.csv"


def link_path(city_id: int, scenario: str, display_group: str | None = None) -> Path:
    if scenario == "original":
        return NETWORK_DIR / f"{city_id}-original_link.csv"
    return revised_root(display_group) / scenario / f"{city_id}-{scenario}_link.csv"


def read_edge_set(path: Path) -> set[tuple[int, int]]:
    df = pd.read_csv(path, header=None)
    out = set()
    for u, v in df.iloc[:, [0, 1]].itertuples(index=False):
        ui, vi = int(u), int(v)
        out.add((min(ui, vi), max(ui, vi)))
    return out


def flow_path(city_id: int, scenario: str, od: int, experiment_group: str | None = None) -> Path:
    if scenario == "original":
        return ORIGINAL_FLOW_DIR / f"flow{od}" / f"{city_id}-original_flow.csv"
    if experiment_group:
        return FLOW_DIR / experiment_group / f"flow{od}_{scenario}" / f"{city_id}-{scenario}_flow.csv"
    return FLOW_DIR / f"flow{od}_{scenario}" / f"{city_id}-{scenario}_flow.csv"


def read_nodes(path: Path) -> pd.DataFrame:
    nodes = pd.read_csv(path, header=None, names=["node_id", "x", "y"])
    nodes["node_id"] = nodes["node_id"].astype(int)
    return nodes


def first_flow_table_row(path: Path) -> int:
    with path.open("r", encoding="utf-8-sig", errors="replace") as handle:
        for idx, line in enumerate(handle):
            parts = [part.strip() for part in line.strip().split(",")]
            if len(parts) < 9:
                continue
            first = parts[0].lower()
            if first in {"oid", "from", "tail"}:
                return idx
            try:
                float(parts[0])
                return idx
            except ValueError:
                continue
    return 0


def read_flow(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, header=None, skiprows=first_flow_table_row(path))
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
                for group in experiment_groups:
                    path = flow_path(city_id, scenario, od, group)
                    required.append(path)
    missing = sorted({path for path in required if not path.exists()})
    if missing:
        raise FileNotFoundError("Missing required files:\n" + "\n".join(str(path) for path in missing))


def rerun_for_selected_cities(args: argparse.Namespace, revision_label: str | None, city_ids: list[int]) -> None:
    base_cmd = [sys.executable, str(SCRIPT_PATH)]
    if revision_label:
        base_cmd += ["--revision-label", revision_label]
    if args.output_group:
        base_cmd += ["--output-group", args.output_group]
    if args.experiment_groups:
        base_cmd += ["--experiment-groups", args.experiment_groups]
    if args.display_group:
        base_cmd += ["--display-group", args.display_group]
    if args.run_dir is not None:
        base_cmd += ["--run-dir", str(args.run_dir)]
    if args.revised_dir is not None:
        base_cmd += ["--revised-dir", str(args.revised_dir)]
    if args.flow_dir is not None:
        base_cmd += ["--flow-dir", str(args.flow_dir)]
    if args.emission_output_dir is not None:
        base_cmd += ["--emission-output-dir", str(args.emission_output_dir)]
    if args.output_dir is not None:
        base_cmd += ["--output-dir", str(args.output_dir)]
    if args.shared_edges_only:
        base_cmd += ["--shared-edges-only"]

    for city_id in city_ids:
        subprocess.run(base_cmd + ["--city-id", str(city_id)], check=True)


def main() -> None:
    global OUTPUT_GROUP, REVISED_DIR, FLOW_DIR, EMISSION_OUTPUT_DIR, OUTPUT_DIR
    parser = argparse.ArgumentParser(
        description="Plot 3x5 original and reconstructed traffic-assignment V/C ratio panels."
    )
    parser.add_argument(
        "--city-id",
        type=int,
        default=None,
        help="City number. If omitted, choose one top-effect city per continent.",
    )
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
    parser.add_argument("--run-dir", type=Path, default=None, help="Legacy run directory, e.g. runs/revision_20pct.")
    parser.add_argument(
        "--revision-label",
        default=None,
        help="Ratio label, e.g. revise_20pct. Defaults to RECONSTRUCTION_REVISION_LABEL or RECONSTRUCTION_RATIO.",
    )
    parser.add_argument("--revised-dir", type=Path, default=None, help="Directory containing generated revised networks.")
    parser.add_argument("--flow-dir", type=Path, default=None, help="Directory containing flow outputs.")
    parser.add_argument("--emission-output-dir", type=Path, default=None, help="Directory containing carbon analysis outputs.")
    parser.add_argument("--output-dir", type=Path, default=None, help="Figure output root.")
    parser.add_argument(
        "--shared-edges-only",
        action="store_true",
        help="For diff maps, exclude newly added edges and compare only roads present in the original network.",
    )
    args = parser.parse_args()

    revision_label = args.revision_label or default_revision_label()
    if revision_label:
        REVISED_DIR = PROJECT_ROOT / "auto_revise" / "output" / revision_label
        FLOW_DIR = PROJECT_ROOT / "flow" / revision_label
        EMISSION_OUTPUT_DIR = PROJECT_ROOT / "carbon_emission_cal" / "output" / revision_label
        OUTPUT_DIR = PROJECT_ROOT / "figures" / "reconstruction_comparison" / revision_label

    run_dir = args.run_dir
    if run_dir is not None:
        run_dir = run_dir if run_dir.is_absolute() else PROJECT_ROOT / run_dir
        REVISED_DIR = run_dir / "auto_revise_output"
        FLOW_DIR = run_dir / "flow"
        EMISSION_OUTPUT_DIR = run_dir / "carbon_emission_output"
        OUTPUT_DIR = PROJECT_ROOT / "figures" / "reconstruction_comparison" / run_dir.name
    if args.revised_dir is not None:
        REVISED_DIR = args.revised_dir if args.revised_dir.is_absolute() else PROJECT_ROOT / args.revised_dir
    if args.flow_dir is not None:
        FLOW_DIR = args.flow_dir if args.flow_dir.is_absolute() else PROJECT_ROOT / args.flow_dir
    if args.emission_output_dir is not None:
        EMISSION_OUTPUT_DIR = (
            args.emission_output_dir
            if args.emission_output_dir.is_absolute()
            else PROJECT_ROOT / args.emission_output_dir
        )
    if args.output_dir is not None:
        OUTPUT_DIR = args.output_dir if args.output_dir.is_absolute() else PROJECT_ROOT / args.output_dir

    experiment_groups = parse_experiment_groups(args.experiment_groups)
    if args.city_id is None:
        city_ids = choose_cities_by_continent_top_effects(
            EMISSION_OUTPUT_DIR,
            experiment_groups,
            [scenario for scenario, _ in SCENARIOS],
            CITY_META_PATH,
        )
        rerun_for_selected_cities(args, revision_label, city_ids)
        return

    city_id = choose_city_from_top_effects(
        args.city_id,
        EMISSION_OUTPUT_DIR,
        experiment_groups,
        [scenario for scenario, _ in SCENARIOS],
    )
    print(f"Selected city: {city_id}")
    display_group = args.display_group or experiment_groups[0]
    OUTPUT_GROUP = args.output_group or experiment_label(experiment_groups)
    validate_city(city_id, experiment_groups, display_group)
    rotation_angle = rotation_angle_to_horizontal(read_nodes(node_path(city_id, "original", display_group)))

    panel_data = {}
    all_values = []
    edge_sets: dict[str, set[tuple[int, int]]] = {}
    for scenario, _ in SCENARIOS:
        edge_sets[scenario] = read_edge_set(link_path(city_id, scenario, display_group))

    for od in OD_LEVELS:
        for scenario, _ in SCENARIOS:
            nodes = rotate_nodes(read_nodes(node_path(city_id, scenario, display_group)), rotation_angle)
            flow = read_mean_flow(city_id, scenario, od, experiment_groups)
            node_ids = set(nodes["node_id"].astype(int))
            flow = flow[flow["src"].isin(node_ids) & flow["dst"].isin(node_ids)].copy()
            edge_set = edge_sets[scenario]
            keys = list(zip(flow["src"].astype(int).tolist(), flow["dst"].astype(int).tolist()))
            mask = [((min(s, d), max(s, d)) in edge_set) for s, d in keys]
            flow = flow[mask].copy()
            panel_data[(od, scenario)] = (nodes, flow)
            all_values.extend(flow[METRIC].replace([np.inf, -np.inf], np.nan).dropna().tolist())

    vmax = 3.4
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

    # --- V/C diff maps: mod - orig (positive red = increase, negative blue = decrease) ---
    from matplotlib import cm
    modified_scenarios = [(s, l) for s, l in SCENARIOS if s != "original"]
    diff_name_suffix = "_shared_edges" if args.shared_edges_only else ""

    def build_diff_segments(od: int, scenario: str):
        nodes_mod, flow_mod = panel_data[(od, scenario)]
        nodes_orig, flow_orig = panel_data[(od, "original")]
        orig_vc = {
            (min(int(r.src), int(r.dst)), max(int(r.src), int(r.dst))): float(getattr(r, METRIC))
            for r in flow_orig.itertuples(index=False)
        }
        coord = nodes_mod.set_index("node_id")[["x", "y"]].to_dict("index")
        segs, vals, shared_flags = [], [], []
        for r in flow_mod.itertuples(index=False):
            s, d = int(r.src), int(r.dst)
            if s not in coord or d not in coord:
                continue
            k = (min(s, d), max(s, d))
            mod_vc = float(getattr(r, METRIC))
            is_shared = k in orig_vc
            if args.shared_edges_only and not is_shared:
                continue
            diff = mod_vc - orig_vc.get(k, 0.0)
            segs.append([(coord[s]["x"], coord[s]["y"]), (coord[d]["x"], coord[d]["y"])])
            vals.append(diff)
            shared_flags.append(is_shared)
        return segs, np.asarray(vals, dtype=float), np.asarray(shared_flags, dtype=bool)

    all_diff_abs = []
    diff_panels = {}
    for od in OD_LEVELS:
        for scenario, _ in modified_scenarios:
            segs, vals, shared = build_diff_segments(od, scenario)
            diff_panels[(od, scenario)] = (segs, vals, shared)
            if vals.size:
                all_diff_abs.append(np.abs(vals[np.isfinite(vals)]))
    diff_concat = np.concatenate(all_diff_abs) if all_diff_abs else np.array([0.0])
    diff_lim = 1.3
    diff_norm = Normalize(vmin=-diff_lim, vmax=diff_lim)
    cmap_diff = CHANGE_CMAP

    def add_diff_panel(ax, segs, vals):
        if not segs:
            ax.axis("off")
            return None
        widths = 0.22 + 1.75 * np.sqrt(np.clip(np.abs(vals) / diff_lim, 0, 1))
        coll = LineCollection(segs, array=vals, cmap=cmap_diff, norm=diff_norm,
                              linewidths=widths, alpha=0.88)
        ax.add_collection(coll)
        ax.autoscale()
        ax.set_aspect("equal", adjustable="box")
        ax.axis("off")
        return coll

    fig3, axes3 = plt.subplots(
        len(OD_LEVELS), len(modified_scenarios),
        figsize=(3.0 * len(modified_scenarios), 2.0 * len(OD_LEVELS)), dpi=180,
    )
    if len(OD_LEVELS) == 1:
        axes3 = np.array([axes3])
    last_coll = None
    for row_idx, od in enumerate(OD_LEVELS):
        for col_idx, (scenario, label) in enumerate(modified_scenarios):
            ax = axes3[row_idx, col_idx]
            segs, vals, shared = diff_panels[(od, scenario)]
            last_coll = add_diff_panel(ax, segs, vals) or last_coll
            shared_vals = vals[shared] if vals.size else vals
            mean_diff = float(np.nanmean(shared_vals)) if shared_vals.size else float("nan")
            ax.text(
                0.5, -0.055, f"Mean V/C change: {mean_diff:+.3f}", transform=ax.transAxes,
                ha="center", va="top", fontsize=fs(7.5), color="#000000", clip_on=False,
                bbox={"facecolor": "none", "edgecolor": "none", "alpha": 0.0, "pad": 0.0},
            )
            if row_idx == 0:
                ax.set_title(label, fontsize=fs(12), weight="bold", pad=5)
            if col_idx == 0:
                ax.text(
                    -0.06, 0.5, f"{od}OD", transform=ax.transAxes,
                    ha="right", va="center", fontsize=fs(11), weight="bold",
                )
    if last_coll is not None:
        cax3 = fig3.add_axes([0.935, 0.18, 0.012, 0.64])
        cbar3 = fig3.colorbar(last_coll, cax=cax3)
        cbar3.set_label(r"$V/C_\mathrm{modified} - V/C_\mathrm{original}$", fontsize=fs(10))
        cbar3.ax.tick_params(labelsize=fs(8))
    fig3.subplots_adjust(left=0.06, right=0.89, bottom=0.070, top=0.95, wspace=0.040, hspace=0.260)
    out_png_d = OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_flow_diff_city{city_id}{diff_name_suffix}.png"
    out_svg_d = OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_flow_diff_city{city_id}{diff_name_suffix}.svg"
    fig3.savefig(out_png_d, bbox_inches="tight", transparent=True)
    fig3.savefig(out_svg_d, bbox_inches="tight", transparent=True)
    plt.close(fig3)
    print(f"Saved: {out_png_d}")
    print(f"Saved: {out_svg_d}")

    # 10OD-only diff
    fig4, axes4 = plt.subplots(1, len(modified_scenarios), figsize=(3.0 * len(modified_scenarios), 2.4), dpi=180)
    last_coll4 = None
    for col_idx, (scenario, label) in enumerate(modified_scenarios):
        ax = axes4[col_idx]
        segs, vals, shared = diff_panels[(10, scenario)]
        last_coll4 = add_diff_panel(ax, segs, vals) or last_coll4
        shared_vals = vals[shared] if vals.size else vals
        mean_diff = float(np.nanmean(shared_vals)) if shared_vals.size else float("nan")
        ax.text(
            0.5, -0.055, f"Mean V/C change: {mean_diff:+.3f}", transform=ax.transAxes,
            ha="center", va="top", fontsize=fs(7.5), color="#000000", clip_on=False,
            bbox={"facecolor": "none", "edgecolor": "none", "alpha": 0.0, "pad": 0.0},
        )
        ax.set_title(label, fontsize=fs(12), weight="bold", pad=5)
        if col_idx == 0:
            ax.text(
                -0.06, 0.5, "10OD", transform=ax.transAxes,
                ha="right", va="center", fontsize=fs(11), weight="bold",
            )
    if last_coll4 is not None:
        cax4 = fig4.add_axes([0.935, 0.18, 0.012, 0.64])
        cbar4 = fig4.colorbar(last_coll4, cax=cax4)
        cbar4.set_label(r"$V/C_\mathrm{modified} - V/C_\mathrm{original}$", fontsize=fs(10))
        cbar4.ax.tick_params(labelsize=fs(8))
    fig4.subplots_adjust(left=0.06, right=0.89, bottom=0.10, top=0.90, wspace=0.040)
    out_png_d10 = OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_flow_diff_city{city_id}_10OD{diff_name_suffix}.png"
    out_svg_d10 = OUTPUT_DIR / OUTPUT_GROUP / f"reconstruction_flow_diff_city{city_id}_10OD{diff_name_suffix}.svg"
    fig4.savefig(out_png_d10, bbox_inches="tight", transparent=True)
    fig4.savefig(out_svg_d10, bbox_inches="tight", transparent=True)
    plt.close(fig4)
    print(f"Saved: {out_png_d10}")
    print(f"Saved: {out_svg_d10}")


if __name__ == "__main__":
    main()
