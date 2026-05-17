# 城市交通网络顶点纠缠分析工具

使用 VertexEntanglement 算法分析城市交通网络中的重要节点，并提供丰富的可视化功能。

## 📁 文件结构

```
traffic_network_analysis/
├── preprocess_network_data.py          # 数据预处理脚本
├── vertexentanglement_city_analysis.py # 主要分析和可视化脚本
├── run_analysis.py                     # 交互式运行脚本
├── batch_analysis.py                   # 批量分析脚本
├── vertexentanglement_ready_data.pkl   # 预处理后的数据
├── README_vertexentanglement_preprocessing.md # 预处理说明
├── analysis_results/                   # 分析结果输出目录
│   └── figures/                        # 可视化图像
└── README.md                          # 本文件
```

## 🚀 快速开始

### 1. 数据准备

确保 `vertexentanglement_ready_data.pkl` 文件存在，该文件包含预处理后的90个城市网络数据。

### 2. 运行分析

#### 批量分析
```bash
# 分析所有城市，每批10个，并行处理4个
python batch_analysis.py --batch-size 10 --max-workers 4

# 只分析特定城市
python batch_analysis.py --cities 1 2 3 5 10

# 限制节点数以加快分析速度
python batch_analysis.py --max-nodes 500
```

### 3. 查看结果

分析完成后，结果保存在 `analysis_results/` 目录中：
- `figures/` - 网络可视化图像
- `vertex_entanglement_report.html` - 详细分析报告
- 批量分析还有额外的汇总文件

## 📊 分析内容

### 单个城市分析
- **顶点纠缠计算**: 使用 VertexEntanglement 算法计算每个节点的纠缠值
- **重要性排序**: 识别网络中的关键节点
- **网络可视化**: 高亮显示重要节点
- **统计分析**: 重要性分布、Top-K节点等

### 多城市对比
- **重要性对比**: 不同城市重要节点的箱线图
- **统计汇总**: 跨城市的统计指标比较

### 批量分析
- **并行处理**: 支持多线程批量分析
- **进度监控**: 实时日志记录分析进度
- **结果汇总**: 完整的统计报告和可视化

## 🔧 参数说明

### 主要参数

| 参数 | 默认值 | 说明 |
|------|-------|-----|
| `max_nodes` | 1000 | 最大节点数限制，避免分析过大网络 |
| `batch_size` | 10 | 批量分析时每批处理的城市场 |
| `max_workers` | 4 | 并行处理的最大线程数 |

### 分析限制

- **节点数限制**: 默认跳过超过1000个节点的城市网络
- **内存考虑**: 大型网络分析需要较多内存
- **计算时间**: 节点数越多，分析时间越长

## 📈 输出结果

### 可视化文件
- `network_importance_City_X.png` - 单个城市的网络和重要性可视化
- `importance_comparison.png` - 多城市重要性对比图

### 数据文件
- `vertex_entanglement_report.html` - 详细HTML报告
- `batch_analysis_summary.csv` - 批量分析汇总表
- `analysis_statistics.txt` - 统计摘要

### 报告内容
- 城市基本信息（节点数、边数）
- 顶点纠缠统计（均值、标准差、最大值）
- Top-K重要节点列表
- 网络拓扑特征

## 🎯 应用场景

### 交通规划
- **关键节点识别**: 找出交通网络中的瓶颈点
- **应急响应**: 确定需要优先维护的道路节点
- **网络优化**: 指导基础设施改进方案

### 城市研究
- **网络结构分析**: 理解城市交通网络的拓扑特性
- **比较研究**: 不同城市交通网络的异同分析
- **可持续发展**: 支持智慧城市规划

## 🛠️ 故障排除

### 常见问题

1. **内存不足**
   - 减少 `max_nodes` 参数
   - 分批处理城市

2. **分析时间过长**
   - 使用批量分析的 `--max-nodes` 参数限制
   - 减少 `batch_size`

3. **可视化失败**
   - 检查 matplotlib 和 seaborn 安装
   - 确认输出目录权限

### 日志查看

批量分析的详细日志保存在 `batch_analysis.log` 文件中。

## 📚 技术细节

### VertexEntanglement 算法

顶点纠缠（Vertex Entanglement）通过计算节点间的量子纠缠度来衡量节点重要性：

1. **拉普拉斯矩阵**: 从邻接矩阵构造网络的拉普拉斯矩阵
2. **特征分解**: 计算拉普拉斯矩阵的特征值和特征向量
3. **扰动分析**: 通过引入扰动计算节点的纠缠度
4. **重要性排序**: 基于纠缠度对节点进行重要性排序

### 复杂度分析

- **时间复杂度**: O(n³) （n为节点数）
- **空间复杂度**: O(n²)
- **限制因素**: 大型网络（>1000节点）计算耗时较长

## 🤝 贡献

欢迎提交问题和改进建议！

## 📄 许可证

本项目遵循相应开源许可证。
