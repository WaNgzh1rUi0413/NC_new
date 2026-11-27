"""图 5-1（上部全球地图周围的 7 个代表城市热力图）。

对应成图：Guiyang、Reykjavik、San Francisco、Paris、Brasilia、
Cape Town 和 Melbourne 的 10× OD Average-degree 排放变化热力图，
以及共用的 ``10× OD · mean ΔE/E`` 色标。

说明：全球底图、引线、城市名和热力图的位置是在 PowerPoint 中组合的；
本脚本负责生成可插入版面的独立 SVG/PNG 热力图组件。
"""

from __future__ import annotations

import argparse
import os
from functools import lru_cache
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import cm
from matplotlib.colors import LinearSegmentedColormap, ListedColormap, Normalize
from matplotlib.lines import Line2D
from scipy.ndimage import gaussian_filter
from scipy.stats import t

import Figure5_1_heatmap_engine as montage


def find_project_root() -> Path:
    """Locate the reproducibility data root from this portable Figure 5 package."""
    env_root = os.environ.get("FIGURE5_PROJECT_ROOT", "").strip()
    candidates = [
        Path(env_root) if env_root else None,
        Path(__file__).resolve().parents[1],
    ]
    for candidate in candidates:
        if candidate and (candidate / "carbon_emission_cal").is_dir():
            return candidate.resolve()
    raise FileNotFoundError(
        "Cannot locate the Figure 5 plotting data directory; set FIGURE5_PROJECT_ROOT."
    )


ROOT_DIR = find_project_root()
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parent / "output"
CITY_IDS = [30, 128, 91, 57, 112, 120, 88]
MUTED_CITY_IDS = CITY_IDS
CITY_NAMES = {
    30: "Guiyang",
    128: "Reykjavik",
    91: "San Francisco",
    112: "Brasilia",
    120: "Cape Town",
    88: "Melbourne",
    57: "Paris",
}
FILE_LABELS = {
    30: "Guiyang",
    128: "Reykjavik",
    91: "San_Francisco",
    112: "Brasilia",
    120: "Cape_Town",
    88: "Melbourne",
    57: "Paris",
}
METHODS = [
    ("original", "Original"),
    ("modified_capacity", "Road capacity"),
    ("modified_degree", "Average degree"),
    ("modified_density", "Density"),
    ("modified_speed_limit", "Speed limit"),
]
COLORS = {
    "original": "#356B9A",
    "modified_capacity": "#168C8C",
    "modified_degree": "#D87979",
    "modified_density": "#E7B642",
    "modified_speed_limit": "#7167C9",
}
PPT_COLORS = {
    "original": "#5494CC",
    "modified_capacity": "#0D898A",
    "modified_degree": "#E18283",
    "modified_density": "#F9CC52",
    "modified_speed_limit": "#7B68EE",
}
Y_LIMITS = (0.12, 0.29)
HEATMAP_LIMIT = 0.30
MUTED_DIVERGING = LinearSegmentedColormap.from_list(
    "muted_emission_change",
    ["#38608D", "#5A8CAF", "#95BFD1", "#F5F2ED", "#E6A198", "#D16666", "#B63B48"],
    N=256,
)


mpl.rcParams.update(
    {
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans", "sans-serif"],
        "font.size": 6.2,
        "axes.linewidth": 0.65,
        "axes.spines.right": False,
        "axes.spines.top": False,
        "legend.frameon": False,
        "svg.fonttype": "none",
        "pdf.fonttype": 42,
        "axes.unicode_minus": False,
    }
)


@lru_cache(maxsize=None)
def read_excel(path_text: str) -> pd.DataFrame:
    return pd.read_excel(path_text)


def city_row(path: Path, city_id: int) -> pd.Series:
    df = read_excel(str(path))
    city = df["City"].astype(str)
    selected = df[city.eq(str(city_id)) | city.str.startswith(f"{city_id}-")]
    if selected.empty:
        raise ValueError(f"City {city_id} not found in {path}")
    return selected.iloc[0]


def configure_montage(revision_label: str) -> list[str]:
    montage.REVISED_DIR = ROOT_DIR / "auto_revise" / "output" / revision_label
    montage.EMISSION_OUTPUT_DIR = ROOT_DIR / "carbon_emission_cal" / "output" / revision_label
    montage.ORIGINAL_EMISSION_OUTPUT_DIR = ROOT_DIR / "carbon_emission_cal" / "output" / "original"
    groups = montage.discover_experiment_groups(montage.EMISSION_OUTPUT_DIR)
    if not groups:
        raise FileNotFoundError("No neighbor_seed_* groups found")
    return groups


def normalized_value(
    city_id: int,
    scenario: str,
    od: int,
    groups: list[str],
) -> float:
    if scenario == "original":
        row = city_row(montage.analysis_path("original"), city_id)
        return float(row[f"Normalized_{od}OD"])
    values = [
        float(city_row(montage.analysis_path(scenario, group), city_id)[f"Normalized_{od}OD"])
        for group in groups
    ]
    return float(np.nanmean(values))


def fixed_grid_for_degree(
    city_id: int,
    display_group: str,
) -> tuple[tuple[float, float], float, tuple[np.ndarray, np.ndarray]]:
    original_nodes_file, original_add_one = montage.node_path(city_id, "original", display_group)
    original_nodes_raw = montage.read_nodes(original_nodes_file, original_add_one)
    rotation_angle = montage.compute_rotation_angle_to_horizontal(original_nodes_raw)
    original_nodes = montage.rotate_node_dict(original_nodes_raw, rotation_angle)
    origin = (
        min(x for x, _ in original_nodes.values()),
        min(y for _, y in original_nodes.values()),
    )

    x_min, x_max = np.inf, -np.inf
    y_min, y_max = np.inf, -np.inf
    # Match the original four-method panel's common spatial extent so the
    # reported mean is unchanged when the other three heatmaps are omitted.
    for scenario, _ in montage.SCENARIOS:
        nodes_file, add_one = montage.node_path(city_id, scenario, display_group)
        nodes = montage.rotate_node_dict(montage.read_nodes(nodes_file, add_one), rotation_angle)
        plot_nodes = montage.normalize_node_coordinates(nodes, origin)
        xs = [point[0] for point in plot_nodes.values()]
        ys = [point[1] for point in plot_nodes.values()]
        x_min, x_max = min(x_min, min(xs)), max(x_max, max(xs))
        y_min, y_max = min(y_min, min(ys)), max(y_max, max(ys))

    step = montage.GRID_STEP_KM
    grid = (
        np.arange(x_min - step, x_max + step, step),
        np.arange(y_min - step, y_max + step, step),
    )
    return origin, rotation_angle, grid


def original_edge_set(city_id: int, display_group: str) -> set[tuple[int, int]]:
    links_file, add_one = montage.link_path(city_id, "original", display_group)
    links = montage.read_network_links(links_file, add_one)
    return {
        (min(int(row.tail), int(row.head)), max(int(row.tail), int(row.head)))
        for row in links.itertuples(index=False)
    }


def degree_relative_surface(
    city_id: int,
    groups: list[str],
) -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    display_group = groups[0]
    origin, rotation_angle, fixed_grid = fixed_grid_for_degree(city_id, display_group)
    shared_edges = original_edge_set(city_id, display_group)
    original = montage.load_panel(
        city_id,
        "original",
        10,
        normalized_value(city_id, "original", 10, groups),
        origin,
        groups,
        display_group,
        fixed_grid=fixed_grid,
        rotation_angle=rotation_angle,
    )
    degree = montage.load_panel(
        city_id,
        "modified_degree",
        10,
        normalized_value(city_id, "modified_degree", 10, groups),
        origin,
        groups,
        display_group,
        fixed_grid=fixed_grid,
        restrict_edges=shared_edges,
        rotation_angle=rotation_angle,
    )

    original_intensity = np.asarray(original["intensity"], dtype=float)
    degree_intensity = np.asarray(degree["intensity_shared"], dtype=float)
    threshold = float(np.nanmax(original_intensity)) * 0.05
    valid = original_intensity > threshold
    relative_filled = np.zeros_like(original_intensity)
    relative_filled[valid] = (
        degree_intensity[valid] - original_intensity[valid]
    ) / original_intensity[valid]
    weights = valid.astype(float)
    smoothed = gaussian_filter(relative_filled * weights, sigma=1.5)
    smoothed_weights = gaussian_filter(weights, sigma=1.5)
    relative = np.full_like(original_intensity, np.nan)
    ok = smoothed_weights > 0.05
    relative[ok] = smoothed[ok] / smoothed_weights[ok]
    finite = relative[np.isfinite(relative)]
    if finite.size == 0:
        raise ValueError(f"City {city_id} produced an empty relative-emission surface")
    return (
        np.asarray(degree["x_mesh"]),
        np.asarray(degree["y_mesh"]),
        relative,
        float(np.mean(finite)),
    )


def trajectory_data(city_id: int, groups: list[str]) -> dict[str, dict[str, np.ndarray]]:
    result: dict[str, dict[str, np.ndarray]] = {}
    ods = np.arange(1, 11)
    for scenario, _ in METHODS:
        means, lows, highs = [], [], []
        for od in ods:
            if scenario == "original":
                values = np.array(
                    [float(city_row(montage.analysis_path("original"), city_id)[f"Normalized_{od}OD"])],
                    dtype=float,
                )
            else:
                values = np.array(
                    [
                        float(
                            city_row(montage.analysis_path(scenario, group), city_id)[
                                f"Normalized_{od}OD"
                            ]
                        )
                        for group in groups
                    ],
                    dtype=float,
                )
            mean = float(np.nanmean(values))
            finite = values[np.isfinite(values)]
            if finite.size > 1:
                half_width = float(
                    t.ppf(0.975, finite.size - 1)
                    * np.std(finite, ddof=1)
                    / np.sqrt(finite.size)
                )
            else:
                half_width = 0.0
            means.append(mean)
            lows.append(mean - half_width)
            highs.append(mean + half_width)
        result[scenario] = {
            "od": ods,
            "mean": np.asarray(means),
            "low": np.asarray(lows),
            "high": np.asarray(highs),
        }
    return result


def draw_heatmap(
    ax: plt.Axes,
    x_mesh: np.ndarray,
    y_mesh: np.ndarray,
    relative: np.ndarray,
    mean_relative: float,
    annotation_size: float = 5.8,
    cmap=None,
    show_annotation: bool = True,
    smooth_edges: bool = False,
) -> None:
    cmap = (cmap or cm.RdBu_r).copy()
    cmap.set_bad((1, 1, 1, 0))
    norm = Normalize(vmin=-HEATMAP_LIMIT, vmax=HEATMAP_LIMIT)
    if smooth_edges:
        # ponytail: the grid is regular here; a feathered raster avoids blocky
        # map-inset edges without altering the underlying values or colour scale.
        valid = np.isfinite(relative)
        alpha = gaussian_filter(valid.astype(float), sigma=0.70)
        alpha = np.clip((alpha - 0.10) / 0.80, 0.0, 1.0)
        rgba = cmap(norm(np.nan_to_num(relative, nan=0.0)))
        rgba[..., 3] = alpha
        ax.imshow(
            rgba,
            extent=(
                float(np.nanmin(x_mesh)),
                float(np.nanmax(x_mesh)),
                float(np.nanmin(y_mesh)),
                float(np.nanmax(y_mesh)),
            ),
            origin="lower",
            interpolation="bilinear",
            aspect="equal",
            rasterized=True,
        )
    else:
        ax.pcolormesh(
            x_mesh,
            y_mesh,
            np.ma.masked_invalid(relative),
            cmap=cmap,
            norm=norm,
            shading="auto",
            rasterized=True,
        )
    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")
    if show_annotation:
        ax.text(
            0.5,
            -0.02,
            f"mean ΔE/E {mean_relative * 100:+.1f}%",
            transform=ax.transAxes,
            ha="center",
            va="top",
            fontsize=annotation_size,
            color="#333333",
        )


def draw_trajectory(
    ax: plt.Axes,
    data: dict[str, dict[str, np.ndarray]],
    compact: bool,
) -> None:
    for scenario, _ in METHODS:
        values = data[scenario]
        color = COLORS[scenario]
        if scenario != "original":
            ax.fill_between(
                values["od"],
                values["low"],
                values["high"],
                color=color,
                alpha=0.10,
                linewidth=0,
            )
        highlight = scenario == "modified_degree"
        ax.plot(
            values["od"],
            values["mean"],
            color=color,
            linewidth=1.05 if highlight else 0.72,
            marker="o",
            markersize=2.2 if highlight else 1.65,
            markeredgewidth=0.35,
            markeredgecolor="white",
            zorder=4 if highlight else 3,
        )

    ax.set_xlim(1, 10)
    ax.set_ylim(*Y_LIMITS)
    ax.set_xticks([1, 5, 10])
    ax.set_yticks([0.14, 0.20, 0.26])
    ax.tick_params(
        axis="both",
        labelsize=5.4 if compact else 6.5,
        length=2.2,
        width=0.55,
        pad=1.2,
    )
    ax.spines["left"].set_linewidth(0.65)
    ax.spines["bottom"].set_linewidth(0.65)
    if compact:
        ax.set_xlabel("Intensity", fontsize=5.8, labelpad=1.0)
    else:
        ax.set_xlabel("Intensity", fontsize=7.0, labelpad=2.0)
        ax.set_ylabel("Normalized emissions", fontsize=7.0, labelpad=2.0)


def save_figure(
    fig: plt.Figure,
    stem: Path,
    dpi: int = 450,
    pad_inches: float = 0.10,
) -> None:
    fig.savefig(
        stem.with_suffix(".svg"),
        bbox_inches="tight",
        pad_inches=pad_inches,
        transparent=True,
    )
    fig.savefig(
        stem.with_suffix(".pdf"),
        bbox_inches="tight",
        pad_inches=pad_inches,
        transparent=True,
    )
    fig.savefig(
        stem.with_suffix(".png"),
        dpi=dpi,
        bbox_inches="tight",
        pad_inches=pad_inches,
        transparent=True,
    )
    plt.close(fig)
    for suffix in (".svg", ".pdf", ".png"):
        output = stem.with_suffix(suffix)
        if not output.exists() or output.stat().st_size == 0:
            raise RuntimeError(f"Failed to create {output}")


def export_city(
    output_dir: Path,
    city_id: int,
    groups: list[str],
) -> Path:
    city_name = CITY_NAMES[city_id]
    file_label = FILE_LABELS[city_id]
    x_mesh, y_mesh, relative, mean_relative = degree_relative_surface(city_id, groups)
    trajectories = trajectory_data(city_id, groups)

    fig_h, ax_h = plt.subplots(figsize=(1.65, 1.30))
    draw_heatmap(ax_h, x_mesh, y_mesh, relative, mean_relative, annotation_size=6.1)
    ax_h.set_title("Average degree · 10OD", fontsize=7.2, fontweight="bold", pad=1.5)
    save_figure(fig_h, output_dir / f"Figure5a_degree_{file_label}_City{city_id}")

    fig_t, ax_t = plt.subplots(figsize=(2.55, 1.65))
    draw_trajectory(ax_t, trajectories, compact=False)
    ax_t.set_title(city_name, fontsize=7.5, fontweight="bold", pad=2.0)
    fig_t.subplots_adjust(left=0.20, right=0.98, bottom=0.24, top=0.86)
    save_figure(fig_t, output_dir / f"Figure5b_trajectory_{file_label}_City{city_id}")

    fig_c = plt.figure(figsize=(8.7 / 2.54, 2.35 / 2.54))
    grid = fig_c.add_gridspec(
        1,
        2,
        width_ratios=[0.34, 0.66],
        left=0.025,
        right=0.995,
        bottom=0.22,
        top=0.82,
        wspace=0.18,
    )
    ax_heat = fig_c.add_subplot(grid[0, 0])
    ax_traj = fig_c.add_subplot(grid[0, 1])
    draw_heatmap(ax_heat, x_mesh, y_mesh, relative, mean_relative, annotation_size=5.2)
    draw_trajectory(ax_traj, trajectories, compact=True)
    fig_c.text(0.025, 0.97, city_name, ha="left", va="top", fontsize=6.8, fontweight="bold")
    card_stem = output_dir / f"Figure5ab_card_{file_label}_City{city_id}"
    save_figure(fig_c, card_stem)
    return card_stem.with_suffix(".png")


def export_shared_guides(output_dir: Path) -> None:
    handles = [
        Line2D(
            [0],
            [0],
            color=COLORS[scenario],
            linewidth=1.5 if scenario == "modified_degree" else 1.0,
            marker="o",
            markersize=3.0,
            markeredgewidth=0.4,
            markeredgecolor="white",
        )
        for scenario, _ in METHODS
    ]
    labels = [label for _, label in METHODS]
    fig_l, ax_l = plt.subplots(figsize=(4.9, 0.42))
    ax_l.axis("off")
    ax_l.legend(
        handles,
        labels,
        ncol=5,
        loc="center",
        fontsize=6.6,
        handlelength=1.6,
        columnspacing=1.15,
        handletextpad=0.45,
    )
    save_figure(fig_l, output_dir / "Figure5b_shared_method_legend", dpi=300)

    fig_b, ax_b = plt.subplots(figsize=(4.1, 0.48))
    fig_b.subplots_adjust(left=0.08, right=0.92, bottom=0.58, top=0.92)
    norm = Normalize(vmin=-HEATMAP_LIMIT, vmax=HEATMAP_LIMIT)
    colorbar = fig_b.colorbar(
        cm.ScalarMappable(norm=norm, cmap=cm.RdBu_r),
        cax=ax_b,
        orientation="horizontal",
    )
    colorbar.set_ticks([-0.30, 0, 0.30])
    colorbar.set_ticklabels(["−30%", "0", "+30%"])
    colorbar.ax.tick_params(labelsize=6.2, length=2.0, pad=1.0)
    colorbar.set_label("Relative emission change, ΔE/E", fontsize=6.5, labelpad=1.5)
    save_figure(fig_b, output_dir / "Figure5a_shared_heatmap_colorbar", dpi=300)


def export_muted_heatmap(
    output_dir: Path,
    city_id: int,
    groups: list[str],
    clean_only: bool = False,
) -> tuple[Path, Path]:
    file_label = FILE_LABELS[city_id]
    x_mesh, y_mesh, relative, mean_relative = degree_relative_surface(city_id, groups)

    labeled_stem = output_dir / f"Figure5-1_heatmap_labeled_{file_label}_City{city_id}"
    if not clean_only:
        fig_labeled, ax_labeled = plt.subplots(figsize=(1.65, 1.30))
        draw_heatmap(
            ax_labeled,
            x_mesh,
            y_mesh,
            relative,
            mean_relative,
            annotation_size=6.1,
            cmap=MUTED_DIVERGING,
            smooth_edges=True,
        )
        ax_labeled.set_title("Average degree · 10OD", fontsize=7.2, fontweight="bold", pad=1.5)
        save_figure(fig_labeled, labeled_stem)

    fig_clean, ax_clean = plt.subplots(figsize=(1.42, 1.16))
    draw_heatmap(
        ax_clean,
        x_mesh,
        y_mesh,
        relative,
        mean_relative,
        cmap=MUTED_DIVERGING,
        show_annotation=False,
        smooth_edges=False,
    )
    fig_clean.subplots_adjust(left=0, right=1, bottom=0, top=1)
    clean_stem = output_dir / f"Figure5-1_heatmap_{file_label}_City{city_id}"
    save_figure(fig_clean, clean_stem, pad_inches=0.01)
    return clean_stem.with_suffix(".png"), clean_stem.with_suffix(".svg")


def export_muted_heatmap_colorbar(output_dir: Path) -> None:
    fig, ax = plt.subplots(figsize=(3.35, 0.72))
    fig.subplots_adjust(left=0.07, right=0.93, bottom=0.30, top=0.64)
    discrete = ListedColormap(MUTED_DIVERGING(np.linspace(0.0, 1.0, 7)))
    ax.imshow(
        np.arange(7, dtype=float)[None, :],
        cmap=discrete,
        interpolation="nearest",
        extent=(-HEATMAP_LIMIT, HEATMAP_LIMIT, 0, 1),
        aspect="auto",
    )
    ax.set_xlim(-HEATMAP_LIMIT, HEATMAP_LIMIT)
    ax.set_ylim(0, 1)
    ax.set_yticks([])
    ax.set_xticks([-HEATMAP_LIMIT, 0, HEATMAP_LIMIT])
    ax.set_xticklabels(["−30%", "0", "+30%"], fontsize=7.0)
    ax.tick_params(axis="x", length=0, pad=2.0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_title("10× OD · mean ΔE/E", fontsize=7.4, fontweight="normal", pad=5.0)
    save_figure(
        fig,
        output_dir / "Figure5-1_heatmap_colorbar",
        dpi=450,
        pad_inches=0.02,
    )


def export_muted_heatmap_preview(output_dir: Path, image_paths: list[Path]) -> None:
    fig, axes = plt.subplots(2, 4, figsize=(8.0, 3.4))
    for ax, path, city_id in zip(axes.flat, image_paths, MUTED_CITY_IDS):
        ax.imshow(plt.imread(path))
        ax.set_title(CITY_NAMES[city_id], fontsize=8.0, fontweight="bold", pad=2.0)
        ax.axis("off")
    for ax in list(axes.flat)[len(image_paths):]:
        ax.axis("off")
    fig.subplots_adjust(left=0.01, right=0.99, bottom=0.02, top=0.94, wspace=0.08, hspace=0.20)
    fig.savefig(
        output_dir / "Figure5-1_heatmap_7city_preview.png",
        dpi=300,
        bbox_inches="tight",
        facecolor="white",
    )
    plt.close(fig)


def draw_ppt_style_trajectory(
    ax: plt.Axes,
    data: dict[str, dict[str, np.ndarray]],
    show_y_label: bool,
    show_x_label: bool = True,
) -> None:
    finite_bounds = []
    for scenario, _ in METHODS:
        values = data[scenario]
        finite_bounds.extend(values["low"][np.isfinite(values["low"])])
        finite_bounds.extend(values["high"][np.isfinite(values["high"])])
    y_min, y_max = float(np.min(finite_bounds)), float(np.max(finite_bounds))
    padding = max((y_max - y_min) * 0.045, 0.001)

    for scenario, _ in METHODS:
        values = data[scenario]
        color = PPT_COLORS[scenario]
        ax.plot(
            values["od"],
            values["mean"],
            color=color,
            linewidth=1.05,
            marker="o",
            markersize=3.55,
            markerfacecolor=color,
            markeredgecolor="#151515",
            markeredgewidth=0.45,
            zorder=3,
        )

    ax.set_xlim(0.75, 10.25)
    ax.set_ylim(y_min - padding, y_max + padding)
    ax.set_xticks([1, 5, 10])
    ax.yaxis.set_major_locator(mpl.ticker.MaxNLocator(nbins=4))
    ax.yaxis.set_major_formatter(mpl.ticker.FormatStrFormatter("%.2f"))
    ax.tick_params(axis="both", labelsize=6.2, length=2.6, width=0.7, pad=1.5)
    ax.spines["left"].set_linewidth(0.8)
    ax.spines["bottom"].set_linewidth(0.8)
    if show_y_label:
        ax.set_ylabel("Normalized emissions", fontsize=7.0, labelpad=2.2)
    if show_x_label:
        ax.set_xlabel("Intensity", fontsize=7.0, labelpad=2.2)


def export_six_city_trajectory_row(
    output_dir: Path,
    city_ids: list[int],
    groups: list[str],
) -> None:
    figure_width_in = 33.0 / 2.54
    figure_height_in = 5.6 / 2.54
    fig, axes = plt.subplots(1, len(city_ids), figsize=(figure_width_in, figure_height_in))
    if len(city_ids) == 1:
        axes = np.asarray([axes])

    for panel_idx, (ax, city_id) in enumerate(zip(axes, city_ids), start=1):
        draw_ppt_style_trajectory(
            ax,
            trajectory_data(city_id, groups),
            show_y_label=panel_idx == 1,
            show_x_label=False,
        )
        ax.set_title(CITY_NAMES[city_id], fontsize=7.6, fontweight="bold", pad=4.0)
        ax.text(
            0.98,
            1.03,
            f"c{panel_idx}",
            transform=ax.transAxes,
            ha="right",
            va="bottom",
            fontsize=7.2,
            fontweight="bold",
        )

    legend_order = [
        "modified_capacity",
        "modified_degree",
        "modified_density",
        "modified_speed_limit",
        "original",
    ]
    legend_labels = {
        "original": "original",
        "modified_capacity": "modified-road capacity",
        "modified_degree": "modified-average degree",
        "modified_density": "modified-density",
        "modified_speed_limit": "modified-speed limit",
    }
    handles = [
        Line2D(
            [0],
            [0],
            color=PPT_COLORS[scenario],
            linewidth=1.25,
            marker="o",
            markersize=4.1,
            markerfacecolor=PPT_COLORS[scenario],
            markeredgecolor="#151515",
            markeredgewidth=0.55,
        )
        for scenario in legend_order
    ]
    fig.legend(
        handles,
        [legend_labels[scenario] for scenario in legend_order],
        loc="upper center",
        bbox_to_anchor=(0.5, 0.995),
        ncol=5,
        fontsize=6.6,
        frameon=False,
        handlelength=1.6,
        columnspacing=1.25,
        handletextpad=0.45,
    )
    fig.supxlabel("Intensity", fontsize=7.0, y=0.025)
    fig.subplots_adjust(left=0.052, right=0.995, bottom=0.25, top=0.72, wspace=0.38)
    save_figure(fig, output_dir / "Figure5b_six_city_trajectories_33cm", dpi=450)


def export_six_city_trajectory_grid(
    output_dir: Path,
    city_ids: list[int],
    groups: list[str],
) -> None:
    fig, axes = plt.subplots(2, 3, figsize=(33.0 / 2.54, 11.5 / 2.54))
    flat_axes = axes.flat
    for panel_idx, (ax, city_id) in enumerate(zip(flat_axes, city_ids), start=1):
        row = (panel_idx - 1) // 3
        col = (panel_idx - 1) % 3
        draw_ppt_style_trajectory(
            ax,
            trajectory_data(city_id, groups),
            show_y_label=col == 0,
            show_x_label=row == 1,
        )
        ax.set_title(CITY_NAMES[city_id], fontsize=8.4, fontweight="bold", pad=4.0)
        ax.text(
            0.985,
            1.035,
            f"c{panel_idx}",
            transform=ax.transAxes,
            ha="right",
            va="bottom",
            fontsize=7.6,
            fontweight="bold",
        )

    legend_order = [
        "modified_capacity",
        "modified_degree",
        "modified_density",
        "modified_speed_limit",
        "original",
    ]
    legend_labels = {
        "original": "Original",
        "modified_capacity": "Road capacity",
        "modified_degree": "Average degree",
        "modified_density": "Density",
        "modified_speed_limit": "Speed limit",
    }
    handles = [
        Line2D(
            [0],
            [0],
            color=PPT_COLORS[scenario],
            linewidth=1.05,
            marker="o",
            markersize=3.55,
            markerfacecolor=PPT_COLORS[scenario],
            markeredgecolor="#151515",
            markeredgewidth=0.45,
        )
        for scenario in legend_order
    ]
    fig.legend(
        handles,
        [legend_labels[scenario] for scenario in legend_order],
        loc="upper center",
        bbox_to_anchor=(0.5, 0.985),
        ncol=3,
        fontsize=7.3,
        frameon=False,
        handlelength=1.7,
        columnspacing=1.8,
        handletextpad=0.5,
    )
    fig.subplots_adjust(left=0.06, right=0.99, bottom=0.10, top=0.84, wspace=0.28, hspace=0.48)
    save_figure(fig, output_dir / "Figure5b_six_city_trajectories_2x3_33cm", dpi=450)


def export_contact_sheet(output_dir: Path, card_paths: list[Path]) -> None:
    fig, axes = plt.subplots(3, 2, figsize=(7.25, 3.45))
    for ax, path in zip(axes.flat, card_paths):
        image = plt.imread(path)
        ax.imshow(image)
        ax.axis("off")
    fig.subplots_adjust(left=0.01, right=0.99, bottom=0.01, top=0.99, wspace=0.03, hspace=0.08)
    fig.savefig(
        output_dir / "Figure5ab_selected_city_cards_preview.png",
        dpi=300,
        bbox_inches="tight",
        facecolor="white",
    )
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Export six Nature-style Figure 5 city heatmaps, trajectories, and map inset cards."
    )
    parser.add_argument("--revision-label", default="revise_10pct")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--city-ids", type=int, nargs="+", default=CITY_IDS)
    parser.add_argument(
        "--trajectory-row-only",
        action="store_true",
        help="Only export the 33-cm-wide six-city Figure 5b trajectory row.",
    )
    parser.add_argument(
        "--muted-heatmaps-only",
        action="store_true",
        help="Only export low-saturation Average-degree heatmaps for the selected cities.",
    )
    parser.add_argument(
        "--clean-heatmaps-only",
        action="store_true",
        help="Export only text-free, transparent Average-degree heatmaps.",
    )
    args = parser.parse_args()

    unknown = [city_id for city_id in args.city_ids if city_id not in CITY_NAMES]
    if unknown:
        raise ValueError(f"Unsupported city IDs: {unknown}")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    groups = configure_montage(args.revision_label)
    if args.clean_heatmaps_only:
        for city_id in args.city_ids:
            print(f"Rendering clean heatmap: {CITY_NAMES[city_id]} (City {city_id})")
            export_muted_heatmap(args.output_dir, city_id, groups, clean_only=True)
        print(f"Saved {len(args.city_ids)} text-free heatmaps to {args.output_dir}")
        return
    if args.muted_heatmaps_only:
        preview_paths = []
        for city_id in args.city_ids:
            print(f"Rendering muted heatmap: {CITY_NAMES[city_id]} (City {city_id})")
            labeled_png, _ = export_muted_heatmap(args.output_dir, city_id, groups)
            preview_paths.append(labeled_png)
        export_muted_heatmap_colorbar(args.output_dir)
        if args.city_ids == MUTED_CITY_IDS:
            export_muted_heatmap_preview(args.output_dir, preview_paths)
        print(f"Saved {len(preview_paths)} muted heatmaps to {args.output_dir}")
        return
    if args.trajectory_row_only:
        export_six_city_trajectory_row(args.output_dir, args.city_ids, groups)
        export_six_city_trajectory_grid(args.output_dir, args.city_ids, groups)
        print(f"Saved six-city trajectory row and 2x3 grid to {args.output_dir}")
        return
    card_paths = []
    for city_id in args.city_ids:
        print(f"Rendering Figure 5 city card: {CITY_NAMES[city_id]} (City {city_id})")
        card_paths.append(export_city(args.output_dir, city_id, groups))
    export_shared_guides(args.output_dir)
    export_six_city_trajectory_row(args.output_dir, args.city_ids, groups)
    export_six_city_trajectory_grid(args.output_dir, args.city_ids, groups)
    export_contact_sheet(args.output_dir, card_paths)
    print(f"Saved {len(card_paths)} city cards and shared guides to {args.output_dir}")


if __name__ == "__main__":
    main()
