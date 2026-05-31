from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


plt.rcParams["font.family"] = "Arial"
plt.rcParams["font.sans-serif"] = ["Arial"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["font.weight"] = "regular"
plt.rcParams["axes.titleweight"] = "bold"
plt.rcParams["axes.labelweight"] = "bold"


SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent
OUTPUT_DIR = ROOT_DIR / "output"
FIGURE_DIR = ROOT_DIR / "figures"
FIGURE_DIR.mkdir(exist_ok=True)

METRIC_PATTERN = "metrics_test_results_part_features_new_*_10_features_new_traffic_assignment_normalized.csv"
SCENARIOS = ["OD", "2OD", "3OD", "4OD", "5OD", "6OD", "7OD", "8OD", "9OD", "10OD"]
MODEL_ORDER = ["xgboost", "lightgbm", "random_forest", "catboost"]
MODEL_LABELS = {
    "xgboost": "XGBoost",
    "lightgbm": "LightGBM",
    "random_forest": "Random Forest",
    "catboost": "CatBoost",
}
METRICS = [
    ("MSE_Normalized", "MSE"),
    ("MAE_Normalized", "MAE"),
    ("RMSE_Normalized", "RMSE"),
    ("R2", "R2"),
]
PALETTE = {
    "xgboost": "#4E79A7",
    "lightgbm": "#F2BE3E",
    "random_forest": "#E15759",
    "catboost": "#59AFA8",
}
GRID_COLOR = "#D0D0D0"
TEXT_COLOR = "#202020"


def scenario_sort_key(path: Path) -> int:
    for idx, scenario in enumerate(SCENARIOS):
        if f"_{scenario}_10_features" in path.name:
            return idx
    return len(SCENARIOS)


def load_metrics() -> pd.DataFrame:
    files = sorted(
        (path for path in OUTPUT_DIR.glob(METRIC_PATTERN) if "_all_" not in path.name),
        key=scenario_sort_key,
    )
    if not files:
        raise FileNotFoundError(
            f"No normalized metric files found in {OUTPUT_DIR}. "
            "Run visualizers/normalized_metrics_from_scalers.py first."
        )

    df = pd.concat((pd.read_csv(path) for path in files), ignore_index=True)
    required = {"Kind", "Model_Type", *(metric for metric, _ in METRICS)}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")

    df = df[df["Model_Type"].isin(MODEL_ORDER)].copy()
    df["Kind"] = pd.Categorical(df["Kind"], categories=SCENARIOS, ordered=True)
    df["Model_Type"] = pd.Categorical(df["Model_Type"], categories=MODEL_ORDER, ordered=True)
    return df.dropna(subset=["Kind", "Model_Type"])


def summarize_metrics(df: pd.DataFrame) -> pd.DataFrame:
    agg_map = {metric: "mean" for metric, _ in METRICS}
    return df.groupby(["Kind", "Model_Type"], as_index=False, observed=False).agg(agg_map)


def build_wide(df_summary: pd.DataFrame, metric: str) -> pd.DataFrame:
    wide = df_summary.pivot(index="Model_Type", columns="Kind", values=metric)
    return wide.reindex(index=MODEL_ORDER, columns=SCENARIOS)


def radial_tick_labels(values: np.ndarray, metric: str) -> list[str]:
    if metric == "R2":
        return [f"{value:.2f}" for value in values]
    return [f"{value:.3f}" for value in values]


def plot_radar(ax, df_metric: pd.DataFrame, metric: str, title: str) -> None:
    labels = df_metric.columns.tolist()
    n_labels = len(labels)
    theta = np.linspace(0, 2 * np.pi, n_labels, endpoint=False)
    theta_closed = np.concatenate([theta, [theta[0]]])

    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)
    ax.set_facecolor("white")

    values = df_metric.to_numpy(dtype=float)
    min_r = float(np.nanmin(values))
    max_r = float(np.nanmax(values))
    span = max(max_r - min_r, 1e-9)
    pad = span * 0.18
    lower = max(0.0, min_r - pad) if min_r >= 0 else min_r - pad
    upper = max_r + pad
    ax.set_ylim(lower, upper)

    for model in MODEL_ORDER:
        vals = df_metric.loc[model].to_numpy(dtype=float)
        vals = np.concatenate([vals, [vals[0]]])
        color = PALETTE[model]
        ax.plot(
            theta_closed,
            vals,
            label=MODEL_LABELS[model],
            linewidth=2.1,
            marker="o",
            markersize=4.2,
            markerfacecolor="white",
            markeredgewidth=1.4,
            color=color,
            solid_capstyle="round",
        )
        ax.fill(theta_closed, vals, color=color, alpha=0.055)

    yticks = np.linspace(lower, upper, 4)
    ax.set_yticks(yticks)
    ax.set_yticklabels(radial_tick_labels(yticks, metric), fontsize=8, color=TEXT_COLOR)
    ax.set_rlabel_position(90)
    ax.set_xticks(theta)
    ax.set_xticklabels(labels, fontsize=9, fontweight="bold", color=TEXT_COLOR)
    ax.set_title(title, fontsize=12, fontweight="bold", color=TEXT_COLOR, pad=12)
    ax.grid(color=GRID_COLOR, linewidth=0.8, linestyle="-", alpha=0.9)
    ax.spines["polar"].set_color("#404040")
    ax.spines["polar"].set_linewidth(1.1)


def main() -> None:
    df = summarize_metrics(load_metrics())

    fig, axes = plt.subplots(1, 4, figsize=(15.2, 3.7), subplot_kw={"projection": "polar"}, dpi=220)
    fig.patch.set_alpha(0)
    axes = axes.ravel()

    handles = labels = None
    for ax, (metric, label) in zip(axes, METRICS):
        wide = build_wide(df, metric)
        plot_radar(ax, wide, metric, label)
        if handles is None:
            handles, labels = ax.get_legend_handles_labels()

    legend = fig.legend(
        handles,
        labels,
        loc="lower center",
        ncol=4,
        frameon=False,
        fontsize=10,
        handlelength=1.8,
        columnspacing=1.8,
    )
    for text in legend.get_texts():
        text.set_fontfamily("Arial")
        text.set_color(TEXT_COLOR)

    fig.tight_layout(rect=(0.0, 0.16, 1.0, 1.0), w_pad=1.4)
    output_svg = FIGURE_DIR / "model_performance_radar_normalized.svg"
    output_png = FIGURE_DIR / "model_performance_radar_normalized.png"
    summary_csv = FIGURE_DIR / "model_performance_radar_normalized_summary.csv"
    df.to_csv(summary_csv, index=False)
    fig.savefig(output_svg, format="svg", dpi=700, transparent=True, bbox_inches="tight")
    fig.savefig(output_png, format="png", dpi=700, transparent=True, bbox_inches="tight")
    plt.close(fig)

    print(f"Saved: {output_svg}")
    print(f"Saved: {output_png}")
    print(f"Saved: {summary_csv}")


if __name__ == "__main__":
    main()
