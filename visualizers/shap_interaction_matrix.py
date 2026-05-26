from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import os
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

from shap_interaction_utils import (
    DISPLAY_NAMES,
    ensure_output_dir,
    global_interaction_matrix,
    load_model_bundle,
    shap_interaction_values,
    top_interaction_pairs,
)


plt.rcParams["font.family"] = "Arial"
plt.rcParams["font.sans-serif"] = ["Arial"]
plt.rcParams["axes.unicode_minus"] = False

OD_KIND = os.environ.get("SHAP_OD_KIND", "10OD")
MODEL_TYPE = os.environ.get("SHAP_MODEL_TYPE", "best")  # best / random_forest / xgboost
MAX_MODELS = int(os.environ.get("SHAP_MAX_MODELS", "5"))
TOP_N_PAIRS = 10
AXIS_FONT_SIZE = 14
TICK_FONT_SIZE = 14
TITLE_FONT_SIZE = 14
PINK = "#C184A3"
BLUE = "#82B8D5"
LAVENDER = "#9B98C9"
GRID = "#D9D9D9"
TEXT_DARK = "#333333"


def lantingirl_cmap(name: str = "lantingirl"):
    return LinearSegmentedColormap.from_list(name, ["#F7FBFC", BLUE, LAVENDER, PINK])


def plot_interaction_heatmap(matrix, output_dir):
    labels = [DISPLAY_NAMES.get(col, col) for col in matrix.columns]
    values = matrix.to_numpy(dtype=float)
    masked = np.ma.masked_where(values <= 0, values)

    fig, ax = plt.subplots(figsize=(8.2, 7.2), dpi=180)
    cmap = lantingirl_cmap().copy()
    cmap.set_bad("#F7F7F7")
    im = ax.imshow(masked, cmap=cmap)
    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
    cbar.set_label("Mean |SHAP interaction|", fontsize=AXIS_FONT_SIZE, weight="bold", color=TEXT_DARK)
    cbar.ax.tick_params(labelsize=TICK_FONT_SIZE, colors=TEXT_DARK)

    ax.set_xticks(np.arange(len(labels)))
    ax.set_yticks(np.arange(len(labels)))
    ax.set_xticklabels(labels, rotation=42, ha="right", fontsize=TICK_FONT_SIZE, color=TEXT_DARK)
    ax.set_yticklabels(labels, fontsize=TICK_FONT_SIZE, color=TEXT_DARK)
    ax.set_title(f"Global TreeSHAP interaction matrix ({MODEL_TYPE}, {OD_KIND})", fontsize=TITLE_FONT_SIZE, weight="bold", color=TEXT_DARK)
    ax.set_facecolor("none")

    threshold = float(np.nanpercentile(values[values > 0], 72)) if np.any(values > 0) else 0
    for i in range(values.shape[0]):
        for j in range(values.shape[1]):
            if i == j or values[i, j] <= 0:
                continue
            color = "white" if values[i, j] >= threshold else TEXT_DARK
            ax.text(j, i, f"{values[i, j]:.4f}", ha="center", va="center", fontsize=9.5, color=color)

    fig.tight_layout()
    png = output_dir / f"shap_interaction_matrix_{MODEL_TYPE}_{OD_KIND}.png"
    svg = output_dir / f"shap_interaction_matrix_{MODEL_TYPE}_{OD_KIND}.svg"
    fig.savefig(png, bbox_inches="tight", transparent=True)
    fig.savefig(svg, bbox_inches="tight", transparent=True)
    plt.close(fig)
    return png, svg


def plot_top_pairs(pairs, output_dir):
    pairs = pairs.copy()
    pairs["label"] = pairs.apply(
        lambda row: f"{DISPLAY_NAMES.get(row.feature_i, row.feature_i)}\n× {DISPLAY_NAMES.get(row.feature_j, row.feature_j)}",
        axis=1,
    )
    fig, ax = plt.subplots(figsize=(8.0, 5.4), dpi=180)
    y = np.arange(len(pairs))[::-1]
    colors = lantingirl_cmap("lantingirl_pairs")(np.linspace(0.95, 0.45, len(pairs)))
    ax.barh(y, pairs["interaction_strength"], color=colors, alpha=0.92)
    ax.set_yticks(y)
    ax.set_yticklabels(pairs["label"], fontsize=TICK_FONT_SIZE, color=TEXT_DARK)
    ax.set_xlabel("Mean |SHAP interaction|", fontsize=AXIS_FONT_SIZE, weight="bold", color=TEXT_DARK)
    ax.set_title(f"Strongest pairwise interactions ({MODEL_TYPE}, {OD_KIND})", fontsize=TITLE_FONT_SIZE, weight="bold", color=TEXT_DARK)
    ax.grid(axis="x", color=GRID, alpha=0.75, linestyle=":", linewidth=0.75)
    ax.tick_params(axis="x", labelsize=TICK_FONT_SIZE, colors=TEXT_DARK)
    ax.tick_params(axis="y", colors=TEXT_DARK)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.set_facecolor("none")
    for ypos, value in zip(y, pairs["interaction_strength"]):
        ax.text(value, ypos, f" {value:.4f}", va="center", fontsize=TICK_FONT_SIZE, color=TEXT_DARK)
    fig.tight_layout()

    png = output_dir / f"shap_top_interaction_pairs_{MODEL_TYPE}_{OD_KIND}.png"
    svg = output_dir / f"shap_top_interaction_pairs_{MODEL_TYPE}_{OD_KIND}.svg"
    fig.savefig(png, bbox_inches="tight", transparent=True)
    fig.savefig(svg, bbox_inches="tight", transparent=True)
    plt.close(fig)
    return png, svg


def main() -> None:
    global MODEL_TYPE
    output_dir = ensure_output_dir()
    bundle = load_model_bundle(MODEL_TYPE, OD_KIND, MAX_MODELS)
    model_type = bundle["model_type"]
    interactions = shap_interaction_values(bundle)
    matrix = global_interaction_matrix(interactions)
    pairs = top_interaction_pairs(matrix, TOP_N_PAIRS)

    matrix_csv = output_dir / f"shap_interaction_matrix_{model_type}_{OD_KIND}.csv"
    pairs_csv = output_dir / f"shap_top_interaction_pairs_{model_type}_{OD_KIND}.csv"
    matrix.to_csv(matrix_csv)
    pairs.to_csv(pairs_csv, index=False)

    MODEL_TYPE = model_type
    for output in plot_interaction_heatmap(matrix, output_dir):
        print(f"Saved: {output}")
    for output in plot_top_pairs(pairs, output_dir):
        print(f"Saved: {output}")
    print(f"Saved: {matrix_csv}")
    print(f"Saved: {pairs_csv}")
    print("Top interactions:")
    print(pairs.to_string(index=False))


if __name__ == "__main__":
    main()
