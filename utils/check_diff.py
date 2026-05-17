import pandas as pd
import numpy as np
import seaborn as sns
import matplotlib.pyplot as plt
from scipy.stats import mannwhitneyu


def run_comprehensive_group_analysis(df, feature_cols, threshold=3.25):
    """
    执行子群体对比分析：统计检验 + 精修可视化
    """
    # 创建分组标签
    df_plot = df.copy()
    df_plot['Group'] = np.where(df_plot['Average degree'] < threshold, f'Group A (<{threshold})', f'Group B (>={threshold})')

    group_a = df_plot[df_plot['Group'] == f'Group A (<{threshold})']
    group_b = df_plot[df_plot['Group'] == f'Group B (>={threshold})']

    # --- 2. 统计差异检验 ---
    stats_list = []
    for col in feature_cols:
        stat, p_val = mannwhitneyu(group_a[col], group_b[col], alternative='two-sided')
        stats_list.append({
            'Feature': col,
            'GroupA_Mean': group_a[col].mean(),
            'GroupB_Mean': group_b[col].mean(),
            'P-Value': p_val,
            'Significant': '*' if p_val < 0.05 else 'ns'  # ns 代表 non-significant
        })

    stats_df = pd.DataFrame(stats_list)
    stats_df.to_csv('statistical_analysis_results.csv', index=False)
    print("✅ 统计分析完成，结果已保存至 'statistical_analysis_results.csv'")

    # --- 3. 精修箱线图 (Boxplot) ---
    sns.set_theme(style="whitegrid")
    n_features = len(feature_cols)
    rows = (n_features + 2) // 3

    fig1, axes1 = plt.subplots(rows, 3, figsize=(14, 4 * rows))
    axes1 = axes1.flatten()

    for i, col in enumerate(feature_cols):
        # width=0.4 让箱子变窄，显得更精致
        sns.boxplot(
            x='Group', y=col, data=df_plot,
            ax=axes1[i], width=0.4, palette='Pastel1',
            linewidth=1.2, fliersize=2
        )
        # 在标题处标注显著性，方便论文引用
        sig_label = stats_df.loc[stats_df['Feature'] == col, 'Significant'].values[0]
        axes1[i].set_title(f"{col} ({sig_label})", fontsize=11, fontweight='bold')
        axes1[i].set_xlabel('')
        axes1[i].set_ylabel('')
        sns.despine(ax=axes1[i])  # 移除上边框和右边框


    # 隐藏多余的子图坐标轴
    for j in range(i + 1, len(axes1)):
        axes1[j].axis('off')

    plt.tight_layout(pad=2.0)
    plt.savefig('refined_boxplots.png', dpi=300)
    print("✅ 精修箱线图已保存为 'refined_boxplots.png'")

    # --- 4. 分布对比图 (KDE Plot) ---
    fig2, axes2 = plt.subplots(rows, 3, figsize=(14, 4 * rows))
    axes2 = axes2.flatten()

    for i, col in enumerate(feature_cols):
        sns.kdeplot(
            data=df_plot, x=col, hue='Group',
            ax=axes2[i], fill=True, common_norm=False,
            palette='Set1', alpha=0.4, linewidth=1.5
        )
        axes2[i].set_title(f"Dist: {col}", fontsize=11)
        axes2[i].set_xlabel('')
        axes2[i].set_ylabel('')
        sns.despine(ax=axes2[i])

    for j in range(i + 1, len(axes2)):
        axes2[j].axis('off')

    plt.tight_layout(pad=2.0)
    plt.savefig('refined_kde_plots.png', dpi=300)
    print("✅ 分布对比图已保存为 'refined_kde_plots.png'")

    return stats_df

df = pd.read_excel('data/数据_0307.xlsx')
FEATURE_COLS = [
                'Average degree', 'Clustering coefficient', 'Pearson degree correlation',
                'Efficiency', 'Transitivity','Density', 'Node Num',
                'Characteristic path length', 'Average node strength',
            ]
stats_summary = run_comprehensive_group_analysis(df, FEATURE_COLS,3.25)
print(stats_summary)