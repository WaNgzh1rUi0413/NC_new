import pandas as pd
import numpy as np
import argparse
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')

# ============ 用户配置参数 ============
# 修改这些参数即可适应不同的聚类结果

# 聚类结果文件路径
CLUSTER_RESULT_FILE = 'cluster_result/clustered_data_kmeans_2_clusters_ALL_SCENARIOS.xlsx'

# 分析类型标识符
ANALYSIS_TYPE = 'ALL_SCENARIOS'

# 输出设置
OUTPUT_DIR = 'cluster_result'
FIGURE_DPI = 300
FIGURE_SIZE = (12, 8)

# 颜色方案（根据聚类类别数调整）
CLUSTER_COLORS = {
    -1: '#808080',  # 灰色 - DBSCAN噪声点
    0: '#2E8B57',   # 绿色 - 鲁棒型
    1: '#FF8C00',   # 橙色 - 敏感型
    2: '#DC143C',   # 红色 - 崩溃型
    3: '#4169E1',   # 蓝色 - 其他类型
    4: '#9370DB',   # 紫色 - 其他类型
    5: '#20B2AA',   # 青色 - 其他类型
    6: '#FF69B4',   # 粉色 - 其他类型
    7: '#32CD32',   # 黄绿色 - 其他类型
}

# ====================================


def parse_args():
    parser = argparse.ArgumentParser(
        description="Visualize OD-emission trends grouped by cluster labels."
    )
    parser.add_argument("--cluster-file", default=CLUSTER_RESULT_FILE)
    parser.add_argument("--analysis-type", default=ANALYSIS_TYPE)
    parser.add_argument("--output-dir", default=OUTPUT_DIR)
    parser.add_argument(
        "--emission-file",
        default=None,
        help="Optional ALL_SCENARIOS file used to supply OD_1x..OD_10x columns when cluster-file only has labels.",
    )
    return parser.parse_args()


def load_cluster_results(file_path):
    """
    Load cluster results data

    :param file_path: str, path to cluster results file
    :return: DataFrame, cluster results data
    """
    try:
        df = pd.read_excel(file_path)
        print(f"Successfully loaded cluster results: {file_path}")
        print(f"Data shape: {df.shape}")
        print(f"Columns: {list(df.columns)}")
        print(f"Cluster distribution: {df['Cluster'].value_counts().to_dict()}")
        return df
    except Exception as e:
        print(f"Failed to load file: {e}")
        return None


def ensure_od_columns(cluster_df, emission_file=None):
    """Ensure Cluster dataframe contains OD_1x..OD_10x emission columns."""
    od_columns = [col for col in cluster_df.columns if col.startswith('OD_') and col.endswith('x')]
    if od_columns:
        return cluster_df

    if emission_file is None:
        raise ValueError(
            "No OD_ columns found in cluster file. Provide --emission-file to merge OD emissions by City."
        )

    emission_df = pd.read_excel(emission_file)
    od_columns = [col for col in emission_df.columns if col.startswith('OD_') and col.endswith('x')]
    if not od_columns:
        # Convert original scenario column names from cluster_all_scenarios output if needed.
        rename_map = {}
        for col in emission_df.columns:
            if col == 'Normalized carbon emissions_OD':
                rename_map[col] = 'OD_1x'
            elif col.startswith('Normalized carbon emissions_') and col.endswith('OD'):
                multiplier = col.split('_')[-1].replace('OD', '')
                rename_map[col] = f'OD_{multiplier}x'
        emission_df = emission_df.rename(columns=rename_map)
        od_columns = [col for col in emission_df.columns if col.startswith('OD_') and col.endswith('x')]

    if not od_columns:
        raise ValueError(f"No OD emission columns found in emission file: {emission_file}")

    merge_cols = ['City'] + od_columns
    if 'City' not in cluster_df.columns:
        raise ValueError("Cluster file must contain City column for merging.")

    cluster_only_cols = [col for col in cluster_df.columns if not (col.startswith('OD_') and col.endswith('x'))]
    merged = cluster_df[cluster_only_cols].merge(
        emission_df[merge_cols],
        on='City',
        how='left',
        validate='one_to_one',
    )
    missing = merged[od_columns].isna().any(axis=1).sum()
    if missing:
        raise ValueError(f"{missing} cities could not be matched to OD emission columns.")

    print(f"Merged OD emission columns from: {emission_file}")
    return merged


def prepare_trend_data(df):
    """
    Convert wide format data to long format and calculate relative growth rates

    :param df: DataFrame, cluster results data
    :return: DataFrame, long format trend data
    """
    # Identify OD multiplier columns
    od_columns = [col for col in df.columns if col.startswith('OD_') and col.endswith('x')]

    if not od_columns:
        print("Error: No OD multiplier columns found")
        return None

    print(f"Found OD columns: {od_columns}")

    # Convert to long format
    trend_data = []

    for _, row in df.iterrows():
        city = row['City']
        cluster = row['Cluster']
        base_emission = row['OD_1x']  # 1x OD as baseline

        for od_col in od_columns:
            # Extract multiplier
            multiplier = int(od_col.replace('OD_', '').replace('x', ''))
            emission = row[od_col]

            # Calculate relative growth rate: (E_current - E_base) / E_base
            if base_emission != 0:
                relative_growth = (emission - base_emission) / base_emission
            else:
                relative_growth = 0  # Avoid division by zero

            trend_data.append({
                'City': city,
                'Cluster': cluster,
                'OD_Multiplier': multiplier,
                'Emission': emission,
                'Relative_Growth': relative_growth,
                'Base_Emission': base_emission
            })

    trend_df = pd.DataFrame(trend_data)

    print(f"Converted trend data shape: {trend_df.shape}")
    print("Relative growth rate statistics:")
    print(trend_df.groupby('Cluster')['Relative_Growth'].describe())

    return trend_df


def create_trend_visualization(trend_df, output_path):
    """
    Create trend visualization with confidence intervals

    :param trend_df: DataFrame, trend data
    :param output_path: str, output file path
    """
    # 设置matplotlib和seaborn样式
    plt.style.use('seaborn-v0_8-whitegrid')
    sns.set_palette("husl")

    # 获取聚类数量和对应的图例标签
    unique_clusters = sorted(trend_df['Cluster'].unique())
    n_clusters = len(unique_clusters)

    # 创建有序的颜色映射，确保与图例顺序一致
    ordered_colors = [CLUSTER_COLORS.get(cluster_id, '#808080') for cluster_id in unique_clusters]

    # 为每个簇选择marker，保证曲线上marker与图例一致
    marker_choices = ['o', 'X', 's', 'D', '^', 'v', 'P', '*', 'X', 'o']
    marker_map = {cluster_id: marker_choices[i % len(marker_choices)] for i, cluster_id in enumerate(unique_clusters)}
    # 将marker_map转换为seaborn接受的格式（dict mapping level -> marker）
    markers_param = marker_map

    # 创建图形
    fig, ax = plt.subplots(figsize=FIGURE_SIZE, dpi=FIGURE_DPI)

    # 使用seaborn创建带置信区间的线图
    sns.lineplot(
        data=trend_df,
        x='OD_Multiplier',
        y='Relative_Growth',
        hue='Cluster',
        style='Cluster',
        markers=markers_param,
        dashes=False,
        linewidth=3,
        markersize=8,
        palette=ordered_colors,  # 使用有序的颜色列表
        ax=ax
    )

    # 生成图例标签
    cluster_labels = []
    for cluster_id in unique_clusters:
        if cluster_id == -1:
            cluster_labels.append('Noise (DBSCAN)')
        else:
            cluster_labels.append(f'Cluster {cluster_id}')

    # 如果是特定的簇数量，可以使用更有意义的标签
    if unique_clusters == [-1, 0, 1, 2]:
        cluster_labels = ['Noise', 'Robust', 'Sensitive', 'Critical']
    elif unique_clusters == [0, 1, 2]:
        cluster_labels = ['Robust', 'Sensitive', 'Critical']
    elif unique_clusters == [0, 1, 2, 3]:
        cluster_labels = ['Robust', 'Moderate', 'Sensitive', 'Critical']

    # 创建自定义图例句柄，确保所有图例项为线条+圆点，而不是色块
    from matplotlib.lines import Line2D
    legend_handles = []
    for cluster_id, color in zip(unique_clusters, ordered_colors):
        mk = marker_map.get(cluster_id, 'o')
        handle = Line2D([0], [0],
                        color=color,
                        lw=3,
                        marker=mk,
                        markersize=8,
                        markerfacecolor=color,
                        markeredgecolor='white')
        legend_handles.append(handle)

    # 更新图例
    ax.legend(handles=legend_handles, title='City Type', labels=cluster_labels,
              bbox_to_anchor=(1.02, 1), loc='upper left')

    # 设置标题和标签
    ax.set_title('Carbon Emission Response Trends\n(Aggregated Trend Lines with 95% CI)',
                fontsize=16, fontweight='bold', pad=20)

    ax.set_xlabel('OD Multiplier (Load Intensity)', fontsize=14, fontweight='bold')
    ax.set_ylabel('Relative Growth Rate (E_current - E_base) / E_base', fontsize=14, fontweight='bold')

    # 设置X轴刻度
    ax.set_xticks(range(1, 11))
    ax.set_xticklabels([f'{i}OD' for i in range(1, 11)])

    # 添加网格
    ax.grid(True, alpha=0.3, linestyle='--')

    # 添加水平参考线（y=0）
    ax.axhline(y=0, color='black', linestyle='-', alpha=0.3, linewidth=1)

    # 设置Y轴格式
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'{x:.1%}'))

    # 调整布局
    plt.tight_layout()

    # 保存图片
    plt.savefig(output_path, dpi=FIGURE_DPI, bbox_inches='tight',
                facecolor='white', edgecolor='none')
    print(f"Trend plot saved: {output_path}")

    # 显示图片
    plt.show()


def create_summary_statistics(trend_df, output_path):
    """
    Create summary statistics table

    :param trend_df: DataFrame, trend data
    :param output_path: str, output file path
    """
    # 计算每个簇的统计信息
    summary_stats = []

    for cluster in sorted(trend_df['Cluster'].unique()):
        cluster_data = trend_df[trend_df['Cluster'] == cluster]

        # 计算每个OD倍数的统计信息
        for od_mult in sorted(cluster_data['OD_Multiplier'].unique()):
            od_data = cluster_data[cluster_data['OD_Multiplier'] == od_mult]

            stats = {
                'Cluster': cluster,
                'OD_Multiplier': od_mult,
                'Mean_Growth': od_data['Relative_Growth'].mean(),
                'Std_Growth': od_data['Relative_Growth'].std(),
                'Min_Growth': od_data['Relative_Growth'].min(),
                'Max_Growth': od_data['Relative_Growth'].max(),
                'Median_Growth': od_data['Relative_Growth'].median(),
                'City_Count': len(od_data)
            }
            summary_stats.append(stats)

    summary_df = pd.DataFrame(summary_stats)

    # 保存统计结果
    summary_df.to_excel(output_path, index=False)
    print(f"Summary statistics saved: {output_path}")

    return summary_df


def create_cluster_characteristics(trend_df, output_path):
    """
    Create cluster characteristics analysis

    :param trend_df: DataFrame, trend data
    :param output_path: str, output file path
    """
    # 计算每个簇的特征
    characteristics = []

    for cluster in sorted(trend_df['Cluster'].unique()):
        cluster_data = trend_df[trend_df['Cluster'] == cluster]

        # 计算增长斜率（线性拟合）
        from scipy import stats
        x = cluster_data['OD_Multiplier'].values
        y = cluster_data['Relative_Growth'].values

        slope, intercept, r_value, p_value, std_err = stats.linregress(x, y)

        # 计算关键指标
        max_growth = cluster_data['Relative_Growth'].max()
        max_growth_od = cluster_data.loc[cluster_data['Relative_Growth'].idxmax(), 'OD_Multiplier']

        # 计算增长弹性（在高负载下的表现）
        high_load_data = cluster_data[cluster_data['OD_Multiplier'] >= 5]
        high_load_growth = high_load_data['Relative_Growth'].mean() if len(high_load_data) > 0 else 0

        characteristics.append({
            'Cluster': cluster,
            'City_Count': len(cluster_data['City'].unique()),
            'Growth_Slope': slope,
            'R_Squared': r_value**2,
            'Max_Growth': max_growth,
            'Max_Growth_OD': max_growth_od,
            'High_Load_Growth': high_load_growth,
            'Avg_Base_Emission': cluster_data['Base_Emission'].mean(),
            'Growth_Volatility': cluster_data.groupby('OD_Multiplier')['Relative_Growth'].std().mean()
        })

    char_df = pd.DataFrame(characteristics)

    # 保存特征分析
    char_df.to_excel(output_path, index=False)
    print(f"Cluster characteristics saved: {output_path}")

    # 打印特征总结
    print("\nCluster characteristics summary:")
    for _, row in char_df.iterrows():
        print(f"Cluster {int(row['Cluster'])}: {row['City_Count']} cities, "
              f"growth slope={row['Growth_Slope']:.4f}, "
              f"max growth={row['Max_Growth']:.1%} (OD{row['Max_Growth_OD']})")

    return char_df


def main():
    """Main function"""
    args = parse_args()
    print("Starting urban clustering trend visualization analysis...")
    print("=" * 60)

    # 确保输出目录存在
    Path(args.output_dir).mkdir(exist_ok=True)

    # 1. 加载聚类结果
    cluster_df = load_cluster_results(args.cluster_file)
    if cluster_df is None:
        return
    cluster_df = ensure_od_columns(cluster_df, args.emission_file)

    # 2. 准备趋势数据
    trend_df = prepare_trend_data(cluster_df)
    if trend_df is None:
        return

    # 3. 创建趋势可视化
    trend_plot_path = f"{args.output_dir}/cluster_trends_{args.analysis_type}.png"
    create_trend_visualization(trend_df, trend_plot_path)

    # 4. 创建汇总统计
    stats_path = f"{args.output_dir}/cluster_statistics_{args.analysis_type}.xlsx"
    create_summary_statistics(trend_df, stats_path)

    # 5. 创建簇特征分析
    char_path = f"{args.output_dir}/cluster_characteristics_{args.analysis_type}.xlsx"
    create_cluster_characteristics(trend_df, char_path)

    print("\n" + "=" * 60)
    print("Urban clustering trend visualization analysis completed!")
    print(f"Trend plot: {trend_plot_path}")
    print(f"Statistics table: {stats_path}")
    print(f"Characteristics analysis: {char_path}")


if __name__ == '__main__':
    main()
