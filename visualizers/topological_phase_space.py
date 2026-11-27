from __future__ import annotations

import os
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


plt.rcParams["font.family"] = "Arial"
plt.rcParams["font.sans-serif"] = ["Arial"]
plt.rcParams["axes.unicode_minus"] = False

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = next((PROJECT_ROOT / "data").glob("*0307.xlsx"))
DATA_SHEET = "Sheet3"
OUTPUT_DIR = PROJECT_ROOT / "figures"
ORIGINAL_EMISSION_OUTPUT_DIR = PROJECT_ROOT / "carbon_emission_cal" / "output" / "original"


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
    return f"revise_{f'{ratio:g}'.replace('.', '_')}pct"


REVISION_LABEL = (
    ratio_to_revision_label(os.getenv("RECONSTRUCTION_REVISION_LABEL"))
    or ratio_to_revision_label(os.getenv("RECONSTRUCTION_RATIO"))
    or "revise_20pct"
)
EMISSION_OUTPUT_DIR = PROJECT_ROOT / "carbon_emission_cal" / "output" / REVISION_LABEL
REVISED_OUTPUT_DIR = PROJECT_ROOT / "auto_revise" / "output" / REVISION_LABEL

# Phase-space target:
#   raw_emissions_10OD / raw_escalation: non-normalized carbon emissions
#   normalized_emissions_10OD / normalized_escalation: normalized carbon emissions
TARGET_MODE = "normalized_emissions_10OD"

ANNOTATE_CITIES = ["Beijing", "Seoul", "London", "New York", "Paris", "Singapore"]
SENSITIVE_CLUSTER = 1
INTERVENTION_SCENARIOS = {
    "modified_degree": {"label": "Increase average degree", "color": "#D62728"},
    "modified_density": {"label": "Reduce / rebalance density", "color": "#2CA02C"},
}


def load_city_data() -> pd.DataFrame:
    df = pd.read_excel(DATA_FILE, sheet_name=DATA_SHEET)
    required = {
        "NO",
        "City",
        "cluster",
        "Density",
        "Average degree",
        "Normalized carbon emissions_OD",
        "Normalized carbon emissions_10OD",
    }
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing columns in {DATA_FILE}: {sorted(missing)}")

    df = df.copy()
    emissions = load_emissions("original")
    df = df.merge(emissions, left_on="NO", right_on="city_id", how="left")

    if TARGET_MODE == "raw_escalation":
        df["phase_target"] = df["emission_10OD"] - df["emission_1OD"]
        df["phase_label"] = "Carbon escalation (10OD - 1OD)"
    elif TARGET_MODE == "raw_emissions_10OD":
        df["phase_target"] = df["emission_10OD"]
        df["phase_label"] = "Carbon emissions (10OD)"
    elif TARGET_MODE == "normalized_escalation":
        df["phase_target"] = df["normalized_10OD"] - df["normalized_1OD"]
        df["phase_label"] = "Normalized carbon escalation (10OD - 1OD)"
    elif TARGET_MODE == "normalized_emissions_10OD":
        df["phase_target"] = df["normalized_10OD"]
        df["phase_label"] = "Normalized carbon emissions (10OD)"
    else:
        raise ValueError(
            "TARGET_MODE must be raw_emissions_10OD, raw_escalation, "
            "normalized_emissions_10OD, or normalized_escalation"
        )

    numeric_cols = ["NO", "cluster", "Density", "Average degree", "phase_target"]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df.dropna(subset=["Density", "Average degree", "phase_target"]).copy()


def load_emissions(scenario: str) -> pd.DataFrame:
    path = ORIGINAL_EMISSION_OUTPUT_DIR / "analysis_original.xlsx" if scenario == "original" else EMISSION_OUTPUT_DIR / f"analysis_{scenario}.xlsx"
    return read_emission_analysis(path)


def topology_from_files(node_file: Path, link_file: Path) -> tuple[float, float] | None:
    if not node_file.exists() or not link_file.exists():
        return None
    n_nodes = pd.read_csv(node_file, header=None).shape[0]
    n_edges = pd.read_csv(link_file, header=None).shape[0]
    if n_nodes <= 1:
        return None
    avg_degree = 2.0 * n_edges / n_nodes
    density = 2.0 * n_edges / (n_nodes * (n_nodes - 1))
    return density, avg_degree


def load_modified_emissions(scenario: str) -> pd.DataFrame:
    frames = []
    for group in discover_experiment_groups(EMISSION_OUTPUT_DIR):
        path = EMISSION_OUTPUT_DIR / group / f"analysis_{scenario}.xlsx"
        if not path.exists():
            continue
        frames.append(read_emission_analysis(path))
    if frames:
        df = pd.concat(frames, ignore_index=True).groupby("city_id", as_index=False).mean(numeric_only=True)
    else:
        df = load_emissions(scenario)
    value_col = "normalized_10OD" if TARGET_MODE.startswith("normalized") else "emission_10OD"
    return df[["city_id", value_col]].rename(columns={value_col: f"{scenario}_emission_10OD"})


def discover_experiment_groups(root: Path) -> list[str]:
    groups = [
        path.name
        for path in sorted(root.glob("neighbor_seed_*"))
        if path.is_dir() and re.match(r"^neighbor_seed_\d+$", path.name)
    ]
    return groups or ["neighbor_seed_01"]


def read_emission_analysis(path: Path) -> pd.DataFrame:
    df = pd.read_excel(path)
    required = {"City", "1OD", "10OD", "Normalized_1OD", "Normalized_10OD"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing columns in {path}: {sorted(missing)}")
    out = df[["City", "1OD", "10OD", "Normalized_1OD", "Normalized_10OD"]].copy()
    out["city_id"] = out["City"].astype(str).str.extract(r"^(\d+)")[0].astype(int)
    out = out.rename(
        columns={
            "1OD": "emission_1OD",
            "10OD": "emission_10OD",
            "Normalized_1OD": "normalized_1OD",
            "Normalized_10OD": "normalized_10OD",
        }
    )
    return out[["city_id", "emission_1OD", "emission_10OD", "normalized_1OD", "normalized_10OD"]]


def build_intervention_vectors(base: pd.DataFrame) -> pd.DataFrame:
    sensitive = base[base["cluster"] == SENSITIVE_CLUSTER].copy()
    rows = []

    for scenario in INTERVENTION_SCENARIOS:
        emissions = load_modified_emissions(scenario)
        groups = discover_experiment_groups(REVISED_OUTPUT_DIR)
        for _, city in sensitive.iterrows():
            city_id = int(city["NO"])
            emission_row = emissions[emissions["city_id"] == city_id]
            if emission_row.empty:
                continue
            modified_emission = float(emission_row.iloc[0][f"{scenario}_emission_10OD"])
            for group in groups:
                node_file = REVISED_OUTPUT_DIR / group / scenario / f"{city_id}-{scenario}_node.csv"
                link_file = REVISED_OUTPUT_DIR / group / scenario / f"{city_id}-{scenario}_link.csv"
                topo = topology_from_files(node_file, link_file)
                if topo is None:
                    continue
                modified_density, modified_degree = topo
                rows.append(
                    {
                        "city_id": city_id,
                        "City": city["City"],
                        "scenario": scenario,
                        "experiment_group": group,
                        "density_start": float(city["Density"]),
                        "degree_start": float(city["Average degree"]),
                        "density_end": modified_density,
                        "degree_end": modified_degree,
                        "emission_drop": float(city["phase_target"]) - modified_emission,
                    }
                )

    return pd.DataFrame(rows)


def draw_phase_background(ax, df: pd.DataFrame) -> None:
    x = df["Density"].to_numpy(dtype=float)
    y = df["Average degree"].to_numpy(dtype=float)
    z = df["phase_target"].to_numpy(dtype=float)

    vmin, vmax = np.nanpercentile(z, [2, 98])
    if not np.isfinite(vmin) or not np.isfinite(vmax) or vmin >= vmax:
        vmin, vmax = float(np.nanmin(z)), float(np.nanmax(z))
    levels = np.linspace(vmin, vmax, 18)

    contour = ax.tricontourf(x, y, z, levels=levels, cmap="YlOrRd", alpha=0.9, extend="both")
    ax.tricontour(x, y, z, levels=levels[::2], colors="white", linewidths=0.45, alpha=0.75)
    cbar = plt.colorbar(contour, ax=ax, pad=0.015)
    cbar.set_label(df["phase_label"].iloc[0], fontsize=11)


def plot_phase_space(df: pd.DataFrame) -> Path:
    fig, ax = plt.subplots(figsize=(8.2, 6.4), dpi=180)
    draw_phase_background(ax, df)

    colors = {0: "#1F77B4", 1: "#D62728"}
    labels = {0: "Demand-resilient", 1: "Demand-sensitive"}
    for cluster in sorted(df["cluster"].dropna().unique()):
        cur = df[df["cluster"] == cluster]
        ax.scatter(
            cur["Density"],
            cur["Average degree"],
            s=30,
            color=colors.get(int(cluster), "#555555"),
            edgecolor="white",
            linewidth=0.5,
            alpha=0.88,
            label=labels.get(int(cluster), f"Cluster {int(cluster)}"),
        )

    for city in ANNOTATE_CITIES:
        hit = df[df["City"].astype(str).str.lower() == city.lower()]
        if hit.empty:
            continue
        row = hit.iloc[0]
        ax.scatter(row["Density"], row["Average degree"], s=72, marker="*", color="black", zorder=5)
        ax.annotate(
            city,
            (row["Density"], row["Average degree"]),
            xytext=(6, 5),
            textcoords="offset points",
            fontsize=9,
            weight="bold",
        )

    ax.set_xlabel("Density", fontsize=12, weight="bold")
    ax.set_ylabel("Average degree", fontsize=12, weight="bold")
    ax.set_title("Topological phase space and carbon-emission gradient", fontsize=13, weight="bold")
    ax.grid(alpha=0.18, linestyle="--")
    ax.legend(frameon=True, loc="best", fontsize=9)
    fig.tight_layout()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output = OUTPUT_DIR / f"topological_phase_space_{TARGET_MODE}.png"
    output_svg = OUTPUT_DIR / f"topological_phase_space_{TARGET_MODE}.svg"
    fig.savefig(output, bbox_inches="tight", transparent=True)
    fig.savefig(output_svg, bbox_inches="tight", transparent=True)
    plt.close(fig)
    return output, output_svg


def plot_intervention_vectors(df: pd.DataFrame, vectors: pd.DataFrame) -> Path:
    fig, ax = plt.subplots(figsize=(8.4, 6.6), dpi=180)
    draw_phase_background(ax, df)

    sensitive = df[df["cluster"] == SENSITIVE_CLUSTER]
    ax.scatter(
        sensitive["Density"],
        sensitive["Average degree"],
        s=22,
        color="#D62728",
        edgecolor="white",
        linewidth=0.4,
        alpha=0.6,
        label="Demand-sensitive baseline",
    )

    if not vectors.empty:
        max_drop = max(vectors["emission_drop"].abs().max(), 1e-9)
        for scenario, meta in INTERVENTION_SCENARIOS.items():
            cur = vectors[vectors["scenario"] == scenario]
            for _, row in cur.iterrows():
                alpha = 0.25 + 0.65 * max(row["emission_drop"], 0) / max_drop
                ax.annotate(
                    "",
                    xy=(row["density_end"], row["degree_end"]),
                    xytext=(row["density_start"], row["degree_start"]),
                    arrowprops={
                        "arrowstyle": "->",
                        "color": meta["color"],
                        "lw": 1.0,
                        "alpha": alpha,
                        "shrinkA": 0,
                        "shrinkB": 0,
                    },
                )
            ax.scatter([], [], color=meta["color"], label=meta["label"])

    ax.set_xlabel("Density", fontsize=12, weight="bold")
    ax.set_ylabel("Average degree", fontsize=12, weight="bold")
    ax.set_title("Counterfactual intervention vectors toward the low-carbon basin", fontsize=13, weight="bold")
    ax.grid(alpha=0.18, linestyle="--")
    ax.legend(frameon=True, loc="best", fontsize=9)
    fig.tight_layout()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output = OUTPUT_DIR / f"topological_intervention_vectors_{TARGET_MODE}.png"
    output_svg = OUTPUT_DIR / f"topological_intervention_vectors_{TARGET_MODE}.svg"
    fig.savefig(output, bbox_inches="tight", transparent=True)
    fig.savefig(output_svg, bbox_inches="tight", transparent=True)
    plt.close(fig)
    return output, output_svg


def main() -> None:
    df = load_city_data()
    phase_outputs = plot_phase_space(df)
    vectors = build_intervention_vectors(df)
    vector_outputs = plot_intervention_vectors(df, vectors)
    for output in phase_outputs:
        print(f"Saved: {output}")
    for output in vector_outputs:
        print(f"Saved: {output}")
    print(f"Intervention vectors: {len(vectors)}")


if __name__ == "__main__":
    main()
