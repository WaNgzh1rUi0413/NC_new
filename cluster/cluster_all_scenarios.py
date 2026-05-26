import matplotlib.pyplot as plt
import pandas as pd
from sklearn.cluster import AgglomerativeClustering, KMeans, DBSCAN
from sklearn.preprocessing import StandardScaler
from sklearn.neighbors import NearestNeighbors
from sklearn.metrics import silhouette_score, calinski_harabasz_score, davies_bouldin_score
import numpy as np
import os
import re
from sklearn_extra.cluster import KMedoids
import jenkspy
KMEDOIDS_AVAILABLE = True


# 场景倍数范围 (1x 到 10x OD)
SCENARIO_MULTIPLIERS = list(range(1, 11))  # [1, 2, 3, ..., 10]

# 基础字段模式 - 用于2倍OD及以上的字段名生成
# 注意：1倍OD的字段名特殊，为 'Normalized carbon emissions_OD'（无数字后缀）
BASE_FIELD_PATTERN = 'Normalized carbon emissions_{}OD'  # {}会被替换为倍数（2及以上）

# 分析标识符
ANALYSIS_TYPE = 'ALL_SCENARIOS'

# ====================================


def extract_scenario_columns(df, multipliers, base_pattern):
    """
    从数据中提取所有场景的碳排放字段

    :param df: DataFrame, 输入数据
    :param multipliers: list, 场景倍数列表
    :param base_pattern: str, 字段名模式
    :return: list, 匹配的字段名列表
    """
    scenario_columns = []
    for multiplier in multipliers:
        if multiplier == 1:
            # 特殊处理：1倍OD没有数字后缀
            field_name = 'Normalized carbon emissions_OD'
        else:
            field_name = base_pattern.format(multiplier)

        if field_name in df.columns:
            scenario_columns.append(field_name)
        else:
            print(f"警告: 字段 '{field_name}' 不存在于数据中")

    print(f"找到 {len(scenario_columns)} 个场景字段: {scenario_columns}")
    return scenario_columns


def create_scenario_feature_vectors(df, scenario_columns, city_column='City'):
    """
    为每个城市创建场景特征向量

    :param df: DataFrame, 输入数据
    :param scenario_columns: list, 场景字段名列表
    :param city_column: str, 城市列名
    :return: tuple, (特征矩阵, 城市列表, 列名列表)
    """
    print(f"为 {len(df)} 个城市创建场景特征向量...")

    # 提取特征数据
    feature_data = df[scenario_columns].values
    cities = df[city_column].values

    print(f"特征矩阵形状: {feature_data.shape}")
    print(f"前5个城市的特征向量示例:")
    for i in range(min(5, len(cities))):
        print(f"  {cities[i]}: {feature_data[i]}")

    return feature_data, cities, scenario_columns


def find_optimal_clusters_scenarios(feature_matrix, max_k=10):
    """
    使用轮廓系数确定最优聚类数量 k（适用于多维特征）

    :param feature_matrix: numpy array, 特征矩阵 (n_samples, n_features)
    :param max_k: int, 最大聚类数量
    :return: int, 最优的聚类数量 k
    """
    silhouette_scores = []

    for k in range(2, max_k + 1):  # 轮廓系数至少需要2个簇
        kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
        cluster_labels = kmeans.fit_predict(feature_matrix)
        score = silhouette_score(feature_matrix, cluster_labels)
        silhouette_scores.append(score)

    # 绘制轮廓系数图
    plt.figure(figsize=(8, 5))
    plt.plot(range(2, max_k + 1), silhouette_scores, marker='o')
    plt.xlabel("Number of Clusters (K)")
    plt.ylabel("Silhouette Score")
    plt.title("Silhouette Score for Optimal K (All Scenarios)")
    plt.grid(True)
    plt.show()

    # 返回轮廓系数最大的 k 值
    optimal_k = range(2, max_k + 1)[np.argmax(silhouette_scores)]
    print(f"最优聚类数量 k = {optimal_k}, 轮廓系数 = {max(silhouette_scores):.4f}")

    return optimal_k


def plot_k_distance_scenarios(feature_matrix, k=5):
    """
    计算 k-距离并绘制 k-距离图（适用于多维特征）

    :param feature_matrix: numpy array, 特征矩阵
    :param k: int, 选择 MinPts
    :return: numpy array, k-距离数组
    """
    # 数据标准化
    scaler = StandardScaler()
    feature_matrix_scaled = scaler.fit_transform(feature_matrix)

    # 计算每个点到其 k 近邻的距离
    nbrs = NearestNeighbors(n_neighbors=k)
    nbrs.fit(feature_matrix_scaled)
    distances, _ = nbrs.kneighbors(feature_matrix_scaled)

    # 取出每个样本到第 k 个最近邻的距离，并排序
    k_distances = np.sort(distances[:, k - 1])

    return k_distances


def reorder_cluster_labels_scenarios(labels, feature_matrix):
    """
    重新排序聚类标签，使其与特征向量的"轨迹"保持某种有序关系

    这里使用特征向量的均值作为排序依据

    :param labels: array-like, 原始聚类标签
    :param feature_matrix: numpy array, 特征矩阵
    :return: array-like, 重新排序后的聚类标签
    """
    # 将数据转换为numpy数组
    labels = np.array(labels)
    feature_matrix = np.array(feature_matrix)

    # 获取唯一的簇标签（排除噪声点-1，如果有的话）
    unique_labels = np.unique(labels)
    if -1 in unique_labels:  # DBSCAN的噪声点
        unique_labels = unique_labels[unique_labels != -1]

    # 计算每个簇的特征向量均值
    cluster_means = {}
    for label in unique_labels:
        mask = labels == label
        # 使用所有特征维度的平均值作为排序依据
        cluster_means[label] = np.mean(feature_matrix[mask])

    # 按照特征均值从小到大排序簇
    sorted_clusters = sorted(cluster_means.items(), key=lambda x: x[1])

    # 创建标签映射：最小均值->0, 次小->1, 最大->n-1
    label_mapping = {}
    for new_label, (old_label, _) in enumerate(sorted_clusters):
        label_mapping[old_label] = new_label

    # 应用新的标签
    reordered_labels = np.copy(labels)
    for old_label, new_label in label_mapping.items():
        reordered_labels[labels == old_label] = new_label

    return reordered_labels


def cluster_data_scenarios(feature_matrix, cities, method='kmeans', n_clusters=3, eps=0.55, min_samples=5, random_state=42):
    """
    对多维场景特征进行聚类分析

    :param feature_matrix: numpy array, 特征矩阵 (n_samples, n_features)
    :param cities: array-like, 城市名称列表
    :param method: str, 聚类方法 ['kmeans', 'dbscan', 'kmedoids', 'jenks']
    :param n_clusters: int, 聚类簇的数量
    :param eps: float, DBSCAN 邻域半径
    :param min_samples: int, DBSCAN 核心点所需最小样本数
    :param random_state: int, 随机种子
    :return: DataFrame（带聚类标签）
    """
    # 数据标准化
    scaler = StandardScaler()
    feature_matrix_scaled = scaler.fit_transform(feature_matrix)

    # 选择聚类算法
    if method == 'kmeans':
        model = KMeans(n_clusters=n_clusters, random_state=random_state, n_init='auto')
    elif method == 'hierarchical':
        model = AgglomerativeClustering(n_clusters=n_clusters, linkage='ward')
    elif method == 'dbscan':
        model = DBSCAN(eps=eps, min_samples=min_samples)
    elif method == 'kmedoids':
        if not KMEDOIDS_AVAILABLE:
            raise ImportError("K-Medoids 需要安装 scikit-learn-extra。请运行：pip install scikit-learn-extra")
        model = KMedoids(n_clusters=n_clusters, random_state=random_state, method='pam')
    elif method == 'jenks':
        # Jenks Natural Breaks 特殊处理
        # 使用第一维特征作为排序依据
        y_values = feature_matrix[:, 0]
        try:
            breaks = jenkspy.jenks_breaks(y_values, n_classes=n_clusters)
            cluster_labels = np.digitize(y_values, breaks[1:-1])
            model = {'breaks': breaks, 'method': 'jenks'}
        except Exception as e:
            cluster_labels = pd.cut(y_values, bins=n_clusters, labels=False)
            model = {'method': 'jenks_fallback', 'error': str(e)}
    else:
        raise ValueError("Invalid method. Choose from: 'kmeans', 'hierarchical', 'dbscan', 'kmedoids', 'jenks'")

    # 执行聚类
    if method != 'jenks':  # jenks已经在上面处理了
        cluster_labels = model.fit_predict(feature_matrix_scaled)

    # 重新排序聚类标签
    cluster_labels = reorder_cluster_labels_scenarios(cluster_labels, feature_matrix_scaled)

    # 创建结果DataFrame
    df_result = pd.DataFrame({
        'City': cities,
        'Cluster': cluster_labels
    })

    # 添加场景特征列
    for i, col_name in enumerate(scenario_columns):
        # 从列名中提取倍数
        if col_name == 'Normalized carbon emissions_OD':
            # 特殊处理：1倍OD
            multiplier = '1'
        else:
            # 其他倍数：从 'Normalized carbon emissions_XOD' 中提取X
            multiplier = col_name.split('_')[-1].replace('OD', '')

        display_col_name = f'OD_{multiplier}x'
        df_result[display_col_name] = feature_matrix[:, i]

    return df_result, model


def evaluate_clustering_methods_scenarios(feature_matrix, cities, original_df, scenario_columns, methods_to_test=None, max_k=10, eps=0.55, min_samples=5):
    """
    比较不同聚类方法在场景特征上的性能

    :param feature_matrix: numpy array, 特征矩阵
    :param cities: array-like, 城市名称列表
    :param methods_to_test: list, 要测试的方法列表
    :param max_k: int, 最大聚类数量
    :param eps: float, DBSCAN 的 eps 参数
    :param min_samples: int, DBSCAN 的 min_samples 参数
    :return: dict, 包含每种方法的评估结果和最佳方法
    """
    if methods_to_test is None:
        methods_to_test = ['kmeans', 'hierarchical']
        if KMEDOIDS_AVAILABLE:
            methods_to_test.extend(['kmedoids'])
        methods_to_test.extend(['jenks', 'dbscan'])

    # 创建结果文件夹
    result_dir = os.path.join(os.path.dirname(__file__), "cluster_result")
    if not os.path.exists(result_dir):
        os.makedirs(result_dir)
        print(f"创建结果文件夹: {result_dir}")

    # 数据标准化（用于评估指标计算）
    scaler = StandardScaler()
    feature_matrix_scaled = scaler.fit_transform(feature_matrix)

    results = {}

    print("开始比较聚类方法 (全场景分析)...")
    print("=" * 70)

    for method in methods_to_test:
        print(f"\n测试方法: {method.upper()}")

        try:
            if method == 'dbscan':
                # 对于 DBSCAN，使用固定的参数
                df_clustered, model = cluster_data_scenarios(feature_matrix, cities, method=method, eps=eps, min_samples=min_samples)
                labels = df_clustered['Cluster'].values

                # 计算簇的数量（排除噪声点-1）
                unique_labels = np.unique(labels)
                n_clusters = len(unique_labels) - (1 if -1 in unique_labels else 0)

                if n_clusters > 1:
                    # 只对非噪声点计算轮廓系数
                    mask = labels != -1
                    if np.sum(mask) > 1:
                        silhouette = silhouette_score(feature_matrix_scaled[mask], labels[mask])
                        ch_score = calinski_harabasz_score(feature_matrix_scaled[mask], labels[mask])
                        db_score = davies_bouldin_score(feature_matrix_scaled[mask], labels[mask])
                    else:
                        silhouette = ch_score = db_score = -999
                else:
                    silhouette = ch_score = db_score = -999

                results[method] = {
                    'eps': eps,
                    'min_samples': min_samples,
                    'silhouette_score': silhouette,
                    'ch_score': ch_score,
                    'db_score': db_score,
                    'n_clusters_found': n_clusters,
                    'noise_points': np.sum(labels == -1),
                    'model': model,
                    'df_clustered': df_clustered
                }

                # 保存聚类结果：合并原始DF以保留 NO/City/Country 和 原始场景列
                final_df = original_df[['NO', 'City', 'Country'] + scenario_columns].merge(
                    df_clustered[['City', 'Cluster']], on='City', how='left')
                # 确保列顺序
                final_cols = ['NO', 'City', 'Country'] + scenario_columns + ['Cluster']
                final_df = final_df[final_cols]
                filename = f"{result_dir}/clustered_data_{method}_{n_clusters}_clusters_{ANALYSIS_TYPE}.xlsx"
                final_df.to_excel(filename, index=False)
                print(f"  结果已保存: {filename}")
                # 更新结果里的 df_clustered 为 final_df
                results[method]['df_clustered'] = final_df

                print(f"  参数: eps={eps}, min_samples={min_samples}")
                print(f"  发现聚类数: {n_clusters}")
                print(f"  噪声点数量: {np.sum(labels == -1)}")
                if silhouette != -999:
                    print(f"  轮廓系数 = {silhouette:.4f}")
                    print(f"  CH分数 = {ch_score:.2f}")
                    print(f"  DB分数 = {db_score:.2f}")

                # 跳过后续的通用处理
                continue

            # 处理确定性聚类方法
            if method in ['kmeans', 'hierarchical', 'kmedoids']:
                # 使用轮廓系数确定最优k
                best_k, k_values, silhouette_scores = find_optimal_clusters_for_method_scenarios(feature_matrix_scaled, method, max_k)

                # 创建轮廓系数与k的关系可视化
                create_silhouette_plot_scenarios(method, k_values, silhouette_scores, best_k, result_dir)
            elif method == 'jenks':
                # 使用轮廓系数确定最优k
                best_k, k_values, silhouette_scores = find_optimal_clusters_for_method_scenarios(feature_matrix_scaled, 'kmeans', max_k)

                # 创建轮廓系数与k的关系可视化
                create_silhouette_plot_scenarios(method, k_values, silhouette_scores, best_k, result_dir)

            df_clustered, model = cluster_data_scenarios(feature_matrix, cities, method=method, n_clusters=best_k)

            # 计算评估指标
            labels = df_clustered['Cluster'].values
            if len(np.unique(labels)) > 1:
                silhouette = silhouette_score(feature_matrix_scaled, labels)
                ch_score = calinski_harabasz_score(feature_matrix_scaled, labels)
                db_score = davies_bouldin_score(feature_matrix_scaled, labels)
            else:
                silhouette = ch_score = db_score = -999

            results[method] = {
                'optimal_k': best_k,
                'silhouette_score': silhouette,
                'ch_score': ch_score,
                'db_score': db_score,
                'n_clusters_found': len(np.unique(labels)),
                'model': model,
                'df_clustered': df_clustered
            }

            # 保存聚类结果：合并原始DF以保留 NO/City/Country 和 原始场景列
            final_df = original_df[['NO', 'City', 'Country'] + scenario_columns].merge(
                df_clustered[['City', 'Cluster']], on='City', how='left')
            final_cols = ['NO', 'City', 'Country'] + scenario_columns + ['Cluster']
            final_df = final_df[final_cols]
            filename = f"{result_dir}/clustered_data_{method}_{best_k}_clusters_{ANALYSIS_TYPE}.xlsx"
            final_df.to_excel(filename, index=False)
            print(f"  结果已保存: {filename}")
            # 更新结果里的 df_clustered 为 final_df
            results[method]['df_clustered'] = final_df

            print(f"  最优聚类数 k = {best_k}")
            print(f"  轮廓系数 = {silhouette:.4f}")
            print(f"  CH分数 = {ch_score:.2f}")
            print(f"  DB分数 = {db_score:.2f}")
        except Exception as e:
            print(f"  错误: {str(e)}")
            results[method] = {'error': str(e)}

    # 选择最佳方法
    best_method = select_best_method(results)
    print(f"\n最佳聚类方法: {best_method.upper()}")

    return results, best_method


def create_silhouette_plot_scenarios(method, k_values, silhouette_scores, best_k, result_dir):
    """
    创建轮廓系数与k的关系折线图（全场景版本）

    :param method: str, 聚类方法名
    :param k_values: list, k值列表
    :param silhouette_scores: list, 对应的轮廓系数
    :param best_k: int, 最优k值
    :param result_dir: str, 结果保存目录
    """
    # 备份当前字体设置
    original_font = plt.rcParams['font.family']

    # 设置字体为Calibri
    plt.rcParams['font.family'] = 'Calibri'

    plt.figure(figsize=(12, 8))

    # 创建折线图 - 使用更淡雅的配色
    plt.plot(k_values, silhouette_scores, 'o-', linewidth=2.5, markersize=8,
             color='#87CEEB', markerfacecolor='white', markeredgecolor='#4682B4', markeredgewidth=1.5)

    # 突出显示最优k值 - 使用更柔和的颜色
    best_idx = k_values.index(best_k)
    plt.plot(best_k, silhouette_scores[best_idx], 'o', markersize=14,
             markerfacecolor='#FF6B6B', markeredgecolor='#DC143C', markeredgewidth=2,
             label=f'Best k = {best_k}')

    # 在最优点添加数值标签 - 使用淡雅的背景色
    plt.annotate(f'{silhouette_scores[best_idx]:.4f}',
                xy=(best_k, silhouette_scores[best_idx]),
                xytext=(best_k, silhouette_scores[best_idx] + 0.02),
                ha='center', va='bottom',
                fontsize=22, fontweight='bold', color='#8B0000',
                bbox=dict(boxstyle='round,pad=0.3', facecolor='#FFFACD', edgecolor='#F0E68C', alpha=0.9))

    # 为所有点添加数值标签 - 使用柔和的颜色
    for k, score in zip(k_values, silhouette_scores):
        plt.annotate(f'{score:.4f}',
                    xy=(k, score),
                    xytext=(k, score + 0.005),
                    ha='center', va='bottom',
                    fontsize=20, color='#4169E1')

    # 设置标题和标签 - 使用Calibri字体
    plt.title(f'{method.upper()} - Silhouette Score vs Number of Clusters\n(All Scenarios Analysis, Best k = {best_k}, Score = {max(silhouette_scores):.4f})',
              fontsize=26, fontweight='bold', pad=20, color='#2F4F4F')
    plt.xlabel('Number of Clusters (k)', fontsize=24, color='#2F4F4F')
    plt.ylabel('Silhouette Score', fontsize=24, color='#2F4F4F')

    # 设置x轴刻度
    plt.xticks(k_values)

    # 添加网格 - 使用更淡雅的颜色
    plt.grid(True, alpha=0.2, color='#D3D3D3', linestyle='--')

    # 设置y轴范围，只比最大值大一点
    y_min = min(silhouette_scores) - 0.01
    y_max = max(silhouette_scores) + 0.03
    plt.ylim(y_min, y_max)

    # 添加图例
    plt.legend(loc='upper right')

    # 添加趋势线
    from scipy import stats
    if len(k_values) > 2:
        slope, intercept, r_value, p_value, std_err = stats.linregress(k_values, silhouette_scores)
        trend_line = [slope * k + intercept for k in k_values]
        plt.plot(k_values, trend_line, '--', color='#708090', alpha=0.6, linewidth=1.5,
                label=f'Trend (R² = {r_value**2:.3f})')

    # 调整布局
    plt.tight_layout()

    # 保存图片
    filename = f"{result_dir}/{method}_silhouette_analysis_{ANALYSIS_TYPE}.png"
    plt.savefig(filename, dpi=300, bbox_inches='tight')
    plt.close()

    # 恢复原始字体设置
    plt.rcParams['font.family'] = original_font

    print(f"  轮廓系数分析图已保存: {filename}")


def find_optimal_clusters_for_method_scenarios(feature_matrix_scaled, method, max_k=10):
    """为指定方法找到最优聚类数（全场景版本）"""
    silhouette_scores = []
    k_values = list(range(2, max_k + 1))

    for k in k_values:
        if method == 'kmeans':
            model = KMeans(n_clusters=k, random_state=42, n_init=10)
        elif method == 'hierarchical':
            model = AgglomerativeClustering(n_clusters=k, linkage='ward')
        elif method == 'kmedoids':
            if not KMEDOIDS_AVAILABLE:
                raise ImportError("K-Medoids 需要安装 scikit-learn-extra")
            model = KMedoids(n_clusters=k, random_state=42, method='pam')

        labels = model.fit_predict(feature_matrix_scaled)
        score = silhouette_score(feature_matrix_scaled, labels)
        silhouette_scores.append(score)

    optimal_k = k_values[np.argmax(silhouette_scores)]
    return optimal_k, k_values, silhouette_scores


def select_best_method(results):
    """基于评估指标选择最佳聚类方法"""
    valid_results = {k: v for k, v in results.items() if 'error' not in v and v.get('silhouette_score', -999) != -999}

    if not valid_results:
        return list(results.keys())[0]  # 返回第一个方法

    # 使用轮廓系数作为主要指标，CH分数作为次要指标
    best_method = max(valid_results.items(),
                     key=lambda x: (x[1]['silhouette_score'], x[1]['ch_score']))[0]

    return best_method


if __name__ == '__main__':
    # 读取数据
    DF = pd.read_excel("./data/数据_0307.xlsx", sheet_name='Sheet3')

    # 提取场景字段
    scenario_columns = extract_scenario_columns(DF, SCENARIO_MULTIPLIERS, BASE_FIELD_PATTERN)

    if not scenario_columns:
        print("错误：没有找到任何场景字段，无法进行聚类分析")
        exit(1)

    # 创建特征向量
    feature_matrix, cities, column_names = create_scenario_feature_vectors(DF, scenario_columns)

    # 绘制 k-距离图（用于 DBSCAN 参数选择）
    print("绘制 k-距离图用于 DBSCAN 参数选择...")
    k_distances = plot_k_distance_scenarios(feature_matrix, k=5)

    # 比较所有聚类方法并选择最佳的
    results, best_method = evaluate_clustering_methods_scenarios(feature_matrix, cities, DF, scenario_columns, max_k=10, eps=0.55, min_samples=5)

    # 显示详细的评估结果摘要
    print("\n" + "=" * 90)
    print("全场景聚类方法比较结果汇总:")
    print("=" * 90)
    print(f"{'方法':<12} {'聚类数':<8} {'轮廓系数':<10} {'CH分数':<10} {'DB分数':<10} {'噪声点%':<8}")
    print("-" * 90)

    for method, result in results.items():
        if 'error' in result:
            print(f"{method.upper():<12} {'错误':<8} {'-':<10} {'-':<10} {'-':<10} {'-':<8}")
            continue

        if method in ['kmeans', 'hierarchical', 'kmedoids', 'jenks']:
            k = result['optimal_k']
            sil = result['silhouette_score']
            ch = result['ch_score']
            db = result['db_score']
            print(f"{method.upper():<12} {k:<8} {sil:<10.4f} {ch:<10.2f} {db:<10.2f} {'N/A':<8}")
        else:  # dbscan
            n_clusters = result['n_clusters_found']
            sil = result['silhouette_score']
            ch = result['ch_score']
            db = result['db_score']
            noise_pct = result['noise_points'] / len(cities) * 100
            print(f"{method.upper():<12} {n_clusters:<8} {sil:<10.4f} {ch:<10.2f} {db:<10.2f} {noise_pct:<8.1f}%")

    print(f"\n推荐使用: {best_method.upper()}")

    # 验证标签同序性
    print("\n" + "=" * 70)
    print("标签同序性验证 (全场景分析):")
    print("=" * 70)

    for method, result in results.items():
        if 'error' in result:
            continue

        print(f"\n{method.upper()} 方法:")
        df_result = result['df_clustered']
        cluster_means = {}

        for cluster in sorted(df_result['Cluster'].unique()):
            if cluster != -1:  # 排除DBSCAN的噪声点
                cluster_data = df_result[df_result['Cluster'] == cluster]
                # 找到第一个场景列：优先OD_格式，否则使用原始场景列名
                od_cols = [col for col in df_result.columns if col.startswith('OD_')]
                if od_cols:
                    first_scenario_col = od_cols[0]
                else:
                    # scenario_columns 从主流程传入
                    first_scenario_col = [col for col in df_result.columns if col in scenario_columns][0]
                cluster_means[cluster] = cluster_data[first_scenario_col].mean()

        if cluster_means:
            sorted_by_mean = sorted(cluster_means.items(), key=lambda x: x[1])
            means = [mean for _, mean in sorted_by_mean]
            is_monotonic = all(means[i] <= means[i+1] for i in range(len(means)-1))

            od_cols = [col for col in df_result.columns if col.startswith('OD_')]
            if od_cols:
                first_scenario_col = od_cols[0]
            else:
                first_scenario_col = [col for col in df_result.columns if col in scenario_columns][0]
            print(f"  簇排序 (按{first_scenario_col}均值): {[f'簇{cluster}({mean:.4f})' for cluster, mean in sorted_by_mean]}")
            print(f"  同序性验证: {'通过' if is_monotonic else '失败'}")
        else:
            print("  无有效簇数据")
