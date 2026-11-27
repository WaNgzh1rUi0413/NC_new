# 各大洲碳排图

from __future__ import annotations

import sys
import warnings
import unicodedata
from pathlib import Path

import cartopy.crs as ccrs
import cartopy.io.shapereader as shpreader
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from matplotlib.lines import Line2D
from matplotlib import patheffects as pe

PROJECT_ROOT = Path(__file__).resolve().parents[1]
VISUALIZER_DIR = Path(__file__).resolve().parent
if str(VISUALIZER_DIR) not in sys.path:
    sys.path.insert(0, str(VISUALIZER_DIR))

from topology_emission_manifold_fidelity import load_city_frame, prediction_frame  # noqa: E402

OUTPUT_DIR = PROJECT_ROOT / "figures" / "submission_check" / "Figure4b"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams["font.family"] = "Arial"
plt.rcParams["font.sans-serif"] = ["Arial"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["svg.fonttype"] = "path"

TEXT = "#222222"
LAND = "#D9D9D9"
EDGE = "#AEB4BA"
POINT_EDGE = "#2B2B2B"
OCEAN = "none"
LEGEND_FONT_SIZE = 8.8
INSET_FONT_SIZE = 7.4
LEGEND_TITLE_Y = -0.030
LEGEND_BOX_Y = -0.205
LEGEND_BOX_HEIGHT = 0.145

# ============================================================
# Color definitions matching R code (bubble_plot_single.R)
# ============================================================
# CLASS_COLORS:
#   low  = "#A296C9"  # Demand-Resilient (purple)
#   high = "#96B6D7"  # Demand-Sensitive (blue)
SENSITIVE_COLOR = "#96B6D7"   # high / sensitive -> blue
RESILIENT_COLOR = "#A296C9"   # low / resilient -> purple

# Legend labels matching R code
CLASS_LEGEND_LABELS = {
    "resilient": "Demand-Resilient",
    "sensitive": "Demand-Sensitive",
    "low": "Demand-Resilient",
    "high": "Demand-Sensitive",
}


def emission_to_bubble_size(values):
    """
    Bubble size according to Normalized carbon emissions_10OD.
    Larger emission -> larger bubble.
    """
    values = np.asarray(values, dtype=float)

    min_size = 25
    max_size = 180

    vmin = values.min()
    vmax = values.max()

    if vmax == vmin:
        return np.full_like(values, (min_size + max_size) / 2)

    return (
        (values - vmin)
        /
        (vmax - vmin)
        *
        (max_size - min_size)
        +
        min_size
    )


BIN_EDGES_5 = np.linspace(-0.05, 0.05, 6)
BIN_LABELS_5 = [
    "-0.05 to -0.03",
    "-0.03 to -0.01",
    "-0.01 to 0.01",
    "0.01 to 0.03",
    "0.03 to 0.05",
]
BIN_SIZES_5 = [76, 52, 30, 52, 76]

BIN_EDGES_8 = np.linspace(-0.05, 0.05, 9)
BIN_LABELS_8 = [
    "-0.050 to -0.038",
    "-0.038 to -0.025",
    "-0.025 to -0.013",
    "-0.013 to 0.000",
    "0.000 to 0.013",
    "0.013 to 0.025",
    "0.025 to 0.038",
    "0.038 to 0.050",
]
BIN_SIZES_8 = [82, 68, 52, 34, 34, 52, 68, 82]

APE_EDGES_8 = np.linspace(0.0, 32.0, 9)
APE_LABELS_8 = [
    "0-4%",
    "4-8%",
    "8-12%",
    "12-16%",
    "16-20%",
    "20-24%",
    "24-28%",
    "28-32%",
]
APE_SIZES_8 = [24, 34, 44, 56, 68, 80, 92, 106]

CITY_COORDS = {
    ("Beijing", "China"): (39.9042, 116.4074),
    ("Shanghai", "China"): (31.2304, 121.4737),
    ("Guangzhou", "China"): (23.1291, 113.2644),
    ("Shenzhen", "China"): (22.5431, 114.0579),
    ("Chengdu", "China"): (30.5728, 104.0668),
    ("Hangzhou", "China"): (30.2741, 120.1551),
    ("Chongqing", "China"): (29.5630, 106.5516),
    ("Zhengzhou", "China"): (34.7466, 113.6254),
    ("Suzhou", "China"): (31.2989, 120.5853),
    ("Tianjin", "China"): (39.3434, 117.3616),
    ("Wuhan", "China"): (30.5928, 114.3055),
    ("Nanjing", "China"): (32.0603, 118.7969),
    ("Xi'an", "China"): (34.3416, 108.9398),
    ("Qingdao", "China"): (36.0671, 120.3826),
    ("Shenyang", "China"): (41.8057, 123.4315),
    ("Xiamen", "China"): (24.4798, 118.0894),
    ("Kunming", "China"): (25.0389, 102.7183),
    ("Hefei", "China"): (31.8206, 117.2272),
    ("Changsha", "China"): (28.2282, 112.9388),
    ("Dalian", "China"): (38.9140, 121.6147),
    ("Changchun", "China"): (43.8171, 125.3235),
    ("Taiyuan", "China"): (37.8706, 112.5489),
    ("Harbin", "China"): (45.8038, 126.5349),
    ("Jinan", "China"): (36.6512, 117.1201),
    ("Urumqi", "China"): (43.8256, 87.6168),
    ("Fuzhou", "China"): (26.0745, 119.2965),
    ("Ningbo", "China"): (29.8683, 121.5440),
    ("Nanning", "China"): (22.8170, 108.3669),
    ("Nanchang", "China"): (28.6820, 115.8579),
    ("Guiyang", "China"): (26.6470, 106.6302),
    ("Haikou", "China"): (20.0440, 110.1999),
    ("Shijiazhuang", "China"): (38.0428, 114.5149),
    ("Xining", "China"): (36.6171, 101.7782),
    ("Yinchuan", "China"): (38.4872, 106.2309),
    ("Hohhot", "China"): (40.8426, 111.7492),
    ("Lanzhou", "China"): (36.0611, 103.8343),
    ("Lhasa", "China"): (29.6500, 91.1000),
    ("Taipei", "China"): (25.0330, 121.5654),
    ("Hong Kong", "China"): (22.3193, 114.1694),
    ("Macau", "China"): (22.1987, 113.5439),
    ("Pyongyang", "Democratic People's Republic of Korea"): (39.0392, 125.7625),
    ("Seoul", "South Korea"): (37.5665, 126.9780),
    ("Osaka", "Japan"): (34.6937, 135.5023),
    ("Tokyo", "Japan"): (35.6762, 139.6503),
    ("Singapore", "Singapore"): (1.3521, 103.8198),
    ("Manila", "Philippines"): (14.5995, 120.9842),
    ("Bangkok", "Thailand"): (13.7563, 100.5018),
    ("Tehran", "Iran"): (35.6892, 51.3890),
    ("Mumbai", "India"): (19.0760, 72.8777),
    ("Dubai", "UAE"): (25.2048, 55.2708),
    ("London", "UK"): (51.5074, -0.1278),
    ("Manchester", "UK"): (53.4808, -2.2426),
    ("Warsaw", "Poland"): (52.2297, 21.0122),
    ("Copenhagen", "Denmark"): (55.6761, 12.5683),
    ("Berlin", "Germany"): (52.5200, 13.4050),
    ("Moscow", "Russia"): (55.7558, 37.6173),
    ("Paris", "France"): (48.8566, 2.3522),
    ("Amsterdam", "Netherlands"): (52.3676, 4.9041),
    ("Lisbon", "Portugal"): (38.7223, -9.1393),
    ("Stockholm", "Sweden"): (59.3293, 18.0686),
    ("Bern", "Switzerland"): (46.9480, 7.4474),
    ("Zurich", "Switzerland"): (47.3769, 8.5417),
    ("Madrid", "Spain"): (40.4168, -3.7038),
    ("Athens", "Greece"): (37.9838, 23.7275),
    ("Rome", "Italy"): (41.9028, 12.4964),
    ("Toronto", "Canada"): (43.6532, -79.3832),
    ("Vancouver", "Canada"): (49.2827, -123.1207),
    ("New York", "United States"): (40.7128, -74.0060),
    ("Los Angeles", "United States"): (34.0522, -118.2437),
    ("Chicago", "United States"): (41.8781, -87.6298),
    ("Houston", "United States"): (29.7604, -95.3698),
    ("Phoenix", "United States"): (33.4484, -112.0740),
    ("Philadelphia", "United States"): (39.9526, -75.1652),
    ("San Antonio", "United States"): (29.4241, -98.4936),
    ("San Diego", "United States"): (32.7157, -117.1611),
    ("Dallas", "United States"): (32.7767, -96.7970),
    ("San Jose", "United States"): (37.3382, -121.8863),
    ("Detroit", "United States"): (42.3314, -83.0458),
    ("Boston", "United States"): (42.3601, -71.0589),
    ("Washington", "United States"): (38.9072, -77.0369),
    ("Miami", "United States"): (25.7617, -80.1918),
    ("Seattle", "United States"): (47.6062, -122.3321),
    ("Denver", "United States"): (39.7392, -104.9903),
    ("Baltimore", "United States"): (39.2904, -76.6122),
    ("Cleveland", "United States"): (41.4993, -81.6944),
    ("Minneapolis", "United States"): (44.9778, -93.2650),
    ("Atlanta", "United States"): (33.7490, -84.3880),
    ("Melbourne", "Australia"): (-37.8136, 144.9631),
    ("Sydney", "Australia"): (-33.8688, 151.2093),
    ("Wellington", "New Zealand"): (-41.2865, 174.7762),
    ("San Francisco", "United States"): (37.7749, -122.4194),
    ("Las Vegas", "United States"): (36.1699, -115.1398),
    ("Portland", "United States"): (45.5152, -122.6784),
    ("Austin", "United States"): (30.2672, -97.7431),
    ("New Orleans", "United States"): (29.9511, -90.0715),
    ("Nashville", "United States"): (36.1627, -86.7816),
    ("Kansas City", "United States"): (39.0997, -94.5786),
    ("Indianapolis", "United States"): (39.7684, -86.1581),
    ("Columbus", "United States"): (39.9612, -82.9988),
    ("Charlotte", "United States"): (35.2271, -80.8431),
    ("Raleigh", "United States"): (35.7796, -78.6382),
    ("Sacramento", "United States"): (38.5816, -121.4944),
    ("Pittsburgh", "United States"): (40.4406, -79.9959),
    ("Cincinnati", "United States"): (39.1031, -84.5120),
    ("Milwaukee", "United States"): (43.0389, -87.9065),
    ("Providence", "United States"): (41.8240, -71.4128),
    ("Hartford", "United States"): (41.7658, -72.6734),
    ("Salt Lake City", "United States"): (40.7608, -111.8910),
    ("Orlando", "United States"): (28.5383, -81.3792),
    ("Richmond", "United States"): (37.5407, -77.4360),
    ("Mexico City", "Mexico"): (19.4326, -99.1332),
    ("Brasilia", "Brazil"): (-15.7939, -47.8828),
    ("Santiago", "Chile"): (-33.4489, -70.6693),
    ("Vienna", "Austria"): (48.2082, 16.3738),
    ("Oslo", "Norway"): (59.9139, 10.7522),
    ("Hamburg", "Germany"): (53.5511, 9.9937),
    ("Geneva", "Switzerland"): (46.2044, 6.1432),
    ("Munich", "Germany"): (48.1351, 11.5820),
    ("Cairo", "Egypt"): (30.0444, 31.2357),
    ("Cape Town", "South Africa"): (-33.9249, 18.4241),
    ("Milan", "Italy"): (45.4642, 9.1900),
    ("Brussels", "Belgium"): (50.8503, 4.3517),
    ("Frankfurt", "Germany"): (50.1109, 8.6821),
    ("Barcelona", "Spain"): (41.3874, 2.1686),
    ("Rotterdam", "Netherlands"): (51.9244, 4.4777),
    ("Edinburgh", "United Kingdom"): (55.9533, -3.1883),
    ("Lausanne", "Switzerland"): (46.5197, 6.6323),
    ("Reykjavik", "Iceland"): (64.1466, -21.9426),
    ("Budapest", "Hungary"): (47.4979, 19.0402),
    ("Bristol", "United Kingdom"): (51.4545, -2.5879),
    ("Florence", "Italy"): (43.7696, 11.2558),
    ("Helsinki", "Finland"): (60.1699, 24.9384),
    ("Birmingham", "United Kingdom"): (52.4862, -1.8904),
    ("Liverpool", "United Kingdom"): (53.4084, -2.9916),
    ("Marseille", "France"): (43.2965, 5.3698),
    ("Prague", "Czech Republic"): (50.0755, 14.4378),
    ("Lyon", "France"): (45.7640, 4.8357),
    ("Dublin", "Ireland"): (53.3498, -6.2603),
    ("Oxford", "United Kingdom"): (51.7520, -1.2577),
    ("Valencia", "Spain"): (39.4699, -0.3763),
}


def normalize_city_name(name: str) -> str:
    """标准化城市名称，移除变音符号并统一撇号字符"""
    if name is None:
        return ""

    name = unicodedata.normalize('NFKD', name)
    name = ''.join(c for c in name if not unicodedata.combining(c))
    name = name.replace('\u2018', "'").replace('\u2019', "'")
    name = name.replace('\u2032', "'").replace('\u201b', "'")
    name = name.lower()

    return name


def add_coordinates(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()

    normalized_coords = {}
    for (city, country), coords in CITY_COORDS.items():
        normalized_city = normalize_city_name(city)
        normalized_country = normalize_city_name(country)
        normalized_coords[(normalized_city, normalized_country)] = coords

    keys = list(zip(out["City"], out["Country"]))
    normalized_keys = [
        (normalize_city_name(city), normalize_city_name(country))
        for city, country in keys
    ]

    missing = []
    for (city, country), (norm_city, norm_country) in zip(keys, normalized_keys):
        if (norm_city, norm_country) not in normalized_coords:
            missing.append((city, country))

    if missing:
        formatted = ", ".join(f"{city}/{country}" for city, country in missing[:5])
        if len(missing) > 5:
            formatted += f" ... and {len(missing) - 5} more"
        raise ValueError(f"Missing city coordinates: {formatted}")

    out["Latitude"] = [
        normalized_coords[(norm_city, norm_country)][0]
        for norm_city, norm_country in normalized_keys
    ]
    out["Longitude"] = [
        normalized_coords[(norm_city, norm_country)][1]
        for norm_city, norm_country in normalized_keys
    ]
    return out


def assign_bins(
    df: pd.DataFrame,
    *,
    metric_column: str,
    bin_edges: np.ndarray,
    bin_labels: list[str],
    bin_column: str,
) -> pd.DataFrame:
    out = df.copy()
    clipped = f"{bin_column}_clipped"
    out[clipped] = out[metric_column].clip(bin_edges[0], bin_edges[-1])
    out[bin_column] = pd.cut(
        out[clipped],
        bins=bin_edges,
        labels=bin_labels,
        include_lowest=True,
        right=False,
    )
    out.loc[out[clipped] == bin_edges[-1], bin_column] = bin_labels[-1]
    return out


def load_prediction_data() -> tuple[pd.DataFrame, str]:
    city_df = load_city_frame()
    pred_df, model_type = prediction_frame(city_df)
    return add_coordinates(pred_df), model_type


def draw_world_base(ax) -> None:
    ax.set_extent([-180, 180, -60, 85], crs=ccrs.PlateCarree())
    ax.set_facecolor(OCEAN)
    countries = shpreader.Reader(
        shpreader.natural_earth(
            resolution="110m", category="cultural", name="admin_0_countries"
        )
    )
    for country in countries.records():
        ax.add_geometries(
            [country.geometry],
            crs=ccrs.PlateCarree(),
            facecolor=LAND,
            edgecolor=EDGE,
            linewidth=0.55,
            zorder=1,
        )
    ax.spines["geo"].set_visible(False)


def plot_map(
    df: pd.DataFrame,
    *,
    bin_edges: np.ndarray,
    bin_labels: list[str],
    bin_sizes: list[int],
    metric_column: str,
    bin_column: str,
    legend_title: str,
    inset_xlabel: str,
    inset_xticks: list[float],
    svg_path: Path,
    csv_path: Path,
    label_range: tuple[float, float] | None = None,
) -> None:
    fig = plt.figure(figsize=(8.6, 4.0), dpi=700)
    fig.patch.set_alpha(0)
    ax = fig.add_subplot(1, 1, 1, projection=ccrs.PlateCarree())
    draw_world_base(ax)

    # Use "Normalized carbon emissions_10OD" for bubble sizes (matching R code)
    emissions_column = "Normalized carbon emissions_10OD"
    if emissions_column not in df.columns:
        emissions_column = "Normalized carbon emissions_OD"
        if emissions_column not in df.columns:
            print(
                "Warning: Neither 'Normalized carbon emissions_10OD' "
                "nor 'Normalized carbon emissions_OD' found"
            )
            emissions_column = None

    if emissions_column:
        all_sizes = emission_to_bubble_size(df[emissions_column])
    else:
        all_sizes = pd.Series(50, index=df.index)

    # Color mapping matching R code CLASS_COLORS
    # low/resilient -> purple (#A296C9)
    # high/sensitive -> blue (#96B6D7)
    if "kind" in df.columns:
        df["plot_color"] = df["kind"].apply(
            lambda k: (
                RESILIENT_COLOR
                if str(k).lower() in ("resilient", "low")
                else (
                    SENSITIVE_COLOR
                    if str(k).lower() in ("sensitive", "high")
                    else "#CCCCCC"
                )
            )
        )
    else:
        print("Warning: 'kind' column not found, using default colors")
        df["plot_color"] = "#CCCCCC"

    for label in bin_labels:
        group = df[df[bin_column] == label]
        if group.empty:
            continue

        sizes = all_sizes[group.index]

        ax.scatter(
            group["Longitude"],
            group["Latitude"],
            s=sizes,
            c=group["plot_color"],
            edgecolors=POINT_EDGE,
            linewidths=0.75,
            alpha=0.92,
            transform=ccrs.PlateCarree(),
            zorder=5,
        )

    if label_range is not None:
        selected_label_cities = {
            ("Cape Town", "South Africa"),
            ("Cairo", "Egypt"),
            ("Tehran", "Iran"),
            ("Harbin", "China"),
            ("Oxford", "United Kingdom"),
            ("Barcelona", "Spain"),
            ("Boston", "United States"),
            ("Los Angeles", "United States"),
            ("Wellington", "New Zealand"),
            ("Sydney", "Australia"),
            ("Brasilia", "Brazil"),
            ("Santiago", "Chile"),
        }

        label_rows = df[
            df.apply(
                lambda row: (str(row["City"]), str(row["Country"]))
                in selected_label_cities,
                axis=1,
            )
        ].copy()

        city_offsets = {
            "Cape Town": (-45, -15),
            "Cairo": (12, 12),
            "Tehran": (12, 12),
            "Harbin": (12, -15),
            "Oxford": (-40, 15),
            "Barcelona": (12, -12),
            "Boston": (12, 15),
            "Los Angeles": (-50, -15),
            "Wellington": (-50, -15),
            "Sydney": (12, -15),
            "Brasilia": (-45, 12),
            "Santiago": (12, -12),
        }

        for _, row in label_rows.iterrows():
            offset = city_offsets.get(str(row["City"]), (10, 10))

            text = ax.annotate(
                str(row["City"]),
                xy=(row["Longitude"], row["Latitude"]),
                xycoords=ccrs.PlateCarree()._as_mpl_transform(ax),
                xytext=offset,
                textcoords="offset points",
                ha="left" if offset[0] >= 0 else "right",
                va="bottom" if offset[1] >= 0 else "top",
                fontsize=10.6,
                fontweight="bold",
                fontname="Arial",
                color=TEXT,
                zorder=8,
                arrowprops={
                    "arrowstyle": "-",
                    "color": TEXT,
                    "linewidth": 0.45,
                    "shrinkA": 1.0,
                    "shrinkB": 2.5,
                    "connectionstyle": "arc3,rad=0.0",
                },
            )
            text.set_path_effects(
                [pe.withStroke(linewidth=2.0, foreground="white")]
            )

    # Legend with colors matching R code
    handles = [
        Line2D(
            [0],
            [0],
            marker="o",
            linestyle="",
            markersize=np.sqrt(50),
            markerfacecolor=RESILIENT_COLOR,
            markeredgecolor=POINT_EDGE,
            markeredgewidth=0.75,
            label="Demand-Resilient",
        ),
        Line2D(
            [0],
            [0],
            marker="o",
            linestyle="",
            markersize=np.sqrt(50),
            markerfacecolor=SENSITIVE_COLOR,
            markeredgecolor=POINT_EDGE,
            markeredgewidth=0.75,
            label="Demand-Sensitive",
        ),
    ]

    legend = ax.legend(
        handles=handles,
        loc="lower left",
        bbox_to_anchor=(0.01, LEGEND_BOX_Y, 0.98, LEGEND_BOX_HEIGHT),
        ncol=2,
        mode="expand",
        frameon=False,
        fontsize=LEGEND_FONT_SIZE,
        handletextpad=0.35,
        columnspacing=0.8,
        handlelength=1.0,
        borderaxespad=0.0,
    )
    legend._legend_box.align = "left"
    ax.text(
        0.01,
        LEGEND_TITLE_Y,
        legend_title,
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=LEGEND_FONT_SIZE,
        color=TEXT,
    )

    fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.26)

    # Inset histogram
    ax_pos = ax.get_position()
    fig_w, fig_h = fig.get_size_inches()
    inset_w = ax_pos.width * 0.165
    inset_h = inset_w * fig_w / fig_h
    inset_left = ax_pos.x0 + ax_pos.width * 0.055
    inset_bottom = ax_pos.y0 + ax_pos.height * 0.145
    inset = fig.add_axes([inset_left, inset_bottom, inset_w, inset_h])
    metric_values = df[metric_column].to_numpy(dtype=float)
    counts, bin_edges, patches = inset.hist(
        metric_values,
        bins=bin_edges,
        color="#C9C9C9",
        edgecolor="white",
        linewidth=0.65,
        alpha=0.68,
    )
    for patch in patches:
        patch.set_edgecolor("white")
        patch.set_alpha(0.68)
    try:
        kde = stats.gaussian_kde(metric_values)
        x_grid = np.linspace(bin_edges[0], bin_edges[-1], 320)
        bin_width = float(np.mean(np.diff(bin_edges)))
        inset.plot(
            x_grid,
            kde(x_grid) * len(metric_values) * bin_width,
            color="#333333",
            linewidth=1.35,
        )
    except Exception:
        pass
    inset.set_xlim(bin_edges[0], bin_edges[-1])
    inset.set_ylim(0, max(counts.max() * 1.18, 1))
    inset.set_xticks(inset_xticks)
    inset.set_yticks([0, 25, 50])
    inset.set_xlabel(inset_xlabel, fontsize=INSET_FONT_SIZE, labelpad=1.5, color=TEXT)
    inset.set_ylabel(
        "Number of Cities", fontsize=INSET_FONT_SIZE, labelpad=1.5, color=TEXT
    )
    inset.tick_params(
        axis="both",
        labelsize=INSET_FONT_SIZE,
        width=0.6,
        length=2.2,
        pad=1.2,
        colors=TEXT,
    )
    inset.spines["top"].set_visible(False)
    inset.spines["right"].set_visible(False)
    inset.spines["left"].set_linewidth(0.7)
    inset.spines["bottom"].set_linewidth(0.7)
    inset.set_facecolor(OCEAN)

    fig.savefig(svg_path, transparent=True, bbox_inches="tight", pad_inches=0)
    fig.savefig(svg_path.with_suffix(".png"), dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")


def main() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        df, model_type = load_prediction_data()
    df["APE_percent"] = (df["Residual"].abs() / df["Actual"].abs()) * 100.0

    outputs = [
        {
            "name": "5 bins",
            "metric": "Residual",
            "edges": BIN_EDGES_5,
            "labels": BIN_LABELS_5,
            "sizes": BIN_SIZES_5,
            "column": "Residual_bin_5",
            "legend_title": "City Category",
            "inset_xlabel": "Error",
            "inset_xticks": [-0.05, 0.0, 0.05],
            "svg": OUTPUT_DIR / "figure2_c2_10OD_residual_world_map.svg",
            "csv": OUTPUT_DIR / "figure2_c2_10OD_residual_world_map_data.csv",
        },
        {
            "name": "8 bins",
            "metric": "Residual",
            "edges": BIN_EDGES_8,
            "labels": BIN_LABELS_8,
            "sizes": BIN_SIZES_8,
            "column": "Residual_bin_8",
            "legend_title": "City Category",
            "inset_xlabel": "Error",
            "inset_xticks": [-0.05, 0.0, 0.05],
            "svg": OUTPUT_DIR / "figure2_c2_10OD_residual_world_map_8bins.svg",
            "csv": OUTPUT_DIR / "figure2_c2_10OD_residual_world_map_8bins_data.csv",
        },
        {
            "name": "8 APE bins",
            "metric": "APE_percent",
            "edges": APE_EDGES_8,
            "labels": APE_LABELS_8,
            "sizes": APE_SIZES_8,
            "column": "APE_bin_8",
            "legend_title": "City Category",
            "inset_xlabel": "APE (%)",
            "inset_xticks": [0, 16, 32],
            "svg": OUTPUT_DIR / "figure2_c2_10OD_ape_world_map_8bins.svg",
            "csv": OUTPUT_DIR / "figure2_c2_10OD_ape_world_map_8bins_data.csv",
            "label_range": (16.0, 32.0),
        },
    ]

    outputs = [outputs[-1]]
    for spec in outputs:
        binned = assign_bins(
            df,
            metric_column=spec["metric"],
            bin_edges=spec["edges"],
            bin_labels=spec["labels"],
            bin_column=spec["column"],
        )
        plot_map(
            binned,
            bin_edges=spec["edges"],
            bin_labels=spec["labels"],
            bin_sizes=spec["sizes"],
            metric_column=spec["metric"],
            bin_column=spec["column"],
            legend_title=spec["legend_title"],
            inset_xlabel=spec["inset_xlabel"],
            inset_xticks=spec["inset_xticks"],
            svg_path=spec["svg"],
            csv_path=spec["csv"],
            label_range=spec.get("label_range"),
        )
        print(f"Saved: {spec['svg']}")
        print(f"Saved: {spec['csv']}")


if __name__ == "__main__":
    main()
