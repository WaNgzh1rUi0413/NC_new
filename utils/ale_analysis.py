import pandas as pd
import matplotlib.pyplot as plt
import matplotlib
import seaborn as sns
import numpy as np
import warnings
import joblib
import os
import pickle
from PyALE import ale

# --- 基础配置 ---
warnings.filterwarnings('ignore')
# 设置学术风格：whitegrid 保证背景干净，font 设置为 Calibri
sns.set_theme(style="whitegrid", font="Calibri", context="notebook")
matplotlib.rcParams['axes.unicode_minus'] = False

# 创建输出目录
output_dir = "figures"
if not os.path.exists(output_dir):
    os.makedirs(output_dir)

# --- 1. 数据与模型加载 (逻辑保持不变) ---
FEATURE_COLS = [
    'Average degree', 'Clustering coefficient', 'Pearson degree correlation',
    'Efficiency', 'Transitivity', 'Density', 'Node Num',
    'Characteristic path length', 'Average node strength',
]

kind = 'OD'
feature_num = len(FEATURE_COLS)
df_path = "data/数据_0307.xlsx"
model_path = f"all_models/random_forest_model_902_{kind}_9_features_new_traffic_assignment.pkl"

# 加载数据
DF = pd.read_excel(df_path, sheet_name='Sheet1').drop(columns=['NO'])

# 加载 Scaler 并转换数据
with open(f"scalers/X_scaler_{kind}_{feature_num}_features_new_traffic_assignment.pkl", "rb") as f:
    X_scaler = pickle.load(f)

X_scaled = pd.DataFrame(X_scaler.transform(DF[FEATURE_COLS]), columns=FEATURE_COLS)
train_data = X_scaled
model = joblib.load(model_path)


# --- 2. 核心函数：提取树分裂阈值 ---
def analyze_feature_splits(model, feature_name, feature_columns):
    feature_idx = list(feature_columns).index(feature_name)
    all_thresholds = []
    # 遍历森林中所有树的决策节点
    for estimator in model.estimators_:
        tree = estimator.tree_
        node_indicator = tree.feature == feature_idx
        all_thresholds.extend(tree.threshold[node_indicator])
    return np.array(all_thresholds)


# --- 3. 生成美化的 ALE 图 (保持之前的高质量标准) ---
print("正在生成 ALE 图...")
for feat in ['Density', 'Average degree', 'Node Num']:
    fig, ax = plt.subplots(figsize=(8, 6))
    # 计算 ALE 效应
    ale_eff = ale(X=train_data, model=model, feature=[feat], grid_size=40, include_CI=True, plot=False)

    # 绘制主效应线和置信区间
    ax.plot(ale_eff.index, ale_eff.iloc[:, 0], color='#2E5A88', lw=2.5, label='ALE Main Effect')
    if 'lower' in ale_eff.columns:
        ax.fill_between(ale_eff.index, ale_eff['lower'], ale_eff['upper'], color='#2E5A88', alpha=0.15, label='95% CI')

    ax.set_title(f'Accumulated Local Effects (ALE) - {feat}', fontsize=14, fontweight='bold', pad=15)
    ax.set_xlabel(f'{feat} (Scaled Value)', fontsize=12)
    ax.set_ylabel('Effect on Prediction (Relative to Mean)', fontsize=12)
    ax.axhline(0, color='black', linestyle='--', alpha=0.3)
    plt.tight_layout()
    plt.savefig(f"{output_dir}/ALE_{feat}.png", dpi=300)
    plt.close()

# --- 4. 生成更新版分裂逻辑溯源图 (仅保留直方图和 Rug Plot) ---
print("正在生成更新版分裂逻辑溯源图...")
target_feat = 'Node Num'
splits = analyze_feature_splits(model, target_feat, train_data.columns)

fig, ax = plt.subplots(figsize=(10, 6))

# 绘制直方图：去掉了 kde=True (蓝色实线)
sns.histplot(splits, bins=45, kde=False, color='#2E5A88', alpha=0.7,
             edgecolor='white', label='Split Threshold Frequency', ax=ax)

# 绘制底部原始数据分布线 (Rug Plot)
sns.rugplot(train_data[target_feat], color='#D62728', alpha=0.4,
            height=0.04, label='Actual Data Distribution', ax=ax)

# 修饰图表
ax.set_title(f'Model Internal Splitting Distribution: {target_feat}', fontsize=14, fontweight='bold', pad=15)
ax.set_xlabel(f'{target_feat} Value (Scaled)', fontsize=12)
ax.set_ylabel('Frequency of Decision Splits', fontsize=12)
ax.legend(loc='upper right', frameon=True)

plt.tight_layout()
plt.savefig(f"{output_dir}/Split_Analysis_Simple_{target_feat}.png", dpi=300)
plt.show()

# 统计核心区间
counts, bin_edges = np.histogram(splits, bins=45)
max_idx = np.argmax(counts)
print("-" * 30)
print(f"该特征的逻辑转折核心区间为: [{bin_edges[max_idx]:.3f}, {bin_edges[max_idx + 1]:.3f}]")