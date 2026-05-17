# 边饱和度重要性分析

基于节点连接的所有边的饱和度总和来计算节点重要性的分析方法。

## 功能概述

- **重要性指标**: 节点连接的所有边的饱和度总和
- **饱和度计算**: `traffic / capacity`
- **排序方式**: 按总饱和度降序排列
- **多强度支持**: 自动处理所有流量强度 (flow_1OD 到 flow_10OD)
- **可视化**: 支持与流量可视化结合显示

## 文件说明

### 核心文件
- `edge_saturation_importance.py`: 边饱和度重要性分析主脚本
- `run_edge_saturation_analysis.py`: 批量分析运行脚本

### 修改的文件
- `plot_flow.py`: 添加了对边饱和度重要性方法的适配支持

## 使用方法

### 1. 运行批量分析（所有强度）

```bash
python run_edge_saturation_analysis.py
```

该脚本会：
- **自动循环处理所有10个流量强度**: flow_1OD, flow_2OD, ..., flow_10OD
- 分析所有90个城市
- 为每个强度生成独立的分析结果文件
- 生成重要性可视化图

### 2. 在plot_flow.py中使用

修改 `plot_flow.py` 中的参数：

```python
importance_method = 'edge_saturation_sum'  # 使用边饱和度方法
```

然后运行：

```bash
python plot_flow.py
```

### 3. 单独使用EdgeSaturationImportanceAnalyzer

```python
from edge_saturation_importance import EdgeSaturationImportanceAnalyzer

# 创建分析器
analyzer = EdgeSaturationImportanceAnalyzer()

# 分析单个城市
result = analyzer.analyze_single_city(
    city_id=1,
    flow_file_path="flow/flow_1OD/1_flow.csv"
)

# 可视化结果
analyzer.visualize_network_with_importance(city_id=1, top_k=20)

# 保存/加载结果
analyzer.save_results()
analyzer.load_results()
```

## 重要性计算逻辑

对于网络中的每个节点 `v`：

```
importance[v] = Σ(saturation(e) for e in edges_connected_to_v)
```

其中：
- `saturation(e) = traffic(e) / capacity(e)`
- 只计算在流量数据中存在的边
- 孤立节点或无流量数据的节点重要性为0

## 输出文件

### 分析结果
- `edge_saturation_importance_results_{flow_strength}.pkl`: 各流量强度的分析结果
  - 例如：`edge_saturation_importance_results_flow_1OD.pkl`
  - 包含对应强度下所有城市的分析结果

### 可视化文件
- `network_edge_saturation_importance_City_X_topK_{flow_strength}.png`: 重要性可视化
- `network_flow_City_X_{flow_strength}_edge_saturation_sum_{flow_strength}.png`: 与流量结合的可视化
  - 例如：`network_flow_City_1_flow_1OD_edge_saturation_sum_flow_1OD.png`

## 参数说明

### EdgeSaturationImportanceAnalyzer
- `data_path`: 城市网络数据路径（默认自动寻找）

### analyze_single_city()
- `city_id`: 城市ID
- `flow_file_path`: 对应的流量CSV文件路径
- `max_nodes`: 最大节点数限制

### visualize_network_with_importance()
- `city_id`: 城市ID
- `top_k`: 高亮显示前k个重要节点
- `save_path`: 保存路径（可选）

## 与VertexEntanglement比较

| 特性 | Vertex Entanglement | 边饱和度重要性 |
|------|-------------------|----------------|
| 计算复杂度 | 高（特征值分解） | 低（简单求和） |
| 理论基础 | 图论/量子信息 | 流量工程 |
| 计算速度 | 较慢 | 很快 |
| 解释性 | 抽象 | 直观 |
| 数据依赖 | 可选流量权重 | 必需流量数据 |

## 多强度分析特性

- **自动强度检测**: 脚本自动识别并处理所有流量强度文件夹
- **独立结果存储**: 每个流量强度生成独立的结果文件，避免混淆
- **智能加载**: 可视化时自动匹配对应的强度分析结果
- **批量处理**: 支持一次性分析所有强度和城市的高效批处理

## 注意事项

1. **数据依赖**: 需要有效的流量数据文件
2. **边匹配**: 只计算在流量文件中存在的边
3. **性能**: 计算速度很快，适合大批量分析
4. **适用性**: 特别适用于交通网络分析
5. **强度区分**: 不同流量强度的结果会分别保存，可单独分析对比

## 故障排除

### 常见问题
1. **找不到流量文件**: 检查 `flow_data_path` 参数是否正确
2. **节点重要性为0**: 检查流量文件中是否包含该节点的边
3. **可视化失败**: 确保已运行过对应的分析

### 调试建议
```python
# 检查流量数据加载
from plot_flow import load_flow_data
flow_data = load_flow_data("flow/flow_1OD/1_flow.csv")
print(f"加载了 {len(flow_data)//2} 条边的数据")
```
