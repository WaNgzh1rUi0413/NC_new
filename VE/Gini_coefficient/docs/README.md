# 城市流量分布 Gini 系数计算

本目录用于计算不同城市的流量分布 Gini 系数。

## 数据约定

1. 城市网络文件位于项目根目录 `network/`，例如：`1-original_link.csv`、`1-original_node.csv`。
2. 流量文件位于项目根目录 `flow/flow_{n}OD/`，例如：`flow_1OD/1_flow.csv`。
3. 每个流量 CSV 的前两行是统计信息，实际数据从第 3 行开始。
4. 流量值取自 CSV 的倒数第三列。

## 脚本

- `calculate_city_flow_gini.py`

## 用法

在项目根目录执行：

```bash
python VE/Gini_coefficient/calculate_city_flow_gini.py --od 1
```

可选参数：

- `--od`：必选，取值为 `1..10` 或 `1OD..10OD`
- `--project-root`：项目根目录，默认自动定位为当前仓库根目录
- `--city-ids`：仅计算指定城市，例如 `--city-ids 1 2 3`

示例：

```bash
python VE/Gini_coefficient/calculate_city_flow_gini.py --od 5OD --city-ids 1 10 50
```

## 输出

结果保存到：

- `VE/Gini_coefficient/results/city_flow_gini_flow{multiplier}.csv`
	对应新命名格式为：`VE/Gini_coefficient/results/city_flow_gini_flow_{n}OD.csv`

字段说明：

- `city_id`：城市 ID
- `flow_file_exists`：流量文件是否存在
- `network_link_file_exists`：link 文件是否存在
- `gini`：Gini 系数
- `num_flow_rows`：参与计算的流量行数
- `num_positive_flow_rows`：正流量行数
- `zero_flow_ratio`：零流量占比
- `network_link_rows`：网络 link 行数（用于核对）
