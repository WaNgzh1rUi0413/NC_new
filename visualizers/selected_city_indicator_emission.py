from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import flow_evolution_network as city_selection


plt.rcParams["font.family"] = "Arial"
plt.rcParams["font.sans-serif"] = ["Arial"]
plt.rcParams["axes.unicode_minus"] = False

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = next((PROJECT_ROOT / "data").glob("*0307.xlsx"))
EMISSION_ANALYSIS_FILE = PROJECT_ROOT / "carbon_emission_cal" / "output" / "original" / "analysis_original.xlsx"
OUTPUT_DIR = PROJECT_ROOT / "figures" / "selected_city_comparison"

TOP4_METRICS = [
    ("Average capacity", "Average capacity"),
    ("Average speed limit", "Average speed limit"),
    ("Average degree", "Average degree"),
    ("Density", "Density"),
]
OD_LEVELS = list(range(1, 11))
EMISSION_MODE = "normalized"  # normalized / raw

CITY_COLORS = {
    "resilient": "#2A9D8F",
    "sensitive": "#D1495B",
}
CITY_MARKERS = ["o", "s", "^", "D"]


def load_full_city_data() -> pd.DataFrame:
    df = pd.read_excel(DATA_FILE, sheet_name="Sheet3")
    required = {"NO", "City", "Country", "kind", *[metric for metric, _ in TOP4_METRICS]}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing columns in {DATA_FILE}: {sorted(missing)}")
    return df.copy()


def selected_city_ids() -> list[int]:
    meta = city_selection.load_city_meta()
    return city_selection.select_city_ids(meta)


def selected_city_data() -> pd.DataFrame:
    city_ids = selected_city_ids()
    df = load_full_city_data()
    selected = df[df["NO"].isin(city_ids)].copy()
    selected["selection_order"] = selected["NO"].map({city_id: idx for idx, city_id in enumerate(city_ids)})
    selected = selected.sort_values("selection_order")
    if len(selected) != len(city_ids):
        missing = sorted(set(city_ids) - set(selected["NO"].astype(int)))
        raise ValueError(f"Selected cities missing from metadata: {missing}")
    for metric, _ in TOP4_METRICS:
        selected[metric] = pd.to_numeric(selected[metric], errors="coerce")
    return selected


def city_label(row: pd.Series) -> str:
    return f"{row['City']}\n{row['Country']}"


def city_color(row: pd.Series) -> str:
    kind = str(row["kind"]).strip().lower()
    return CITY_COLORS.get(kind, "#666666")


def plot_top4_metrics(selected: pd.DataFrame) -> tuple[Path, Path]:
    fig, axes = plt.subplots(2, 2, figsize=(11.2, 7.2), dpi=180)
    axes = axes.ravel()
    x = np.arange(len(selected))
    labels = [city_label(row) for _, row in selected.iterrows()]
    colors = [city_color(row) for _, row in selected.iterrows()]

    for ax, (metric, label) in zip(axes, TOP4_METRICS):
        values = selected[metric].to_numpy(dtype=float)
        bars = ax.bar(x, values, color=colors, edgecolor="white", linewidth=0.8, width=0.68)
        ax.set_title(label, fontsize=12, weight="bold")
        ax.set_xticks(x)
        ax.set_xticklabels(labels, rotation=28, ha="right", fontsize=8.5)
        ax.grid(axis="y", alpha=0.22, linestyle="--", linewidth=0.6)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.set_facecolor("none")

        ymax = max(float(np.nanmax(values)), 1e-9)
        ax.set_ylim(0, ymax * 1.18)
        for bar, value in zip(bars, values):
            if not np.isfinite(value):
                continue
            text = f"{value:.4f}" if abs(value) < 1 else f"{value:.2f}"
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                value + ymax * 0.025,
                text,
                ha="center",
                va="bottom",
                fontsize=8,
            )

    handles = [
        plt.Line2D([0], [0], marker="s", color="none", markerfacecolor=color, markersize=8, label=kind.title())
        for kind, color in CITY_COLORS.items()
    ]
    fig.legend(handles=handles, loc="upper center", ncol=2, frameon=False, bbox_to_anchor=(0.5, 0.995))
    fig.suptitle("Top-four network indicators of selected cities", fontsize=14, weight="bold", y=1.035)
    fig.tight_layout(rect=(0, 0, 1, 0.95))

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_png = OUTPUT_DIR / "selected_cities_top4_indicators.png"
    output_svg = OUTPUT_DIR / "selected_cities_top4_indicators.svg"
    fig.savefig(output_png, bbox_inches="tight", transparent=True)
    fig.savefig(output_svg, bbox_inches="tight", transparent=True)
    plt.close(fig)
    return output_png, output_svg


def load_emission_curves(selected: pd.DataFrame) -> pd.DataFrame:
    df = pd.read_excel(EMISSION_ANALYSIS_FILE)
    df["NO"] = df["City"].astype(str).str.extract(r"^(\d+)-")[0].astype(int)
    rows = []
    for row in selected.itertuples(index=False):
        emission_row = df[df["NO"] == int(row.NO)]
        if emission_row.empty:
            continue
        emission_row = emission_row.iloc[0]
        for od in OD_LEVELS:
            col = f"Normalized_{od}OD" if EMISSION_MODE == "normalized" else f"{od}OD"
            rows.append(
                {
                    "NO": int(row.NO),
                    "City": row.City,
                    "Country": row.Country,
                    "kind": row.kind,
                    "od": od,
                    "emission": float(emission_row[col]),
                }
            )
    return pd.DataFrame(rows)


def plot_emission_curves(selected: pd.DataFrame) -> tuple[Path, Path]:
    curves = load_emission_curves(selected)
    fig, ax = plt.subplots(figsize=(8.8, 5.4), dpi=180)

    for idx, (_, city) in enumerate(selected.iterrows()):
        cur = curves[curves["NO"] == int(city["NO"])]
        ax.plot(
            cur["od"],
            cur["emission"],
            color=city_color(city),
            marker=CITY_MARKERS[idx % len(CITY_MARKERS)],
            linewidth=2.2,
            markersize=5.5,
            label=f"{city['City']} ({city['kind'].title()})",
        )

    ax.set_xticks(OD_LEVELS)
    ax.set_xticklabels([f"{od}OD" for od in OD_LEVELS])
    ylabel = "Normalized carbon emissions" if EMISSION_MODE == "normalized" else "Carbon emissions"
    ax.set_ylabel(ylabel, fontsize=12, weight="bold")
    ax.set_xlabel("Demand level", fontsize=12, weight="bold")
    ax.set_title("Carbon-emission trajectories under 1-10OD demand", fontsize=14, weight="bold")
    ax.grid(alpha=0.22, linestyle="--", linewidth=0.7)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=False, fontsize=9, loc="best")
    fig.tight_layout()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_png = OUTPUT_DIR / "selected_cities_emission_curves.png"
    output_svg = OUTPUT_DIR / "selected_cities_emission_curves.svg"
    fig.savefig(output_png, bbox_inches="tight", transparent=True)
    fig.savefig(output_svg, bbox_inches="tight", transparent=True)
    plt.close(fig)
    return output_png, output_svg


def main() -> None:
    selected = selected_city_data()
    print("Selected cities:")
    print(selected[["NO", "City", "Country", "kind"]].to_string(index=False))

    for output in plot_top4_metrics(selected):
        print(f"Saved: {output}")
    for output in plot_emission_curves(selected):
        print(f"Saved: {output}")


if __name__ == "__main__":
    main()
