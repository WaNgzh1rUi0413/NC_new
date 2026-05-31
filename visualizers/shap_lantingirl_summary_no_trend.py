from __future__ import annotations

import glob
import os
import pickle
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

from shap_interaction_utils import DISPLAY_NAMES, FEATURE_COLUMNS, best_model_type


plt.rcParams["font.family"] = "Arial"
plt.rcParams["font.sans-serif"] = ["Arial"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["font.size"] = 11

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = next((PROJECT_ROOT / "data").glob("*0307.xlsx"))
OUTPUT_DIR = PROJECT_ROOT / "figures" / "shap_lantingirl"

OD_KIND = os.environ.get("SHAP_OD_KIND", "10OD")
MODEL_TYPE = os.environ.get("SHAP_MODEL_TYPE", "best")  # best / xgboost / random_forest
MAX_MODELS = os.environ.get("SHAP_MAX_MODELS", "all")
OD_RANGE = list(range(1, 11))
PINK = "#C184A3"
BLUE = "#82B8D5"
LAVENDER = "#9B98C9"
GRID = "#D9D9D9"
TEXT_DARK = "#333333"
BG = "white"
AXIS_FONT_SIZE = 14
TREND_COLORS = ["#82B8D5", "#9B98C9", "#B88CB6", "#C184A3"]


def resolved_model_type() -> str:
    return best_model_type(OD_KIND) if MODEL_TYPE == "best" else MODEL_TYPE


def model_seed(path: str) -> int:
    name = Path(path).name
    parts = name.split("_")
    for part in parts:
        if part.isdigit():
            return int(part)
    return 10**9


def load_models(model_type: str) -> list:
    pattern = PROJECT_ROOT / "all_models" / f"{model_type}_model_*_{OD_KIND}_10_features_*traffic_assignment.pkl"
    paths = sorted(glob.glob(str(pattern)), key=model_seed)
    if not paths:
        raise FileNotFoundError(f"No model files found for {pattern}")
    if MAX_MODELS != "all":
        paths = paths[: int(MAX_MODELS)]
    return [joblib.load(path) for path in paths]


def load_scaled_features() -> pd.DataFrame:
    df = pd.read_excel(DATA_FILE, sheet_name="Sheet3")
    x_scaler_path = PROJECT_ROOT / "scalers" / f"X_scaler_{OD_KIND}_10_features_new_traffic_assignment.pkl"
    with x_scaler_path.open("rb") as f:
        x_scaler = pickle.load(f)
    return pd.DataFrame(x_scaler.transform(df[FEATURE_COLUMNS]), columns=FEATURE_COLUMNS)


def compute_shap_values(model_type: str, x_scaled: pd.DataFrame) -> np.ndarray:
    import shap

    values = []
    for model in load_models(model_type):
        explainer = shap.TreeExplainer(model)
        shap_values = explainer.shap_values(x_scaled)
        if isinstance(shap_values, list):
            shap_values = shap_values[0]
        values.append(np.asarray(shap_values, dtype=float))
    return np.mean(np.stack(values, axis=0), axis=0)


def od_shap_path(od: int) -> Path:
    name = "shap_values_OD.csv" if od == 1 else f"shap_values_{od}OD.csv"
    return PROJECT_ROOT / "output" / name


def load_od_importance_table() -> tuple[pd.DataFrame, pd.DataFrame]:
    rows = []
    for od in OD_RANGE:
        path = od_shap_path(od)
        if not path.exists():
            raise FileNotFoundError(f"Missing SHAP importance file: {path}")
        df = pd.read_csv(path)
        if not {"feature", "mean_abs_shap"}.issubset(df.columns):
            raise ValueError(f"Missing required columns in {path}")
        df = df[["feature", "mean_abs_shap"]].copy()
        total = df["mean_abs_shap"].sum()
        df["importance_pct"] = df["mean_abs_shap"] / total * 100 if total > 0 else 0
        df["od"] = od
        rows.append(df)

    od_table = pd.concat(rows, ignore_index=True)
    summary = (
        od_table.groupby("feature", as_index=False)
        .agg(
            mean_abs_shap=("mean_abs_shap", "mean"),
            std_abs_shap=("mean_abs_shap", "std"),
            mean_importance_pct=("importance_pct", "mean"),
            std_importance_pct=("importance_pct", "std"),
        )
        .fillna(0)
        .sort_values("mean_abs_shap", ascending=False)
    )
    return summary, od_table


def load_importance_table(shap_values: np.ndarray) -> pd.DataFrame:
    path = PROJECT_ROOT / "output" / f"shap_values_{OD_KIND}.csv"
    if path.exists():
        importance = pd.read_csv(path)
        if {"feature", "mean_abs_shap"}.issubset(importance.columns):
            return importance[["feature", "mean_abs_shap"]].copy()

    return pd.DataFrame(
        {
            "feature": FEATURE_COLUMNS,
            "mean_abs_shap": np.mean(np.abs(shap_values), axis=0),
        }
    ).sort_values("mean_abs_shap", ascending=False)


def feature_colors(features: list[str]) -> list[str]:
    colors = []
    for idx, feature in enumerate(features):
        if feature in {"Average capacity", "Density", "Average degree", "Average speed limit"}:
            colors.append(PINK)
        elif feature in {"Clustering coefficient"}:
            colors.append(LAVENDER)
        else:
            colors.append(BLUE)
    return colors


def apply_arial(ax) -> None:
    for item in [ax.title, ax.xaxis.label, ax.yaxis.label, *ax.get_xticklabels(), *ax.get_yticklabels()]:
        item.set_fontfamily("Arial")
    for text in ax.texts:
        text.set_fontfamily("Arial")


def apply_arial_to_figure(fig) -> None:
    for text in fig.findobj(matplotlib.text.Text):
        text.set_fontfamily("Arial")


def display_name(feature: str) -> str:
    return DISPLAY_NAMES.get(feature, feature)


def draw_bar_panel(ax, importance: pd.DataFrame, ordered_features: list[str]) -> None:
    importance = importance.set_index("feature").loc[ordered_features].reset_index()
    y = np.arange(len(importance))
    values = importance["mean_abs_shap"].to_numpy(dtype=float)
    errors = importance["std_abs_shap"].to_numpy(dtype=float) if "std_abs_shap" in importance else np.zeros_like(values)
    colors = feature_colors(ordered_features)
    raw_axis_max = max(values + errors)
    axis_max = min(np.ceil(raw_axis_max * 200) / 200, 0.075)

    ax.barh(y, -values, color=colors, height=0.70, edgecolor="none")
    ax.errorbar(
        -values,
        y,
        xerr=errors,
        fmt="none",
        ecolor="#777777",
        elinewidth=1.0,
        capsize=2.5,
        capthick=1.0,
        zorder=3,
    )
    ax.axvline(0, color="#8A8A8A", linewidth=1.8)
    ax.set_ylim(-0.6, len(y) - 0.4)
    ax.invert_yaxis()
    ax.set_yticks([])
    ax.set_xlim(-axis_max, 0)
    ax.set_facecolor(BG)
    ax.grid(False)
    for name, spine in ax.spines.items():
        spine.set_visible(name == "bottom")
        spine.set_color(TEXT_DARK)
        spine.set_linewidth(1.0)

    label_anchor_x = -axis_max * 0.01
    for rank, (yi, feature, value) in enumerate(zip(y, ordered_features, values)):
        color = "white" if rank < 4 else TEXT_DARK
        ax.text(
            label_anchor_x,
            yi,
            display_name(feature),
            ha="right",
            va="center",
            color=color,
            fontsize=14,
        )

    ticks = np.arange(0.01, axis_max + 0.001, 0.01)
    ax.set_xticks(-ticks)
    ax.set_xticklabels([f"{tick:.02f}" for tick in ticks], fontsize=AXIS_FONT_SIZE, color=TEXT_DARK)
    ax.set_xlabel("Mean(|SHAP value|)", fontsize=AXIS_FONT_SIZE, color=TEXT_DARK, labelpad=10)
    ax.tick_params(axis="x", length=3, colors=TEXT_DARK, labelsize=AXIS_FONT_SIZE)

    inset = ax.inset_axes([-0.085, -0.035, 0.56, 0.875], projection="polar")
    total = values.sum()
    percentages = values / total * 100
    angles = np.linspace(0, 2 * np.pi, len(values), endpoint=False)
    width = 2 * np.pi / max(len(values), 1)
    inner_radius = max(percentages) * 0.25
    label_offset = max(percentages) * 0.20
    inset.set_theta_zero_location("N")
    inset.set_theta_direction(-1)
    for i, (angle, percentage) in enumerate(zip(angles, percentages)):
        inset.bar(
            angle,
            percentage,
            width=width * 0.90,
            bottom=inner_radius,
            align="edge",
            color=colors[i],
            edgecolor=BG,
            linewidth=0.6,
            alpha=0.96,
        )
        if percentage >= 5:
            inset.text(
                angle + width * 0.45,
                inner_radius + percentage + label_offset,
                f"{percentage:.1f}%",
                ha="center",
                va="center",
                fontsize=14.25,
                color=TEXT_DARK,
                fontfamily="Arial",
            )
    inset.set_axis_off()
    inset.set_ylim(0, inner_radius + max(percentages) * 1.48)
    apply_arial(ax)


def draw_beeswarm_panel(ax, shap_values: np.ndarray, x_scaled: pd.DataFrame, ordered_features: list[str]) -> None:
    import shap

    cmap = LinearSegmentedColormap.from_list("lantingirl", [BLUE, LAVENDER, PINK])
    feature_indices = [FEATURE_COLUMNS.index(feature) for feature in ordered_features]
    shap_ordered = shap_values[:, feature_indices]
    x_ordered = x_scaled[ordered_features]

    plt.sca(ax)
    shap.summary_plot(
        shap_ordered,
        x_ordered,
        feature_names=[display_name(feature) for feature in ordered_features],
        max_display=len(ordered_features),
        show=False,
        sort=False,
        color_bar=False,
        plot_size=None,
        cmap=cmap,
        alpha=0.95,
    )

    ax.axvline(0, color="#8A8A8A", linewidth=1.8, zorder=0)
    ax.set_facecolor(BG)
    ax.grid(axis="y", linestyle=":", linewidth=0.65, color=GRID)
    ax.set_yticklabels([])
    ax.set_ylabel("")
    ax.set_xlabel("SHAP value", fontsize=AXIS_FONT_SIZE, color=TEXT_DARK, labelpad=10)
    for name, spine in ax.spines.items():
        spine.set_visible(name == "bottom")
        spine.set_color(TEXT_DARK)
        spine.set_linewidth(1.0)
    ax.set_xlim(-0.17, 0.17)
    ticks = np.arange(-0.15, 0.151, 0.05)
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{tick:.2f}" for tick in ticks], fontsize=AXIS_FONT_SIZE, color=TEXT_DARK)
    ax.tick_params(axis="x", length=3, colors=TEXT_DARK, labelsize=AXIS_FONT_SIZE)
    apply_arial(ax)


def draw_od_trend_panel(ax, od_table: pd.DataFrame, top_features: list[str]) -> None:
    colors = TREND_COLORS[: len(top_features)]
    for feature, color in zip(top_features, colors):
        sub = od_table.loc[od_table["feature"] == feature].sort_values("od")
        ax.plot(
            sub["od"],
            sub["importance_pct"],
            color=color,
            marker="o",
            markersize=3.5,
            linewidth=1.6,
            label=display_name(feature),
        )

    ax.set_facecolor(BG)
    ax.grid(axis="y", linestyle=":", linewidth=0.7, color=GRID)
    ax.set_xlim(0.8, 10.2)
    ax.set_xticks(OD_RANGE)
    ax.set_xticklabels([f"{od}OD" for od in OD_RANGE], rotation=45, ha="right", fontsize=AXIS_FONT_SIZE, color=TEXT_DARK)
    ax.tick_params(axis="y", labelsize=AXIS_FONT_SIZE, colors=TEXT_DARK)
    ax.tick_params(axis="x", length=3, colors=TEXT_DARK, labelsize=AXIS_FONT_SIZE)
    ax.set_ylabel("Importance (%)", fontsize=AXIS_FONT_SIZE, color=TEXT_DARK, labelpad=6)
    ax.set_xlabel("Intensity", fontsize=AXIS_FONT_SIZE, color=TEXT_DARK, labelpad=7)
    ax.legend(
        loc="upper right",
        frameon=False,
        fontsize=8.5,
        handlelength=1.4,
        borderaxespad=0.2,
    )
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(TEXT_DARK)
    ax.spines["bottom"].set_color(TEXT_DARK)
    apply_arial(ax)


def main() -> None:
    model_type = resolved_model_type()
    x_scaled = load_scaled_features()
    shap_values = compute_shap_values(model_type, x_scaled)
    importance, od_table = load_od_importance_table()
    ordered_features = importance.sort_values("mean_abs_shap", ascending=False)["feature"].tolist()

    fig = plt.figure(figsize=(14.4, 4.96), dpi=220, facecolor=BG)
    gs = fig.add_gridspec(1, 2, width_ratios=[1.05, 1.40], wspace=0.07)
    ax_bar = fig.add_subplot(gs[0, 0])
    ax_swarm = fig.add_subplot(gs[0, 1])

    draw_bar_panel(ax_bar, importance, ordered_features)
    draw_beeswarm_panel(ax_swarm, shap_values, x_scaled, ordered_features)
    apply_arial_to_figure(fig)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_png = OUTPUT_DIR / f"shap_lantingirl_summary_no_trend_{model_type}_1-10OD.png"
    output_svg = OUTPUT_DIR / f"shap_lantingirl_summary_no_trend_{model_type}_1-10OD.svg"
    fig.savefig(output_png, bbox_inches="tight", transparent=True)
    fig.savefig(output_svg, bbox_inches="tight", transparent=True)
    plt.close(fig)

    print(f"Model: {model_type}")
    print(f"Saved: {output_png}")
    print(f"Saved: {output_svg}")


if __name__ == "__main__":
    main()
