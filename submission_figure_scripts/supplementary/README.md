# NC 投稿附图 S1–S13

编号以 `revision_20261110/Nature_Communications_Supplementary_Information.docx` 的 **图注** 为准，而不是素材名或在 Word 中出现的先后次序。这里是附图的统一运行入口；统计和绘图仍由下表链接的 Python/R 源码完成，不另存同一算法的副本。

在项目根目录执行，传一个或多个图号：

```powershell
.\venv\Scripts\python.exe submission_figure_scripts\supplementary\run.py S02
.\venv\Scripts\python.exe submission_figure_scripts\supplementary\run.py S05 S06
.\venv\Scripts\python.exe submission_figure_scripts\supplementary\run.py S12 S13
```

结果写入 `figures/supplementary_check/Sxx/`，同图号再次运行会更新该目录的同名输出，不写回桌面投稿文件或正文图目录。需要项目内已有数据/模型；R 图需要 Rscript、原绘图依赖，SVG 转 PNG 使用 rsvg。S11 会明确报错，不会用示意性近似图替代。

| 图号 | 画什么、是哪一版 | 绘图实现 | 检查哪份结果 |
|---|---|---|---|
| S01 | 104 个需求敏感城市的 10OD 路段排放曲面，按标准化排放降序排列 | [单城曲面](../../visualizers/visualize_emissionsv0.py) + [分页](layout.py)；先检查每个城市的三份输入 | `S01_page_01.png` 至 `05`，每页最多 24 城 |
| S02 | 容量、限速和标准化排放，依次展示 1–10 OD；使用 features 聚类 | [3D 气泡图](../../visualizers/3d_plot_nc.R) | `S02.png`；另有 10 张 SVG |
| S03 | 密度、平均度和标准化排放，其余口径同 S02 | [同一 R 脚本](../../visualizers/3d_plot_nc.R)，不同变量对 | `S03.png`；另有 10 张 SVG |
| S04 | XGBoost 在 1、5、10 OD 的模型响应面，三组纵向排列 | [响应面](../../visualizers/model_response_surface.py)；沿用项目批绘默认最多 5 个模型，不是所有 seed，也未从投稿图片反推出训练配置 | `S04.png` 和各 OD 的源图 |
| S05 / S06 | 四种改造在十档 OD 的减排比例分布；分别为 **10% / 20%** | [减排小提琴图](../../visualizers/violin_reduction_1x10.R)，指定 10 个 neighbor seed | 各目录内 `carbon_reduction_violin_1x10_*.svg` 及 PNG |
| S07 / S08 | 104 个敏感城市原始与改造排放的逐城需求轨迹；分别为 **10% / 20%** | [城市曲线与整页拼版](../../visualizers/restruction.R) | `reconstruction_all_01.svg` 至 `05` 及 PNG，另有单城图 |
| S09 / S10，a–d | 开普敦（city 120）的 **10% / 20%** 空间诊断，1、5、10 OD；a/b 为相对变化及平滑场，c 为绝对排放，d 为原有道路的排放差 | [排放路网图及两页拼版](../../visualizers/research/reconstruction_emissions_montage_network_map.py)。仅差值比较限定共有边，不能把绝对排放图也解释成共有边差值 | 各目录的 `Sxx_page_01.png`、`Sxx_page_02.png` |
| S09 / S10，e–f | 同一城市同一比例的 V/C 和共有边的 V/C 变化，不是排放量 | [流量/V-C 对照](../../visualizers/research/reconstruction_flow_comparison_nature.py) + [第 3 页拼版](layout.py) | 各目录的 `Sxx_page_03.png` |
| S11 | 平均度与密度两种结构改造的原理示意 | [相关路网原理图脚本](../../auto_revise/plot_urban_reconstruction_principle.py)是候选，**未确认是投稿图的绘制源** | 不生成 |
| S12 | 全球北方与南方的敏感城市比例、排放及 SHAP 归因对比 | [南北分组](../../visualizers/research/figureS_north_south_supplementary.py)，读取已有排放统计和 SHAP 源表 | `Supplementary_Figure_12.png/.svg` 和统计源表 |
| S13 | 10% 与 20% 改造下南北分组的干预收益，覆盖 1–10 OD | [同一脚本的干预分析](../../visualizers/research/figureS_north_south_supplementary.py)，读取两种比例、十个 seed 的改造工作簿 | `Supplementary_Figure_13.png/.svg` 和统计源表 |

## 来源与核查

- S01–S08：根据稿件图注、桌面 manuscript 下的 `rebuild_supplementary_from_existing_figures.py`、`convert_existing_svg_assets.ps1` 及 `prepare_existing_supplementary_assets.py` 核对。旧素材 S10/S11 小提琴图是投稿 **S5/S6**，旧 S12/S13 atlas 是投稿 **S7/S8**。SVG 预览改用 rsvg，不声称与原 PowerPoint 栅格化完全一致。
- S09/S10：分别核对了桌面 `supplementary_figure_work` 的排放脚本、流量脚本和 `update_supplementary_all_fig9_fig10_soft_redblue.py` 中的页面组成。项目内两个绘图版本与桌面版本的源码差异只有路径定位。仅复用拼版函数，未引入会改写 Word 文档的操作。
- 本次运行了 **S02、S05、S12、S13**。其中 S12、S13 的 PNG 与投稿 Word 内对应图片尺寸一致，逐 RGB 像素比较完全相同。S01 核过 104 城全部节点、边及流量输入；其余图未逐张重跑或验证像素一致。
