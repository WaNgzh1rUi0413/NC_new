# NC_new 项目模块说明

**从这里开始：** [绘图脚本按任务查找](visualizers/README.md) · [投稿图 2–6 入口与缺项](submission_figure_scripts/README.md) · [原始/改造流程及目录约定](docs/workflows.md) · [文件迁移对照与清理范围](docs/organization.md)

> 本文档面向项目维护、复现实验和论文/报告整理，概述当前仓库中各模块的职责、输入输出和典型运行路径。项目主体围绕“城市路网构建、交通分配、碳排放计算、机器学习预测、网络改造与可视化分析”展开。

## 1. 项目全景

```mermaid
flowchart LR
    A[config.json<br/>城市边界与实验参数] --> B[preprocess_network<br/>路网预处理]
    B --> C[network / output nodes / output links<br/>节点与边文件]
    C --> D[traffic_assignment<br/>OD 生成与交通分配]
    D --> E[flow<br/>不同 OD 场景流量结果]
    E --> F[carbon_emission_cal<br/>碳排放计算与归一化]
    F --> G[data / output<br/>训练数据与统计结果]
    G --> H[train.py + model_trainer.py<br/>模型训练与评估]
    H --> I[all_models / scalers / logs<br/>模型、归一化器、日志]
    I --> J[pred.py / feature_importance.py<br/>预测与解释]
    G --> K[cluster / correlation_with_economy / VE<br/>聚类、经济相关性与网络重要性分析]
    C --> L[auto_revise<br/>路网改造方案]
    L --> D
```

项目可以理解为一条闭环实验链：先从城市边界生成路网，再做交通分配和碳排放计算；随后用路网拓扑指标预测不同 OD 强度下的归一化碳排放，并进一步做聚类、解释性分析、经济相关性分析和自动路网改造验证。

## 2. 根目录核心文件

| 文件 | 作用 | 主要产物 |
|---|---|---|
| `config.json` | 全局配置文件，包含训练方法、数据路径、特征列、OD 场景、随机种子、城市 polygon 边界等。 | 被 `train.py`、`preprocess_network/node_gen.py` 等读取 |
| `train.py` | 主训练流水线入口，读取 Excel 数据，按 OD 场景训练多个回归模型并生成集成模型。 | `all_models/`、`scalers/`、`output/metrics_*.csv`、`logs/` |
| `model_trainer.py` | 模型工厂与训练器，封装 RandomForest、XGBoost、LightGBM、CatBoost 以及参数搜索。 | 单模型 `.pkl`、训练指标 |
| `bayesian_optimizer.py` | 贝叶斯优化支持模块，用于 `BayesianSkopt` / `BayesianOptuna` 调参路径。 | 最优参数、交叉验证模型 |
| `train_tools.py` | 训练/评估指标落盘工具。 | 训练与测试 CSV |
| `pred.py` | 加载已训练模型和 scaler，对各 OD 场景进行预测。 | 控制台预测值 |
| `feature_importance.py` | 基于 SHAP 的特征重要性分析，主要面向 CatBoost 模型。 | 特征重要性图与统计结果 |
| `visualizers/feature_correlation_heatmap.py` | 原 `coor.py`；按 OD 计算特征关联并绘图。 | `output/correlation_matrix_*.csv` 等 |
| `test.py` | 实验草稿和辅助分析脚本，包含大量 Pandas、统计与绘图片段。 | 视具体片段而定 |

## 3. 数据与结果目录

```mermaid
flowchart TB
    subgraph Raw[原始与中间数据]
        D1[data]
        D2[network]
        D3[flow]
        D4[revised_network]
    end
    subgraph Model[模型资产]
        M1[all_models]
        M2[scalers]
        M3[catboost_info]
    end
    subgraph Result[分析结果]
        R1[output]
        R2[figures]
        R3[visualizations]
        R4[outputs]
        R5[logs]
    end
    D1 --> M1
    D1 --> R1
    D2 --> D3
    D3 --> R1
    M1 --> R2
    M1 --> R1
    D4 --> D3
```

| 目录 | 说明 |
|---|---|
| `data/` | 项目训练数据与少量说明文档，例如碳排放、拓扑指标、城市信息整合后的 Excel。 |
| `network/` | 原始路网节点和边文件，通常命名为 `城市编号-original_node.csv`、`城市编号-original_link.csv`。 |
| `output nodes/`、`output links/` | 路网预处理阶段生成的节点/边原始输出。 |
| `flow/` | 交通分配输出，不同 OD 倍数常以 `flow1` 到 `flow10` 或带后缀目录组织。 |
| `revised_network/` | 自动改造后的路网文件，用于再次进行交通分配和碳排验证。 |
| `all_models/` | 训练好的模型文件，按模型、随机种子、OD 场景、特征数和调参方法命名。 |
| `scalers/` | 每个 OD 场景对应的 `X_scaler` 与 `y_scaler`。 |
| `output/` | 训练指标、相关矩阵、RMSE 汇总、SHAP 值、碳减排分析等表格和图。 |
| `figures/` | 特征散点、重要性、趋势等论文图或分析图。 |
| `visualizations/` | 路网可视化结果和交互式 HTML，例如 `output_networks/*.png`。 |
| `logs/` | 训练和交通分配日志。 |
| `cache/` | 外部数据或接口调用缓存。 |

## 4. 路网预处理模块：`preprocess_network/`

该模块负责从城市 polygon 或已有路网文件生成统一格式的节点、边和拓扑指标。

```mermaid
flowchart LR
    A[config.json<br/>polygon_data] --> B[node_gen.py<br/>OSMnx 下载与简化路网]
    B --> C[output nodes<br/>*-original_node.csv]
    C --> D[link_gen.py<br/>生成边文件]
    D --> E[output links / network<br/>*-original_link.csv]
    E --> F[topo_metrics_cal.py<br/>计算拓扑指标]
    F --> G[preprocess_network/indicators.csv]
    E --> H[visualize_output_networks.py<br/>路网图片]
    H --> I[visualizations/output_networks]
```

| 文件 | 说明 |
|---|---|
| `node_gen.py` | 读取 `config.json` 中的城市 polygon，用 OSMnx 下载驾驶路网并做交叉口合并，输出节点 CSV。 |
| `link_gen.py` | 将节点/边结构转换成交通分配所需的 link 格式。 |
| `topo_metrics_cal.py` | 使用 NetworkX 计算平均度、聚类系数、传递性、密度、平均节点强度、特征路径长度、效率等指标。 |
| `visualize_output_networks.py` | 批量绘制路网图。 |

需要路网预览时，运行 [visualize_output_networks.py](preprocess_network/visualize_output_networks.py) 生成本地图片。

## 5. 交通分配模块：`traffic_assignment/`

该模块主要由 C++ 程序和批处理脚本组成，用于生成 OD、运行交通分配并输出每条边的流量、通行时间和速度。

| 文件 | 说明 |
|---|---|
| `data.cpp` / `data.exe` | 根据 node/link 文件生成交通分配所需的中间数据。 |
| `gOD.cpp` / `gOD.exe` | 生成不同 OD 倍数下的 OD 需求。 |
| `igp.cpp` / `temp.exe` | 执行交通分配核心计算。 |
| `ncrun.bat` | Windows 批量入口，可处理 `network`、`revised_network` 或两者。 |
| `run.sh`、`ncrun.sh` | Shell 版本运行脚本。 |

常见运行方式：

```bat
traffic_assignment\ncrun.bat network
traffic_assignment\ncrun.bat revised 63
traffic_assignment\ncrun.bat both
traffic_assignment\ncrun.bat revised 63 4
```

Windows 批处理会并行处理彼此独立的网络。第三个参数用于控制并发任务数；省略时默认最多使用 `8` 个逻辑处理器。单个网络内部仍按顺序计算 OD 倍率 `1..10`，避免输出文件覆盖。

输出通常进入 `flow/` 或改造方案对应的流量目录，后续由碳排放模块读取。

交通分配生成的中间输入文件统一放在 `network/traffic_assignment_input/` 或
`revised_network/neighbor_seed_XX/traffic_assignment_input/`，包括 `new_node.csv`、
`new_link.csv` 和 `new_od.csv`。改造网络的流量结果进入
`flow/neighbor_seed_XX/flowN_<scenario>/`。

## 6. 碳排放计算模块：`carbon_emission_cal/`

该模块读取交通分配输出的 flow CSV，根据速度、道路长度和流量计算路段碳排放，再生成网络总碳排放和归一化碳排放。

```mermaid
flowchart LR
    A[flow/*_flow.csv] --> B[pipeline.py<br/>补表头与读取流量]
    B --> C[路段碳排放计算]
    C --> D[updated_*_flow.csv]
    D --> E[normalized_carbon.xlsx]
    E --> F[跨 OD 场景汇总分析]
    F --> G[carbon_emission_cal/output<br/>output/碳排统计]
```

| 文件 | 说明 |
|---|---|
| `pipeline.py` | 主逻辑：修正表头、计算路段与网络碳排、归一化、跨 OD 场景汇总。 |
| `run_pipeline.py` | 命令行入口。 |
| `analysis.py`、`all_emissions.py`、`all_gyh.py`、`all_title.py` | 历史或批处理分析脚本。 |
| `carbon_reduction_analysis.py` | 对比原始和改造网络的碳减排效果。 |
| `visualize_modified_comparison.py` | 可视化改造前后碳排或路网差异。 |

核心公式在 `pipeline.py` 中实现：

```text
emission = (0.0000236 * v_kmh^2 - 0.00430 * v_kmh + 0.317) * distance_km * flow
```

## 7. 机器学习训练与预测模块

训练模块将拓扑指标、容量/限速等特征映射到不同 OD 场景下的归一化碳排放。

```mermaid
flowchart TB
    A[data/数据_0307.xlsx] --> B[特征列<br/>Average degree / Density / Capacity ...]
    A --> C[目标列<br/>Normalized carbon emissions_OD...10OD]
    B --> D[MinMaxScaler]
    C --> E[MinMaxScaler]
    D --> F[ModelTrainer]
    E --> F
    F --> G[RandomForest]
    F --> H[XGBoost]
    F --> I[LightGBM]
    F --> J[CatBoost]
    G --> K[VotingRegressor 集成]
    H --> K
    I --> K
    J --> K
    K --> L[评估指标 RMSE/R2/MSE/MAE]
```

| 模块 | 说明 |
|---|---|
| `train.py` | 完整实验流程，支持读取 `config.json`，按 `kinds` 和 `random_states` 批量训练。 |
| `model_trainer.py` | 定义模型、参数空间和 `RandomizedSearchCV` / `GridSearchCV` / 贝叶斯优化路径。 |
| `bayesian_optimizer.py` | 封装 skopt 或 optuna 优化。 |
| `pred.py` | 加载指定模型和 scaler，对数据集进行预测并反归一化。 |
| `shap_analysis.ipynb`、`feature_importance.py` | SHAP 解释性分析。 |

典型命令：

```bash
python train.py
python train.py --config config.json
python pred.py
python feature_importance.py
```

典型结果图：

![RMSE 箱线图](output/rmse_boxplot_by_model.svg)

## 8. 自动路网改造模块：`auto_revise/`

该模块基于拥堵边、容量、限速、密度、平均度等策略生成改造后的节点/边文件，并可视化改造前后差异。

| 文件 | 说明 |
|---|---|
| `revise_network.py` | 主改造脚本，比例流程用 `flow/original/flow<RankingOd>/` 的流量作为 V/C 排序输入，默认 10OD。 |
| `realistic_builder.py` | 构造更符合空间约束的新增节点和边。 |
| `validate_invariants.py` | 校验改造后路网约束，例如节点数、边数、度数等。 |
| `visualize_network.py` | 绘制改造前后对比图。 |
| `move_sensitive_revised_network.py` | 按 `data/数据_0307.xlsx` 中的 `sensitive` 类别筛选并复制改造网络文件。 |

主要改造场景包括：

| 场景 | 目标 |
|---|---|
| `modified_capacity` | 全网各边的容量乘以同一系数。 |
| `modified_speed_limit` | 提升限速或等效自由流速度。 |
| `modified_density` | 调整网络密度。 |
| `modified_degree` | 调整平均度或局部连边结构。 |
| `congested_edges` / `edge_count` | 面向拥堵边数量和边数变化的策略测试。 |

拓扑改造中新增节点相对原道路中点的垂直偏移量固定为道路长度的 `10%`。
对于新增节点的附加邻接边，程序从半径范围内的可用节点中按距离加权无放回抽样，
权重为 `exp(-3 * distance / radius)`。距离越近，连接概率越高。

实验使用 10 组可复现种子，目录名为 `neighbor_seed_01` 到 `neighbor_seed_10`。
比例流程的最终结果按 `revise_<比例>pct/neighbor_seed_XX/` 分类，不应把阶段工作目录当作最终结果。详见[流程说明](docs/workflows.md)。

## 9. 聚类与统计分析模块

### `cluster/`

用于按多 OD 场景碳排放特征对城市聚类，支持 KMeans、DBSCAN、KMedoids、Jenks 等方法。

| 文件 | 说明 |
|---|---|
| `cluster_all_scenarios.py` | 读取多个 `Normalized carbon emissions_*` 列，构造城市场景向量并聚类。 |
| `Gini_analysis.py` | 面向城市或场景差异的 Gini 系数分析。 |

### `correlation_with_economy/`

用于分析碳排放与经济指标之间的关系。

| 文件 | 说明 |
|---|---|
| `main.py` | 一站式入口：数据加载、城市匹配、相关性分析、可视化。 |
| `data_processor.py` | 读取经济与碳排数据，做城市名匹配和敏感性指标计算。 |
| `correlation_analyzer.py` | Pearson / Spearman 等相关性统计。 |
| `visualizer.py` | 输出相关性图表。 |

典型命令：

```bash
python correlation_with_economy/main.py --input data/emission_economy.xlsx --output output
```

## 10. K-center 设施选址模块：`k_center/`

该模块解决路网节点上的 K-center 问题，可用于设施布局或交通服务点选址。

| 文件 | 说明 |
|---|---|
| `k_center_solver.py` | 核心求解器，包含贪心近似、MILP、二分半径可行性判定等方法。 |
| `main.py` | 批量运行入口，输出每个城市的中心点选择结果。 |
| `evaluation.py` | 对选址结果进行质量和耗时评估。 |
| `test_binary_search_time.py` | 测试二分搜索方法在不同 k 下的运行时间。 |
| `docs/k_center.md` | 已有详细算法说明。 |

输出目录：

| 目录 | 内容 |
|---|---|
| `k_center/results/` | 每个城市的中心点 CSV。 |
| `k_center/figures/` | 选址可视化和评估图。 |

## 11. VE 网络重要性模块：`VE/`

`VE/` 目录实现 Vertex Entanglement 及相关网络重要性分析，用于识别城市交通网络中的关键节点或关键边。

| 子目录 | 说明 |
|---|---|
| `VE/src/` | Vertex Entanglement 核心算法实现，包括 `VE.py`、`GNDR.py`、`reinsertion.py`。 |
| `VE/utils/` | 图读取、邻接矩阵、MATLAB 辅助函数等工具。 |
| `VE/traffic_analysis/` | 面向交通网络的批量分析、介数中心性、接近中心性、边饱和度等脚本。 |
| `VE/Gini_coefficient/` | 城市流量 Gini 系数计算。 |
| `VE/data/` | VE 示例或外部网络数据。 |
| `VE/docs/`、`VE/traffic_analysis/docs/` | 已有模块文档。 |

典型入口：

```bash
python VE/traffic_analysis/preprocess_network_data.py
python VE/traffic_analysis/batch_analysis.py --batch-size 10 --max-workers 4
python VE/Gini_coefficient/calculate_city_flow_gini.py
```

## 12. 可视化模块

项目中可视化分散在 `visualizers/`、`figures/`、`visualizations/`、`output/` 和各分析模块内部。

| 目录/文件 | 说明 |
|---|---|
| `visualizers/visualize_cluster.py` | 聚类结果可视化。 |
| `visualizers/visualize_3d_tsne.py` | 3D t-SNE 降维可视化。 |
| `visualizers/radar_plot.py` | 雷达图。 |
| `visualizers/plot_dots.py` | 特征散点图。 |
| `visualizers/3d_visualization.py` | 三维分析图。 |
| `figures/` | 大量特征点图、SHAP 或论文图。 |
| `visualizations/output_networks/` | 140 个左右城市路网 PNG。 |
| `output/*.svg`、`output/*.png` | RMSE、箱线图、KDE、相关矩阵等统计图。 |

示例图：

![RMSE 趋势图](output/rmse_lineplot_trend.svg)

## 13. 备份与历史模块

| 目录 | 说明 |
|---|---|
| `nc_backup/` | 早期代码备份，结构与主目录部分类似。一般不作为当前主流程入口。 |
| `backups/` | 运行中或手工保存的备份文件。 |
| `outputs/` | 历史输出或额外实验结果。 |
| `catboost_info/` | CatBoost 训练过程自动生成的日志与 TensorBoard 事件文件。 |
| `venv/`、`__pycache__/` | 本地运行环境与 Python 缓存，不属于业务逻辑。 |

## 14. 推荐复现实验顺序

```mermaid
sequenceDiagram
    participant U as 研究者
    participant P as 预处理
    participant T as 交通分配
    participant C as 碳排计算
    participant M as 模型训练
    participant A as 分析可视化

    U->>P: 配置 config.json 的 polygon 和实验参数
    P->>P: 生成 node/link 与拓扑指标
    P->>T: 提供 network/*.csv
    T->>T: 生成 OD 并执行交通分配
    T->>C: 提供 flow/*_flow.csv
    C->>C: 计算总碳排与归一化碳排
    C->>M: 汇总训练数据
    M->>M: 训练模型、保存 scaler 和指标
    M->>A: 输出模型解释、聚类、经济相关性与图表
```

建议顺序：

1. 检查 `config.json` 中的 `data_path`、`sheet_name`、`features`、`kinds`、`random_states`。
2. 如需重新生成路网，运行 `preprocess_network/node_gen.py`、`link_gen.py` 和 `topo_metrics_cal.py`。
3. 运行 `run_original_pipeline.ps1` 完成原始路网的选址、交通分配与排放计算。
4. 检查 `flow/original/` 和 `carbon_emission_cal/output/original/`。
5. 运行 `python train.py --config config.json` 训练模型。
6. 运行 `feature_importance.py`、`cluster/cluster_all_scenarios.py`、`correlation_with_economy/main.py` 等做后续分析。
7. 如需评估改造方案，运行 `run_reconstruction_pipeline_by_ratio.ps1`，显式指定 `-ChangeRatio`。

## 15. 维护建议

- 已有 `.gitignore` 排除环境、模型和批量结果。忽略规则不是删除清单，特别是不可直接使用 `git clean -fdx`。
- 部分 Python 文件中的中文注释在当前环境显示为乱码，建议统一以 UTF-8 保存，避免跨平台阅读困难。
- 数据和结果目录规模较大，建议把“可复现输入数据”和“派生结果”分开管理，例如保留 `data/`、`network/` 的核心样例，将大批量模型与图表迁移到外部存储或 release artifact。
- 若要把项目交给新同学复现，推荐先固定一条最小样例链路：1 个城市、1 个 OD 场景、1 个随机种子、1 种模型，验证端到端流程后再批量扩展。
