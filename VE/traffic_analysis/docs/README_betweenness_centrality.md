# 介数中心性重要性分析

基于介数中心性评估节点在网络中的桥梁作用

## 功能概述

- **重要性指标**: 介数中心性 (Betweenness Centrality)
- **计算公式**: betweenness(v) = Σ(σ_st(v) / σ_st) for all s ≠ t ≠ v
- **含义**: 节点在网络中作为"桥梁"的重要程度
- **多强度支持**: 自动为所有强度生成独立结果（保持一致性）
- **计算方式**: 使用 NetworkX 的标准实现

## 核心算法

### 介数中心性计算
对于节点 v：
```
betweenness(v) = Σ(σ_st(v) / σ_st) for all s ≠ t ≠ v
```

其中：
- σ_st 是节点 s 和 t 之间的最短路径总数
- σ_st(v) 是经过节点 v 的 s 和 t 之间的最短路径数
- 标准化：除以最大可能值 (n-1)×(n-2)/2

### 算法特点
- **计算复杂度**: O(n×m) 或 O(n³)（取决于实现）
- **精确性**: 使用标准图论算法
- **连通性**: 只在连通分量内计算
- **标准化**: 结果在 [0,1] 范围内

## 文件说明

### 核心文件
- `betweenness_centrality.py`: 介数中心性分析主脚本
- `run_betweenness_analysis.py`: 批量分析运行脚本

### 修改的文件
- `plot_flow.py`: 添加了对介数中心性方法的适配支持

## 使用方法

### 1. 运行批量分析（所有强度）

```bash
python run_betweenness_analysis.py
```

该脚本会：
- **只计算一次**（因为不依赖流量数据）
- **自动为所有10个流量强度生成结果文件**: flow_1OD, flow_2OD, ..., flow_10OD
- 分析所有90个城市
- 使用 NetworkX 的标准介数中心性算法

### 2. 在plot_flow.py中使用

修改 `plot_flow.py` 中的参数：

```python
importance_method = 'betweenness_centrality'  # 使用介数中心性方法
```

然后运行：

```bash
python plot_flow.py
```

### 3. 单独使用BetweennessCentralityAnalyzer

```python
from betweenness_centrality import BetweennessCentralityAnalyzer

# 创建分析器
analyzer = BetweennessCentralityAnalyzer(flow_data_path=r"E:\PycharmProjects\NC_new\flow\flow_1OD")

# 分析单个城市
result = analyzer.analyze_single_city(city_id=1)

# 可视化结果
analyzer.visualize_network_with_importance(city_id=1, top_k=20)

# 保存/加载结果
analyzer.save_results()
analyzer.load_results()
```

## 输出文件

### 分析结果
- `betweenness_centrality_results_{flow_strength}.pkl`
  - 例如：`betweenness_centrality_results_flow_1OD.pkl`
  - 包含对应强度下所有城市的分析结果

### 可视化文件
- `network_betweenness_{CityLabel}_top{K}_{flow_strength}.png`
- `network_flow_{CityLabel}_{flow_strength}_betweenness_centrality_{flow_strength}.png`

## 算法优势

### 介数中心性的特点
- **桥梁作用**: 反映节点控制网络流量的能力
- **全局视角**: 考虑所有节点对之间的路径
- **鲁棒性**: 对局部网络变化相对不敏感
- **解释性**: 直观易懂的"关键节点"概念

### 计算效率
- **NetworkX优化**: 使用高效的图算法库
- **标准化输出**: 结果在标准范围内便于比较
- **内存优化**: 支持大型网络的计算

## 应用场景

### 交通网络分析
- **关键交叉口**: 识别交通流量控制的关键节点
- **网络脆弱性**: 评估节点故障对网络连通性的影响
- **应急响应**: 确定需要优先修复的关键道路节点

### 网络设计优化
- **基础设施规划**: 确定需要加强保护的关键节点
- **交通管理**: 优化交通信号和流量控制策略
- **风险评估**: 识别网络中的单点故障风险

## 与其他方法的比较

| 方法 | 计算复杂度 | 数据依赖 | 评估角度 | 适用场景 |
|------|------------|----------|----------|----------|
| Vertex Entanglement | 高 | 可选 | 量子信息论 | 理论分析 |
| Edge Saturation Sum | 低 | 必需 | 流量统计 | 快速评估 |
| Closeness Centrality | 中 | 无 | 距离效率 | 位置优势 |
| **Betweenness Centrality** | **中-高** | **无** | **桥梁作用** | **流量控制** |

## 注意事项

1. **计算时间**: 对于大型网络可能需要较长时间
2. **连通性要求**: 只在连通分量内计算，不可达节点介数为0
3. **标准化**: 使用 NetworkX 的标准化输出
4. **内存使用**: 大型网络需要较多内存
5. **计算优化**: 不依赖流量数据，只需计算一次

## 故障排除

### 常见问题
1. **计算时间过长**: 网络太大，可以减少城市数量或增加 max_nodes 限制
2. **介数为0**: 检查网络连通性，该节点可能在孤立分量中
3. **内存不足**: 减少同时分析的城市数量

### 性能优化建议
```python
# 对于超大网络，可以考虑采样计算
# 或者使用近似算法（NetworkX 支持 k 参数进行近似计算）
betweenness = nx.betweenness_centrality(G, k=100)  # 使用100个节点采样
```

## 参考文献

介数中心性由 Freeman (1977) 首次提出，是图论中最经典的中心性度量之一。在交通网络分析中，介数中心性可以有效识别出控制城市交通流的关键节点和道路交叉口。
