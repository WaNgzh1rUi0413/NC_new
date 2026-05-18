import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib
import matplotlib as mpl
from pathlib import Path
from matplotlib.ticker import MaxNLocator
# 全局字体设置为常规
mpl.rcParams['font.weight']        = 'regular'
mpl.rcParams['axes.titleweight']   = 'regular'
mpl.rcParams['axes.labelweight']   = 'regular'
matplotlib.rcParams['font.family'] = 'Calibri'
matplotlib.rcParams['font.serif'] = 'Calibri'


script_dir = Path(__file__).resolve().parent
folder_path = (script_dir / ".." / "output").resolve()

files = list(folder_path.glob("metrics_test_results_part_features_new_*_10_features_new_traffic_assignment.csv"))
if not files:
    raise FileNotFoundError(f"No metric files found in {folder_path}")

dfs = [pd.read_csv(f) for f in files]

df = pd.concat(dfs, ignore_index=True)

df = df[df['Model_Type'] != 'ensemble']
def summarize_metrics(df: pd.DataFrame) -> pd.DataFrame:
    df_summary = (
        df.groupby(['Kind', 'Model_Type'], as_index=False)
        .agg({
            'MSE': 'mean',
            'RMSE': 'mean',
            'R2': 'mean',
            'MAE': 'mean'
        })
        [['Kind', 'Model_Type', 'MSE', 'RMSE', 'R2', 'MAE']]
    )
    return df_summary
df = summarize_metrics(df)

KINDS = ['MSE', 'MAE', 'RMSE', 'R2']
ORDERED_KINDS = ['OD', '2OD', '3OD', '4OD', '5OD', '6OD', '7OD', '8OD', '9OD', '10OD']
PALETTE = ['#8FB4DC', '#FFC839', '#F5867F', '#70CDBE', '#C2B1D7', '#F58E87']


def build_wide(df_summary: pd.DataFrame, metric: str) -> pd.DataFrame:
    df_wide = df_summary.pivot(index='Model_Type', columns='Kind', values=metric)
    return df_wide[ORDERED_KINDS]


def plot_radar(ax, df_metric: pd.DataFrame, title: str, margin_ratio: float = 0.15):
    labels = df_metric.columns.tolist()
    n = len(labels)
    theta = np.linspace(0, 2 * np.pi, n, endpoint=False)
    theta = np.concatenate((theta, [theta[0]]))

    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)

    min_r, max_r = df_metric.values.min(), df_metric.values.max()
    margin = (max_r - min_r) * margin_ratio
    ax.set_ylim(min_r - margin, max_r + margin)

    for i, model in enumerate(df_metric.index):
        vals = df_metric.loc[model].tolist()
        vals += [vals[0]]
        color = PALETTE[i % len(PALETTE)]
        ax.plot(theta, vals, label=model, linewidth=1.6, marker='o', markersize=3.5, color=color)
        ax.fill(theta, vals, alpha=0.12, color=color)

    yticks = np.linspace(min_r, max_r, 4)
    ax.set_yticks(yticks)
    ax.set_yticklabels([f"{v:.2E}" for v in yticks], fontsize=18, fontweight='bold')
    ax.set_xticks(theta[:-1])
    ax.set_xticklabels(labels, fontsize=18, fontweight='bold')
    ax.set_title(title, fontsize=18, pad=8, fontweight='bold')
    ax.grid(color='#D9D9D9', linewidth=0.6)
    ax.spines['polar'].set_color('#B5B5B5')


fig, axes = plt.subplots(1, 4, figsize=(14, 3.6), subplot_kw={'projection': 'polar'})
fig.patch.set_alpha(0)
axes = axes.flatten()

handles = None
labels = None
for idx, metric in enumerate(KINDS):
    df_wide = build_wide(df, metric)
    plot_radar(axes[idx], df_wide, metric)
    if handles is None:
        handles, labels = axes[idx].get_legend_handles_labels()

pretty_labels = [label.replace('_', ' ').title() for label in labels]
pretty_labels = [lbl.replace('Xgboost', 'XGBoost') for lbl in pretty_labels]
legend = fig.legend(handles, pretty_labels, loc='lower center', ncol=min(4, len(pretty_labels)), frameon=False, fontsize=18)
for text in legend.get_texts():
    text.set_fontweight('bold')
plt.tight_layout(rect=(0, 0.12, 1, 1))
plt.savefig('figures/Model_performance_radar.svg', format='svg', dpi=700, transparent=True)
plt.show()
