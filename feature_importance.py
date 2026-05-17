import pandas as pd
import matplotlib.pyplot as plt
import matplotlib
import numpy as np
import warnings
import joblib
import glob
import os
import pickle
from sklearn.preprocessing import StandardScaler, MinMaxScaler
matplotlib.rcParams['axes.unicode_minus'] = False
matplotlib.rcParams['font.family'] = 'Calibri'
matplotlib.rcParams['font.serif'] = 'Calibri'
warnings.filterwarnings('ignore')

FEATURE_COLS = [
                'Average degree', 'Clustering coefficient', 'Pearson degree correlation',
                'Efficiency', 'Transitivity','Density',
                'Characteristic path length', 'Average node strength',
                "Average speed limit","Average capacity"
            ]

# 数据加载
DF = pd.read_excel("./data/数据_0307.xlsx", sheet_name='Sheet3')
DF = DF.drop(columns=['NO'])
DF.describe()

# ==== SHAP计算准备 ====
import shap

# 定义所有场景
kinds = ['OD'] + [f'{i}OD' for i in range(2, 11)]
feature_num = len(FEATURE_COLS)

# 存储每个场景的前五个特征占比
top4_features_results = {}

for kind in kinds:
    print(f"处理场景: {kind}")

    # 读取所有模型
    model_files = glob.glob(f"all_models/catboost_model_*_{kind}_{feature_num}_features_*traffic_assignment.pkl")

    if not model_files:
        print(f"警告: 未找到 {kind} 的模型文件")
        continue

    # 预备输入数据：保持与训练阶段一致
    X_scaler_path = f"scalers/X_scaler_{kind}_{feature_num}_features_new_traffic_assignment.pkl"
    y_scaler_path = f"scalers/y_scaler_{kind}_{feature_num}_features_new_traffic_assignment.pkl"

    if os.path.exists(X_scaler_path):
        with open(X_scaler_path, "rb") as f:
            X_scaler = pickle.load(f)
    else:
        warnings.warn(f"未找到保存的 X_scaler ({kind})，使用当前数据重新拟合 StandardScaler")
        X_scaler = MinMaxScaler().fit(DF[FEATURE_COLS])

    if os.path.exists(y_scaler_path):
        with open(y_scaler_path, "rb") as f:
            y_scaler = pickle.load(f)
    else:
        warnings.warn(f"未找到保存的 y_scaler ({kind})，使用当前数据重新拟合 MinMaxScaler")
        y_scaler = MinMaxScaler().fit(DF[[f'Normalized carbon emissions_{kind}']])

    X_scaled = pd.DataFrame(X_scaler.transform(DF[FEATURE_COLS]), columns=FEATURE_COLS)
    y_scaled = pd.DataFrame(
        y_scaler.transform(DF[[f'Normalized carbon emissions_{kind}']]),
        columns=[f'Normalized carbon emissions_{kind}']
    )

    temp_df = pd.concat([X_scaled, y_scaled], axis=1)
    train_data = temp_df.drop(columns=[f'Normalized carbon emissions_{kind}'])
    train_label = temp_df[f'Normalized carbon emissions_{kind}'].values

    # 针对所有模型计算shap值，最后求平均
    all_shap_values = []
    for model_file in model_files:
        model = joblib.load(model_file)
        explainer = shap.TreeExplainer(model)
        shap_values = explainer.shap_values(train_data)
        all_shap_values.append(np.array(shap_values))

    # 多个模型的shap值均值
    shap_values_mean = np.mean(np.stack(all_shap_values), axis=0)

    # 计算每个特征的平均绝对SHAP值
    feature_importance = np.mean(np.abs(shap_values_mean), axis=0)

    # 获取前四个最重要的特征
    top4_indices = np.argsort(feature_importance)[::-1][:4]
    top4_features = [FEATURE_COLS[i] for i in top4_indices]
    top4_importance = feature_importance[top4_indices]

    # 计算每个特征的占比（所有特征）
    total_importance = np.sum(feature_importance)
    feature_percentages = (feature_importance / total_importance) * 100
    top4_percentages = (top4_importance / total_importance) * 100

    top4_features_results[kind] = {
        'features': top4_features,
        'percentages': top4_percentages,
        'all_features': FEATURE_COLS,
        'all_percentages': feature_percentages
    }

    print(f"{kind} 前4个特征: {top4_features}")
    print(f"所有特征占比: {dict(zip(FEATURE_COLS, feature_percentages.round(2)))}")
    print("-" * 50)

# 定义要分析的4个特定特征
target_features = ['Average capacity', 'Average speed limit', 'Density', 'Average degree']

# 绘制5副柱状图：每个图显示一个特征在不同场景下的占比变化
fig, axes = plt.subplots(2, 2, figsize=(18, 12))
axes = axes.flatten()

# 为每个特征创建一幅图
for idx, feature in enumerate(target_features):
    ax = axes[idx]
    feature_data = []

    # 收集该特征在所有场景中的占比
    for kind in kinds:
        if kind in top4_features_results:
            features = top4_features_results[kind]['features']
            percentages = top4_features_results[kind]['percentages']

            # 找到该特征在当前场景中的占比
            if feature in features:
                feature_index = features.index(feature)
                percentage = percentages[feature_index]
            else:
                percentage = 0  # 如果特征不在前五中，占比为0
        else:
            percentage = 0

        feature_data.append(percentage)

    # 绘制柱状图
    # 马卡龙配色方案
    macaron_colors = ['#fdc1c1', '#e1f8c0', '#ffb3dd', '#acffff', '#eeacff', 
                      '#bbc4ff', '#b7e4ff', '#b0ffb0', '#f8f4c0', '#aeffe4']
    bars = ax.bar(kinds, feature_data, color=macaron_colors[:len(kinds)])
    ax.set_title(f'{feature} SHAP Importance', fontsize=36, fontweight='bold')
    ax.set_xlabel('Scenario', fontsize=28)
    ax.set_ylabel('SHAP Importance (%)', fontsize=28)
    ax.tick_params(axis='x', rotation=45, labelsize=20)
    ax.tick_params(axis='y', labelsize=22)

    # 添加数值标签
    for bar, value in zip(bars, feature_data):
        if value > 0:
            ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.1,
                    f'{value:.1f}', ha='center', va='bottom', fontsize=18)

# 隐藏最后一个子图（如果有的话）
if len(axes) > 5:
    axes[4].set_visible(False)
    axes[5].set_visible(False)

plt.tight_layout()
plt.savefig("figures/feature_shap_comparison.svg", format='svg', dpi=1000, bbox_inches='tight', transparent=True)
plt.close()

print("Completed! Results saved as 'figures/feature_shap_comparison.svg'")

# ==== 分析OD场景下城市饱和度均值 ====
print("\n开始分析OD场景下城市饱和度均值...")

import re

# OD场景对应的文件夹名称
od_scenarios = ['flow0.5', 'flow1', 'flow1.5', 'flow2', 'flow2.5', 'flow3', 'flow3.5', 'flow4', 'flow4.5', 'flow5']
scenario_labels = ['OD', '2OD', '3OD', '4OD', '5OD', '6OD', '7OD', '8OD', '9OD', '10OD']

saturation_means = {}

for scenario, label in zip(od_scenarios, scenario_labels):
    print(f"处理场景: {label}")
    folder_path = f"flow/{scenario}"
    saturation_values = []

    # 遍历90个城市的CSV文件
    for city_id in range(1, 91):
        csv_file = f"{folder_path}/{city_id}_flow.csv"
        try:
            with open(csv_file, 'r', encoding='utf-8') as f:
                # 读取第二行，提取ConLinkPer值
                lines = f.readlines()
                if len(lines) >= 2:
                    second_line = lines[1].strip()
                    # 使用正则表达式提取数值
                    match = re.search(r'ConLinkPer=([\d.]+)', second_line)
                    if match:
                        saturation = float(match.group(1))
                        saturation_values.append(saturation)
        except FileNotFoundError:
            print(f"警告: 找不到文件 {csv_file}")
        except Exception as e:
            print(f"读取文件 {csv_file} 时出错: {e}")

    if saturation_values:
        mean_saturation = np.mean(saturation_values)
        saturation_means[label] = mean_saturation
        print(f"{label}: {len(saturation_values)} 个城市, 平均饱和度 = {mean_saturation:.4f}")
    else:
        print(f"{label}: 未找到有效数据")

print("\n所有场景的平均饱和度:")
for scenario, mean_val in saturation_means.items():
    print(f"{scenario}: {mean_val:.4f}")

# 绘制饱和度均值柱状图
fig, ax = plt.subplots(figsize=(12, 6))

scenarios = list(saturation_means.keys())
means = list(saturation_means.values())

# 马卡龙配色方案
macaron_colors = ['#fdc1c1', '#e1f8c0', '#ffb3dd', '#acffff', '#eeacff', 
                  '#bbc4ff', '#b7e4ff', '#b0ffb0', '#f8f4c0', '#aeffe4']

bars = ax.bar(scenarios, means, color=macaron_colors[:len(scenarios)])
ax.set_title('Average Saturation Degree by OD Scenario', fontsize=40, fontweight='bold')
ax.set_xlabel('OD Scenario', fontsize=32)
ax.set_ylabel('Average Saturation Degree', fontsize=32)
ax.tick_params(axis='x', rotation=45, labelsize=24)
ax.tick_params(axis='y', labelsize=24)

# 添加数值标签
for bar, value in zip(bars, means):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.001,
            f'{value:.4f}', ha='center', va='bottom', fontsize=22)

plt.tight_layout()
plt.savefig("figures/od_saturation_comparison.svg", format='svg', dpi=1000, bbox_inches='tight', transparent=True)
plt.close()

print("完成! OD场景饱和度分析结果已保存为 'figures/od_saturation_comparison.svg'")

# ==== 输出各特征在不同kind下的SHAP占比表格 ====
print("\n" + "="*80)
print("生成各特征在不同kind下的SHAP值占比表格...")
print("="*80)

# 创建DataFrame：行为特征，列为kind
shap_percentage_table = pd.DataFrame(index=FEATURE_COLS, columns=kinds)

for kind in kinds:
    if kind in top4_features_results:
        all_features = top4_features_results[kind]['all_features']
        all_percentages = top4_features_results[kind]['all_percentages']
        
        for feat, pct in zip(all_features, all_percentages):
            shap_percentage_table.loc[feat, kind] = pct

# 转换为数值类型
shap_percentage_table = shap_percentage_table.astype(float)

# 显示表格
print("\n各特征在不同kind下的SHAP值占比 (%):\n")
print(shap_percentage_table.round(2).to_string())

# 保存为CSV
output_path = "feature_importance/shap_percentage_by_kind.csv"
os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else ".", exist_ok=True)
shap_percentage_table.round(4).to_csv(output_path)
print(f"\n表格已保存至: {output_path}")

# 同时保存一份带均值的详细表格
shap_percentage_table['Mean'] = shap_percentage_table.mean(axis=1)
shap_percentage_table['Std'] = shap_percentage_table[kinds].std(axis=1)
shap_percentage_table_sorted = shap_percentage_table.sort_values('Mean', ascending=False)

print("\n按均值排序的详细表格 (包含均值和标准差):\n")
print(shap_percentage_table_sorted.round(2).to_string())

# 保存详细表格
detailed_output_path = "feature_importance/shap_percentage_detailed.csv"
shap_percentage_table_sorted.round(4).to_csv(detailed_output_path)
print(f"\n详细表格已保存至: {detailed_output_path}")