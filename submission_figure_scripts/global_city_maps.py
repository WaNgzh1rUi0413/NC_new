from __future__ import annotations

import argparse
import re
import sys
import unicodedata
import zipfile
from pathlib import Path

import geopandas as gpd
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from shapely.geometry import Point


SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
ASSET_DIR = PROJECT_ROOT / "data" / "global_map_assets"
OUTPUT_DIR = PROJECT_ROOT / "figures" / "global_maps"

FEATURE_LABELS = {
    "Average capacity": "Road capacity",
    "Average speed limit": "Speed limit",
    "Average degree": "Average degree",
    "Density": "Density",
}

FEATURE_COLORS = {
    "Road capacity": "#148F8B",
    "Speed limit": "#7367D8",
    "Average degree": "#D96972",
    "Density": "#E4AE35",
}

INTERVENTION_LABELS = {
    "modified_capacity": "Road capacity",
    "modified_speed_limit": "Speed limit",
    "modified_degree": "Average degree",
    "modified_density": "Density",
}

INTERVENTION_COLORS = {
    "Road capacity": "#148F8B",
    "Speed limit": "#7367D8",
    "Average degree": "#D96972",
    "Density": "#E4AE35",
}

LAND = "#F1F2F2"
COAST = "#B5BABD"
TEXT = "#25292B"
GRID = "#D5D9DB"
SENSITIVE = "#F3BE96"
RESILIENT = "#83C978"


def configure_style() -> None:
    mpl.rcParams.update(
        {
            "font.family": "Arial",
            "font.sans-serif": ["Arial"],
            "font.size": 9,
            "axes.unicode_minus": False,
            "svg.fonttype": "none",
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )


def normalize_name(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", text)


def ensure_extracted() -> tuple[Path, Path]:
    natural_earth_dir = ASSET_DIR / "natural_earth"
    geonames_dir = ASSET_DIR / "geonames"
    natural_earth_dir.mkdir(parents=True, exist_ok=True)
    geonames_dir.mkdir(parents=True, exist_ok=True)

    shp_path = natural_earth_dir / "ne_110m_admin_0_countries.shp"
    if not shp_path.exists():
        with zipfile.ZipFile(ASSET_DIR / "ne_110m_admin_0_countries.zip") as archive:
            archive.extractall(natural_earth_dir)

    cities_path = geonames_dir / "cities15000.txt"
    if not cities_path.exists():
        with zipfile.ZipFile(ASSET_DIR / "cities15000.zip") as archive:
            archive.extractall(geonames_dir)

    return shp_path, cities_path


def country_codes() -> dict[str, str]:
    mapping: dict[str, str] = {}
    for line in (ASSET_DIR / "countryInfo.txt").read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        fields = line.split("\t")
        mapping[fields[4]] = fields[0]

    mapping.update(
        {
            "UK": "GB",
            "United Kingdom": "GB",
            "United States": "US",
            "Russia": "RU",
            "UAE": "AE",
            "South Korea": "KR",
            "Democratic People's Republic of Korea": "KP",
            "Iran": "IR",
            "Czech Republic": "CZ",
            "Netherlands": "NL",
        }
    )
    return mapping


def city_metadata() -> pd.DataFrame:
    source = next((PROJECT_ROOT / "data").glob("*0307.xlsx"))
    frame = pd.read_excel(source, sheet_name="Sheet3")
    return frame.copy()


def geonames_index(cities_path: Path) -> dict[tuple[str, str], list[tuple[float, float, int, str]]]:
    columns = [
        "geonameid",
        "name",
        "asciiname",
        "alternatenames",
        "latitude",
        "longitude",
        "feature_class",
        "feature_code",
        "country_code",
        "cc2",
        "admin1_code",
        "admin2_code",
        "admin3_code",
        "admin4_code",
        "population",
        "elevation",
        "dem",
        "timezone",
        "modification_date",
    ]
    raw = pd.read_csv(
        cities_path,
        sep="\t",
        header=None,
        names=columns,
        dtype={"country_code": str},
        low_memory=False,
    )
    index: dict[tuple[str, str], list[tuple[float, float, int, str]]] = {}
    for row in raw.itertuples(index=False):
        names = {normalize_name(row.name), normalize_name(row.asciiname)}
        names.update(normalize_name(item) for item in str(row.alternatenames).split(",") if item and item != "nan")
        record = (float(row.latitude), float(row.longitude), int(row.population or 0), str(row.name))
        for name in names:
            index.setdefault((str(row.country_code), name), []).append(record)
    return index


def attach_coordinates(frame: pd.DataFrame, cities_path: Path) -> pd.DataFrame:
    codes = country_codes()
    index = geonames_index(cities_path)
    special_codes = {"Taipei": "TW", "Hong Kong": "HK", "Macau": "MO"}
    rows: list[dict[str, object]] = []
    missing: list[str] = []
    for row in frame.itertuples(index=False):
        city = str(row.City)
        country = str(row.Country)
        iso = special_codes.get(city, codes.get(country))
        candidates = index.get((str(iso), normalize_name(city)), [])
        if not candidates:
            missing.append(f"{city}, {country}")
            continue
        latitude, longitude, _, matched_name = max(candidates, key=lambda item: item[2])
        values = row._asdict()
        values.update(
            {
                "latitude": latitude,
                "longitude": longitude,
                "geonames_match": matched_name,
                "country_code": iso,
            }
        )
        rows.append(values)
    if missing:
        raise RuntimeError(f"Unmatched cities: {missing}")
    return pd.DataFrame(rows).sort_values("NO").reset_index(drop=True)


def world_layers(shp_path: Path) -> tuple[gpd.GeoDataFrame, str]:
    world = gpd.read_file(shp_path)
    world = world[world["CONTINENT"] != "Antarctica"].copy()
    crs = "+proj=robin +lon_0=0 +datum=WGS84 +units=m +no_defs"
    return world.to_crs(crs), crs


def points_gdf(frame: pd.DataFrame, crs: str) -> gpd.GeoDataFrame:
    geometry = [Point(lon, lat) for lon, lat in zip(frame["longitude"], frame["latitude"])]
    return gpd.GeoDataFrame(frame.copy(), geometry=geometry, crs="EPSG:4326").to_crs(crs)


def base_map(ax: plt.Axes, world: gpd.GeoDataFrame) -> None:
    world.plot(ax=ax, color=LAND, edgecolor=COAST, linewidth=0.35, zorder=1)
    ax.set_axis_off()
    ax.margins(0)


def circle_sizes(values: pd.Series | np.ndarray, minimum: float = 16, maximum: float = 82) -> np.ndarray:
    arr = np.asarray(values, dtype=float)
    finite = arr[np.isfinite(arr)]
    if finite.size == 0 or np.nanmax(finite) == np.nanmin(finite):
        return np.full_like(arr, (minimum + maximum) / 2, dtype=float)
    lo, hi = np.nanpercentile(finite, [5, 95])
    scaled = np.clip((arr - lo) / max(hi - lo, 1e-12), 0, 1)
    return minimum + scaled * (maximum - minimum)


def reference_circle_sizes(values: pd.Series | np.ndarray, references: np.ndarray, minimum: float, maximum: float) -> np.ndarray:
    arr = np.asarray(values, dtype=float)
    finite = arr[np.isfinite(arr)]
    lo, hi = np.nanpercentile(finite, [5, 95])
    if hi == lo:
        return np.full_like(references, (minimum + maximum) / 2, dtype=float)
    scaled = np.clip((np.asarray(references, dtype=float) - lo) / (hi - lo), 0, 1)
    return minimum + scaled * (maximum - minimum)


def save_figure(fig: plt.Figure, stem: str) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with mpl.rc_context({"svg.fonttype": "none"}):
        fig.savefig(OUTPUT_DIR / f"{stem}.svg", bbox_inches="tight", pad_inches=0.04, transparent=True)
    with mpl.rc_context({"svg.fonttype": "path"}):
        fig.savefig(OUTPUT_DIR / f"{stem}_ppt.svg", bbox_inches="tight", pad_inches=0.04, transparent=True)
    fig.savefig(OUTPUT_DIR / f"{stem}.pdf", bbox_inches="tight", pad_inches=0.04, transparent=True)
    fig.savefig(OUTPUT_DIR / f"{stem}.png", dpi=600, bbox_inches="tight", pad_inches=0.04, facecolor="white")
    plt.close(fig)


def model_error_data(meta: pd.DataFrame) -> pd.DataFrame:
    sys.path.insert(0, str(PROJECT_ROOT / "visualizers"))
    import topology_emission_manifold_fidelity as fidelity

    merged = meta[["NO", "City", "Country", "Continent", "latitude", "longitude"]].copy()
    residual_columns: list[str] = []
    for od in range(1, 11):
        od_kind = "OD" if od == 1 else f"{od}OD"
        fidelity.OD_KIND = od_kind
        fidelity.TARGET = f"Normalized carbon emissions_{od_kind}"
        frame = fidelity.load_city_frame()
        prediction, _ = fidelity.prediction_frame(frame)
        col = f"Residual_{od}OD"
        residual_columns.append(col)
        part = prediction[["City", "Country", "Residual"]].rename(columns={"Residual": col})
        merged = merged.merge(part, on=["City", "Country"], how="left", validate="one_to_one")
    merged["Mean residual"] = merged[residual_columns].mean(axis=1)
    merged["Mean absolute error"] = merged[residual_columns].abs().mean(axis=1)
    return merged


def plot_figure2_map(meta: pd.DataFrame, world: gpd.GeoDataFrame, crs: str) -> None:
    data = model_error_data(meta)
    data.to_csv(OUTPUT_DIR / "figure2_global_model_error_data.csv", index=False, encoding="utf-8-sig")
    points = points_gdf(data, crs)

    fig, ax = plt.subplots(figsize=(8.1, 3.25))
    base_map(ax, world)
    limit = float(np.nanpercentile(np.abs(data["Mean residual"]), 95))
    scatter = ax.scatter(
        points.geometry.x,
        points.geometry.y,
        c=data["Mean residual"],
        s=circle_sizes(data["Mean absolute error"], 18, 92),
        cmap="RdBu_r",
        norm=mpl.colors.TwoSlopeNorm(vmin=-limit, vcenter=0, vmax=limit),
        edgecolors="white",
        linewidths=0.45,
        alpha=0.92,
        zorder=3,
    )
    cbar = fig.colorbar(scatter, ax=ax, orientation="horizontal", fraction=0.045, pad=0.018, shrink=0.47)
    cbar.set_label("Mean signed OOF residual across 1×–10× OD", fontsize=8)
    cbar.ax.tick_params(labelsize=7, length=2)
    size_values = np.quantile(data["Mean absolute error"], [0.25, 0.75])
    reference_sizes = reference_circle_sizes(data["Mean absolute error"], size_values, 18, 92)
    handles = [ax.scatter([], [], s=size, facecolor="#A7A9AC", edgecolor="white", linewidth=0.45) for size in reference_sizes]
    labels = [f"MAE {value:.3f}" for value in size_values]
    ax.legend(handles, labels, title="Error magnitude", loc="lower left", frameon=False, fontsize=7, title_fontsize=7.5, handletextpad=0.6)
    ax.set_title("Geographic distribution of model residuals", fontsize=10, fontweight="bold", color=TEXT, pad=2)
    save_figure(fig, "figure2_global_model_performance")


def shap_driver_data(meta: pd.DataFrame, od_kind: str) -> pd.DataFrame:
    sys.path.insert(0, str(PROJECT_ROOT / "visualizers"))
    import shap_interaction_utils as shap_utils

    bundle = shap_utils.load_model_bundle("best", od_kind, None)
    values = shap_utils.shap_values(bundle)
    abs_values = np.abs(values)
    feature_index = {feature: idx for idx, feature in enumerate(shap_utils.FEATURE_COLUMNS)}
    topological = abs_values[:, [feature_index["Average degree"], feature_index["Density"]]].sum(axis=1)
    operational = abs_values[:, [feature_index["Average capacity"], feature_index["Average speed limit"]]].sum(axis=1)
    source = bundle["raw_df"][["NO", "City", "Country"]].copy()
    source["Topological |SHAP|"] = topological
    source["Operational |SHAP|"] = operational
    source["Topological share"] = topological / np.maximum(topological + operational, 1e-12)
    return meta[["NO", "City", "Country", "Continent", "latitude", "longitude"]].merge(
        source, on=["NO", "City", "Country"], how="inner", validate="one_to_one"
    )


def plot_figure3_map(meta: pd.DataFrame, world: gpd.GeoDataFrame, crs: str) -> None:
    frames = {"1× OD": shap_driver_data(meta, "OD"), "10× OD": shap_driver_data(meta, "10OD")}
    pd.concat([frame.assign(Demand=label) for label, frame in frames.items()]).to_csv(
        OUTPUT_DIR / "figure3_global_shap_driver_data.csv", index=False, encoding="utf-8-sig"
    )

    cmap = mpl.colors.LinearSegmentedColormap.from_list("shap_balance", ["#2F78B7", "#F7F7F4", "#D95F59"])
    norm = mpl.colors.TwoSlopeNorm(vmin=0, vcenter=0.5, vmax=1)
    fig, axes = plt.subplots(1, 2, figsize=(10.0, 3.2))
    for ax, (label, frame) in zip(axes, frames.items()):
        base_map(ax, world)
        points = points_gdf(frame, crs)
        ax.scatter(
            points.geometry.x,
            points.geometry.y,
            s=34,
            c=frame["Topological share"],
            cmap=cmap,
            norm=norm,
            edgecolors="white",
            linewidths=0.45,
            alpha=0.93,
            zorder=3,
        )
        ax.set_title(label, fontsize=10, fontweight="bold", color=TEXT, pad=2)
    scalar = mpl.cm.ScalarMappable(norm=norm, cmap=cmap)
    cbar = fig.colorbar(scalar, ax=axes, orientation="horizontal", fraction=0.055, pad=0.035, shrink=0.48)
    cbar.set_ticks([0, 0.5, 1])
    cbar.set_ticklabels(["Operational", "Balanced", "Topological"])
    cbar.set_label("Topological share of the top-four absolute SHAP contributions", fontsize=8)
    cbar.ax.tick_params(labelsize=7.5, length=2)
    fig.suptitle("City-level transition from operational to topological control", fontsize=10.5, fontweight="bold", color=TEXT, y=0.99)
    fig.subplots_adjust(wspace=0.02, bottom=0.16, top=0.89)
    save_figure(fig, "figure3_global_shap_drivers")


def plot_figure4_map(meta: pd.DataFrame, world: gpd.GeoDataFrame, crs: str) -> None:
    data = meta[["NO", "City", "Country", "Continent", "kind", "latitude", "longitude"]].copy()
    data.to_csv(OUTPUT_DIR / "figure4_global_cluster_data.csv", index=False, encoding="utf-8-sig")
    points = points_gdf(data, crs)
    fig, ax = plt.subplots(figsize=(8.1, 3.15))
    base_map(ax, world)
    for kind, label, color in [
        ("sensitive", "Demand-sensitive", SENSITIVE),
        ("resilient", "Demand-resilient", RESILIENT),
    ]:
        mask = data["kind"].str.lower() == kind
        ax.scatter(
            points.geometry.x[mask],
            points.geometry.y[mask],
            s=34,
            color=color,
            edgecolors="#3D4346",
            linewidths=0.5,
            alpha=0.95,
            label=f"{label} (n = {int(mask.sum())})",
            zorder=3,
        )
    ax.legend(loc="lower left", frameon=False, fontsize=8, handletextpad=0.5)
    ax.set_title("Global distribution of urban carbon-resilience regimes", fontsize=10, fontweight="bold", color=TEXT, pad=2)
    save_figure(fig, "figure4_global_resilience_clusters")


def intervention_data(meta: pd.DataFrame) -> pd.DataFrame:
    root = PROJECT_ROOT / "carbon_emission_cal" / "output" / "revise_10pct"
    baseline = pd.read_excel(root / "analysis_original.xlsx")
    baseline["NO"] = baseline["City"].astype(str).str.extract(r"^(\d+)")[0].astype(int)
    baseline = baseline.set_index("NO")
    records: list[pd.DataFrame] = []
    for scenario in INTERVENTION_LABELS:
        values: list[pd.Series] = []
        for seed_dir in sorted(root.glob("neighbor_seed_*")):
            path = seed_dir / f"analysis_{scenario}.xlsx"
            if not path.exists():
                continue
            modified = pd.read_excel(path)
            modified["NO"] = modified["City"].astype(str).str.extract(r"^(\d+)")[0].astype(int)
            modified = modified.set_index("NO")
            common = baseline.index.intersection(modified.index)
            reduction = (baseline.loc[common, "Normalized_10OD"] - modified.loc[common, "Normalized_10OD"]) / baseline.loc[common, "Normalized_10OD"] * 100
            values.append(reduction.rename(seed_dir.name))
        matrix = pd.concat(values, axis=1)
        mean = matrix.mean(axis=1)
        records.append(pd.DataFrame({"NO": mean.index, "Intervention": scenario, "Reduction (%)": mean.values}))
    long = pd.concat(records, ignore_index=True)
    best_index = long.groupby("NO")["Reduction (%)"].idxmax()
    best = long.loc[best_index].copy()
    best["Best intervention"] = best["Intervention"].map(INTERVENTION_LABELS)
    result = meta[["NO", "City", "Country", "Continent", "kind", "latitude", "longitude"]].merge(best, on="NO", how="inner")
    return result[result["kind"].str.lower() == "sensitive"].reset_index(drop=True)


def plot_figure5_map(meta: pd.DataFrame, world: gpd.GeoDataFrame, crs: str) -> None:
    data = intervention_data(meta)
    data.to_csv(OUTPUT_DIR / "figure5_global_intervention_data.csv", index=False, encoding="utf-8-sig")
    points = points_gdf(data, crs)
    sizes = circle_sizes(data["Reduction (%)"].clip(lower=0), 18, 92)
    fig, ax = plt.subplots(figsize=(8.1, 3.2))
    base_map(ax, world)
    for intervention, color in INTERVENTION_COLORS.items():
        mask = data["Best intervention"] == intervention
        ax.scatter(
            points.geometry.x[mask],
            points.geometry.y[mask],
            s=sizes[mask],
            color=color,
            edgecolors="white",
            linewidths=0.5,
            alpha=0.92,
            label=intervention,
            zorder=3,
        )
    color_handles = [Line2D([0], [0], marker="o", linestyle="", markersize=6.5, markerfacecolor=color, markeredgecolor="white", label=label) for label, color in INTERVENTION_COLORS.items()]
    color_legend = ax.legend(handles=color_handles, title="Most effective intervention", loc="lower left", frameon=False, fontsize=7.5, title_fontsize=8, ncol=2, handletextpad=0.4, columnspacing=1.0)
    ax.add_artist(color_legend)
    quantiles = np.quantile(data["Reduction (%)"].clip(lower=0), [0.25, 0.75])
    reference_sizes = reference_circle_sizes(data["Reduction (%)"].clip(lower=0), quantiles, 18, 92)
    size_handles = [ax.scatter([], [], s=float(size), color="#9EA4A7", edgecolor="white", linewidth=0.5) for size in reference_sizes]
    size_legend = ax.legend(size_handles, [f"{value:.1f}%" for value in quantiles], title="Emission reduction", loc="lower right", frameon=False, fontsize=7.5, title_fontsize=8, handletextpad=0.6)
    ax.set_title("Best-performing network intervention in demand-sensitive cities (10× OD)", fontsize=10, fontweight="bold", color=TEXT, pad=2)
    save_figure(fig, "figure5_global_intervention_effects")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate global city maps for manuscript Figures 2–5.")
    parser.add_argument("--figure", choices=["2", "3", "4", "5", "all"], default="all")
    args = parser.parse_args()

    configure_style()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    shp_path, cities_path = ensure_extracted()
    meta = attach_coordinates(city_metadata(), cities_path)
    meta.to_csv(OUTPUT_DIR / "global_city_coordinates.csv", index=False, encoding="utf-8-sig")
    world, crs = world_layers(shp_path)

    actions = {
        "2": plot_figure2_map,
        "3": plot_figure3_map,
        "4": plot_figure4_map,
        "5": plot_figure5_map,
    }
    for number, action in actions.items():
        if args.figure in (number, "all"):
            action(meta, world, crs)
            print(f"Generated Figure {number} global map")


if __name__ == "__main__":
    main()
