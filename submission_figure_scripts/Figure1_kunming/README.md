# Fig. 1 昆明排放图（保留版）

保留作者选定的 9 个 SVG，并为其中两张地图各保留一份标注版，共 11 张。同一系列合用一个脚本。桌面定稿不作为绘图输入，也不会被覆盖。

从 NC_new 根目录执行：

```powershell
.\venv\Scripts\python.exe -B submission_figure_scripts\Figure1_kunming\render_selected.py
```

输出目录：[figures/submission_check/Figure1](../../figures/submission_check/Figure1)。也可以单独运行以下任一分组脚本。

只重画地图：把上面命令的脚本名换为 `geographic_scenes.py`。两个入口都接受 `--map-annotations off`（仅净版）、`on`（仅标注版）或 `both`（默认，两版分别输出）。参数不影响其余七张图，也不会删除另一版。直接从 IDE 运行时可修改 geographic_scenes.py 中的 `DEFAULT_MAP_ANNOTATIONS`。

| 文件名 | 绘图脚本 | 内容 |
|---|---|---|
| 原图.svg | [kunming.py](kunming.py) | 暖金色排放尖峰，浅米色底 |
| 原图无底图.svg | kunming.py | 同一峰形，透明底；路网保留 |
| 珊瑚形.svg | kunming.py | 暖金色丘陵，浅米色底；“珊瑚形”是文件名，并非珊瑚色 |
| 珊瑚形无底图.svg | kunming.py | 同一丘陵，透明底；路网保留 |
| 01_olive_gold_ribbons.svg | [emission_maps_2d.py](emission_maps_2d.py) | 橄榄绿路网，高排放路段叠加琥珀色带 |
| 03_gold_link_map.svg | emission_maps_2d.py | 暖金色线宽和深浅表示路段排放 |
| 04_hotspot_contours.svg | emission_maps_2d.py | 路段中点排放分格汇总后平滑的热点等值线 |
| 01_satellite_overview.svg | [geographic_scenes.py](geographic_scenes.py) | 卫星全景净版，排放线为矢量，影像内嵌，无定位框 |
| street_map版本.svg | geographic_scenes.py | OSM 街道底图与排放线，纯矢量净版 |
| 01_satellite_overview_annotated.svg | geographic_scenes.py | 卫星全景标注版：标题、比例尺、指北针、排放图例、来源及原街区定位框 |
| street_map版本_annotated.svg | geographic_scenes.py | 街道标注版：标题、比例尺、指北针、排放图例和来源 |

**数据与来源**：使用本目录的 17new_node.csv 和 updated_17_flow.csv，沿用原模型的无向简单图，保留 1,127 条边，不另行合计反向重复记录。地理底图使用项目内 network/17-original_node.csv、cache/kunming_world_imagery_32648.jpg 及 cache/3d6ffe21e867e9eb539fdc5cf4b6751bf2b20b14.json。不依赖桌面路径或在线刷新。

**地图图注**：两张地图按单路段模型排放（kg）分为 <100、100–<500、500–<1,500、1,500–<3,000、≥3,000 五档。卫星图署名 *Imagery: Esri World Imagery, Vantor*；街道图署名 *© OpenStreetMap contributors*（[ODbL](https://www.openstreetmap.org/copyright)）。净版不在图面印署名，拼版时请纳入总图注并核对使用条件。
