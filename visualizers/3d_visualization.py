import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import plotly.express as px
import glob

TARGET_FIELD = 'Normalized carbon emissions_OD'  # 目标字段名（用于聚类和z轴）
suffix = TARGET_FIELD.rsplit('_', 1)[-1]
method = 'kmeans'

files = glob.glob(f'cluster_result/*{method}*_ALL_SCENARIOS.xlsx')
CLUSTER_RESULT_FILE = files[0]  # 聚类结果文件路径

def create_3d_visualization():
    """
    创建三维交互式可视化，展示城市交通数据的多维度特征
    """
    # 读取数据
    print("读取数据...")
    df = pd.read_excel("data/数据_0307.xlsx", sheet_name='Sheet3')

    # 检查必要的列是否存在
    required_columns = [
        'City', 'Average capacity', 'Average speed limit',
        'Average degree', 'Density', TARGET_FIELD
    ]

    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        print(f"警告：缺少必要的列：{missing_columns}")
        print(f"现有列：{df.columns.tolist()}")
        return

    # 检查是否有类别（Cluster）列，如果没有则使用聚类结果
    if 'Cluster' not in df.columns:
        print("No 'Cluster' column found in data — attempting to load from CLUSTER_RESULT_FILE...")
        try:
            # 从聚类结果中获取类别信息，优先使用数值型 'Cluster' 列
            cluster_df = pd.read_excel(CLUSTER_RESULT_FILE)
            if 'Cluster' in cluster_df.columns:
                df = df.merge(cluster_df[['NO', 'Cluster']], on='NO', how='left')
            elif '类别' in cluster_df.columns:
                # 如果聚类结果使用了中文类别标签，进行因子化为序号
                codes, uniques = pd.factorize(cluster_df['类别'])
                cluster_df = cluster_df.copy()
                cluster_df['Cluster'] = codes
                df = df.merge(cluster_df[['NO', 'Cluster']], on='NO', how='left')
            else:
                raise KeyError('No Cluster column in cluster result')
            print("Successfully obtained cluster labels from CLUSTER_RESULT_FILE")
        except Exception as e:
            print(f"Failed to obtain cluster labels: {e}")
            print("Proceeding without cluster labels; defaulting to cluster 0")
            df['Cluster'] = 0  # default cluster
    else:
        # 如果数据本身有中文的 '类别' 列但没有 'Cluster'，优先转换
        if '类别' in df.columns and 'Cluster' not in df.columns:
            # 将中文类别因子化为序号
            codes, uniques = pd.factorize(df['类别'])
            df['Cluster'] = codes

    print(f"数据形状：{df.shape}")
    print(f"Number of clusters: {df['Cluster'].nunique()}")
    print(f"Cluster distribution: {df['Cluster'].value_counts().to_dict()}")

    # 数据预处理
    # 确保数值列为数值类型
    numeric_columns = ['Average capacity', 'Average speed limit', 'Average degree',
                      'Density', TARGET_FIELD]

    for col in numeric_columns:
        df[col] = pd.to_numeric(df[col], errors='coerce')

    # 删除包含NaN的行
    df_clean = df.dropna(subset=numeric_columns + ['City'])
    print(f"清理后数据形状：{df_clean.shape}")

    if df_clean.empty:
        print("错误：清理后没有有效数据")
        return

    # 创建颜色映射 (根据Average speed limit使用Viridis色系)
    speed_min = df_clean['Average speed limit'].min()
    speed_max = df_clean['Average speed limit'].max()

    # 归一化Average speed limit到0-1范围用于颜色映射
    df_clean['speed_normalized'] = (df_clean['Average speed limit'] - speed_min) / (speed_max - speed_min)

    # 计算点的大小 (根据Average capacity)
    capacity_min = df_clean['Average capacity'].min()
    capacity_max = df_clean['Average capacity'].max()
    sizes = 10 + 40 * (df_clean['Average capacity'] - capacity_min) / (capacity_max - capacity_min)

    # 创建3D散点图
    fig = go.Figure()

    # 添加数据点
    scatter = go.Scatter3d(
        x=df_clean['Average degree'],
        y=df_clean['Density'],
        z=df_clean[TARGET_FIELD],
        mode='markers',
        marker=dict(
            size=sizes,
            color=df_clean['speed_normalized'],
            colorscale='Viridis',
            opacity=0.8,
            line=dict(width=1, color='black'),
            showscale=True,
            colorbar=dict(
                title="Average Speed Limit",
                tickformat=".2f"
            )
        ),
        text=df_clean['City'],  # 鼠标悬停显示城市名
        hovertemplate=
        "<b>%{text}</b><br>" +
        "Average Degree: %{x:.2f}<br>" +
        "Density: %{y:.4f}<br>" +
        "Normalized Carbon Emissions: %{z:.4f}<br>" +
        "Average Capacity: %{customdata[0]:.2f}<br>" +
        "Average Speed Limit: %{customdata[1]:.2f}<br>" +
        "Category: %{customdata[2]}<br>" +
        "<extra></extra>",
        customdata=np.column_stack((
            df_clean['Average capacity'],
            df_clean['Average speed limit'],
            df_clean['Cluster']
        )),
        name='Cities'
    )

    fig.add_trace(scatter)

    # 根据聚类结果文件获取类别（优先使用聚类结果中的标签顺序）
    try:
        cluster_source = pd.read_excel(CLUSTER_RESULT_FILE)
        if 'Cluster' in cluster_source.columns:
            unique_categories = sorted(cluster_source['Cluster'].unique())
        elif '类别' in cluster_source.columns:
            # 因子化中文标签为序号
            codes, uniques = pd.factorize(cluster_source['类别'])
            unique_categories = sorted(pd.Series(codes).unique())
        else:
            unique_categories = sorted(df_clean['Cluster'].unique())
        # 仅保留在当前清理数据中存在的类别（以防聚类结果包含外部样本）
        unique_categories = [c for c in unique_categories if c in df_clean['Cluster'].unique()]
        if not unique_categories:
            unique_categories = sorted(df_clean['Cluster'].unique())
    except Exception:
        # 回退到数据内部的类别
        unique_categories = sorted(df_clean['Cluster'].unique())

    # 为每个类别边界创建与 XOY 平面平行的半透明分割平面（z = 常数）
    # 注意：散点使用的 X、Y 分别是 Average degree 和 Density，分割面应使用相同的 X/Y 范围
    x_min, x_max = df_clean['Average degree'].min(), df_clean['Average degree'].max()
    y_min, y_max = df_clean['Density'].min(), df_clean['Density'].max()

    # 网格用于绘制平面（较低分辨率以减少输出体积）
    xx, yy = np.meshgrid(np.linspace(x_min, x_max, 2), np.linspace(y_min, y_max, 2))

    for i in range(len(unique_categories) - 1):
        cat1, cat2 = unique_categories[i], unique_categories[i + 1]

        # 计算两个类别之间的z值中点（按照目标字段），使用数值型 Cluster 列
        z_cat1 = df_clean[df_clean['Cluster'] == cat1][TARGET_FIELD].max()
        z_cat2 = df_clean[df_clean['Cluster'] == cat2][TARGET_FIELD].min()
        z_boundary = (z_cat1 + z_cat2) / 2

        # 平面 z 值为常数
        zz = np.full_like(xx, z_boundary)

        # 使用一致的浅灰色半透明作为分割面颜色
        surface = go.Surface(
            x=xx,
            y=yy,
            z=zz,
            surfacecolor=zz,  # 给定数值以便着色器接受
            colorscale=[[0, 'rgba(200,200,200,0.3)'], [1, 'rgba(200,200,200,0.3)']],
            showscale=False,
            opacity=1,
            name=f'Boundary Cat{cat1}-{cat2}',
            hovertemplate=f'Category Boundary: {cat1} ↔ {cat2}<br>Z = {z_boundary:.6f}<extra></extra>'
        )

        fig.add_trace(surface)

    # 设置布局
    fig.update_layout(
        title=dict(
            text="3D Visualization of City Traffic Data<br><sub>Average Degree | Density | Carbon Emissions</sub>",
            x=0.5,
            y=0.95,
            xanchor='center',
            yanchor='top',
            font=dict(size=26, family='Calibri', color='#2F4F4F')
        ),
        scene=dict(
            xaxis=dict(
                title="Average Degree",
                tickfont=dict(size=16, family='Calibri', color='#2F4F4F'),
                gridcolor='#E0E0E0',
                linecolor='#D0D0D0',
                range=[df_clean['Average degree'].min() * 0.95, df_clean['Average degree'].max() * 1.05]
            ),
            yaxis=dict(
                title="Density",
                tickfont=dict(size=16, family='Calibri', color='#2F4F4F'),
                gridcolor='#E0E0E0',
                linecolor='#D0D0D0',
                range=[df_clean['Density'].min() * 0.95, df_clean['Density'].max() * 1.05]
            ),
            zaxis=dict(
                title="Normalized Carbon Emissions",
                tickfont=dict(size=16, family='Calibri', color='#2F4F4F'),
                gridcolor='#E0E0E0',
                linecolor='#D0D0D0',
                range=[df_clean[TARGET_FIELD].min() * 0.95,
                       df_clean[TARGET_FIELD].max() * 1.05]
            ),
            bgcolor='rgba(240,248,255,0.5)'  # 淡蓝色背景
        ),
        width=1000,
        height=800,
        font=dict(family='Calibri', size=16),
        margin=dict(l=0, r=0, t=50, b=0)
    )

    # 添加图例说明
    annotations = [
        dict(
            text="Point Size: Average Capacity<br>Point Color: Average Speed Limit (Viridis)",
            x=0.02, y=0.98, xref='paper', yref='paper',
            showarrow=False, align='left',
            bgcolor='rgba(255,255,255,0.8)',
            bordercolor='black',
            borderwidth=1,
            font=dict(size=16, family='Calibri')
        )
    ]

    fig.update_layout(annotations=annotations)

    # 保存为HTML文件
    output_file = f"cluster_result/3d_traffic_visualization_{suffix}_ALL_SCENARIOS.html"
    fig.write_html(output_file)
    print(f"3D可视化已保存到: {output_file}")

    # 显示图表
    fig.show()

    return fig

if __name__ == "__main__":
    print("开始创建3D交通数据可视化...")
    fig = create_3d_visualization()
    if fig:
        print("3D可视化创建完成！")
    else:
        print("创建可视化失败，请检查数据格式。")
