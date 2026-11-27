from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import os
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FormatStrFormatter
from matplotlib.colors import LinearSegmentedColormap

from shap_interaction_utils import (
    DISPLAY_NAMES,
    FEATURE_COLUMNS,
    ensure_output_dir,
    global_interaction_matrix,
    load_model_bundle,
    predict_original_units,
    shap_interaction_values,
    top_interaction_pairs,
)


plt.rcParams["font.family"] = "Arial"
plt.rcParams["font.sans-serif"] = ["Arial"]
plt.rcParams["axes.unicode_minus"] = False

OD_KIND = os.environ.get("SHAP_OD_KIND", "10OD")
MODEL_TYPE = os.environ.get("SHAP_MODEL_TYPE", "best")  # best / random_forest / xgboost
MAX_MODELS = int(os.environ.get("SHAP_MAX_MODELS", "5"))
GRID_SIZE = 80
TOP_N_FEATURES = 4
AXIS_FONT_SIZE = 14
TICK_FONT_SIZE = 14
TITLE_FONT_SIZE = 14
PINK = "#C184A3"
BLUE = "#82B8D5"
LAVENDER = "#9B98C9"
GRID = "#D9D9D9"
TEXT_DARK = "#333333"


def lantingirl_surface_cmap(name: str = "lantingirl_surface"):
    return LinearSegmentedColormap.from_list(
        name,
        ["#F7FBFC", "#DDECF2", BLUE, LAVENDER, PINK, "#9F5F86"],
    )


def lantingirl_scatter_cmap(name: str = "lantingirl_points"):
    return LinearSegmentedColormap.from_list(name, [BLUE, LAVENDER, PINK])


def choose_surface_pairs(matrix) -> list[tuple[str, str]]:
    feature_strength = matrix.sum(axis=1).sort_values(ascending=False)
    top_features = feature_strength.head(TOP_N_FEATURES).index.tolist()
    rows = []
    for i, x_feature in enumerate(top_features):
        for y_feature in top_features[i + 1:]:
            rows.append(
                {
                    "pair": (x_feature, y_feature),
                    "interaction_strength": float(matrix.loc[x_feature, y_feature]),
                }
            )
    rows = sorted(rows, key=lambda row: row["interaction_strength"], reverse=True)
    return [row["pair"] for row in rows]


def grid_for_pair(raw_df: pd.DataFrame, pair: tuple[str, str]) -> tuple[np.ndarray, np.ndarray, pd.DataFrame]:
    x_feature, y_feature = pair
    x_min, x_max = raw_df[x_feature].min(), raw_df[x_feature].max()
    y_min, y_max = raw_df[y_feature].min(), raw_df[y_feature].max()
    x_pad = (x_max - x_min) * 0.02
    y_pad = (y_max - y_min) * 0.02
    x_min, x_max = x_min - x_pad, x_max + x_pad
    y_min, y_max = y_min - y_pad, y_max + y_pad
    x_values = np.linspace(float(x_min), float(x_max), GRID_SIZE)
    y_values = np.linspace(float(y_min), float(y_max), GRID_SIZE)
    xx, yy = np.meshgrid(x_values, y_values)

    baseline = raw_df[FEATURE_COLUMNS].median(numeric_only=True)
    grid = pd.DataFrame(np.tile(baseline.to_numpy(dtype=float), (xx.size, 1)), columns=FEATURE_COLUMNS)
    grid[x_feature] = xx.ravel()
    grid[y_feature] = yy.ravel()
    return xx, yy, grid


def plot_surface(ax, bundle, pair: tuple[str, str]) -> None:
    raw_df = bundle["raw_df"]
    xx, yy, grid = grid_for_pair(raw_df, pair)
    zz = predict_original_units(bundle, grid).reshape(xx.shape)

    levels = np.linspace(float(np.nanmin(zz)), float(np.nanmax(zz)), 18)
    contour = ax.contourf(xx, yy, zz, levels=levels, cmap=lantingirl_surface_cmap(), alpha=0.92)
    ax.contour(xx, yy, zz, levels=levels[::3], colors="white", linewidths=0.55, alpha=0.82)

    x_feature, y_feature = pair
    scatter = ax.scatter(
        raw_df[x_feature],
        raw_df[y_feature],
        c=raw_df[bundle["target"]],
        cmap=lantingirl_scatter_cmap(),
        s=28,
        edgecolor="black",
        linewidth=0.25,
        alpha=0.8,
    )
    ax.set_xlabel(DISPLAY_NAMES.get(x_feature, x_feature), fontsize=AXIS_FONT_SIZE, weight="bold", color=TEXT_DARK)
    ax.set_ylabel(DISPLAY_NAMES.get(y_feature, y_feature), fontsize=AXIS_FONT_SIZE, weight="bold", color=TEXT_DARK)
    ax.grid(color=GRID, alpha=0.75, linestyle=":", linewidth=0.65)
    ax.tick_params(axis="both", labelsize=TICK_FONT_SIZE, colors=TEXT_DARK)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.set_facecolor("none")
    cbar = plt.colorbar(contour, ax=ax, pad=0.012, fraction=0.046)
    cbar.set_label("Predicted normalized emissions", fontsize=AXIS_FONT_SIZE, color=TEXT_DARK)
    cbar.ax.tick_params(labelsize=TICK_FONT_SIZE, colors=TEXT_DARK)
    cbar.ax.yaxis.set_major_formatter(FormatStrFormatter("%.2f"))


def main() -> None:
    global MODEL_TYPE
    output_dir = Path(os.environ["NC_SI_OUTPUT_DIR"]) if "NC_SI_OUTPUT_DIR" in os.environ else ensure_output_dir()
    output_dir.mkdir(parents=True, exist_ok=True)
    bundle = load_model_bundle(MODEL_TYPE, OD_KIND, MAX_MODELS)
    MODEL_TYPE = bundle["model_type"]
    interactions = shap_interaction_values(bundle)
    matrix = global_interaction_matrix(interactions)
    pairs = choose_surface_pairs(matrix)

    fig, axes = plt.subplots(2, 3, figsize=(17.2, 8.0), dpi=180, constrained_layout=False)
    fig.subplots_adjust(left=0.055, right=0.975, bottom=0.09, top=0.97, wspace=0.62, hspace=0.38)
    for ax, pair in zip(axes.ravel(), pairs):
        plot_surface(ax, bundle, pair)
    for ax in axes.ravel()[len(pairs):]:
        ax.axis("off")

    png = output_dir / f"model_response_surfaces_{MODEL_TYPE}_{OD_KIND}.png"
    svg = output_dir / f"model_response_surfaces_{MODEL_TYPE}_{OD_KIND}.svg"
    fig.savefig(png, bbox_inches="tight", transparent=True)
    fig.savefig(svg, bbox_inches="tight", transparent=True)
    plt.close(fig)
    print(f"Saved: {png}")
    print(f"Saved: {svg}")
    print(f"Pairs: {pairs}")


if __name__ == "__main__":
    main()
