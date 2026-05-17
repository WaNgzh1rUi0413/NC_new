# VertexEntanglement 网络数据预处理指南

本指南介绍如何将90个城市的交通网络数据预处理为 VertexEntanglement 项目可以使用的格式。

## 数据概览

原始数据位于 `network/` 文件夹中，包含90个城市的网络数据：
- **节点文件**: `{city_id}-original_node.csv` - 包含节点ID和地理坐标
- **边文件**: `{city_id}-original_link.csv` - 包含边连接信息和交通属性
- **可视化**: `{city_id}.png` - 城市网络的可视化图像

## 预处理步骤

### 1. 运行预处理脚本

```bash
python preprocess_network_data.py
```

该脚本将：
- 读取所有城市的原始数据
- 创建 NetworkX 图对象
- 计算网络统计信息
- 生成多种数据格式（邻接矩阵、边列表等）
- 保存处理后的数据到 `processed_networks/` 文件夹

### 2. 准备 VertexEntanglement 输入

```bash
python vertexentanglement_analysis_example.py
```

该脚本将：
- 加载预处理后的数据
- 转换为 VertexEntanglement 期望的格式
- 创建使用示例脚本

## 输出文件说明

### processed_networks/
- `city_{id}_processed.pkl`: 每个城市的完整处理数据
- `network_summary_statistics.csv`: 所有城市的网络统计汇总

### 预处理数据/
- `vertexentanglement_ready_data.pkl`: 优化后的 VertexEntanglement 输入格式

### vertexentanglement_ready_data.pkl
准备好的数据文件，包含：
- `graphs`: NetworkX 图对象列表
- `labels`: 图标签列表
- `city_ids`: 城市ID列表
- `adjacency_matrices`: 邻接矩阵列表

## 使用 VertexEntanglement 进行分析

### 基本使用示例

```python
import pickle
from vertexentanglement import VertexEntanglementAnalyzer  # 假设的导入

# 加载数据
with open('vertexentanglement_ready_data.pkl', 'rb') as f:
    data = pickle.load(f)

graphs = data['graphs']
labels = data['labels']

# 初始化分析器
analyzer = VertexEntanglementAnalyzer()

# 分析顶点纠缠
for graph, label in zip(graphs, labels):
    entanglement = analyzer.compute_vertex_entanglement(graph)
    print(f"{label}: {entanglement:.4f}")
```

### 运行完整分析

```bash
python vertexentanglement_example_script.py
```

该脚本将：
- 对所有城市计算顶点纠缠值
- 生成可视化图表
- 保存详细结果到 CSV 文件

## 网络统计信息

预处理后获得了以下统计信息：

| 统计指标 | 平均值 | 说明 |
|---------|-------|-----|
| 节点数 | 451.6 | 城市网络的节点数量 |
| 边数 | 697.5 | 城市网络的边数量 |
| 密度 | 0.0123 | 网络密度 |
| 平均聚类系数 | 0.0859 | 网络聚类程度 |
| 连通图比例 | 76.67% | 连通网络的比例 |

## 数据格式说明

### NetworkX 图属性

每个图包含以下节点属性：
- `pos`: (x, y) 地理坐标

每个边包含以下属性：
- `length`: 边长度
- `capacity`: 容量
- `flow`: 流量
- `speed`: 速度
- `density`: 密度
- `lanes`: 车道数
- `weight`: 主要权重（使用长度）
- `euclidean_dist`: 欧几里得距离

### 邻接矩阵

- 形状: (num_nodes, num_nodes)
- 值: 0/1 表示连接关系

## 注意事项

1. **内存使用**: 某些城市（如城市49、57、58）的网络较大，可能需要较多内存
2. **计算时间**: 顶点纠缠分析对大型网络可能需要较长时间
3. **数据质量**: 所有数据已通过预处理验证，确保格式正确

## 故障排除

### 常见问题

1. **导入错误**: 确保已安装 `networkx`, `numpy`, `pandas`
2. **内存不足**: 对大型网络，可以逐个城市进行分析
3. **文件不存在**: 检查 `network/` 文件夹中是否有所有必要的文件

### 调试建议

```python
# 检查数据完整性
import pickle
with open('vertexentanglement_ready_data.pkl', 'rb') as f:
    data = pickle.load(f)

print(f"加载了 {len(data['graphs'])} 个图")
print(f"第一个图有 {data['graphs'][0].number_of_nodes()} 个节点")
```

## 扩展分析

基于这些预处理数据，你还可以进行：

1. **网络拓扑分析**: 度分布、介数中心性等
2. **时空分析**: 结合流量数据分析网络动态特性
3. **比较分析**: 不同城市网络的结构比较
4. **机器学习**: 使用网络特征进行城市分类或预测

## 联系与支持

如果在使用过程中遇到问题，请检查：
1. 数据文件完整性
2. 依赖包版本
3. 内存和计算资源充足性
