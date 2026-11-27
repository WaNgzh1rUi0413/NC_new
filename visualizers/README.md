# 绘图从哪里开始

**按附图图号找**：[Supplementary Figures S1–S13](../submission_figure_scripts/supplementary/README.md)，包含 10%/20% 对照、城市图集、开普敦空间诊断及南北分组分析。

**按论文图号找**：用[投稿子图清单](../submission_figure_scripts/README.md)，不要根据研究脚本名猜最终图号。检查用成图在[本机图集](../figures/submission_check/index.html)。[核查记录](../docs/figure_source_audit/README.md)说明哪些子图还有外部素材缺口。

**按科学问题找**：下表是日常分析入口。默认从项目根目录执行；即使同用一份数据，研究版本和投稿版本也不一定使用相同的 seed、配色、子图组合或输出目录。

| 想看什么 | 脚本 | 读图或使用时注意 |
|---|---|---|
| 改造前后，排放变化发生在哪里？ | [网格排放差](reconstruction_emissions_montage.py)、[流量对照](reconstruction_flow_comparison.py) | 用 `--revision-label revise_10pct` 或 `revise_20pct` 指定实验；`--shared-edges-only` 只比较共有边；选城逻辑见 [reconstruction_city_selection.py](reconstruction_city_selection.py)。 |
| 改造对各档 OD 有多大影响？ | [逐城市曲线](restruction.R)、[减排比例小提琴图](violin_reduction_1x10.R) | 城市曲线与跨样本分布不是同一种统计量。 |
| 不改造时不同城市/大洲的排放分布如何？ | [十档 OD](violin_plot_1x10.R)、[小提琴图](violin_plot.R)、[大洲类别占比](city_kind_pie_by_continent.py)、[极坐标图](global_plot.R) | 区别于上述“减排”图。 |
| 路网属性与排放怎样关联？ | [相关矩阵](matrix_corr.R)、[Python 相关热图](feature_correlation_heatmap.py)、[单变量](bubble_plot_single.R)、[变量对](bubble_plot_multi.R)、[三维图](3d_plot_nc.R)、[选城指标图](selected_city_indicator_emission.py) | Python 热图原名 coor.py；读取工作簿并写出相关矩阵。 |
| 模型预测是否可靠？ | [性能箱线图](performance_boxplot_by_scenario.py)、[多指标雷达图](radar_plot.py)、[预测与流形](topology_emission_manifold_fidelity.py) | 输入包括训练指标，部分分析还需已训练模型及 scaler。 |
| 哪些特征驱动模型？ | [SHAP 交互矩阵](shap_interaction_matrix.py)、[条件散点](shap_conditional_scatter.py)、[响应面](model_response_surface.py)、[跨 OD SHAP 图](research/README.md) | [shap_interaction_utils.py](shap_interaction_utils.py) 是共享模块而非独立图。 |
| 网络、聚类或空间演化？ | [流量演化](flow_evolution_network.py)、[聚类](visualize_cluster.py)、[相空间](topological_phase_space.py)、[城市地图](global_city_maps.py)、[研究图目录](research/) | 研究图包括南北分组、城市排放地图及其他版式。旧结果位置 `figures/visualizers_new/` 未改。 |

## 为什么还有模块内的图

下面的图直接依赖所在模块的中间文件或内部调用，因此保留在生产者旁边，不复制第二份实现：

| 模块 | 入口及用途 |
|---|---|
| 路网预处理 | [生成的节点/边是否正确](../preprocess_network/visualize_output_networks.py) |
| 路网改造 | [改造网络检查](../auto_revise/visualize_network.py)、[改造原理图](../auto_revise/plot_urban_reconstruction_principle.py) |
| 排放 | [改造场景比较](../carbon_emission_cal/visualize_modified_comparison.py) |
| 经济相关性 | [画图模块](../correlation_with_economy/visualizer.py)，由该目录的 main.py 调用 |
| 网络重要性分析 | [分析用流量图](../VE/traffic_analysis/plot_flow.py) |

新增通用研究图请放在本目录或 research 下，以“研究对象_图形或指标”命名；不要另建 visualizers_new2，也不要把开发中的脚本放进 figures 结果目录。
