# 运行入口和结果目录

以下命令从 NC_new 根目录执行。**原始与改造流程均为覆盖运行**：不要在已有完整结果的工作区直接用单城模式试跑。原始脚本会重建整个 flow/original 与排放输出，改造脚本会重建选定比例的阶段目录。单城参数限定计算样本，不隔离已有结果。

| 任务 | 入口 | 输入 → 输出 |
|---|---|---|
| 原始基线 | [run_original_pipeline.ps1](../run_original_pipeline.ps1) | network → k_center/results/original → flow/original/flow1…flow10 → carbon_emission_cal/output/original |
| 比例改造 | [run_reconstruction_pipeline_by_ratio.ps1](../run_reconstruction_pipeline_by_ratio.ps1) | 基线流量、路网、分类 → auto_revise/output、revised_network、k_center/results、flow、carbon_emission_cal/output、output 各自的 revise_10pct 或 revise_20pct 子目录 |
| 模型与统计 | [训练](../train.py)、[预测](../pred.py)、[按排放聚类](../cluster/cluster_all_scenarios.py)、[按路网属性聚类](../cluster/cluster_by_features.py) | config.json、数据表 → all_models、scalers、output 或 cluster/cluster_result |
| 出图 | [研究图索引](../visualizers/README.md)、[投稿图入口](../submission_figure_scripts/README.md) | 已算好的指标/模型/排放 → 各研究输出目录或 figures/submission_check |

```powershell
.\run_original_pipeline.ps1 -MaxWorkers 8
.\run_reconstruction_pipeline_by_ratio.ps1 -ChangeRatio 10 -RankingOd 10 -MaxWorkers 8 -RunVisualizers
```

比例改为 20 即写入 revise_20pct。两个脚本均支持 `-CityIds 1`；不传则处理该流程的完整候选集。改造脚本中 RankingOd 是 V/C 排序所用的基线 OD，并不限制 TA 只算一个 OD。Stage 5 仍会归档工作目录并清理临时 seed 目录，避免并发启动两个比例流程。

**只检查图片时不必重跑 TA。** 单独从绘图入口读取已有结果即可。例如：

```powershell
.\venv\Scripts\python.exe visualizers\reconstruction_flow_comparison.py --revision-label revise_10pct --shared-edges-only
```
