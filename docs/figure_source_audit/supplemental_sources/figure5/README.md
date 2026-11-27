# Figure 5 绘图代码索引

本文件夹按当前 Figure 5 成图整理。所有脚本均以 `Figure5` 和对应子图编号命名，脚本开头也标明了其对应的可见面板、主要输入和输出。

## 当前成图与代码对应关系

| 当前成图区域 | 代码文件 | 说明 |
|---|---|---|
| Figure 5a 上部：7 个代表城市热力图 | `Figure5a_01_city_heatmaps.py` | 生成 Guiyang、Reykjavik、San Francisco、Paris、Brasilia、Cape Town、Melbourne 的独立热力图、共享色标和预览图。 |
| Figure 5a 热力图底层计算 | `Figure5a_01_heatmap_engine.py` | 读取路网与排放结果，计算空间差值并绘制热力图；由上一个脚本调用。 |
| Figure 5a 城市选择辅助 | `Figure5a_01_city_selection.py` | 热力图代码依赖；最终版 7 个城市已在主脚本中固定。 |
| Figure 5a 数据准备 | `Figure5a_02_prepare_strategy_data.R` | 汇总 104 个 sensitive cities 的 1×--10× OD 排放、减排和优势策略，为后续策略图提供 CSV。 |
| Figure 5a 中部上排：三张全球策略地图 | `Figure5a_03_global_strategy_maps.R` | 生成 1×、5×、10× OD 三张地图；5× OD 图中标注 GGMCF 重合城市前 10 名。 |
| Figure 5a 中部下排：折线图和城市矩阵 | `Figure5a_04_strategy_share_and_city_matrix.R` | 生成 Global strategy share、City-level strategy，并分别导出图例、左图和右图。 |
| Figure 5b：底部小提琴图 | `Figure5b_emission_reduction_violin.R` | 生成四类改造策略在 1×--10× OD 下的标准化减排分布和显著性比较。 |

## 关于 Figure 5a 上部全球地图

当前成图中的全球底图、气泡、热力图位置、城市名和引线是在 PowerPoint 中组合排版的，不是由一个独立脚本整体生成。为保证记录真实，本文件夹没有把旧版地图脚本误标成当前版本。

- 全球底图组件：`G:\nc\Figure5_map_atomic_clean.png`
- 当前排版源文件：`G:\nc\图5_scientific_illustrator_v1.pptx`
- 7 个独立热力图组件由 `Figure5a_01_city_heatmaps.py` 生成。

## 推荐运行顺序

在 PowerShell 中进入本文件夹：

```powershell
Set-Location 'G:\nc\main_figures_2_5_reproducibility\Figure5_plotting_code'
```

1. 生成 7 个城市热力图和共享色标：

```powershell
python .\Figure5a_01_city_heatmaps.py --revision-label revise_10pct --muted-heatmaps-only --output-dir 'G:\nc'
```

2. 汇总 Figure 5a 策略数据：

```powershell
& 'D:\R-4.6.1\bin\Rscript.exe' .\Figure5a_02_prepare_strategy_data.R
```

3. 先生成策略占比/城市矩阵及 GGMCF 前 10 名匹配结果：

```powershell
& 'D:\R-4.6.1\bin\Rscript.exe' .\Figure5a_04_strategy_share_and_city_matrix.R 'C:\Users\10722\Desktop\GGMCF_top500cities.txt'
```

4. 再生成三张全球策略地图：

```powershell
& 'D:\R-4.6.1\bin\Rscript.exe' .\Figure5a_03_global_strategy_maps.R
```

5. 生成 Figure 5b 小提琴图：

```powershell
& 'D:\R-4.6.1\bin\Rscript.exe' .\Figure5b_emission_reduction_violin.R
```

## 主要输出位置

- 热力图组件：`G:\nc\Figure5a_degree_muted_clean_*.svg`
- 共享热力图色标：`G:\nc\Figure5a_reference_style_heatmap_colorbar.svg`
- 全球策略地图及策略矩阵：`figures/reconstruction/neighbor_seed_summary_revise_10pct/`
- 小提琴图：`figures/carbon_reduction_violin_1x10_neighbor_seed_summary_revise_10pct.svg`

## 环境依赖

- Python：`matplotlib`、`numpy`、`pandas`、`scipy`、`networkx`、`openpyxl`
- R：`ggplot2`、`dplyr`、`tidyr`、`readxl`、`svglite`、`ragg`、`maps`、`patchwork`、`ggprism`、`gghalves`

数据根目录由脚本位置自动识别为：

`G:\nc\main_figures_2_5_reproducibility`

