import os
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use('Agg')

import matplotlib.pyplot as plt
from matplotlib import cm

# Font settings
matplotlib.rcParams['font.family'] = 'Arial'
matplotlib.rcParams['font.sans-serif'] = ['Arial']
plt.rcParams['axes.labelweight'] = 'bold'
plt.rcParams['axes.titleweight'] = 'bold'

# Config
OUTPUT_DIR = 'output'
FIG_DIR = 'figures'
ODS = list(range(1, 11))
BASE_OD = 10
TOP_N = 4
FEATURE_ORDER = [
    'Average capacity',
    'Average speed limit',
    'Density',
    'Average degree',
]
DISPLAY_NAMES = {
    'Average capacity': 'Road capacity',
    'Average speed limit': 'Speed limit',
}

PALETTE = ['#8FB4DC', '#FFC839', '#F5867F', '#70CDBE', '#C2B1D7', '#F58E87']
GRID_COLOR = '#D7D7D7'
EDGE_COLOR = '#6E6E6E'


def _od_file_name(od):
    if od == 1:
        return 'shap_values_OD.csv'
    return f'shap_values_{od}OD.csv'


def load_shap_values(od):
    file_path = os.path.join(OUTPUT_DIR, _od_file_name(od))
    if not os.path.exists(file_path):
        raise FileNotFoundError(f'Missing SHAP file: {file_path}')
    df = pd.read_csv(file_path)
    return df[['feature', 'mean_abs_shap']]


def get_top_features(base_od=BASE_OD, top_n=TOP_N):
    base_df = load_shap_values(base_od)
    base_df = base_df.sort_values('mean_abs_shap', ascending=False)
    return base_df['feature'].head(top_n).tolist()


def display_name(feature):
    return DISPLAY_NAMES.get(feature, feature)


def build_percentage_table(features):
    rows = []
    for od in ODS:
        df = load_shap_values(od)
        total = df['mean_abs_shap'].sum()
        od_row = {'od': od}
        for feat in features:
            value = df.loc[df['feature'] == feat, 'mean_abs_shap']
            pct = (value.iloc[0] / total * 100) if not value.empty and total > 0 else 0.0
            od_row[feat] = pct
        rows.append(od_row)
    return pd.DataFrame(rows)


def plot_3d_shap_percentages(table, features):
    fig = plt.figure(figsize=(10, 6))
    fig.patch.set_alpha(0)
    ax = fig.add_subplot(111, projection='3d')

    x_pos = np.arange(len(ODS))
    y_pos = np.arange(len(features))
    dx = 0.6
    dy = 0.6

    for j, feat in enumerate(features):
        z = table[feat].values
        xs = x_pos
        ys = np.full_like(xs, j)
        ax.bar3d(
            xs,
            ys,
            np.zeros_like(z),
            dx,
            dy,
            z,
            color=PALETTE[j % len(PALETTE)],
            alpha=0.8,
            edgecolor=EDGE_COLOR,
            linewidth=0.3,
            shade=False
        )

    ax.set_xticks(x_pos + dx / 2)
    ax.set_xticklabels([f'{od}OD' for od in ODS], rotation=45, ha='right')
    ax.set_yticks(y_pos + dy / 2)
    ax.set_yticklabels([display_name(feature) for feature in features])
    ax.set_zlabel('SHAP Importance (%)', fontsize=18, fontweight='bold')
    ax.set_xlabel('Scenario', fontsize=18, fontweight='bold')
    ax.set_ylabel('Feature', fontsize=18, fontweight='bold')

    ax.xaxis.pane.fill = False
    ax.yaxis.pane.fill = False
    ax.zaxis.pane.fill = False
    ax.xaxis.pane.set_edgecolor(GRID_COLOR)
    ax.yaxis.pane.set_edgecolor(GRID_COLOR)
    ax.zaxis.pane.set_edgecolor(GRID_COLOR)
    ax.xaxis._axinfo["grid"]["color"] = GRID_COLOR
    ax.yaxis._axinfo["grid"]["color"] = GRID_COLOR
    ax.zaxis._axinfo["grid"]["color"] = GRID_COLOR
    ax.grid(True)

    os.makedirs(FIG_DIR, exist_ok=True)
    fig.savefig(os.path.join(FIG_DIR, 'shap_top4_3d.svg'), format='svg', bbox_inches='tight', transparent=True)
    plt.close(fig)


def plot_2d_shap_percentages(table, features):
    fig, axes = plt.subplots(2, 2, figsize=(10, 6))
    fig.patch.set_alpha(0)
    axes = axes.flatten()

    for i, feat in enumerate(features):
        ax = axes[i]
        values = table[feat].values
        color = PALETTE[i % len(PALETTE)]
        ax.bar([f'{od}OD' for od in ODS], values, color=color, alpha=0.85, edgecolor=EDGE_COLOR, linewidth=0.3)
        ax.set_title(display_name(feat), fontsize=18, fontweight='bold')
        ax.tick_params(axis='x', rotation=45, labelsize=13)
        ax.tick_params(axis='y', labelsize=13)
        ax.grid(axis='y', color=GRID_COLOR, linestyle='-', linewidth=0.5, alpha=0.8)
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.set_facecolor('none')

    for j in range(len(features), len(axes)):
        axes[j].axis('off')

    fig.text(0.01, 0.5, 'SHAP Importance (%)', rotation=90, va='center', fontsize=18, fontweight='bold')
    fig.text(0.5, 0.02, 'SHAP importance of top features', ha='center', fontsize=18, fontweight='bold')
    plt.tight_layout(rect=(0.03, 0.05, 1, 0.98))
    os.makedirs(FIG_DIR, exist_ok=True)
    fig.savefig(os.path.join(FIG_DIR, 'shap_top4_2d.svg'), format='svg', bbox_inches='tight', transparent=True)
    plt.close(fig)


def plot_2d_shap_percentages_grouped(table, features):
    fig, ax = plt.subplots(figsize=(16, 5.2))
    fig.patch.set_alpha(0)
    ax.set_facecolor('none')

    x = np.arange(len(ODS))
    width = 0.18
    offsets = (np.arange(len(features)) - (len(features) - 1) / 2) * width

    for i, feat in enumerate(features):
        values = table[feat].values
        color = PALETTE[i % len(PALETTE)]
        xpos = x + offsets[i]
        ax.bar(
            xpos,
            values,
            width=width * 0.92,
            color=color,
            alpha=0.82,
            edgecolor=EDGE_COLOR,
            linewidth=0.35,
            label=display_name(feat),
            zorder=2,
        )
        ax.plot(
            xpos,
            values,
            color=color,
            linewidth=2.0,
            marker='o',
            markersize=4.8,
            markerfacecolor='white',
            markeredgewidth=1.2,
            zorder=3,
        )

    ax.set_xticks(x)
    ax.set_xticklabels([f'{od}OD' for od in ODS], fontsize=13)
    ax.set_ylabel('SHAP Importance (%)', fontsize=18, fontweight='bold')
    ax.set_xlabel('Intensity', fontsize=18, fontweight='bold')
    ax.tick_params(axis='y', labelsize=13)
    ax.tick_params(axis='x', length=4, width=1.0)
    ax.grid(axis='y', color=GRID_COLOR, linestyle='-', linewidth=0.55, alpha=0.8, zorder=0)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_linewidth(1.0)
    ax.spines['bottom'].set_linewidth(1.0)
    ax.legend(
        loc='upper center',
        bbox_to_anchor=(0.5, 0.9),
        ncol=4,
        frameon=False,
        fontsize=15,
        handlelength=1.6,
        columnspacing=1.6,
    )

    os.makedirs(FIG_DIR, exist_ok=True)
    fig.savefig(os.path.join(FIG_DIR, 'shap_top4_2d_grouped_trend.svg'), format='svg', bbox_inches='tight', transparent=True)
    fig.savefig(os.path.join(FIG_DIR, 'shap_top4_2d_grouped_trend.png'), dpi=600, bbox_inches='tight', transparent=True)
    plt.close(fig)


if __name__ == '__main__':
    top_features = FEATURE_ORDER
    table = build_percentage_table(top_features)
    plot_3d_shap_percentages(table, top_features)
    plot_2d_shap_percentages(table, top_features)
    plot_2d_shap_percentages_grouped(table, top_features)
