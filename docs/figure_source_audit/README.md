# 投稿 Figure 2-6 本地绘图脚本核查

核查日期：2026-11-24。

投稿对象：`C:\Users\Wlov3X\Desktop\Submission\NC submission\revision_20261110\Figures\Figure_2.pdf` 至 `Figure_6.pdf`。

## Figure 5 最新补件：2026-11-25

已接入 [figure5_plotting_pipeline](../../submission_figure_scripts/figure5_plotting_pipeline/README.md)，来源 ZIP 的 SHA-256 为 `4055D67B3779311ED04B65976D085B299B52A3048C18D89AD03D69267F0607F5`。本机重跑 8 步全部通过；GGMCF 文件 SHA-256 与包说明一致。5b 策略表 1040 行、三档地图表 312 行、标注表 10 行。5a 的底图、七城参考组件及第 2 页 PPT 排版均已找到；检查目录中验证了 5a/5b/5c 的 8/4/1 个 SVG。未对整幅图与投稿 PDF 做逐像素比对。以下旧记录中的 5a/5b 缺项已由本补件取代。

## 早期整理与试跑：2026-11-25

按后续要求，先整理可用部分到 [`submission_figure_scripts/`](../../submission_figure_scripts/README.md)，不再等待全部缺口补齐。入口按最终图号命名，原文件保持不变；原始快照及 SHA-256 一并保存。

本次实际运行 20 个步骤，18 个成功。2 个失败步骤均属 Figure 5b：缺 GGMCF 排名文件，因而无法生成其派生 top10 CSV；未生成兜底排名。Figure 5b 数据准备与基础策略转换图已成功。Figure 2d 未执行，Figure 5a 只生成七城热图组件，不含整体地图/PPT 排版。其他子图均生成了对应检查输出。

集中查看 [`figures/submission_check/index.html`](../../figures/submission_check/index.html)，逐项状态见 `figures/submission_check/run_status.json`。输出只写到新的检查目录，不覆盖原有图。已检查 PNG 不为空白、检查页链接存在以及来源快照校验值一致；这不代表所有子图已经与投稿版样式完全一致。

## 补充核查：桌面“绘图副本”

同日追加核查 `C:\Users\Wlov3X\Desktop\绘图副本` 中全部三个 ZIP。以下结论更新原核查中相应项，其余章节保留为首轮核查记录。

**补充后仍未达到“全部投稿子图具有完整脚本及依赖”的条件，因此尚未执行最终脚本集的批量复制、重命名。** 已将 ZIP 中 Python/R/Markdown 文件解压到 `tmp/figure_source_audit/supplemental_sources/` 供核对，未修改原 ZIP 和源码；没有解压缓存字节码。

| 来源 ZIP | 补齐内容 | 对投稿最终编号的映射与剩余问题 |
|---|---|---|
| `图2代码.zip` | 2a 箱线图、2b 雷达图、2c 配色/标注版，另有 2d APE 入口 | 2c 的新脚本按 APE 16%-32% 选标注城市，补充了此前缺失的标注逻辑。2d 只有入口，不含兼容的底层地图实现。 |
| `3d气泡图+各大洲碳排图代码.zip` | 4a 三维气泡、4b 类别/排放地图 | 这两份代码仍为橙色配色，与投稿紫/蓝不同。地图模块不是 2d 所需 APE 版本。 |
| `Figure5_plotting_code.zip` | 5a 七城热图及引擎；5b 策略数据、三张全球地图、占比折线和城市矩阵；5c 小提琴 | ZIP 内旧编号不等于投稿编号：`Figure5a_02/03/04` 实际支撑投稿 5b；`Figure5b_emission_reduction_violin.R` 实际是投稿 5c。此前未找到的 5b 主要绘图代码现已找到。 |

### 仍需补齐或确认

1. **Figure 2d 的兼容地图模块缺失。** ZIP 入口 `plot_figure2d_ape_world_map.py` 第 5-16 行导入 `plot_figure2_c2_world_map`，其中要求 `APE_COLORS_8`，第 36 行还向 `plot_map()` 传 `bin_colors`。静态 AST 检查确认：另一 ZIP 中的地图模块及项目当前同名模块均没有定义 `APE_COLORS_8`，`plot_map()` 也都不接受 `bin_colors` 或任意关键字参数。不能把这个入口单独存在当作完整实现；需找到原 APE 地图版本，或另行明确修复并验证。
2. **Figure 5a 是脚本组件加手工排版，不存在完整整体绘图脚本的证据。** ZIP 的 README 明确注明全球底图、气泡、热图位置、城市名和引线由 PowerPoint 组合，并列出 `G:\nc\Figure5_map_atomic_clean.png` 和 `G:\nc\图5_scientific_illustrator_v1.pptx`。两者均未包含在这三个 ZIP 内。这属于排版源文件缺口，不等同于热图分析代码缺失。若接受“组件脚本 + PPT”作为支撑，应补充这两个实际文件，不能虚构一个整体生成脚本。
3. **Figure 5b 的 GGMCF 注释输入未随 ZIP 提供。** `Figure5a_04_strategy_share_and_city_matrix.R` 默认读桌面 `GGMCF_top500cities.txt`，或通过位置参数指定其他路径；三个 ZIP 中没有此文件，本机当前桌面根目录也未找到。数据准备 -> share/matrix -> maps 是依赖顺序，地图会读 share/matrix 导出的 top10 CSV。
4. 尚未重新执行这些新提供的脚本。Figure 5 ZIP 原先对应另一台机器的目录层级和 R 环境；批量改名还需同步 Python 内部导入与项目根目录解析，不能仅更改文件名。

待以上缺口补齐后，建议最终命名：`Figure2a.py`、`Figure2b.py`、`Figure2c.py`、`Figure2d.py`、`Figure3a.py` 至 `Figure3d.py`、`Figure4a.R`、`Figure4b.py`、`Figure4c.R`、`Figure5a.py`、`Figure5b_01_prepare_data.R`、`Figure5b_02_share_and_city_matrix.R`、`Figure5b_03_global_maps.R`、`Figure5c.R`、`Figure6a.py` 至 `Figure6e.py`；共用引擎和依赖单独归入 `support/`，同时保留来源清单及原脚本校验值。

## 结论与边界

**不能确认当前投稿图的每张子图都已有完整、可直接复现的本地脚本。** 多数分析有代码支撑；突出缺口是 Figure 2d 的最终 APE 地图、Figure 5a 的全球地图与六城热图组合、Figure 5b 的干预策略转换组合。

本次逐张渲染查看投稿 PDF，核对 Python/R 源码和部分已有输出。没有重新运行模型、交通分配或全套绘图，也没有验证全部输入内容及环境。因此“有脚本”不等于“运行已通过”，更不等于“像素级复现投稿版”。

检索范围包括本项目的 `visualizers/`、`visualizers_new/`、`figures_2_to_5_archive/visualizers/`、其他本项目脚本，以及桌面 `manuscript` 和相关绘图目录中的候选脚本；未对整台计算机做穷尽检索。“未找到”仅针对这些范围，不代表脚本绝对不存在。

状态含义：

- **有脚本**：找到对应计算与绘图功能；可能仍需最终排版或配色同步。
- **部分支撑**：存在基础分析或相似绘图代码，但投稿版存在明确未覆盖部分。
- **未找到完整脚本**：未定位到能生成该组合子图的实现。

以下脚本路径均相对 `E:\PycharmProjects\NC_new`。

## Figure 2

| 子图 | 投稿版内容 | 状态 | 本地脚本及证据 |
|---|---|---|---|
| 2a | 四模型、十档 OD 的 MSE 箱线图及显著性 | 有脚本 | [performance_boxplot_by_scenario.py](../../visualizers/performance_boxplot_by_scenario.py)，`plot_metric_boxplot()`；应选择 `--metric MSE_Normalized`，不能沿用默认的 `RMSE_Normalized`。输出 `figures/model_mse_normalized_boxplot_by_scenario.svg`。 |
| 2b | MSE、MAE、RMSE、R2 四张雷达图 | 有脚本 | [radar_plot.py](../../visualizers/radar_plot.py)，`METRICS` 和 `plot_radar()`；输出 `figures/model_performance_radar_normalized.svg`。 |
| 2c | 按大洲着色的 OOF 预测/计算排放散点及两侧直方图 | 部分支撑 | [topology_emission_manifold_fidelity.py](../../visualizers/topology_emission_manifold_fidelity.py)，`plot_fidelity()`。已有 PNG 的 R2=0.79、RMSE=0.018、rho=0.89 与投稿一致；但当前配色、直方图颜色、横轴名称和标注不同。当前仅标注绝对残差最大的 4 城，投稿另含 Cairo、Mexico City、Nanning 等标注，不能原样重现。 |
| 2d | 全球 APE 八档误差地图、APE 频数分布和城市标注 | 部分支撑 | [plot_figure2_c2_world_map.py](../../visualizers/research/plot_figure2_c2_world_map.py) 仍计算 APE 和八档分组，但当前 `plot_map()` 实际按 `kind` 着色，按排放量定气泡大小，图例也是 Normalized emissions；已不是投稿版误差地图。`sq/figure2_c2_10OD_ape_world_map_8bins.png` 名称虽含 APE，实际也是类别/排放地图。另一个 [global_city_maps.py](../../visualizers/global_city_maps.py) 画的是 signed residual 地图，也不能替代。 |

## Figure 3

| 子图 | 投稿版内容 | 状态 | 本地脚本及证据 |
|---|---|---|---|
| 3a 上、下 | 10x OD 的 operational/topological 二维响应面气泡图 | 有脚本 | [shap_response_bubble_2d.py](../../visualizers/research/shap_response_bubble_2d.py)，`draw_panel()`；分别输出 `figures/visualizers_new/shap_response_bubble_2d/shap_response_bubble_{operational,topological}_10OD.svg`。 |
| 3b 左、右及环图 | 全指标 SHAP 三种汇总统计、重要性组成环图、跨需求 beeswarm | 有脚本 | [shap_reference_style.py](../../visualizers/research/shap_reference_style.py)，`draw_importance()`、`draw_importance_donut()`、`draw_beeswarm()`；组合输出 `figures/visualizers_new/shap/shap_global_importance_with_beeswarm_1-10OD.svg`。 |
| 3c 左、右 | 1x 与 10x OD 的 topological SHAP share 全球地图 | 有脚本 | [global_shap_driver_maps.py](../../visualizers/research/global_shap_driver_maps.py) 输出 1x/5x/10x 三列组合 `global_shap_drivers_1_5_10OD.svg`；投稿只保留 1x 与 10x，需要裁切或调整导出，不是现成两列版。基础计算在 `visualizers/global_city_maps.py` 的 `shap_driver_data()`。 |
| 3d 折线、分布、底部带状图 | 四指标 SHAP 重要性随需求变化、城市配对变化、operational/topological 组成转换 | 有脚本 | [shap_demand_transition.py](../../visualizers/research/shap_demand_transition.py) 输出 `figures/visualizers_new/shap/shap_demand_transition_fancy.svg`；已有 PNG 的 45.6、23.7、-29.4、+18.4 等数值与投稿对应。当前四指标配色与投稿不同。 |

## Figure 4

| 子图 | 投稿版内容 | 状态 | 本地脚本及证据 |
|---|---|---|---|
| 4a 左、右 | 按敏感/韧性类别着色的两张三维气泡图及投影 | 有脚本，需样式同步 | [3d_plot_nc_fig2.R](../../visualizers/research/3d_plot_nc_fig2.R) 包含三维坐标、投影、城市标注和气泡面积映射，文件开头也标为图 4a。当前 `CLASS_COLORS` 在 198-200 行为两种橙色，投稿为紫/蓝，不可直接复现当前投稿配色。`visualizers/3d_plot_nc.R` 是另一旧版，不能仅凭名称认定为最终版本。 |
| 4b | 类别着色、排放定大小的全球城市地图及城市引线 | 部分支撑 | [plot_figure2_c2_world_map.py](../../visualizers/research/plot_figure2_c2_world_map.py) 当前实际实现更接近此图：按 `kind` 着色、排放定大小，带 Oxford、Boston、Cairo 等城市引线和 0.15/0.23/0.31 大小图例；但目前是橙色而非投稿紫/蓝，标签集合也需同步。[global_city_maps.py](../../visualizers/global_city_maps.py) 的旧 4 图地图固定 `s=34`、不含这些城市引线，不能原样替代。 |
| 4c | 北美、欧洲、亚洲在 1-10 OD 下的排放小提琴分布、趋势和显著性 | 有脚本 | [violin_plot_1x10.R](../../visualizers/violin_plot_1x10.R)，含半小提琴、散点、箱线、虚线中心趋势、两两检验和括号；输出 `figures/carbon_emission_violin_1x10.svg`。 |

## Figure 5

| 子图/内部组成 | 投稿版内容 | 状态 | 本地脚本及证据 |
|---|---|---|---|
| 5a 全球底图 | 城市级减排大小气泡及全球分布 | 部分支撑 | [global_city_maps.py](../../visualizers/global_city_maps.py) 有旧版最佳干预地图和减排大小映射，但颜色表示最佳干预类型，且不含六城热图嵌入与引线。不能将其视为投稿 5a 的完整脚本。 |
| 5a 六城热图及标注 | Reykjavík、Guiyang、San Francisco、Paris、Cape Town、Melbourne 的 mean gridded delta-E/E | 部分支撑 | [reconstruction_emissions_montage.py](../../visualizers/reconstruction_emissions_montage.py) 及 [reconstruction_emissions_montage_network_map.py](../../visualizers/research/reconstruction_emissions_montage_network_map.py) 能生成单城市相对差异网格图/路网图；但未定位到“确定改造情景及种子汇总、全球地图嵌六城图、计算并标注 -14.7% 等数值”的完整组合实现。不能仅由相似颜色断定其与当前差异图使用同一统计口径。 |
| 5b 顶排三地图及占比条 | 1x/5x/10x 最优干预策略全球地图与各策略城市比例 | 未找到完整脚本 | `global_city_maps.py` 的干预地图只处理 10x；`figure6_global_north_south.py` 的最佳干预地图也只处理 10x。未找到投稿三联图及各地图底部占比条的完整实现。 |
| 5b 左下折线 | Global interventions transition，十档 OD 的最优策略占比及 crossover | 未找到完整脚本 | 未找到相应十档最优干预选择、占比曲线和 crossover 绘图实现。SHAP transition 脚本讨论的是特征归因，不是干预收益，不能替代。 |
| 5b 右下带状图 | City-level interventions transition，城市策略序列及 GMCF 城市注释 | 未找到完整脚本 | 未找到该城市级转换绘图、排序和注释实现。现有南北分组策略份额图不是此图。 |
| 5c | 四种改造在十档 OD 下的减排比例分布 | 有脚本，需样式同步 | [violin_reduction_1x10.R](../../visualizers/violin_reduction_1x10.R)，默认读 `revise_10pct`；先按城市/改造/OD 对各 seed 改造值取均值，再与原始值计算减排。输出 `figures/carbon_reduction_violin_1x10_neighbor_seed_summary_revise_10pct.svg`。当前四策略颜色与投稿不一致。 |

## Figure 6

注意：**脚本内部 6a/6b/6d 命名与投稿最终 a/b/c/d 顺序不同。** 应按内容映射，不能按输出文件字母直接拼图。

| 子图 | 投稿版内容 | 状态 | 本地脚本及证据 |
|---|---|---|---|
| 6a | 大洲 -> Global North/South -> 敏感/韧性桑基图 | 有脚本 | [draw_continent_kind_sankey.py](../../visualizers/research/draw_continent_kind_sankey.py)；输出 `figures/visualizers_new/continent_economic_group_kind_sankey.svg` 和计数 CSV。当前 kind 颜色与投稿不同。桌面 `manuscript/draw_continent_kind_sankey.py` 另有副本。 |
| 6b 上下两组及差值带 | 南北分组 operational/topological SHAP share 与 gap | 有脚本 | [figure6_global_north_south.py](../../visualizers/research/figure6_global_north_south.py) 的 `plot_6d_shap_mechanism()`；输出 `figure6d_shap_mechanism.svg`，实际对应投稿 6b。 |
| 6c 地图、双环图及底部大洲分布 | 南北分组全球分布、样本/排放份额、大洲中位数及 IQR | 有脚本 | 同文件 `plot_6a_global_distribution()`（252 行）；输出 `figure6a_global_economic_groups.svg`，实际对应投稿 6c。已有 PNG 的 88/52、63%/37%、0.168/0.188/0.211 等标记与投稿对应。 |
| 6d | 南北城市排放轨迹、分组中心趋势、检验 | 有脚本 | 同文件 `plot_6b_emission_trajectories()`（470 行）；输出 `figure6b_emission_trajectories.svg`，实际对应投稿 6d。 |
| 6e 三列分布与右侧热图 | 南北分组四改造收益、1x/5x/10x、median gap | 有脚本，但需确认 seed 口径 | 同文件 `plot_6e_intervention_distributions()`（808 行），输出 `figure6e_intervention_distributions.svg`；已有 PNG 的样本 76/28 和 gap 数值与投稿对应。但 `load_interventions()`（748 行）只读 `neighbor_seed_01`，不是多 seed 均值。 |

Figure 6 上述输出均在 `figures/visualizers_new/figure6_global_north_south/`。该脚本还输出 `figure6c_effect_sizes` 和 `figure6f_global_best_intervention`，但这两张不是投稿 Figure 6 中相同字母的子图。

## 复现归档前需处理的问题

1. 恢复或补齐 Figure 2d 的 APE 着色、误差分档图例、频数插图及最终城市标注；不能继续用当前误导性的 APE 输出文件名判断图的内容。
2. 找到或补写 Figure 5a 的全球六城热图组合，以及 Figure 5b 的三地图、策略占比折线、城市级转换带。需同时保留对应计算口径和 source data，而不只是最终 SVG/PDF。
3. 确认 Figure 5c 多 seed 均值与 Figure 6e 仅 seed 01 是否有意采用不同口径；不应在没有说明的情况下把两者称为相同结果汇总。
4. 将已核实的最终配色、城市标注、裁切和子图顺序写入代码或最终排版配置。当前部分差异是样式变化，不代表基础分析无代码。
5. 更新 `figures_2_to_5_archive/README.md`。其中仍将 Figure 2a 写为雷达、2b 写为箱线，Figure 3/4/5 的组成也对应旧稿；不能作为本次投稿版的准确脚本索引。
6. Figure 6 当前还依赖旧复现包中的元数据、全局坐标 CSV、已导出的 SHAP source CSV 和干预结果，单独复制 `visualizers_new` 不构成独立复现包。相关关键路径本次确认存在，但未重新执行验证。

## 本次操作

只新增本核查报告和 `docs/figure_source_audit/Figure_{2..6}.png` 审阅预览；未修改投稿文件、现有绘图代码或计算结果。
