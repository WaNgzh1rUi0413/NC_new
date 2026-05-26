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
TOP_N_FEATURES = 4
AXIS_FONT_SIZE = 14
TICK_FONT_SIZE = 14
TITLE_FONT_SIZE = 14
PINK = "#C184A3"
BLUE = "#82B8D5"
LAVENDER = "#9B98C9"
GRID = "#D9D9D9"
TEXT_DARK = "#333333"


def lantingirl_cmap(name: str = "lantingirl"):
    return LinearSegmentedColormap.from_list(name, [BLUE, LAVENDER, PINK])


def feature_index(feature: str) -> int:
    from shap_interaction_utils import FEATURE_COLUMNS

    return FEATURE_COLUMNS.index(feature)


def choose_pairs(matrix) -> list[tuple[str, str]]:
    feature_strength = matrix.sum(axis=1).sort_values(ascending=False)
    top_features = feature_strength.head(TOP_N_FEATURES).index.tolist()
    rows = []
    for i, primary in enumerate(top_features):
        for partner in top_features[i + 1:]:
            rows.append(
                {
                    "pair": (primary, partner),
                    "interaction_strength": float(matrix.loc[primary, partner]),
                }
            )
    rows = sorted(rows, key=lambda row: row["interaction_strength"], reverse=True)
    return [row["pair"] for row in rows]


def plot_pair(ax, raw_df, interactions, pair: tuple[str, str]) -> None:
    primary, partner = pair
    i = feature_index(primary)
    x = raw_df[primary].to_numpy(dtype=float)
    y = interactions[:, i, i]
    c = raw_df[partner].to_numpy(dtype=float)

    sc = ax.scatter(x, y, c=c, cmap=lantingirl_cmap(), s=44, edgecolor="white", linewidth=0.45, alpha=0.9)
    ax.axhline(0, color="#8A8A8A", linewidth=0.9, alpha=0.8)
    ax.set_xlabel(DISPLAY_NAMES.get(primary, primary), fontsize=AXIS_FONT_SIZE, weight="bold", color=TEXT_DARK)
    ax.set_ylabel("SHAP main effect", fontsize=AXIS_FONT_SIZE, weight="bold", color=TEXT_DARK)
    ax.set_title(
        f"{DISPLAY_NAMES.get(primary, primary)} conditioned by {DISPLAY_NAMES.get(partner, partner)}",
        fontsize=TITLE_FONT_SIZE,
        weight="bold",
        color=TEXT_DARK,
    )
    ax.grid(color=GRID, alpha=0.75, linestyle=":", linewidth=0.65)
    ax.tick_params(axis="both", labelsize=TICK_FONT_SIZE, colors=TEXT_DARK)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.set_facecolor("none")
    cbar = plt.colorbar(sc, ax=ax, pad=0.012, fraction=0.046)
    cbar.set_label(DISPLAY_NAMES.get(partner, partner), fontsize=AXIS_FONT_SIZE, color=TEXT_DARK)
    cbar.ax.tick_params(labelsize=TICK_FONT_SIZE, colors=TEXT_DARK)


def main() -> None:
    global MODEL_TYPE
    output_dir = ensure_output_dir()
    bundle = load_model_bundle(MODEL_TYPE, OD_KIND, MAX_MODELS)
    MODEL_TYPE = bundle["model_type"]
    interactions = shap_interaction_values(bundle)
    matrix = global_interaction_matrix(interactions)
    pairs = choose_pairs(matrix)

    fig, axes = plt.subplots(2, 3, figsize=(15.0, 8.0), dpi=180)
    for ax, pair in zip(axes.ravel(), pairs):
        plot_pair(ax, bundle["raw_df"], interactions, pair)
    for ax in axes.ravel()[len(pairs):]:
        ax.axis("off")
    fig.suptitle(
        f"Conditional SHAP main-effect maps ({MODEL_TYPE}, {OD_KIND})",
        fontsize=TITLE_FONT_SIZE,
        weight="bold",
        y=1.02,
    )
    fig.tight_layout()

    png = output_dir / f"shap_conditional_scatter_{MODEL_TYPE}_{OD_KIND}.png"
    svg = output_dir / f"shap_conditional_scatter_{MODEL_TYPE}_{OD_KIND}.svg"
    fig.savefig(png, bbox_inches="tight", transparent=True)
    fig.savefig(svg, bbox_inches="tight", transparent=True)
    plt.close(fig)
    print(f"Saved: {png}")
    print(f"Saved: {svg}")
    print(f"Pairs: {pairs}")


if __name__ == "__main__":
    main()
