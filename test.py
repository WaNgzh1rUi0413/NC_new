import numpy as np
import pandas as pd

# --- Pandas: Mapping / Rename 示例 ---
# def build_combined_index_map(dict1, dict2):
#     # 在 dict2 的 level_1_map 中建立 (code, category, rep) -> idx2
#     lookup1 = {(code, category, rep): idx2
#                for idx2, code, category, rep in dict2['level_1_map']}
#     # 在 dict2 的 level_2_map 中建立 (code, category, dealer, rep) -> idx2
#     lookup2 = {(code, category, dealer, rep): idx2
#                for idx2, code, category, dealer, rep in dict2['level_2_map']}
#
#     combined = {}
#     # 处理 dict1 的 level_1_map
#     for idx1, code, category, rep in dict1['level_1_map']:
#         combined[idx1] = lookup1.get((code, category, rep))
#     # 处理 dict1 的 level_2_map
#     for idx1, code, category, dealer, rep in dict1['level_2_map']:
#         combined[idx1] = lookup2.get((code, category, dealer, rep))
#
#     return combined
#
# # ===== 示例 =====
# if __name__ == '__main__':
#     dict1 = {
#         'level_1_map': [
#             (1, 'P001', '大类A', '代表处X'),
#             (2, 'P002', '大类B', '代表处Y'),
#             (3, 'P003', '大类C', '代表处Z'),
#         ],
#         'level_2_map': [
#             (11, 'P001', '大类A', '经销商M', '代表处X'),
#             (12, 'P003', '大类C', '经销商K', '代表处Z'),
#             (13, 'P004', '大类D', '经销商L', '代表处W'),
#         ]
#     }
#
#     dict2 = {
#         'level_1_map': [
#             (10, 'P003', '大类C', '代表处Z'),
#             (20, 'P001', '大类A', '代表处X'),
#             (30, 'P002', '大类B', '代表处Y'),
#         ],
#         'level_2_map': [
#             (100, 'P003', '大类C', '经销商K', '代表处Z'),
#             (200, 'P001', '大类A', '经销商M', '代表处X'),
#             (300, 'P002', '大类B', '经销商N', '代表处Y'),
#         ]
#     }
#
#     mapping = build_combined_index_map(dict1, dict2)
#     print(mapping)
#     # 输出：{1: 20, 2: 30, 3: 10, 11: 200, 12: 100, 13: None}
#
# def rename_columns_by_mapping(df: pd.DataFrame, mapping: dict, drop_none: bool = False) -> pd.DataFrame:
#     """
#     将 df 的列名按 mapping 映射替换。
#
#     参数
#     ----
#     df : pandas.DataFrame
#         原始数据，columns 为需映射的“旧序号”。
#     mapping : dict
#         序号映射字典，如 {1:20, 2:30, 3:10, 11:200, 12:100, 13:None}。
#     drop_none : bool, 默认 False
#         是否删除映射后列名为 None 的列。
#
#     返回
#     ----
#     pandas.DataFrame
#         列名已替换的新 DataFrame。
#     """
#     # 按 mapping 重命名
#     df_renamed = df.rename(columns=mapping)
#     # 可选：删除映射到 None 的列
#     if drop_none:
#         df_renamed = df_renamed.loc[:, df_renamed.columns.notnull()]
#     return df_renamed
#
#
# # ===== 测试示例 =====
# if __name__ == '__main__':
#     # 构造示例 mapping （乱序亦可）
#     mapping = {3: 10, 1: 20, 2: 30, 13: None, 12: 100, 11: 200}
#
#     # 构造示例 DataFrame，columns 顺序故意打乱
#     df = pd.DataFrame({
#         11: [70, 75, 80],
#         2:  [30, 35, 40],
#         1:  [10, 15, 20],
#         13: [110,115,120],
#         3:  [50, 55, 60],
#         12: [90, 95, 100],
#     }, index=['202501','202502','202503'])
#     print("原 DataFrame：")
#     print(df)
#
#     # 重命名，但保留 None 列
#     df2 = rename_columns_by_mapping(df, mapping, drop_none=False)
#     print("\n重命名后（保留 None 列）：")
#     print(df2)
#
#     # 重命名并删除 None 列
#     df3 = rename_columns_by_mapping(df, mapping, drop_none=True)
#     print("\n重命名后（删除 None 列）：")
#     print(df3)

# --- Pandas: Filtering / Aggregation 示例 ---
# # 创建数据框
# data = {
#     'node': [1, 1, 1, 2, 2, 2],
#     'acc': [-1, -1, 0, -1, -1, -1],
#     'demand':[9,9,9,9,9,9]
# }
# df = pd.DataFrame(data)
#
# # 筛选条件：按 node 分组，检查 acc 是否不全为 -1
# filtered_df = df.groupby('node').filter(lambda x: not (x['acc'] == -1).all())
#
# print(filtered_df)
#
# seeds = [650,312,200,521,46,500,1904,211,3000,2003,42,35,350,300,225,213,5000,4001,2002,234]
# df = pd.read_csv('all_metrics_summary_0713.csv')
# df = df[df['seed'].isin(seeds)]
# df = df[['OD','model','R2','MSE','RMSE','MAE']]
# df = df.groupby(['model','OD']).mean()
# print(df)
# df.to_csv('group_performance_0714.csv')
#
# data = pd.read_csv('output/metrics_test_results_part_features_new_speed.csv')
# best = data.loc[data['Model_Type']=='catboost']['RMSE'].idxmin()
# best_model = data.loc[best]
# print(data.groupby('Model_Type')['RMSE'].mean())

# --- Combinatorics: Team Split 示例 ---
# from itertools import combinations
#
# info = {
#     '玩家1': 1789, '玩家2': 1800, '玩家3': 1790, '玩家4': 1801, '玩家5': 1791,
#     '玩家6': 1802, '玩家7': 1792, '玩家8': 1803, '玩家9': 1793, '玩家10': 1804
# }
#
# players = list(info.keys())
# gap_groups = {}          # 差值 -> [(A, B), ...]
#
# # 枚举所有 5v5 组合
# for team_a in combinations(players, 5):
#     team_b = tuple(p for p in players if p not in team_a)
#     sum_a = sum(info[p] for p in team_a)
#     sum_b = sum(info[p] for p in team_b)
#     gap = abs(sum_a - sum_b)
#
#     # 把 (team_a, team_b) 存进对应差值桶里
#     gap_groups.setdefault(gap, []).append((team_a, team_b))
#
# # 找最小差值
# min_gap = min(gap_groups.keys())
#
# # 输出所有最小差值组合
# print(f"最小积分差 = {min_gap}")
# for idx, (ta, tb) in enumerate(gap_groups[min_gap], 1):
#     print(f"方案{idx}:")
#     print("  队伍A:", list(ta))
#     print("  队伍B:", list(tb))
#
#
# # 10人积分
# info = {
#     '玩家1':1789,'玩家2':1800,'玩家3':1790,'玩家4':1801,'玩家5':1791,
#     '玩家6':1802,'玩家7':1792,'玩家8':1803,'玩家9':1793,'玩家10':1804
# }
#
# players = list(info.keys())          # 固定顺序，方便去重
# n = len(players)
# gapTable = {}                        # 差值 -> [(A_idx_tuple, B_idx_tuple), ...]
#
# # 递归枚举 5 人组合，idx 当前下标，cnt 已选人数，path 已选下标列表
# def dfs(idx, cnt, path):
#     if cnt == 5:                     # 已选够 5 人
#         # 计算两队和
#         sumA = sum(info[players[i]] for i in path)
#         sumB = sum(info[players[i]] for i in range(n) if i not in path)
#         gap = abs(sumA - sumB)
#         # 存表，用下标元组可避免顺序不同重复
#         key = tuple(path)
#         gapTable.setdefault(gap, []).append(key)
#         return
#     if idx == n:                     # 越界
#         return
#     # 选
#     dfs(idx + 1, cnt + 1, path + [idx])
#     # 不选
#     dfs(idx + 1, cnt, path)
#
# # 启动
# dfs(0, 0, [])
#
# # 找最小差值
# minGap = min(gapTable.keys())
# print("最小积分差 =", minGap)
#
# # 输出所有最小方案
# for idx, pathIdx in enumerate(gapTable[minGap], 1):
#     teamA = [players[i] for i in pathIdx]
#     teamB = [players[i] for i in range(n) if i not in pathIdx]
#     print(f"方案{idx}:")
#     print("  队伍A:", teamA)
#     print("  队伍B:", teamB)

# --- Pandas / NumPy: Feature Importance & CV 示例 ---
# df = pd.read_excel('data/feature_importance.xlsx', sheet_name='Sheet1')
# df = df.set_index('Feature')  # 把 Feature 设为行名
# df_numeric = df.apply(pd.to_numeric, errors='coerce')
# df_percent = df_numeric.div(df_numeric.sum(axis=0), axis=1)
# print(df_percent)
# df_percent.to_csv('feature_importance_per.csv', index=False)
#
# def compute_cv(df, col):
#     """
#     计算 DataFrame 某一列的变异系数（CV = std / mean）
#     自动忽略缺失值
#     """
#     x = df[col].dropna()
#     mean = x.mean()
#     std = x.std(ddof=1)  # 样本标准差
#
#     if mean == 0:
#         return np.nan
#
#     return std / mean
# data = pd.read_csv('output/metrics_test_results_part_features_new_OD_11_features_new_traffic_assignment.csv')
# # print(compute_cv(data,'Normalized carbon emissions_5OD'))
# data.sort_values(by='RMSE', inplace=True)
# print(data)

# --- Algorithm Demos (LeetCode) ---
# class Solution(object):
#     def searchInsert(self, nums, target):
#         """
#         :type nums: List[int]
#         :type target: int
#         :rtype: int
#         """
#         start = 0
#         end = len(nums)
#         while end > start:
#             mid = (start + end) // 2
#             if target > nums[mid]:
#                 start = mid + 1
#             elif target <= nums[mid]:
#                 end = mid
#         return start
# nums = [1,3,4]
# target = 2
# so = Solution()
# print(so.searchInsert(nums,target))
#
# class Solution(object):
#     def rotate(self, matrix):
#         """
#         :type matrix: List[List[int]]
#         :rtype: None Do not return anything, modify matrix in-place instead.
#         """
#         x,y = len(matrix),len(matrix[0])
#         new_matrix = [[0] * x for _ in range(y)]
#         for i in range(x):
#             for j in range(y):
#                 new_matrix[j][x-i-1] = matrix[i][j]
#         matrix = new_matrix
#         print(matrix)
# matrix =[
#   [ 5, 1, 9,11],
#   [ 2, 4, 8,10],
#   [13, 3, 6, 7],
#   [15,14,12,16]
# ]
# so = Solution()
# so.rotate(matrix)
#
#
# class Solution(object):
#     def setZeroes(self, matrix):
#         """
#         :type matrix: List[List[int]]
#         :rtype: None Do not return anything, modify matrix in-place instead.
#         """
#         idxs = []
#         x, y = len(matrix), len(matrix[0])
#         for i in range(x):
#             for j in range(y):
#                 if matrix[i][j] == 0:
#                     idxs.append([i, j])
#         for u, v in idxs:
#             for i in range(x):
#                 matrix[i][v] = 0
#             for j in range(y):
#                 matrix[u][j] = 0
#
#
# class Solution(object):
#     def setZeroes(self, matrix):
#         """
#         :type matrix: List[List[int]]
#         :rtype: None Do not return anything, modify matrix in-place instead.
#         """
#         if not matrix:
#             return
#
#         rows, cols = len(matrix), len(matrix[0])
#         first_row_zero = any(matrix[0][j] == 0 for j in range(cols))
#         first_col_zero = any(matrix[i][0] == 0 for i in range(rows))
#
#         # 用第一行和第一列标记其他行列是否需要置零
#         for i in range(1, rows):
#             for j in range(1, cols):
#                 if matrix[i][j] == 0:
#                     matrix[i][0] = 0
#                     matrix[0][j] = 0
#
#         # 根据标记置零
#         for i in range(1, rows):
#             for j in range(1, cols):
#                 if matrix[i][0] == 0 or matrix[0][j] == 0:
#                     matrix[i][j] = 0
#
#         # 最后处理第一行和第一列
#         if first_row_zero:
#             for j in range(cols):
#                 matrix[0][j] = 0
#         if first_col_zero:
#             for i in range(rows):
#                 matrix[i][0] = 0
#
# from itertools import combinations
# class Solution:
#     def arrayPairSum(self, nums) -> int:
#         combines_all = combinations(nums, 2)
#         combines_part = list(combinations(combines_all,2))
#         results = [min(a)+min(b) for a,b in combines_part]
#         return max(results)
# so = Solution()
# nums = [1,4,2,3]
# print(so.arrayPairSum(nums))

# --- NumPy: Forward Pass Demo ---
# --- 1. 超参数定义 ---
N = 8          # Batch Size: 一次训练8个样本
d_in = 10      # 输入特征数: 每个样本10个特征
d_h1 = 16      # 隐藏层1神经元数
d_h2 = 12      # 隐藏层2神经元数
d_out = 3      # 输出维度: 比如3分类任务

# --- 2. 初始化参数 ---
# 权重形状说明: (输出通道, 输入通道)
# 这样在做 X @ W.T 时，(N, d_in) @ (d_in, d_h1) -> (N, d_h1)
X = np.random.randn(N, d_in)               # (8, 10)

W1 = np.random.randn(d_h1, d_in)           # (16, 10)
b1 = np.random.randn(d_h1)                 # (16,)

W2 = np.random.randn(d_h2, d_h1)           # (12, 16)
b2 = np.random.randn(d_h2)                 # (12,)

W_out = np.random.randn(d_out, d_h2)       # (3, 12)
b_out = np.random.randn(d_out)             # (3,)

# --- 3. 前向传播 (Forward Pass) ---

print(f"输入 X 维度: {X.shape}") # (8, 10)

# 第一层: Layer 1
# 计算: X @ W1.T + b1
# 维度变化: (8, 10) @ (10, 16) + (16,) -> (8, 16)
z1 = X @ W1.T + b1
h1 = np.maximum(0, z1) # ReLU 激活函数，不改变维度
print(f"隐藏层 1 输出维度: {h1.shape}")

# 第二层: Layer 2
# 计算: h1 @ W2.T + b2
# 维度变化: (8, 16) @ (16, 12) + (12,) -> (8, 12)
z2 = h1 @ W2.T + b2
h2 = np.maximum(0, z2)
print(f"隐藏层 2 输出维度: {h2.shape}")

# 输出层: Output Layer
# 计算: h2 @ W_out.T + b_out
# 维度变化: (8, 12) @ (12, 3) + (3,) -> (8, 3)
logits = h2 @ W_out.T + b_out
print(f"最终输出维度: {logits.shape}")

# --- 4. 为什么是这些维度？ ---
# 每个样本 (10维) 经过三步线性压缩/扩张：
# 10 -> 16 (提取特征)
# 16 -> 12 (进一步抽象)
# 12 -> 3  (映射到分类概率)
# Batch Size (8) 在整个过程中保持不变，因为它代表样本的数量。

# --- NumPy: Simple Neural Network Demo ---
np.random.seed(42)

def softmax(x):
    x = x - x.max(axis=1, keepdims=True)
    exp_x = np.exp(x)
    return exp_x / exp_x.sum(axis=1, keepdims=True)

def cross_entropy(probs, y_true):
    n = y_true.shape[0]
    return -np.log(probs[np.arange(n), y_true] + 1e-12).mean()

# Tiny synthetic dataset
num_samples = 32
num_features = 4
num_classes = 3
X_train = np.random.randn(num_samples, num_features)
y_train = np.random.randint(0, num_classes, size=num_samples)

# Two-layer MLP: 4 -> 8 -> 3
W1 = 0.1 * np.random.randn(8, num_features)
b1 = np.zeros(8)
W2 = 0.1 * np.random.randn(num_classes, 8)
b2 = np.zeros(num_classes)
lr = 0.1

# One training step
z1 = X_train @ W1.T + b1
h1 = np.maximum(0, z1)
logits = h1 @ W2.T + b2
probs = softmax(logits)
loss = cross_entropy(probs, y_train)

# Backprop (single step)
grad_logits = probs
grad_logits[np.arange(num_samples), y_train] -= 1
grad_logits /= num_samples

grad_W2 = grad_logits.T @ h1
grad_b2 = grad_logits.sum(axis=0)
grad_h1 = grad_logits @ W2
grad_z1 = grad_h1 * (z1 > 0)
grad_W1 = grad_z1.T @ X_train
grad_b1 = grad_z1.sum(axis=0)

# SGD update
W2 -= lr * grad_W2
b2 -= lr * grad_b2
W1 -= lr * grad_W1
b1 -= lr * grad_b1

print(f"Simple NN one-step loss: {loss:.4f}")




        
    
    
    