from __future__ import annotations

import os
import sys
import joblib
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.gridspec import GridSpec, GridSpecFromSubplotSpec
from matplotlib import patheffects as pe
from scipy import stats
from sklearn.base import clone
from sklearn.decomposition import PCA
from sklearn.manifold import TSNE
from sklearn.metrics import r2_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

PROJECT_ROOT = Path(__file__).resolve().parents[1]
VISUALIZER_DIR = Path(__file__).resolve().parent
if str(VISUALIZER_DIR) not in sys.path:
    sys.path.insert(0, str(VISUALIZER_DIR))

from shap_interaction_utils import FEATURE_COLUMNS, best_model_type, load_model_bundle, model_seed


plt.rcParams["font.family"] = "Arial"
plt.rcParams["font.sans-serif"] = ["Arial"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["font.size"] = 15


DATA_FILE = next((PROJECT_ROOT / "data").glob("*0307.xlsx"))
OUTPUT_DIR = PROJECT_ROOT / "figures" / "submission_check" / "Figure2c"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OD_KIND = os.environ.get("TOPOLOGY_OD_KIND", "10OD")
MODEL_TYPE = os.environ.get("TOPOLOGY_MODEL_TYPE", "best")
MAX_MODELS_ENV = os.environ.get("TOPOLOGY_MAX_MODELS", "all")
MAX_MODELS = None if MAX_MODELS_ENV == "all" else int(MAX_MODELS_ENV)
RANDOM_STATE = int(os.environ.get("TOPOLOGY_RANDOM_STATE", "42"))
N_PERMUTATIONS = int(os.environ.get("TOPOLOGY_N_PERMUTATIONS", "1000"))
TARGET = f"Normalized carbon emissions_{OD_KIND}"

BLUE = "#D7A1C6"
YELLOW = "#F2BE3E"
RED = "#E15759"
TEAL = "#59AFA8"
PINK = "#C184A3"
LAVENDER = "#9B98C9"
TEXT = "#202020"
GRID = "#D4D4D4"
FONT_SCALE = 1.5


def fs(size: float) -> float:
    return size * FONT_SCALE

EMISSION_CMAP = LinearSegmentedColormap.from_list("emission_manifold", [BLUE, "#DDECF2", LAVENDER, PINK, RED])
CONTINENT_COLORS = {
    "Asia": "#A296C9",
    "Europe": "#96B6D7",
    "North America": "#687AA9",
    "Oceania": "#E3AC89",
    "South America": "#89B6A7",
    "Africa": "#D996AB",
}

def load_city_frame() -> pd.DataFrame:
    df = pd.read_excel(DATA_FILE, sheet_name="Sheet3")
    required = {"City", "Country", "Continent", TARGET, *FEATURE_COLUMNS}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing columns in {DATA_FILE}: {sorted(missing)}")

    cols = ["City", "Country", "Continent", *FEATURE_COLUMNS, TARGET]
    out = df[cols].copy()
    for col in FEATURE_COLUMNS + [TARGET]:
        out[col] = pd.to_numeric(out[col], errors="coerce")
    return out.dropna(subset=FEATURE_COLUMNS + [TARGET]).reset_index(drop=True)


def compute_embedding(df: pd.DataFrame) -> tuple[np.ndarray, str]:
    x = StandardScaler().fit_transform(df[FEATURE_COLUMNS])

    try:
        import umap  # type: ignore

        reducer = umap.UMAP(
            n_neighbors=15,
            min_dist=0.18,
            metric="euclidean",
            random_state=RANDOM_STATE,
        )
        return reducer.fit_transform(x), "UMAP"
    except Exception:
        init = PCA(n_components=2, random_state=RANDOM_STATE).fit_transform(x)
        reducer = TSNE(
            n_components=2,
            perplexity=22,
            learning_rate="auto",
            init=init,
            random_state=RANDOM_STATE,
            max_iter=1500,
        )
        return reducer.fit_transform(x), "t-SNE"


def prediction_frame(df: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    bundle = load_model_bundle(MODEL_TYPE, OD_KIND, MAX_MODELS)
    predictions = [[] for _ in range(len(bundle["raw_df"]))]
    indices = np.arange(len(bundle["raw_df"]))

    for path, model in zip(bundle["model_paths"], bundle["models"]):
        seed = model_seed(str(path))
        _, test_idx = train_test_split(indices, test_size=0.2, random_state=seed)
        pred_scaled = np.asarray(model.predict(bundle["x_scaled"].iloc[test_idx]), dtype=float).reshape(-1, 1)
        pred_original = bundle["y_scaler"].inverse_transform(pred_scaled).ravel()
        for idx, value in zip(test_idx, pred_original):
            predictions[int(idx)].append(float(value))

    fallback_model_type = best_model_type(OD_KIND) if MODEL_TYPE == "best" else MODEL_TYPE
    if any(len(values) == 0 for values in predictions):
        fallback_bundle = load_model_bundle(fallback_model_type, OD_KIND, 5)
        fallback_scaled = np.column_stack([model.predict(fallback_bundle["x_scaled"]) for model in fallback_bundle["models"]])
        fallback_pred = fallback_bundle["y_scaler"].inverse_transform(fallback_scaled.mean(axis=1).reshape(-1, 1)).ravel()
    else:
        fallback_pred = np.full(len(predictions), np.nan)

    pred = np.array(
        [np.mean(values) if values else fallback_pred[idx] for idx, values in enumerate(predictions)],
        dtype=float,
    )
    raw = bundle["raw_df"].copy()
    raw["Actual"] = raw[bundle["target"]].to_numpy(dtype=float)
    raw["Predicted"] = pred
    raw["Residual"] = raw["Predicted"] - raw["Actual"]
    raw["APE_percent"] = raw["Residual"].abs() / raw["Actual"].abs() * 100.0
    raw["APE_percent_clipped"] = raw["APE_percent"].clip(0.0, 32.0)
    raw["OOF_Count"] = [len(values) for values in predictions]

    extra = df[["City", "Country", "Continent"]].copy()
    merged = raw.merge(extra, on=["City", "Country"], how="left", suffixes=("", "_source"))
    if "Continent_source" in merged.columns:
        merged["Continent"] = merged["Continent_source"].combine_first(merged.get("Continent"))
        merged = merged.drop(columns=["Continent_source"])
    return merged, str(bundle["model_type"])


def style_axes(ax) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(TEXT)
    ax.spines["bottom"].set_color(TEXT)
    ax.spines["left"].set_linewidth(1.7)
    ax.spines["bottom"].set_linewidth(1.7)
    ax.tick_params(axis="both", colors=TEXT, labelsize=fs(9), width=1.4, length=5.5)
    ax.grid(color=GRID, linestyle=":", linewidth=1.05, alpha=0.95)
    ax.set_facecolor("none")


def plot_manifold(ax, df: pd.DataFrame, embedding: np.ndarray, method: str):
    sc = ax.scatter(
        embedding[:, 0],
        embedding[:, 1],
        c=df[TARGET],
        cmap=EMISSION_CMAP,
        s=54,
        edgecolor="white",
        linewidth=0.75,
        alpha=0.94,
    )
    ax.set_xlabel(f"{method} 1", fontsize=fs(11), fontweight="bold", color=TEXT)
    ax.set_ylabel(f"{method} 2", fontsize=fs(11), fontweight="bold", color=TEXT)
    style_axes(ax)
    cbar = plt.colorbar(sc, ax=ax, pad=0.014, fraction=0.046)
    cbar.set_label("Normalized emissions", fontsize=fs(9), fontweight="bold", color=TEXT, labelpad=7)
    cbar.ax.tick_params(labelsize=fs(8), colors=TEXT, width=1.2, length=4.5)
    return sc


def plot_fidelity(scatter_ax, hist_x_ax, hist_y_ax, pred_df: pd.DataFrame) -> None:
    actual = pred_df["Actual"].to_numpy(dtype=float)
    predicted = pred_df["Predicted"].to_numpy(dtype=float)

    for continent, group in pred_df.groupby("Continent", dropna=False):
        label = "Unknown" if pd.isna(continent) else str(continent)
        color = CONTINENT_COLORS.get(label, "#7F7F7F")
        scatter_ax.scatter(
            group["Actual"],
            group["Predicted"],
            s=50,
            color=color,
            edgecolor="white",
            linewidth=0.75,
            alpha=0.86,
            label=label,
        )

    xy_min = float(min(actual.min(), predicted.min()))
    xy_max = float(max(actual.max(), predicted.max()))
    pad = (xy_max - xy_min) * 0.07
    xy_min -= pad
    xy_max += pad
    scatter_ax.plot([xy_min, xy_max], [xy_min, xy_max], color="#111111", linewidth=2.0, linestyle="--")
    scatter_ax.set_xlim(xy_min, xy_max)
    scatter_ax.set_ylim(xy_min, xy_max)
    scatter_ax.set_aspect("equal", adjustable="box")
    scatter_ax.set_xlabel("Actual emissions", fontsize=fs(11), fontweight="bold", color=TEXT)
    scatter_ax.set_ylabel("Predicted emissions", fontsize=fs(11), fontweight="bold", color=TEXT)
    style_axes(scatter_ax)

    label_rows = pred_df[
        (pred_df["APE_percent_clipped"] >= 16.0) & (pred_df["APE_percent_clipped"] <= 32.0)
    ].copy()
    label_rows = label_rows.sort_values(["Actual", "Predicted"]).reset_index(drop=True)
    offsets = [(12, 8), (12, -12), (-13, 9), (-13, -13), (16, 15), (-17, 15), (16, -17), (-17, -17)]
    city_offsets = {
        "Harbin": (12, 2),
        "Tianjin": (18, 18),
    }
    for idx, row in label_rows.iterrows():
        offset = city_offsets.get(str(row["City"]), offsets[idx % len(offsets)])
        text = scatter_ax.annotate(
            str(row["City"]),
            (row["Actual"], row["Predicted"]),
            xytext=offset,
            textcoords="offset points",
            ha="left" if offset[0] >= 0 else "right",
            va="bottom" if offset[1] >= 0 else "top",
            fontsize=fs(7.5),
            color=TEXT,
            arrowprops={
                "arrowstyle": "-",
                "color": TEXT,
                "linewidth": 0.7,
                "shrinkA": 1.5,
                "shrinkB": 2.8,
                "connectionstyle": "arc3,rad=0.0",
            },
        )
        text.set_path_effects([pe.withStroke(linewidth=1.8, foreground="white")])

    r2 = 1 - np.sum((predicted - actual) ** 2) / np.sum((actual - actual.mean()) ** 2)
    rmse = np.sqrt(np.mean((predicted - actual) ** 2))
    rho, _ = stats.spearmanr(actual, predicted)
    scatter_ax.text(
        0.04,
        0.96,
        f"OOF $R^2$ = {r2:.2f}\nRMSE = {rmse:.3f}\nSpearman $\\rho$ = {rho:.2f}",
        transform=scatter_ax.transAxes,
        ha="left",
        va="top",
        fontsize=fs(9),
        color=TEXT,
    )

    bins = np.linspace(xy_min, xy_max, 22)
    # Equal on-page bar thickness on a rectangular panel requires different bin counts.
    top_count = max(1, round((len(bins) - 1) * hist_x_ax.bbox.width / hist_y_ax.bbox.height))
    top_bins = np.linspace(xy_min, xy_max, top_count + 1)
    hist_x_ax.hist(actual, bins=top_bins, color="#BDDBCF", alpha=1.0, edgecolor="white", linewidth=0.55)
    hist_y_ax.hist(
        predicted,
        bins=bins,
        color="#BED4E8",
        alpha=1.0,
        edgecolor="white",
        linewidth=0.55,
        orientation="horizontal",
    )
    hist_x_ax.set_xlim(xy_min, xy_max)
    hist_y_ax.set_ylim(xy_min, xy_max)
    hist_x_ax.axis("off")
    hist_y_ax.axis("off")
    scatter_ax.legend(frameon=False, fontsize=fs(7.5), loc="lower right", handletextpad=0.25, borderpad=0.2)


def actual_oof_score(pred_df: pd.DataFrame) -> float:
    return float(r2_score(pred_df["Actual"], pred_df["Predicted"]))


def representative_estimator(model_type: str, od_kind: str):
    bundle = load_model_bundle(model_type, od_kind, 1)
    estimator = clone(bundle["models"][0])
    params = estimator.get_params()
    if "random_state" in params:
        estimator.set_params(random_state=RANDOM_STATE)
    if "n_jobs" in params:
        estimator.set_params(n_jobs=1)
    if "verbose" in params:
        estimator.set_params(verbose=0)
    return estimator


def permutation_scores(df: pd.DataFrame, model_type: str) -> np.ndarray:
    cache_path = OUTPUT_DIR / f"permutation_null_r2_{model_type}_{OD_KIND}_{N_PERMUTATIONS}.csv"
    if cache_path.exists():
        cached = pd.read_csv(cache_path)
        if "R2" in cached.columns and len(cached) == N_PERMUTATIONS:
            return cached["R2"].to_numpy(dtype=float)

    x = StandardScaler().fit_transform(df[FEATURE_COLUMNS])
    y = df[TARGET].to_numpy(dtype=float)
    estimator = representative_estimator(model_type, OD_KIND)
    indices = np.arange(len(y))
    train_idx, test_idx = train_test_split(indices, test_size=0.2, random_state=RANDOM_STATE)
    rng = np.random.default_rng(RANDOM_STATE)
    scores = np.empty(N_PERMUTATIONS, dtype=float)

    for i in range(N_PERMUTATIONS):
        y_perm = rng.permutation(y)
        model = clone(estimator)
        if hasattr(model, "set_params") and "random_state" in model.get_params():
            model.set_params(random_state=RANDOM_STATE + i)
        model.fit(x[train_idx], y_perm[train_idx])
        scores[i] = r2_score(y_perm[test_idx], model.predict(x[test_idx]))
        if (i + 1) % 100 == 0:
            print(f"Permutation {i + 1}/{N_PERMUTATIONS}: R2={scores[i]:.3f}", flush=True)

    pd.DataFrame({"Permutation": np.arange(1, N_PERMUTATIONS + 1), "R2": scores}).to_csv(cache_path, index=False)
    return scores


def plot_permutation_null(ax, null_scores: np.ndarray, observed_r2: float) -> None:
    bins = np.linspace(
        min(float(null_scores.min()), observed_r2) - 0.04,
        max(float(null_scores.max()), observed_r2) + 0.04,
        46,
    )
    counts, bin_edges, _ = ax.hist(
        null_scores,
        bins=bins,
        density=False,
        color="#C9C9C9",
        edgecolor="white",
        linewidth=0.55,
        alpha=0.95,
    )

    try:
        kde = stats.gaussian_kde(null_scores)
        x_grid = np.linspace(bins.min(), bins.max(), 400)
        bin_width = float(np.mean(np.diff(bin_edges)))
        ax.plot(x_grid, kde(x_grid) * len(null_scores) * bin_width, color="#7A7A7A", linewidth=2.1)
    except Exception:
        pass

    p_value = (np.sum(null_scores >= observed_r2) + 1) / (len(null_scores) + 1)
    ax.axvline(observed_r2, color=RED, linestyle="--", linewidth=2.6)
    ax.text(
        0.92,
        0.98,
        f"Observed OOF $R^2$ = {observed_r2:.2f}\n$p < 0.001$" if p_value < 0.001 else f"Observed OOF $R^2$ = {observed_r2:.2f}\n$p = {p_value:.3f}$",
        transform=ax.transAxes,
        ha="right",
        va="top",
        fontsize=fs(9),
        color=RED,
        fontweight="bold",
    )
    ax.set_xlabel("Null-model $R^2$", fontsize=fs(11), fontweight="bold", color=TEXT)
    ax.set_ylabel("Frequency", fontsize=fs(11), fontweight="bold", color=TEXT)
    style_axes(ax)


def save_single_manifold(df: pd.DataFrame, embedding: np.ndarray, method: str) -> None:
    fig, ax = plt.subplots(figsize=(5.6, 4.8), dpi=220)
    fig.patch.set_alpha(0)
    plot_manifold(ax, df, embedding, method)
    fig.tight_layout()
    svg = OUTPUT_DIR / f"topology_emission_manifold_{method.lower()}_{OD_KIND}.svg"
    fig.savefig(svg, bbox_inches="tight", transparent=True)
    fig.savefig(svg.with_suffix(".png"), dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved: {svg}")


def save_single_fidelity(pred_df: pd.DataFrame, model_type: str) -> None:
    fig = plt.figure(figsize=(849.868516 / 72, 370.820734 / 72), dpi=220)
    fig.patch.set_alpha(0)
    # Match the exported Figure 2a page and left axis, without stretching text or markers.
    fig.subplots_adjust(left=63.408516 / 849.868516, right=1 - 7.2 / 849.868516, bottom=0.132, top=0.981)
    gs = GridSpec(2, 2, figure=fig, width_ratios=[8, 1], height_ratios=[0.82, 4.0], hspace=0.04, wspace=0.04)
    ax_hist_x = fig.add_subplot(gs[0, 0])
    ax_scatter = fig.add_subplot(gs[1, 0])
    ax_hist_y = fig.add_subplot(gs[1, 1])
    plot_fidelity(ax_scatter, ax_hist_x, ax_hist_y, pred_df)
    ax_scatter.set_aspect("auto")
    svg = OUTPUT_DIR / f"prediction_fidelity_topological_residuals_{model_type}_{OD_KIND}.svg"
    fig.savefig(svg, transparent=True)
    fig.savefig(svg.with_suffix(".png"), dpi=180, facecolor="white")
    plt.close(fig)
    print(f"Saved: {svg}")


def save_single_permutation(null_scores: np.ndarray, observed_r2: float, model_type: str) -> None:
    fig, ax = plt.subplots(figsize=(6.0, 4.8), dpi=220)
    fig.patch.set_alpha(0)
    plot_permutation_null(ax, null_scores, observed_r2)
    fig.tight_layout()
    svg = OUTPUT_DIR / f"permutation_null_model_distribution_{model_type}_{OD_KIND}.svg"
    fig.savefig(svg, bbox_inches="tight", transparent=True)
    fig.savefig(svg.with_suffix(".png"), dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved: {svg}")


def save_combined(
    df: pd.DataFrame,
    embedding: np.ndarray,
    method: str,
    pred_df: pd.DataFrame,
    model_type: str,
    null_scores: np.ndarray,
    observed_r2: float,
) -> None:
    fig = plt.figure(figsize=(20.8, 5.6), dpi=220)
    fig.patch.set_alpha(0)
    outer = GridSpec(1, 3, figure=fig, width_ratios=[1.0, 1.02, 1.0], wspace=0.54)
    ax_manifold = fig.add_subplot(outer[0, 0])
    plot_manifold(ax_manifold, df, embedding, method)

    right = GridSpecFromSubplotSpec(
        2,
        2,
        subplot_spec=outer[0, 1],
        width_ratios=[4.0, 0.82],
        height_ratios=[0.82, 4.0],
        hspace=0.04,
        wspace=0.04,
    )
    ax_hist_x = fig.add_subplot(right[0, 0])
    ax_scatter = fig.add_subplot(right[1, 0])
    ax_hist_y = fig.add_subplot(right[1, 1])
    plot_fidelity(ax_scatter, ax_hist_x, ax_hist_y, pred_df)

    ax_null = fig.add_subplot(outer[0, 2])
    plot_permutation_null(ax_null, null_scores, observed_r2)

    svg = OUTPUT_DIR / f"topology_emission_mapping_fidelity_permutation_{method.lower()}_{model_type}_{OD_KIND}.svg"
    fig.savefig(svg, bbox_inches="tight", transparent=True)
    fig.savefig(svg.with_suffix(".png"), dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved: {svg}")


def main() -> None:
    df = load_city_frame()
    pred_df, model_type = prediction_frame(df)
    save_single_fidelity(pred_df, model_type)


if __name__ == "__main__":
    main()
