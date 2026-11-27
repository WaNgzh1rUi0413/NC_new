import argparse
import re
from pathlib import Path
from itertools import combinations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

try:
    from scipy import stats
except ImportError:  # pragma: no cover - plotting still works without stars.
    stats = None


matplotlib.rcParams["font.family"] = "Arial"
matplotlib.rcParams["font.serif"] = "Arial"
matplotlib.rcParams["axes.labelweight"] = "bold"
matplotlib.rcParams["axes.titleweight"] = "bold"
matplotlib.rcParams["svg.fonttype"] = "path"


SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent
OUTPUT_DIR = ROOT_DIR / "output"
FIGURE_DIR = ROOT_DIR / "figures" / "submission_check" / "Figure2a"
FIGURE_DIR.mkdir(parents=True, exist_ok=True)

METRIC_FILE_PATTERN = "metrics_test_results_part_features_new_*_10_features_new_traffic_assignment_normalized.csv"
Y_METRIC = "RMSE_Normalized"
X_LABEL = "Intensity"
Y_LABELS = {
    "R2": "R2",
    "MSE": "MSE",
    "RMSE": "RMSE",
    "MAE": "MAE",
    "MSE_Normalized": "MSE",
    "RMSE_Normalized": "RMSE",
    "MAE_Normalized": "MAE",
}
AXIS_LABEL_SIZE = 18
LEGEND_FONT_SIZE = 10.5
NON_METRIC_COLUMNS = {
    "Kind",
    "Random_State",
    "Model_Type",
    "Is_Ensemble",
    "Target_Range",
}
DEFAULT_ALL_METRICS = ["R2", "MSE_Normalized", "RMSE_Normalized", "MAE_Normalized"]
SHOW_SIGNIFICANCE = True
PAIRWISE_ALPHA = 0.05
SCENARIOS = ["OD", "2OD", "3OD", "4OD", "5OD", "6OD", "7OD", "8OD", "9OD", "10OD"]
MODELS = ["xgboost", "lightgbm", "random_forest", "catboost"]
MODEL_LABELS = {
    "xgboost": "XGBoost",
    "lightgbm": "LightGBM",
    "random_forest": "Random Forest",
    "catboost": "CatBoost",
}
PALETTE = {
    "xgboost": "#7497B8",
    "lightgbm": "#9E89B5",
    "random_forest": "#BD8593",
    "catboost": "#729E91",
}
FILL_PALETTE = {
    "xgboost": "#B7D1E6",
    "lightgbm": "#D2C2E3",
    "random_forest": "#EDC2C8",
    "catboost": "#BADBCD",
}


def load_metric_results(metric: str) -> pd.DataFrame:
    files = sorted(
        (path for path in OUTPUT_DIR.glob(METRIC_FILE_PATTERN) if "_all_" not in path.name),
        key=lambda p: scenario_sort_key(p.name),
    )
    if not files:
        raise FileNotFoundError(
            f"No normalized metric files found in {OUTPUT_DIR}. "
            "Run visualizers/normalized_metrics_from_scalers.py first."
        )

    df = pd.concat((pd.read_csv(path) for path in files), ignore_index=True)
    missing = {"Kind", "Random_State", "Model_Type", metric} - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")

    df = df[df["Model_Type"].isin(MODELS)].copy()
    df["Kind"] = pd.Categorical(df["Kind"], categories=SCENARIOS, ordered=True)
    df["Model_Type"] = pd.Categorical(df["Model_Type"], categories=MODELS, ordered=True)
    return df.dropna(subset=["Kind", "Model_Type", metric])


def available_metrics(df: pd.DataFrame) -> list[str]:
    metrics = []
    for column in df.columns:
        if column in NON_METRIC_COLUMNS:
            continue
        if pd.api.types.is_numeric_dtype(df[column]):
            metrics.append(column)
    return metrics


def metric_slug(metric: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", metric.lower()).strip("_")


def metric_label(metric: str) -> str:
    return Y_LABELS.get(metric, metric.replace("_Normalized", "").replace("_", " ").lower())


def scenario_sort_key(name: str) -> int:
    for idx, scenario in enumerate(SCENARIOS):
        marker = f"_{scenario}_10_features"
        if marker in name:
            return idx
    return len(SCENARIOS)


def scenario_is_significant(df: pd.DataFrame, scenario: str, metric: str, alpha: float = 0.05) -> bool:
    if stats is None:
        return False

    wide = (
        df[df["Kind"] == scenario]
        .pivot_table(index="Random_State", columns="Model_Type", values=metric, observed=False)
        .reindex(columns=MODELS)
        .dropna()
    )
    if len(wide) < 3:
        return False

    _, p_value = stats.friedmanchisquare(*(wide[model].to_numpy() for model in MODELS))
    return p_value < alpha


def holm_adjust(p_values: list[float]) -> list[float]:
    n = len(p_values)
    indexed = sorted(enumerate(p_values), key=lambda item: item[1])
    adjusted = [1.0] * n
    running_max = 0.0

    for rank, (idx, p_value) in enumerate(indexed):
        corrected = min((n - rank) * p_value, 1.0)
        running_max = max(running_max, corrected)
        adjusted[idx] = running_max

    return adjusted


def p_to_stars(p_value: float) -> str:
    if p_value < 0.001:
        return "***"
    if p_value < 0.01:
        return "**"
    if p_value < 0.05:
        return "*"
    return ""


def compute_pairwise_tests(df: pd.DataFrame, metric: str) -> pd.DataFrame:
    rows = []
    for scenario in SCENARIOS:
        wide = (
            df[df["Kind"] == scenario]
            .pivot_table(index="Random_State", columns="Model_Type", values=metric, observed=False)
            .reindex(columns=MODELS)
            .dropna()
        )
        scenario_rows = []
        for model_a, model_b in combinations(MODELS, 2):
            if stats is None or len(wide) < 3:
                statistic = np.nan
                p_value = np.nan
            else:
                diff = wide[model_a].to_numpy() - wide[model_b].to_numpy()
                if np.allclose(diff, 0):
                    statistic = 0.0
                    p_value = 1.0
                else:
                    statistic, p_value = stats.wilcoxon(
                        wide[model_a].to_numpy(),
                        wide[model_b].to_numpy(),
                        alternative="two-sided",
                    )

            scenario_rows.append(
                {
                    "Kind": scenario,
                    "Metric": metric,
                    "Model_A": model_a,
                    "Model_B": model_b,
                    "N": len(wide),
                    "Statistic": statistic,
                    "P_Value": p_value,
                }
            )

        valid_p = [row["P_Value"] for row in scenario_rows if not pd.isna(row["P_Value"])]
        adjusted = holm_adjust(valid_p) if valid_p else []
        adjusted_iter = iter(adjusted)
        for row in scenario_rows:
            row["P_Adjusted_Holm"] = next(adjusted_iter) if not pd.isna(row["P_Value"]) else np.nan
            row["Significance"] = p_to_stars(row["P_Adjusted_Holm"]) if not pd.isna(row["P_Adjusted_Holm"]) else ""
        rows.extend(scenario_rows)

    return pd.DataFrame(rows)


def add_significance_bar(
    ax,
    x_left: float,
    x_right: float,
    y: float,
    height: float,
    label: str,
) -> None:
    ax.plot(
        [x_left, x_left, x_right, x_right],
        [y, y + height, y + height, y],
        color="#222222",
        linewidth=0.8,
        clip_on=False,
    )
    ax.text(
        (x_left + x_right) / 2,
        y + height * 1.9,
        label,
        ha="center",
        va="bottom",
        fontsize=12,
        fontweight="bold",
        color="#111111",
        clip_on=False,
    )


def plot_metric_boxplot(df: pd.DataFrame, metric: str) -> tuple[Path, Path]:
    fig, ax = plt.subplots(figsize=(11.8, 3.2))
    fig.patch.set_alpha(0)

    group_centers = np.arange(len(SCENARIOS), dtype=float)
    offsets = np.linspace(-0.27, 0.27, len(MODELS))
    box_width = 0.15

    for model_idx, model in enumerate(MODELS):
        positions = group_centers + offsets[model_idx]
        data = [
            df[(df["Kind"] == scenario) & (df["Model_Type"] == model)][metric].to_numpy()
            for scenario in SCENARIOS
        ]
        bp = ax.boxplot(
            data,
            positions=positions,
            widths=box_width,
            patch_artist=True,
            manage_ticks=False,
            showfliers=True,
            medianprops={"color": "#222222", "linewidth": 1.1},
            whiskerprops={"color": "#383838", "linewidth": 1.0},
            capprops={"color": "#383838", "linewidth": 1.0},
            boxprops={"edgecolor": PALETTE[model], "linewidth": 1.0},
            flierprops={
                "marker": ".",
                "markersize": 2.0,
                "markerfacecolor": PALETTE[model],
                "markeredgecolor": PALETTE[model],
                "alpha": 0.75,
            },
        )
        for patch in bp["boxes"]:
            patch.set_facecolor(FILL_PALETTE[model])
            patch.set_edgecolor(PALETTE[model])
            patch.set_alpha(1.0)

    y_min = float(df[metric].min())
    y_max = float(df[metric].max())
    y_range = y_max - y_min
    if y_range == 0:
        y_range = max(abs(y_max), 1.0) * 0.1
    bar_height = y_range * 0.016
    base_pad = y_range * 0.075
    bar_step = y_range * 0.07
    slug = metric_slug(metric)
    pairwise = compute_pairwise_tests(df, metric)
    pairwise_path = FIGURE_DIR / f"model_{slug}_pairwise_wilcoxon.csv"
    pairwise.to_csv(pairwise_path, index=False)
    significant_counts = []

    for idx, scenario in enumerate(SCENARIOS):
        scenario_pairs = pairwise[
            (pairwise["Kind"] == scenario)
            & (pairwise["P_Adjusted_Holm"] < PAIRWISE_ALPHA)
            & (pairwise["Significance"] != "")
        ].copy()
        if not scenario_pairs.empty:
            scenario_pairs["Span"] = scenario_pairs.apply(
                lambda row: abs(MODELS.index(row["Model_A"]) - MODELS.index(row["Model_B"])),
                axis=1,
            )
            scenario_pairs = scenario_pairs.sort_values(["Span", "P_Adjusted_Holm"], ascending=[True, True])
        significant_counts.append(len(scenario_pairs))

        if SHOW_SIGNIFICANCE:
            scenario_max = df[df["Kind"] == scenario][metric].max()
            pair_level = 0
            used_levels: list[tuple[float, float, int]] = []
            for _, row in scenario_pairs.iterrows():
                left_model_idx = MODELS.index(row["Model_A"])
                right_model_idx = MODELS.index(row["Model_B"])
                x_left = group_centers[idx] + offsets[left_model_idx]
                x_right = group_centers[idx] + offsets[right_model_idx]

                pair_level = 0
                while any(
                    pair_level == level and not (x_right < used_left or x_left > used_right)
                    for used_left, used_right, level in used_levels
                ):
                    pair_level += 1
                used_levels.append((x_left, x_right, pair_level))

                add_significance_bar(
                    ax,
                    x_left,
                    x_right,
                    scenario_max + base_pad + pair_level * bar_step,
                    bar_height,
                    row["Significance"],
                )

    ax.set_xlim(-0.65, len(SCENARIOS) - 0.35)
    max_stack = max(significant_counts) if SHOW_SIGNIFICANCE and significant_counts else 0
    lower_pad = y_range * 0.08
    upper_pad = y_range * (0.22 + 0.07 * max_stack)
    y_lower = max(0, y_min - lower_pad) if y_min >= 0 else y_min - lower_pad
    ax.set_ylim(y_lower, y_max + upper_pad)
    ax.set_xticks(group_centers)
    ax.set_xticklabels(SCENARIOS, fontsize=15)
    ax.set_xlabel(X_LABEL, fontsize=AXIS_LABEL_SIZE, fontweight="bold")
    ax.set_ylabel(metric_label(metric), fontsize=AXIS_LABEL_SIZE, fontweight="bold")
    ax.tick_params(axis="both", which="major", labelsize=13.5, width=2.0, length=6)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_linewidth(2.0)
    ax.spines["bottom"].set_linewidth(2.0)

    handles = [
        plt.Line2D(
            [0],
            [0],
            marker="s",
            markersize=7,
            linestyle="",
            markerfacecolor=FILL_PALETTE[model],
            markeredgecolor=PALETTE[model],
            markeredgewidth=1.1,
            label=MODEL_LABELS[model],
        )
        for model in MODELS
    ]
    ax.legend(
        handles=handles,
        loc="upper left",
        bbox_to_anchor=(0.02, 0.98),
        frameon=False,
        fontsize=LEGEND_FONT_SIZE,
        handlelength=0.8,
        handletextpad=0.35,
        borderpad=0.15,
        borderaxespad=0.0,
    )

    plt.tight_layout(pad=0.7)
    svg_path = FIGURE_DIR / f"model_{slug}_boxplot_by_scenario.svg"
    fig.savefig(svg_path, format="svg", dpi=700, transparent=True, bbox_inches="tight")
    fig.savefig(svg_path.with_suffix(".png"), dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return svg_path, pairwise_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Plot grouped model metric boxplots by OD intensity.")
    parser.add_argument("--metric", default=Y_METRIC, help="Metric column to plot.")
    parser.add_argument("--all-metrics", action="store_true", help="Plot every numeric metric column in the table.")
    args = parser.parse_args()

    base_df = load_metric_results(args.metric)
    if args.all_metrics:
        metrics = [metric for metric in DEFAULT_ALL_METRICS if metric in base_df.columns]
    else:
        metrics = [args.metric]
    for metric in metrics:
        if metric not in base_df.columns:
            raise ValueError(f"Metric '{metric}' not found. Available metrics: {available_metrics(base_df)}")
        df = base_df.dropna(subset=[metric]).copy()
        svg_path, pairwise_path = plot_metric_boxplot(df, metric)
        print(f"Saved: {svg_path}")
        print(f"Saved: {pairwise_path}")


if __name__ == "__main__":
    main()
