import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib
import matplotlib as mpl
from pathlib import Path
from matplotlib.ticker import MaxNLocator
# 全局字体设置为粗体
mpl.rcParams['font.weight']        = 'bold'
mpl.rcParams['axes.titleweight']   = 'bold'
mpl.rcParams['axes.labelweight']   = 'bold'
matplotlib.rcParams['font.family'] = 'Calibri'
matplotlib.rcParams['font.serif'] = 'Calibri'


folder_path = Path("../output")

files = folder_path.glob("metrics_test_results_part_features_new_*_10_features_new_traffic_assignment.csv")

dfs = [pd.read_csv(f) for f in files]

df = pd.concat(dfs, ignore_index=True)

df = df[df['Model_Type']!='ensemble']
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
kind = 'RMSE'
df_wide = df.pivot(index='Model_Type', columns='Kind', values=kind)
df_wide = df_wide[['OD','2OD','3OD','4OD','5OD','6OD','7OD','8OD','9OD','10OD']]
print(df_wide.mean(axis=0))
def plot_radar(df, margin_ratio=0.1):
    labels = df.columns.tolist()
    N = len(labels)
    theta = np.linspace(0, 2*np.pi, N, endpoint=False)
    theta = np.concatenate((theta, [theta[0]]))

    fig, ax = plt.subplots(figsize=(8, 8), subplot_kw={'projection': 'polar'})
    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)

    # 先计算 min/max，再加上 margin
    min_r, max_r = df.values.min(), df.values.max()
    margin = (max_r - min_r) * margin_ratio
    ax.set_ylim(min_r - margin, max_r + margin)

    # 绘制各模型曲线
    for model in df.index:
        vals = df.loc[model].tolist()
        vals += [vals[0]]
        ax.plot(theta, vals, label=model, linewidth=2, marker='o')
        ax.fill(theta, vals, alpha=0.25)

    # 刻度、标签、图例
    yticks = np.linspace(min_r, max_r, 4)
    ax.set_yticks(yticks)
    ax.set_yticklabels([f"{v:.2E}" for v in yticks])
    ax.set_xticks(theta[:-1])

    ax.tick_params(axis='x', labelsize=18)
    ax.tick_params(axis='y', labelsize=16)
    ax.set_xticklabels(labels)
    ax.legend(loc='lower center',
              bbox_to_anchor=(0.5, -0.25),
              ncol=len(df.index)/2,
              fontsize=20,frameon=False)

    return fig

fig = plot_radar(df_wide,margin_ratio=0.25)
plt.tight_layout()
plt.savefig(f'figures/Model performance ({kind}) under different OD scenarios.svg',format='svg',dpi=700)

plt.show()
