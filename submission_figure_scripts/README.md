# 投稿正文绘图脚本

Fig. 1 昆明排放小图：[9 张定稿及两张地图的标注版、对应脚本和重画命令](Figure1_kunming/README.md)。这组图单独运行，不随 Fig. 2–6 的批处理重画。

附图另见 [Supplementary Figures S1–S13：按图号运行、脚本来源及缺项](supplementary/README.md)。

2026-11-25 按投稿 PDF 的最终子图编号整理。原脚本及 ZIP 均未改动。

## 检查入口

重新生成的图片在 [`../figures/submission_check/index.html`](../figures/submission_check/index.html) 集中浏览。各子图文件夹内的 `Figure2a.svg`、`Figure3a_01.svg` 等是按最终编号命名的检查副本；同目录还保留脚本原始输出名称、可编辑 SVG 和 source-data CSV（取决于源脚本）。不是简单复制之前的成图。

运行记录：`../figures/submission_check/run_status.json`；逐项日志：`../figures/submission_check/logs/`。

## 入口脚本

| 投稿子图 | 入口 | 内容与状态 |
|---|---|---|
| 2a | `Figure2a.py --metric MSE_Normalized` | MSE 箱线图及检验，已运行 |
| 2b | `Figure2b.py` | 四指标雷达图，已运行 |
| 2c | `Figure2c.py` | OOF 散点及边缘分布，已运行 |
| 2d | 暂无可运行入口 | 缺兼容的 APE 地图模块，不伪造结果 |
| 3a | `Figure3a.py --od 10 --max-models all` | 两张响应面气泡图，已运行 |
| 3b | `Figure3b.py --od 10 --max-models all` | 全局 SHAP、环图、beeswarm，已运行 |
| 3c | `Figure3c.py` | 1x/10x SHAP 全球地图，已运行 |
| 3d | `Figure3d.py` | SHAP 需求演化、城市变化分布与组成带，已运行 |
| 4a | `Figure4a.R` | 两张三维气泡图，已运行 |
| 4b | `Figure4b.py` | 类别着色、排放定大小的全球地图，已运行 |
| 4c | `Figure4c.R` | 大洲排放小提琴图，已运行 |
| 5a | [复现包脚本](figure5_plotting_pipeline/scripts/Figure5-1_city_heatmaps.py) | 重画七城 degree 热图与色标；[可编辑排版](figure5_plotting_pipeline/assets/图5_scientific_illustrator_v1.pptx)见第 2 页 |
| 5b | [新版脚本目录](figure5_plotting_pipeline/scripts/) 中 Figure5-2 系列 | 策略汇总 → GGMCF 匹配 → 独立图例、占比折线、城市矩阵及三联地图 |
| 5c | [新版小提琴图](figure5_plotting_pipeline/scripts/Figure5-3_emission_reduction_violin.R) | 归一化减排小提琴图，33 × 8 cm SVG |
| 6a | `Figure6a.py` | 桑基图，已运行，原脚本输出 SVG |
| 6b | `Figure6b.py` | 南北分组 SHAP share，已运行 |
| 6c | `Figure6c.py` | 南北分组全球分布及组成，已运行 |
| 6d | `Figure6d.py` | 南北分组排放轨迹，已运行 |
| 6e | `Figure6e.py` | 南北分组干预收益及 gap，已运行 |

## 运行

在 NC_new 根目录的 PowerShell 中：

```powershell
.\submission_figure_scripts\run_all.ps1
```

仅重跑指定子图：

```powershell
.\submission_figure_scripts\run_all.ps1 -Panels Figure2a,Figure2b,Figure4a
```

R 图统一通过 `run_r.R` 启动，先设置 UTF-8 再读取脚本，避免当前 Windows R 环境中文路径解码失败：

```powershell
Rscript .\submission_figure_scripts\run_r.R .\submission_figure_scripts\Figure4a.R
```

单独重跑新版 Figure 5（包内提供榜单、坐标和排放输入，无需另配桌面文件）：

```powershell
.\venv\Scripts\python.exe submission_figure_scripts\run_all.py --panels Figure5a Figure5b Figure5c
```

`run_all.py` 会覆盖本检查目录的同名输出，不跳过已有文件。任何阶段失败会保留日志、继续其他子图，最后返回非零退出码。检查页说明哪些是部分输出，不能把整个目录当作已完成的最终投稿版。

## 数据与来源

- 本集合是 NC_new 项目内的绘图脚本集合，不是包含全部数据/模型的独立复现包。输入仍读取 NC_new 的既有数据、模型、flow 与排放目录。
- `originals/` 保存逐字节原始脚本快照；`source_manifest.json` 记录来源及 SHA-256。`figure6_engine.py`、`style.py`、`shap_interaction_utils.py` 等为共用依赖，不对应额外投稿子图。
- Figure 6b-e 的命名已按投稿内容映射，不沿用原引擎里的 a/b/d 字母顺序。
- Figure 5 当前使用[独立复现包](figure5_plotting_pipeline/README.md)，其 scripts/output 保存原始导出，scripts/source_data 保存匹配表。检查页读取各面板 2026-11-25 子目录；上一级旧图和旧 Figure5*.py/R 仅作历史记录。
- `build_bundle.py` 从当前源码重建整理副本，同时更新 originals 与来源清单；仅重画时不要运行它。ZIP 解压来源在 [核查资料](../docs/figure_source_audit/supplemental_sources/) 中。现有清单记录的是采集时的路径，原源码目录 `visualizers_new/` 现为 `visualizers/research/`。
- 新增的 R `maps`、`rsvg` 包安装在本目录 `r_library/`，没有替换系统 R 库。

## 与投稿版的已知差异

- 2026-11-26 配色更新：2a 箱体、2c 散点及边缘分布采用马卡龙色；4c 参照 4a 的蓝紫色系。2c 与 4c 的亚洲（丁香紫）、欧洲（雾蓝）、北美（靛蓝）同色。这三张为后续设计调整，不是原投稿 PDF 的逐色复制。

- 正文配色以 revision_20261110 的 Figure_2–6.pdf 为依据：按面板从渲染后的图例、条形及色标取样，而非把整篇统一成单一调色板。颜色已写入实际执行的 Python/R 脚本；[重建色值规则](publication_color_edits.json)用于 build_bundle.py 重建时保留改动。Figure 5 独立包的本地绘图脚本亦已调整，原始 ZIP 和手工排版 PPT 未修改。
- 图 3b 的投稿条形外层（最大值）为蓝色、内层（均值）为橙色，但投稿图例将两者标反。重画按条形取色，图例按代码所绘统计量标注。连续色带重建、透明叠加和抗锯齿不等同于对投稿整页的像素复制。
- 图 3c 按投稿仅导出 1x 与 10x；原输出 basename 仍含 `1_5_10OD`，检查副本统一为 `Figure3c`。
- 图 4a 使用 Excel 的 `kind` 分类，未重新聚类。4a/4b 的图例均为 Demand-Resilient 紫色 `#A296C9`、Demand-Sensitive 蓝色 `#96B6D7`。
- 图 5a 的代码重绘热图，不自动重建 PowerPoint；复现包同时保留旧排版画布尺寸对应的参考 SVG。
- 图 5c 保留多 seed 均值，图 6e 保留来源脚本 seed 01，未悄悄改变统计口径。
- 已增加 PNG 预览和独立输出目录；原始分析算法未为匹配投稿数字而改写。
