# K-center 算法说明

## 1. 问题定义

K-center 问题：给定 $n$ 个点，选择 $k$ 个中心点，使得所有点到最近中心点的最大距离最小。

在本项目中，该问题用于路网节点级设施布局（例如充电设施）的近似求解与对比评估。

## 2. 已实现方法

- `greedy_random`：Gonzalez 贪心法，多次随机初始点运行。
- `greedy_exhaustive`：Gonzalez 贪心法，遍历所有节点作为初始点。
- `milp`：混合整数规划（需 COPT），全局最优。
- `binary_search`：二分半径 + 可行性判定模型（需 COPT），全局最优。

## 3. 贪心算法核心思想

1. 选择第一个中心点（随机或指定）。
2. 迭代选择距离“当前中心集合最近距离”最大的点作为新中心。
3. 直到选满 $k$ 个中心。

核心代码逻辑（简化）：

```python
for _ in range(k - 1):
  min_distances = np.min(dist_matrix[center_indices, :], axis=0)
  farthest_idx = np.argmax(min_distances)
  center_indices.append(int(farthest_idx))
```

该策略有经典 2-近似保证，工程上稳定且高效。

## 4. 复杂度说明

- 距离矩阵计算：$O(n^2)$
- 迭代选点：约 $O(nk)$
- 总体：$O(n^2 + nk)$，当 $k \ll n$ 时主要由 $O(n^2)$ 主导。

## 5. 与精确法关系

- `milp` 与 `binary_search` 方法在求解器可用时可得到全局最优结果。
- `greedy_*` 方法用于高效近似和大规模快速实验。

## 6. 文件关系

- `k_center_solver.py`：核心求解器实现。
- `main.py`：批量运行、结果保存、可视化与评估入口。
- `evaluation.py`：解质量统计与评估图输出。
- `test_binary_search_time.py`：不同 $k$ 下的求解时间测试。

## 7. 输出结果

- `k_center/results/`：CSV 结果。
- `k_center/figures/`：可视化图与评估图。
##  啊啊啊