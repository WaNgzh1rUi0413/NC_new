# 正文 Figure 2–5：绘图脚本、数据与子图源文件说明

## 1. 整理范围

本文件夹是正文 Figure 2–5 的可复现资料副本，**不包含 Figure 1**。整理过程仅执行复制操作，未移动或修改 `E:\PycharmProjects\NC_new` 中的原始文件及原始 PowerPoint 文件。

文件夹尽量保留了 `NC_new` 原有目录结构，使通过项目根目录定位输入文件的脚本仍可正常解析相对路径。除非下文另有说明，运行命令时应将本文件夹作为当前工作目录。

- `layout_sources/`：Figure 2–5 的可编辑组合 PPT。
- `figures/`：当前论文使用的 SVG 子图源文件。
- `visualizers/`：相关 Python 和 R 绘图脚本。
- `FILE_INVENTORY.csv`：所有文件的相对路径、字节大小和 SHA-256 校验值。

## 2. 共用数据与模型

- `data/数据_0307.xlsx`：140 个城市的主数据表。绘图脚本主要读取 `Sheet3`，其中包含城市信息、10 个路网指标、1×–10× OD 情景下的标准化碳排放，以及 Demand-sensitive 和 Demand-resilient 分类。
- `output/metrics_test_results_part_features_new_*_10_features_new_traffic_assignment.csv`：原始响应单位下的交叉验证结果。
- `output/metrics_test_results_part_features_new_*_10_features_new_traffic_assignment_normalized.csv`：Figure 2a、b 直接使用的标准化交叉验证结果。
- `output/shap_values_OD.csv` 至 `output/shap_values_10OD.csv`：Figure 3 使用的城市级汇总 SHAP 值。
- `all_models/xgboost_model_*_10OD_10_features_*traffic_assignment.pkl`：模型拟合评估、SHAP 分析和响应面分析使用的完整 10×OD XGBoost 模型集合。
- `scalers/X_scaler_*` 和 `scalers/y_scaler_*`：1×–10× OD 情景对应的特征缩放器和响应变量缩放器。
- `cluster/cluster_result/clustered_data_hierarchical_2_clusters_FEATURES.xlsx`：Figure 4 使用的两类城市层次聚类结果。

## 3. Figure 2

可编辑组合文件：`layout_sources/Figure2.pptx`。

| 子图 | 内容 | 绘图脚本 | 主要输入 | 当前 SVG |
|---|---|---|---|---|
| 2a | 不同 OD 情景下的模型性能雷达图 | `visualizers/radar_plot.py` | `output/metrics_test_results_part_features_new_*_10_features_new_traffic_assignment_normalized.csv` | `figures/model_performance_radar_normalized.svg` |
| 2b | 不同模型的残差误差分布 | `visualizers/performance_boxplot_by_scenario.py --metric RMSE_Normalized` | `output/metrics_test_results_part_features_new_*_10_features_new_traffic_assignment_normalized.csv` | `figures/model_rmse_normalized_boxplot_by_scenario.svg` |
| 2c1 | 以碳排放着色的城市 t-SNE 流形 | `visualizers/topology_emission_manifold_fidelity.py` | `data/数据_0307.xlsx`；`all_models/xgboost_model_*_10OD_10_features_*traffic_assignment.pkl`；`scalers/X_scaler_10OD_10_features_new_traffic_assignment.pkl`；`scalers/y_scaler_10OD_10_features_new_traffic_assignment.pkl` | `figures/topology_emission_mapping/topology_emission_manifold_t-sne_10OD.svg` |
| 2c2 | 折外预测碳排放与实际碳排放的对比 | 与 2c1 相同 | 与 2c1 相同，文件位置见上一行 | `figures/topology_emission_mapping/prediction_fidelity_topological_residuals_xgboost_10OD.svg` |
| 2c3 | 置换检验的零分布 | 与 2c1 相同 | 与 2c1 相同；缓存结果位于 `figures/topology_emission_mapping/permutation_null_r2_xgboost_10OD_1000.csv` | `figures/topology_emission_mapping/permutation_null_model_distribution_xgboost_10OD.svg` |

运行示例：

```powershell
python visualizers\radar_plot.py
python visualizers\performance_boxplot_by_scenario.py --metric RMSE_Normalized
python visualizers\topology_emission_manifold_fidelity.py
```

如需从原始模型评估结果重新计算标准化指标，可运行：

```powershell
python visualizers\normalized_metrics_from_scalers.py
```

## 4. Figure 3

可编辑组合文件：`layout_sources/Figure3.pptx`。

| 子图 | 内容 | 绘图脚本 | 主要输入 | 当前 SVG |
|---|---|---|---|---|
| 3a | 全局 SHAP 排名及城市级 SHAP 分布 | `visualizers/shap_lantingirl_summary_no_trend.py` | `data/数据_0307.xlsx`；`all_models/xgboost_model_*_10OD_10_features_*traffic_assignment.pkl`；`scalers/X_scaler_10OD_10_features_new_traffic_assignment.pkl`；`output/shap_values_OD.csv` 至 `output/shap_values_10OD.csv` | `figures/shap_lantingirl/shap_lantingirl_summary_no_trend_xgboost_1-10OD.svg` |
| 3b | 前四个关键指标在不同需求情景下的重要性占比 | `visualizers/visualize_shap_od.py` | `output/shap_values_*.csv` | `figures/shap_top4_2d_grouped_trend.svg` |
| 3c1–c4 | 前四个关键指标与碳排放之间的边际关系 | `visualizers/plot_dots.py` | `data/数据_0307.xlsx`；`output/shap_values_10OD.csv` | `figures/first4_features_fit_10OD.svg` |
| 3d1–d6 | 指标两两组合的模型响应面 | `visualizers/model_response_surface.py` | `data/数据_0307.xlsx`；`all_models/xgboost_model_*_10OD_10_features_*traffic_assignment.pkl`；`scalers/X_scaler_10OD_10_features_new_traffic_assignment.pkl`；`scalers/y_scaler_10OD_10_features_new_traffic_assignment.pkl` | `figures/shap_interactions/model_response_surfaces_xgboost_10OD.svg` |

共用辅助脚本：`visualizers/shap_interaction_utils.py`。

运行示例：

```powershell
python visualizers\shap_lantingirl_summary_no_trend.py
python visualizers\visualize_shap_od.py
python visualizers\plot_dots.py
python visualizers\model_response_surface.py
```

SHAP 汇总脚本默认对所有可用的 10×OD XGBoost 模型取平均。只有在进行快速调试时，才建议通过环境变量 `SHAP_MAX_MODELS` 限制模型数量。

## 5. Figure 4

可编辑组合文件：`layout_sources/Figure4.pptx`。

| 子图 | 内容 | 绘图脚本 | 主要输入 | 当前 SVG 或源文件 |
|---|---|---|---|---|
| 4a | 四个关键指标构成的联合特征空间及城市类别 | `visualizers/3d_plot_nc.R`、`visualizers/bubble_plot_single_3d.py` | `data/数据_0307.xlsx`；`cluster/cluster_result/clustered_data_hierarchical_2_clusters_FEATURES.xlsx` | `figures/bubble_single_3d_svg_layers_4panels_1OD_5OD_10OD_features.svg` |
| 4b–d | 1×、5× 和 10× OD 下的分类截面 | `visualizers/bubble_plot_single.R`，随后由 `bubble_plot_single_3d.py` 组合 | 原始数据：`data/数据_0307.xlsx`、`cluster/cluster_result/clustered_data_hierarchical_2_clusters_FEATURES.xlsx`；组合脚本输入：12 个 `figures/bubble_single_{average_capacity,average_speed_limit,average_degree,density}_nc_{1OD,5OD,10OD}_features.svg` | 12 个 `figures/bubble_single_*_{1OD,5OD,10OD}_features.svg` |
| 4e | 不同大洲的碳排放分布 | `visualizers/violin_plot_1x10.R` | `data/数据_0307.xlsx` | `figures/carbon_emission_violin_1x10.svg` |
| 4f | 布拉格和洛杉矶的流量/容量比演化 | `visualizers/flow_evolution_network.py` | 140 城市节点：`network/*-original_node.csv`；140 城市流量：`flow/original/flow{1,5,10}/*-original_flow.csv`；城市信息：`data/数据_0307.xlsx`；自动选城辅助表：`carbon_emission_cal/output/original/analysis_original.xlsx` | `figures/spatiotemporal_flow_evolution_vc_ratio.svg` |

运行示例：

```powershell
Rscript visualizers\bubble_plot_single.R
python visualizers\bubble_plot_single_3d.py
Rscript visualizers\violin_plot_1x10.R
python visualizers\flow_evolution_network.py
```

Figure 4f 所需的节点坐标和 1×、5×、10× OD 原始流量均已按 140 个城市完整归档。当前脚本设置 `CITY_SELECTION_MODE = "manual"`，并通过 `MANUAL_CITY_IDS = [69, 136]` 复现正文中展示的布拉格和洛杉矶；可修改该列表绘制任意城市，或切换为 `"auto"` 后依据城市规模、类别和碳排放排序自动选择代表城市。

由 R 生成的单指标 SVG 也已保留，因为 Python 组合脚本会将这些文件作为矢量图层导入。

## 6. Figure 5

可编辑组合文件：`layout_sources/Figure5.pptx`。

| 子图 | 内容 | 绘图脚本 | 主要输入 | 当前 SVG 或源文件 |
|---|---|---|---|---|
| 5a | 四类 10% 路网改造下的路段级碳排放变化 | `visualizers/reconstruction_emissions_montage.py` | 城市信息：`data/数据_0307.xlsx`；140 城市完整原始路网：`flow/original/traffic_assignment_input/*-originalnew_{node,link,od}.csv`；140 城市完整改造路网：`auto_revise/output/revise_10pct/neighbor_seed_01/modified_*/*-modified_*_{node,link}.csv`；140 城市 1×/5×/10× OD 原始路段排放：`carbon_emission_cal/output/original/flow{1,5,10}/updated/updated_*-original_flow.csv`；140 城市、10 个 neighbor seeds、四类改造和 1×/5×/10× OD 的完整改造路段排放：`carbon_emission_cal/output/revise_10pct/neighbor_seed_{01..10}/flow{1,5,10}_modified_*/updated/updated_*-modified_*_flow.csv` | `figures/reconstruction_comparison/revise_10pct/neighbor_seed_summary/reconstruction_emissions_diff_city*_10OD_shared_edges.svg` |
| 5b | 代表性城市改造前后的碳排放轨迹 | `visualizers/restruction.R` | 原始汇总：`carbon_emission_cal/output/original/analysis_original.xlsx`；改造汇总：`carbon_emission_cal/output/revise_10pct/neighbor_seed_{01..10}/analysis_modified_{capacity,degree,density,speed_limit}.xlsx`；城市名称与分类：`data/数据_0307.xlsx` | `figures/reconstruction/neighbor_seed_summary_revise_10pct/reconstruction_City{30,97,128}.svg` |
| 5c | 104 个 Demand-sensitive 城市的碳减排分布 | `visualizers/violin_reduction_1x10.R` | `carbon_emission_cal/output/original/analysis_original.xlsx`；`carbon_emission_cal/output/revise_10pct/neighbor_seed_{01..10}/analysis_modified_{capacity,degree,density,speed_limit}.xlsx`；`data/数据_0307.xlsx` | `figures/carbon_reduction_violin_1x10_neighbor_seed_summary_revise_10pct.svg` |

运行示例：

```powershell
python visualizers\reconstruction_emissions_montage.py --revision-label revise_10pct --city-id 30 --shared-edges-only
python visualizers\reconstruction_emissions_montage.py --revision-label revise_10pct --city-id 97 --shared-edges-only
python visualizers\reconstruction_emissions_montage.py --revision-label revise_10pct --city-id 128 --shared-edges-only
python visualizers\run_selected_heatmap_cities.py
Rscript visualizers\restruction.R
Rscript visualizers\violin_reduction_1x10.R
```

Figure 5a 的输入已按 140 个城市完整归档，而不是仅保留正文展示城市。热力图脚本使用 `neighbor_seed_01` 的改造路网作为显示几何，并对 `neighbor_seed_01` 至 `neighbor_seed_10` 的路段排放结果求平均。当前六大洲代表城市清单保存在 `data/heatmap_selected_cities.csv`：

| 大洲 | 城市 | City ID |
|---|---|---:|
| 亚洲 | Guiyang | 30 |
| 欧洲 | Reykjavík | 128 |
| 北美洲 | San Francisco | 91 |
| 南美洲 | Brasília | 112 |
| 非洲 | Cape Town | 120 |
| 大洋洲 | Melbourne | 88 |

运行 `python visualizers\run_selected_heatmap_cities.py` 可依次重绘这六个城市；也可以继续使用 `reconstruction_emissions_montage.py --city-id <ID>` 绘制完整输入中的任意城市。


## 7. 软件依赖

Python 脚本按具体任务使用以下软件包：

`pandas`、`numpy`、`matplotlib`、`scipy`、`scikit-learn`、`joblib`、`shap`、`xgboost`、`networkx`、`openpyxl` 和 `svgutils`。

R 脚本按具体任务使用以下软件包：

`ggplot2`、`readxl`、`dplyr`、`tidyr`、`svglite`、`gridExtra`、`ggprism` 和 `gghalves`。

本文件夹保存的是当前正文 Figure 2–5 所对应的分析状态和绘图资料。若需要长期公开复现，还应另外归档完整的软件环境、原始 OpenStreetMap 路网获取流程及全部上游计算代码。
