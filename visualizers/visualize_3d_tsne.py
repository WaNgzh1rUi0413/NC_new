import pandas as pd
import numpy as np
import plotly.graph_objects as go
from sklearn.manifold import TSNE
import warnings
import os
warnings.filterwarnings('ignore')

# 项目数据路径（相对项目根）
DATA_PATH = r'data/数据_0307.xlsx'

# 特征列（与 shap_new.ipynb 中一致）
FEATURE_COLS = [
    'Average degree', 'Clustering coefficient', 'Pearson degree correlation',
    'Efficiency', 'Transitivity', 'Node Num',
    'Characteristic path length', 'Average node strength'
]

# 目标列
TARGET_COL = 'Normalized carbon emissions_OD'

# 可选：限制样本数（None 表示使用全部）
SAMPLE_SIZE = None

print("正在从 Excel 加载数据...")
df = pd.read_excel(DATA_PATH, sheet_name=0)
print(f"原始数据行数: {len(df)}, 列数: {df.shape[1]}")

# 选择 X 与 y
missing_features = [c for c in FEATURE_COLS if c not in df.columns]
if missing_features:
    raise ValueError(f"缺少特征列: {missing_features} 在 {DATA_PATH}")
if TARGET_COL not in df.columns:
    raise ValueError(f"缺少目标列: {TARGET_COL} 在 {DATA_PATH}")

X = df[FEATURE_COLS].copy()
y = df[[TARGET_COL]].copy()

# 如果指定 SAMPLE_SIZE，截取前 SAMPLE_SIZE 条样本
if SAMPLE_SIZE is not None:
    X = X.iloc[:SAMPLE_SIZE]
    y = y.iloc[:SAMPLE_SIZE]

print(f"用于可视化的样本数: {len(X)}, 特征数: {X.shape[1]}")

print("\n正在进行 t-SNE 降维（%d 维 -> 3 维）..." % X.shape[1])
tsne = TSNE(n_components=3, random_state=42, perplexity=min(30, max(5, X.shape[0]-1)))
X_tsne = tsne.fit_transform(X.values)
print("t-SNE 降维完成！")

# y 为一列，进行单目标可视化
y_values = y.values.ravel()

# 创建悬停文本
hover_texts = []
for i in range(len(y_values)):
    hover_text = f'样本 {i+1}<br>'
    for j, col in enumerate(FEATURE_COLS):
        hover_text += f'{col}: {X.iloc[i, j]:.3f}<br>'
    hover_text += f'{TARGET_COL}: {y_values[i]:.3f}'
    hover_texts.append(hover_text)

# 创建3D散点图
fig = go.Figure(data=go.Scatter3d(
    x=X_tsne[:, 0],
    y=X_tsne[:, 1],
    z=X_tsne[:, 2],
    mode='markers',
    marker=dict(
        size=6,
        color=y_values,
        colorscale='Viridis',
        showscale=True,
        colorbar=dict(title=dict(text=TARGET_COL, font=dict(size=12))),
        line=dict(color='black', width=0.3),
        opacity=0.9
    ),
    text=hover_texts,
    hovertemplate='%{text}<extra></extra>'
))

fig.update_layout(
    title=dict(text=f'{TARGET_COL} 的 3D t-SNE 可视化', x=0.5, font=dict(size=16)),
    scene=dict(
        xaxis_title='t-SNE 第一维',
        yaxis_title='t-SNE 第二维',
        zaxis_title='t-SNE 第三维',
        xaxis=dict(gridcolor='lightgray', showbackground=True, backgroundcolor='white'),
        yaxis=dict(gridcolor='lightgray', showbackground=True, backgroundcolor='white'),
        zaxis=dict(gridcolor='lightgray', showbackground=True, backgroundcolor='white'),
        camera=dict(eye=dict(x=1.2, y=1.2, z=1.2))
    ),
    width=1000,
    height=800,
    margin=dict(l=0, r=0, t=50, b=0)
)

# 输出文件
output_path = 'visualizations'
os.makedirs(output_path, exist_ok=True)
out_file = os.path.join(output_path, f'{TARGET_COL}_3d_tsne.html')
fig.write_html(out_file)
print(f"已保存交互式 HTML 文件: {out_file}")

