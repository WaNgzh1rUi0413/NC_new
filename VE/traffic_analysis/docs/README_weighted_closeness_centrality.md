# 接近中心性重要性分析

支持普通和带权两种模式的接近中心性计算

## 功能概述

### 两种计算模式

#### 1. 普通接近中心性 (Closeness Centrality)
- **重要性指标**: 标准接近中心性
- **距离计算**: 最短路径跳数
- **公式**: closeness(v) = reachable_nodes / Σ(distance(v,target))
- **多强度支持**: 自动为所有强度生成独立结果（保持一致性）
- **适用**: 标准图论分析，无需额外数据

#### 2. 带权接近中心性 (Weighted Closeness Centrality)
- **重要性指标**: 带权接近中心性
- **权重计算**: 权重 = 1/flow（流量越大，权重越小，表示"更容易到达"）
- **距离计算**: 带权最短路径
- **公式**: closeness(v) = reachable_nodes / Σ(weighted_distance(v,target))
- **多强度支持**: 自动处理所有流量强度 (flow_1OD 到 flow_10OD)

## 核心算法

### 权重计算
对于每条边 (u,v)：
```
weight(u,v) = 1 / flow(u,v)
```
- 流量越大，权重越小（表示这条边"更容易通过"）
- 如果没有流量数据，默认权重为1.0

### 接近中心性计算
对于节点 v：
```
closeness(v) = reachable_nodes / Σ(weight_along_shortest_path(v,target))
```
- 只在连通分量内计算
- 考虑所有可达节点的带权距离

## 文件说明

### 核心文件
- `weighted_closeness_centrality.py`: 带权接近中心性分析主脚本
- `run_weighted_closeness_analysis.py`: 批量分析运行脚本

### 修改的文件
- `plot_flow.py`: 添加了对带权接近中心性方法的适配支持

## 使用方法

### 1. 运行批量分析

#### 普通接近中心性
```bash
python run_closeness_analysis.py
```
该脚本会：
- **只计算一次**（因为不依赖流量数据）
- **自动为所有10个流量强度生成结果文件**: flow_1OD, flow_2OD, ..., flow_10OD
- 分析所有90个城市
- 使用标准图论的接近中心性（最短路径跳数）

#### 带权接近中心性（所有强度）
```bash
python run_weighted_closeness_analysis.py
```
该脚本会：
- **自动循环处理所有10个流量强度**: flow_1OD, flow_2OD, ..., flow_10OD
- 分析所有90个城市
- 为每个强度生成独立的分析结果文件
- 生成重要性可视化图

### 2. 在plot_flow.py中使用

修改 `plot_flow.py` 中的参数：

```python
# 选择接近中心性类型
importance_method = 'weighted_closeness_centrality'  # 带权模式
# 或者
importance_method = 'closeness_centrality'  # 普通模式
```

然后运行：

```bash
python plot_flow.py
```

### 3. 单独使用WeightedClosenessCentralityAnalyzer

```python
from weighted_closeness_centrality import WeightedClosenessCentralityAnalyzer

# 创建分析器
analyzer = WeightedClosenessCentralityAnalyzer(flow_data_path=r"E:\PycharmProjects\NC_new\flow\flow_1OD")

# 分析单个城市
result = analyzer.analyze_single_city(
    city_id=1,
    flow_file_path=r"E:\PycharmProjects\NC_new\flow\flow_1OD\1_flow.csv"
)

# 可视化结果
analyzer.visualize_network_with_importance(city_id=1, top_k=20)

# 保存/加载结果
analyzer.save_results()
analyzer.load_results()
```

## 输出文件

### 分析结果
- `weighted_closeness_centrality_results_{flow_strength}.pkl`
  - 例如：`weighted_closeness_centrality_results_flow_1OD.pkl`
  - 包含对应强度下所有城市的分析结果

### 可视化文件
- **普通模式**: `network_unweighted_closeness_{CityLabel}_top{K}_{flow_strength}.png`
- **带权模式**: `network_weighted_closeness_{CityLabel}_top{K}_{flow_strength}.png`
- **流量结合**: `network_flow_{CityLabel}_{flow_strength}_weighted_closeness_centrality_{flow_strength}.png` 或 `network_flow_{CityLabel}_{flow_strength}_closeness_centrality_{flow_strength}.png`

## 算法特点

### 优势
- **直观解释**: 考虑了边的通行难易程度
- **网络效率**: 反映节点在加权网络中的中心性
- **流量敏感**: 流量大的边权重小，更符合实际通行情况

### 计算复杂度
- **时间复杂度**: O(N × (V + E))，其中 N 为节点数
- **空间复杂度**: O(V + E)
- **适用性**: 适合中等规模网络

## 与其他方法的比较

| 方法 | Vertex Entanglement | 边饱和度求和 | 带权接近中心性 |
|------|-------------------|-------------|----------------|
| **理论基础** | 量子信息 | 流量统计 | 图论中心性 |
| **计算复杂度** | 高 | 低 | 中 |
| **权重使用** | 可选 | 直接使用流量 | 流量倒数 |
| **解释性** | 抽象 | 直观 | 直观 |
| **适用场景** | 复杂网络分析 | 快速评估 | 交通效率分析 |

## 注意事项

1. **连通性要求**: 只在连通分量内计算，不可达节点中心性为0
2. **权重处理**: 没有流量的边使用默认权重1.0
3. **计算时间**: 对于大型网络可能需要较长时间
4. **内存使用**: 需要存储最短路径计算结果
5. **计算优化**: 加权模式需要为每个强度分别计算，普通模式只需计算一次

## 故障排除

### 常见问题
1. **计算时间过长**: 网络可能太大，可以增加 max_nodes 限制
2. **中心性为0**: 检查网络连通性，该节点可能在孤立分量中
3. **内存不足**: 减少同时分析的城市数量

### 调试建议
```python
# 检查连通性
G = result['graph']
print(f"Number of components: {nx.number_connected_components(G)}")

# 检查流量数据
from plot_flow import load_flow_data
flow_data = load_flow_data("flow/flow_1OD/1_flow.csv")
print(f"Edges with flow data: {len(flow_data)//2}")
```
