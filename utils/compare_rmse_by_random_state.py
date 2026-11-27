"""
方差分析(ANOVA)和Kruskal-Wallis检验
用于检验不同随机状态下模型性能(RMSE)的差异
"""

import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from scipy.stats import f_oneway, kruskal

# 配置常量
INPUT_FILE = "output/metrics_test_results_part_features_new_OD_10_features.csv"
OUTPUT_FIGURE_DIR = "figures"
OUTPUT_FIGURE_FILE = "figures/metrics_test_results.svg"
MIN_GROUP_SIZE = 2  # 最小组样本数
XTICK_INTERVAL = 5  # X轴刻度间隔

# 确保输出目录存在
os.makedirs(OUTPUT_FIGURE_DIR, exist_ok=True)

# 读取数据
df = pd.read_csv(INPUT_FILE)

# 数据预处理
df["RMSE"] = pd.to_numeric(df["RMSE"], errors="coerce")
df = df.dropna(subset=["RMSE", "Model_Type", "Random_State"])

# 按 Random_State 分组
groups = [group["RMSE"].values for _, group in df.groupby("Random_State")]

# 过滤掉样本数太少的组
groups = [g for g in groups if len(g) >= MIN_GROUP_SIZE]

print(f"有效 random_state 组数: {len(groups)}")

# 统计检验
anova_result = f_oneway(*groups)
kruskal_result = kruskal(*groups)

print("=== 不同 random_state 间 RMSE 差异检验 ===")
print(f"ANOVA 检验 p值: {anova_result.pvalue:.6f}")
print(f"Kruskal-Wallis 检验 p值: {kruskal_result.pvalue:.6f}")

# 绘制箱线图
plt.figure(figsize=(12, 6))
ax = sns.boxplot(x="Random_State", y="RMSE", data=df, palette="Set3")

# 设置图表标题和坐标轴标签
plt.title("Model Performance Under Different Random States")
plt.xlabel("Random State")
plt.ylabel("RMSE")

# 设置X轴刻度：每隔5个显示一个标签
random_states_sorted = sorted(df["Random_State"].unique())
xtick_indices = np.arange(0, len(random_states_sorted), XTICK_INTERVAL)
ax.set_xticks(xtick_indices)
ax.set_xticklabels([str(random_states_sorted[i]) for i in xtick_indices], rotation=45)

# 保存和显示图表
plt.tight_layout()
plt.savefig(OUTPUT_FIGURE_FILE)
plt.show()
