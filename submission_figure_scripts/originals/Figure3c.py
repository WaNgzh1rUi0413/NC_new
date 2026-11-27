from __future__ import annotations

import sys
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
VISUALIZERS_DIR = PROJECT_ROOT / "visualizers"
if str(VISUALIZERS_DIR) not in sys.path:
    sys.path.insert(0, str(VISUALIZERS_DIR))

import global_city_maps as maps  # noqa: E402


OUTPUT_DIR = (
    PROJECT_ROOT
    / "figures"
    / "visualizers_new"
    / "global_shap_driver_maps"
)
DEMAND_REGIMES = {
    "1× OD": "OD",
    "5× OD": "5OD",
    "10× OD": "10OD",
}


def save_figure(fig: plt.Figure, stem: str) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    editable_svg = OUTPUT_DIR / f"{stem}_editable.svg"
    ppt_svg = OUTPUT_DIR / f"{stem}.svg"
    pdf_path = OUTPUT_DIR / f"{stem}.pdf"
    png_path = OUTPUT_DIR / f"{stem}.png"

    with mpl.rc_context({"svg.fonttype": "none"}):
        fig.savefig(
            editable_svg,
            bbox_inches="tight",
            pad_inches=0.04,
            transparent=True,
        )
    with mpl.rc_context({"svg.fonttype": "path"}):
        fig.savefig(
            ppt_svg,
            bbox_inches="tight",
            pad_inches=0.04,
            transparent=True,
        )
    fig.savefig(
        pdf_path,
        bbox_inches="tight",
        pad_inches=0.04,
        transparent=True,
    )
    fig.savefig(
        png_path,
        dpi=600,
        bbox_inches="tight",
        pad_inches=0.04,
        facecolor="white",
    )
    plt.close(fig)


def plot_global_shap_drivers(
    meta: pd.DataFrame,
    world,
    crs: str,
) -> None:
    frames = {
        label: maps.shap_driver_data(meta, od_kind)
        for label, od_kind in DEMAND_REGIMES.items()
    }
    source = pd.concat(
        [frame.assign(Demand=label) for label, frame in frames.items()],
        ignore_index=True,
    )
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    source.to_csv(
        OUTPUT_DIR / "global_shap_driver_data_1_5_10OD.csv",
        index=False,
        encoding="utf-8-sig",
    )

    cmap = mpl.colors.LinearSegmentedColormap.from_list(
        "shap_balance",
        ["#2F78B7", "#F7F7F4", "#D95F59"],
    )
    norm = mpl.colors.TwoSlopeNorm(vmin=0, vcenter=0.5, vmax=1)
    fig, axes = plt.subplots(1, 3, figsize=(15.0, 3.2))

    for ax, (label, frame) in zip(axes, frames.items()):
        maps.base_map(ax, world)
        points = maps.points_gdf(frame, crs)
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
        ax.set_title(
            label,
            fontsize=10,
            fontweight="bold",
            color=maps.TEXT,
            pad=2,
        )

    scalar = mpl.cm.ScalarMappable(norm=norm, cmap=cmap)
    colorbar = fig.colorbar(
        scalar,
        ax=axes,
        orientation="horizontal",
        fraction=0.055,
        pad=0.035,
        shrink=0.34,
    )
    colorbar.set_ticks([0, 0.5, 1])
    colorbar.set_ticklabels(["Operational", "Balanced", "Topological"])
    colorbar.set_label(
        "Topological share of the top-four absolute SHAP contributions",
        fontsize=8,
    )
    colorbar.ax.tick_params(labelsize=7.5, length=2)

    fig.suptitle(
        "City-level transition from operational to topological control",
        fontsize=10.5,
        fontweight="bold",
        color=maps.TEXT,
        y=0.99,
    )
    fig.subplots_adjust(
        wspace=0.02,
        bottom=0.17,
        top=0.89,
        left=0.01,
        right=0.99,
    )
    save_figure(fig, "global_shap_drivers_1_5_10OD")


def main() -> None:
    maps.configure_style()
    shape_path, cities_path = maps.ensure_extracted()
    metadata = maps.attach_coordinates(maps.city_metadata(), cities_path)
    world, crs = maps.world_layers(shape_path)
    plot_global_shap_drivers(metadata, world, crs)
    print(f"Saved global SHAP driver map in {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
