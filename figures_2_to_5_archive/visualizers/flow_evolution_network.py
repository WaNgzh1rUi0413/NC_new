from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap


plt.rcParams["font.family"] = "Arial"
plt.rcParams["font.sans-serif"] = ["Arial"]
plt.rcParams["axes.unicode_minus"] = False

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = next((PROJECT_ROOT / "data").glob("*0307.xlsx"))
ORIGINAL_FLOW_DIR = PROJECT_ROOT / "flow" / "original"
EMISSION_ANALYSIS_FILE = PROJECT_ROOT / "carbon_emission_cal" / "output" / "original" / "analysis_original.xlsx"
OUTPUT_DIR = PROJECT_ROOT / "figures"

# City selection:
#   "auto"   - choose by kind, city size, and carbon-emission rank.
#   "manual" - use MANUAL_CITY_IDS, useful for focused two-city panels.
CITY_SELECTION_MODE = "manual"
MANUAL_CITY_IDS: list[int] = [69, 136]
CITY_KIND_COUNTS = {"resilient": 2, "sensitive": 2}
SELECTION_EMISSION_OD = 10
LARGE_CITY_NODE_QUANTILE = 0.5
OD_LEVELS = [1, 5, 10]
METRIC = "vc_ratio"  # vc_ratio / flow
MAX_SEGMENTS = 8000
FONT_SCALE = 1.5

# Soft congestion palette; avoids the black endpoint in magma/inferno.
FLOW_CMAP = LinearSegmentedColormap.from_list(
    "soft_congestion",
    ["#FFF7BC", "#FEC44F", "#FB6A4A", "#C51B7D", "#542788"],
)


def fs(size: float) -> float:
    return size * FONT_SCALE


def load_city_meta() -> pd.DataFrame:
    df = pd.read_excel(DATA_FILE, sheet_name="Sheet3")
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
    node_file = PROJECT_ROOT / "network" / f"{city_id}-original_node.csv"
    if not node_file.exists():
        return False
    return all(
        (ORIGINAL_FLOW_DIR / f"flow{od}" / f"{city_id}-original_flow.csv").exists()
        for od in OD_LEVELS
    )


def load_selection_emissions() -> pd.DataFrame:
    emission_col = f"Normalized_{SELECTION_EMISSION_OD}OD"
    df = pd.read_excel(EMISSION_ANALYSIS_FILE)
    if "City" not in df.columns or emission_col not in df.columns:
        raise ValueError(
            f"{EMISSION_ANALYSIS_FILE} must contain City and {emission_col} columns "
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


def read_nodes(city_id: int) -> pd.DataFrame:
    path = PROJECT_ROOT / "network" / f"{city_id}-original_node.csv"
    df = pd.read_csv(path, header=None, names=["node_id", "x", "y"])
    df["node_id"] = df["node_id"].astype(int)
    return df


def read_flow(city_id: int, od: int) -> pd.DataFrame:
    path = ORIGINAL_FLOW_DIR / f"flow{od}" / f"{city_id}-original_flow.csv"
    df = pd.read_csv(path, skiprows=2, header=None)
    if df.shape[1] < 9:
        raise ValueError(f"Unexpected flow file format: {path}")

    out = pd.DataFrame(
        {
            "src": pd.to_numeric(df.iloc[:, 0], errors="coerce").astype("Int64") - 1,
            "dst": pd.to_numeric(df.iloc[:, 1], errors="coerce").astype("Int64") - 1,
            "capacity": pd.to_numeric(df.iloc[:, 3], errors="coerce"),
            "flow": pd.to_numeric(df.iloc[:, -3], errors="coerce"),
        }
    )
    out = out.dropna(subset=["src", "dst", "capacity", "flow"]).copy()
    out["src"] = out["src"].astype(int)
    out["dst"] = out["dst"].astype(int)
    out["vc_ratio"] = out["flow"] / out["capacity"].replace(0, np.nan)
    return out.dropna(subset=["vc_ratio"]).copy()


def make_segments(nodes: pd.DataFrame, flow: pd.DataFrame) -> tuple[list[list[tuple[float, float]]], np.ndarray]:
    coord = nodes.set_index("node_id")[["x", "y"]].to_dict("index")
    segments = []
    values = []
    for _, row in flow.iterrows():
        src = int(row["src"])
        dst = int(row["dst"])
        if src not in coord or dst not in coord:
            continue
        segments.append([(coord[src]["x"], coord[src]["y"]), (coord[dst]["x"], coord[dst]["y"])])
        values.append(float(row[METRIC]))

    if len(segments) > MAX_SEGMENTS:
        values_arr = np.asarray(values)
        keep = np.argsort(values_arr)[-MAX_SEGMENTS:]
        segments = [segments[i] for i in keep]
        values = values_arr[keep].tolist()
    return segments, np.asarray(values, dtype=float)


def add_network_panel(ax, city_id: int, od: int, value_max: float) -> None:
    nodes = read_nodes(city_id)
    flow = read_flow(city_id, od)
    segments, values = make_segments(nodes, flow)
    if len(segments) == 0:
        ax.text(0.5, 0.5, "No segments", transform=ax.transAxes, ha="center", va="center")
        ax.axis("off")
        return

    if METRIC == "flow":
        norm_values = values / max(value_max, 1e-9)
        label_values = values
    else:
        norm_values = np.clip(values / max(value_max, 1e-9), 0, 1)
        label_values = values

    widths = 0.15 + 2.7 * np.sqrt(norm_values)
    lc = LineCollection(
        segments,
        array=label_values,
        cmap=FLOW_CMAP,
        linewidths=widths,
        alpha=0.9,
        norm=plt.Normalize(0, value_max),
    )
    ax.add_collection(lc)
    ax.autoscale()
    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")
    return lc


def metric_max(city_ids: list[int], od_levels: list[int]) -> float:
    values = []
    for city_id in city_ids:
        for od in od_levels:
            flow = read_flow(city_id, od)
            values.extend(flow[METRIC].replace([np.inf, -np.inf], np.nan).dropna().tolist())
    if not values:
        return 1.0
    return float(np.nanpercentile(values, 98))


def main() -> None:
    meta = load_city_meta()
    city_ids = select_city_ids(meta)
    selected_names = meta[meta["NO"].isin(city_ids)][["NO", "City", "kind"]]
    print("Selected cities:")
    print(selected_names.to_string(index=False))
    vmax = metric_max(city_ids, OD_LEVELS)
    fig, axes = plt.subplots(
        len(city_ids),
        len(OD_LEVELS),
        figsize=(3.5 * len(OD_LEVELS), 3.0 * len(city_ids)),
        dpi=180,
        constrained_layout=False,
    )
    if len(city_ids) == 1:
        axes = np.expand_dims(axes, axis=0)

    last_collection = None
    for row_idx, city_id in enumerate(city_ids):
        city_row = meta[meta["NO"] == city_id]
        city_name = str(city_row.iloc[0]["City"]) if not city_row.empty else f"City {city_id}"
        cluster_label = format_kind_label(city_row)
        for col_idx, od in enumerate(OD_LEVELS):
            ax = axes[row_idx, col_idx]
            last_collection = add_network_panel(ax, city_id, od, vmax)
            if row_idx == len(city_ids) - 1:
                ax.text(
                    0.5,
                    -0.08,
                    f"{od}OD",
                    transform=ax.transAxes,
                    ha="center",
                    va="top",
                    fontsize=fs(12),
                    weight="bold",
                )
            if col_idx == 0:
                ax.text(
                    -0.02,
                    0.5,
                    f"{city_name}\n{cluster_label}",
                    transform=ax.transAxes,
                    ha="right",
                    va="center",
                    fontsize=fs(10),
                    weight="bold",
                )

    if last_collection is not None:
        cbar = fig.colorbar(
            last_collection,
            ax=axes.ravel().tolist(),
            shrink=0.72,
            pad=0.04,
            fraction=0.026,
            aspect=34,
        )
        cbar.set_label("V/C ratio" if METRIC == "vc_ratio" else "Flow", fontsize=fs(11))
        cbar.ax.tick_params(labelsize=fs(9))

    fig.subplots_adjust(left=0.12, right=0.87, bottom=0.12, top=0.98, wspace=0.02, hspace=-0.08)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_png = OUTPUT_DIR / f"spatiotemporal_flow_evolution_{METRIC}.png"
    output_svg = OUTPUT_DIR / f"spatiotemporal_flow_evolution_{METRIC}.svg"
    fig.savefig(output_png, bbox_inches="tight", transparent=True)
    fig.savefig(output_svg, bbox_inches="tight", transparent=True)
    plt.close(fig)
    print(f"Saved: {output_png}")
    print(f"Saved: {output_svg}")


if __name__ == "__main__":
    main()
