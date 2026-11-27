# Figure 5 复现包

本包从已计算好的路网与排放数据重绘 Figure 5 的组件，并提供最终整图的 PowerPoint 排版源。绘图输入随包提供，解压后可在独立目录运行。

| 最终面板 | 对应脚本 | 主要输出 |
|---|---|---|
| a｜全球地图与 7 个城市热力图 | `scripts/Figure5-1_city_heatmaps.py`；同目录的 `Figure5_1_heatmap_engine.py` 和 `Figure5_1_city_selection.py` 为依赖 | `Figure5-1_heatmap_*.svg`、`Figure5-1_heatmap_colorbar.svg` |
| b｜1×、5×、10× OD 三张全球干预地图与图例 | `scripts/Figure5-2_global_intervention_maps.R`、`scripts/Figure5-2-1_intervention_legend.R` | 三联地图及独立图例 |
| b｜全球干预占比折线、城市级干预矩阵 | `scripts/Figure5-2-2_global_intervention_share.R`、`scripts/Figure5-2-3_city_level_intervention.R` | 两张独立图，横轴均为 **OD-demand intensity** |
| c｜归一化减排小提琴图 | `scripts/Figure5-3_emission_reduction_violin.R` | 33 × 8 cm 透明底 SVG，横轴 **Demand intensity**，纵轴 **Normalized emissions reduction** |

图 a 的全球底图、气泡、引线、城市名、热力图位置及整图排版保存在 `assets/图5_scientific_illustrator_v1.pptx`（第 2 页）。`assets/Figure5_map_atomic_clean.png` 是用于排版的底图资产。Python 脚本重绘 10× OD 下平均度干预的 7 张热力图与共享色标，PowerPoint 保存它们的最终组合位置。

`assets/heatmaps_layout_reference/` 归档原排版版本的 7 张热力图与共享色标 SVG。实跑时热力图组件的 SVG 画布和内嵌像素尺寸与旧版归档有差异；复用原排版尺寸时可使用这些归档组件。

## 运行

在解压后的包根目录用 PowerShell 运行。若两个解释器均在 PATH 中，直接执行 `./run_figure5.ps1`。也可通过参数指定本机路径，例如：

```powershell
.\run_figure5.ps1 -Python python -Rscript 'C:\path\to\Rscript.exe'
```

实测使用 Python 3.13 与 R 4.6.1。Python 依赖为 `matplotlib numpy pandas scipy networkx openpyxl`。R 依赖为 `ggplot2 dplyr tidyr readxl svglite ragg maps patchwork ggprism gghalves`。建议安装 Arial 以匹配原图字体。所有组件输出到 `scripts/output/`，中间表写入 `scripts/source_data/`。

运行顺序为 **图 a 热力图 → 图 b 策略数据准备 → GGMCF 城市匹配 → 独立图例、折线图、城市矩阵 → 三联地图 → 图 c 小提琴图**。策略数据准备按 10 个种子汇总 104 城市 × 10 档 OD 的干预结果。图 b 在四种干预中使用种子获胜数最多的方案，平票按脚本中的固定顺序处理。GGMCF 匹配按规范化的城市名、国家连接，按绝对碳足迹全球排名从重合样本中取前 10 名。三联地图和城市矩阵均读取该次生成的标注表。

## 输入和来源

- `flow/`、`auto_revise/`、`carbon_emission_cal/` 收录重绘 7 张热力图所需的路网和逐路段排放文件，以及策略图和小提琴图使用的 1 份基线汇总与 40 份干预汇总工作簿。本包从这些排放输出开始复现绘图。
- `data/city_metadata_0307.xlsx` 为研究城市名称和分类。`scripts/source_data/Figure5-2_city_coordinates_104.csv` 为地图坐标。
- `scripts/source_data/GGMCF_top500cities.txt` 是 [GGMCF 官方绝对碳足迹 Top 500 榜单](https://citycarbonfootprints.info/GGMCF_top500cities.txt) 的原样副本，500 行数据。来源为 Moran 等（2018），数据年份 2013，官网列明 [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) 许可。SHA-256 为 `7DFA42F7F125D8B06E5549B286CA5455C749941D035BFA079DDB7ABE94632E52`。
