"""
K-center 算法实现。

支持以下方法：
1. Gonzalez 贪心近似算法（2-近似）
2. 基于 COPT 的 MILP 精确求解
3. 二分半径 + 可行性模型精确求解
"""

import numpy as np
import pandas as pd
from typing import List, Tuple, Optional
from scipy.spatial.distance import cdist
import os
import sys
import gc


# 尝试导入 COPT 求解器
try:
    import coptpy as copt
    COPT_AVAILABLE = True
except ImportError:
    COPT_AVAILABLE = False
    print("Warning: COPT solver not available. Install with: pip install coptpy")


class KCenterSolver:
    """K-center 问题求解器。"""

    def __init__(self, k: int = 50, random_seed: Optional[int] = None):
        """
        初始化 K-center 求解器。

        参数:
            k: 中心点数量
            random_seed: 随机种子，用于可重复实验
        """
        self.k = k
        self.random_seed = random_seed
        if random_seed is not None:
            np.random.seed(random_seed)

    def compute_distance_matrix(self, points: np.ndarray) -> np.ndarray:
        """
        计算点之间的欧氏距离矩阵。

        参数:
            points: 形状为 (n, 2) 的数组，每行表示一个点的 (x, y)

        返回:
            距离矩阵，形状为 (n, n)
        """
        return cdist(points, points, metric='euclidean')

    def solve_greedy(self, points: np.ndarray, initial_center_idx: Optional[int] = None) -> Tuple[np.ndarray, float, List[int]]:
        """
        使用 Gonzalez 贪心算法求解 K-center 问题。

        算法步骤:
        1. 选择第一个中心点（随机或指定）
        2. 每一步选择“到当前中心集合最近距离最大”的点作为新中心

        参数:
            points: 形状为 (n, 2) 的数组，每行表示一个点的 (x, y)
            initial_center_idx: 可选，第一个中心点索引；若为 None 则随机选择

        返回:
            centers: 选中的中心点坐标，形状为 (k, 2)
            max_distance: 最大最小距离（目标函数值）
            center_indices: 中心点索引列表
        """
        n = len(points)
        if n <= self.k:
            # 如果点数不超过 k，则所有点都可作为中心
            return points.copy(), 0.0, list(range(n))

        dist_matrix = self.compute_distance_matrix(points)

        if initial_center_idx is not None:
            center_indices = [initial_center_idx]
        else:
            center_indices = [np.random.randint(0, n)]

        for _ in range(self.k - 1):
            min_distances = np.min(dist_matrix[center_indices, :], axis=0)
            farthest_idx = np.argmax(min_distances)
            center_indices.append(int(farthest_idx))

        center_dist_matrix = dist_matrix[center_indices, :]
        min_distances = np.min(center_dist_matrix, axis=0)
        max_distance = np.max(min_distances)

        centers = points[center_indices]
        return centers, max_distance, center_indices

    def solve_multiple_runs(self, points: np.ndarray, n_runs: int = 10) -> List[Tuple[np.ndarray, float, List[int]]]:
        """
        多次运行贪心算法，选取更优结果。

        参数:
            points: 形状为 (n, 2) 的数组
            n_runs: 运行次数

        返回:
            每次运行结果列表，元素为 (centers, max_distance, center_indices)
        """
        results = []
        for i in range(n_runs):
            if self.random_seed is not None:
                np.random.seed(self.random_seed + i)
            result = self.solve_greedy(points)
            results.append(result)

        results.sort(key=lambda x: x[1])
        return results

    def solve_exhaustive(self, points: np.ndarray) -> List[Tuple[np.ndarray, float, List[int]]]:
        """
        遍历所有节点作为初始中心，寻找更优贪心解。

        参数:
            points: 形状为 (n, 2) 的数组

        返回:
            运行结果列表，按 max_distance 升序排列
        """
        n = len(points)
        results = []

        print(f"  遍历所有 {n} 个节点作为初始点...")
        for i in range(n):
            if (i + 1) % max(1, n // 10) == 0 or i == n - 1:
                print(f"    进度: {i + 1}/{n} ({100 * (i + 1) / n:.1f}%)")
            result = self.solve_greedy(points, initial_center_idx=i)
            results.append(result)

        results.sort(key=lambda x: x[1])
        return results

    def find_optimal_solutions(self, points: np.ndarray, n_runs: int = 10,
                              tolerance: float = 1e-6,
                              use_exhaustive: bool = False,
                              use_milp: bool = False,
                              use_binary_search: bool = False) -> List[Tuple[np.ndarray, float, List[int]]]:
        """
        查找最优解（含容差去重）。

        参数:
            points: 形状为 (n, 2) 的数组
            n_runs: 运行次数（仅在普通贪心多次运行模式下使用）
            tolerance: 目标值等价容差
            use_exhaustive: 是否遍历所有初始点
            use_milp: 是否使用 MILP 精确求解（需要 COPT）
            use_binary_search: 是否使用二分半径可行性法（需要 COPT）

        返回:
            最优解列表
        """
        if use_binary_search:
            if not COPT_AVAILABLE:
                raise ImportError("COPT solver not available. Cannot use binary search feasibility method.")
            result = self.solve_binary_search_feasibility(points, tolerance=tolerance)
            return [result]
        elif use_milp:
            if not COPT_AVAILABLE:
                raise ImportError("COPT solver not available. Cannot use MILP method.")
            result = self.solve_milp(points)
            return [result]
        elif use_exhaustive:
            results = self.solve_exhaustive(points)
        else:
            results = self.solve_multiple_runs(points, n_runs)

        if not results:
            return []

        best_distance = results[0][1]

        optimal_solutions = [
            result for result in results
            if abs(result[1] - best_distance) <= tolerance
        ]

        unique_solutions = []
        seen_indices_sets = set()

        for result in optimal_solutions:
            indices_set = tuple(sorted(result[2]))
            if indices_set not in seen_indices_sets:
                seen_indices_sets.add(indices_set)
                unique_solutions.append(result)

        return unique_solutions

    def solve_milp(self, points: np.ndarray) -> Tuple[np.ndarray, float, List[int]]:
        """
        使用混合整数线性规划（MILP）求解 K-center 问题。

        数学模型:
        - 目标: min W
        - 约束1: sum(y_j) = k
        - 约束2: sum(x_ij) = 1, 对所有 i
        - 约束3: x_ij <= y_j, 对所有 i,j
        - 约束4: sum(d_ij * x_ij) <= W, 对所有 i
        - 变量: x_ij, y_j 为二元变量，W 为非负连续变量

        参数:
            points: 形状为 (n, 2) 的数组，每行表示一个点的 (x, y)

        返回:
            centers: 选中的中心点坐标
            max_distance: 目标值 W
            center_indices: 中心点索引列表
        """
        if not COPT_AVAILABLE:
            raise ImportError("COPT solver not available. Please install coptpy.")

        n = len(points)
        if n <= self.k:
            return points.copy(), 0.0, list(range(n))

        dist_matrix = self.compute_distance_matrix(points)

        env = copt.Envr()
        model = env.createModel("K-Center Problem")

        y = {}
        for j in range(n):
            y[j] = model.addVar(vtype=copt.COPT.BINARY, name=f"y_{j}")

        x = {}
        for i in range(n):
            for j in range(n):
                x[i, j] = model.addVar(vtype=copt.COPT.BINARY, name=f"x_{i}_{j}")

        W = model.addVar(lb=0.0, vtype=copt.COPT.CONTINUOUS, name="W")

        model.setObjective(W, sense=copt.COPT.MINIMIZE)

        model.addConstr(sum(y[j] for j in range(n)) == self.k, name="select_k_centers")

        for i in range(n):
            model.addConstr(sum(x[i, j] for j in range(n)) == 1, name=f"assign_node_{i}")

        for i in range(n):
            for j in range(n):
                model.addConstr(x[i, j] <= y[j], name=f"logic_{i}_{j}")

        for i in range(n):
            model.addConstr(
                sum(dist_matrix[i, j] * x[i, j] for j in range(n)) <= W,
                name=f"radius_{i}"
            )

        print("  使用 COPT 求解 MILP 模型...")
        print(f"    变量数: {n * (n + 1) + 1} (x_ij: {n*n}, y_j: {n}, W: 1)")
        print(f"    约束数: {1 + n + n*n + n} (选 k: 1, 分配: {n}, 逻辑: {n*n}, 半径: {n})")

        model.solve()

        status = model.status
        if status == copt.COPT.OPTIMAL:
            print("    求解状态: 最优解")
        elif status == copt.COPT.TIME_OUT:
            print("    警告: 求解超时")
        elif status == copt.COPT.INFEASIBLE:
            raise ValueError("MILP 模型无可行解")
        else:
            print(f"    警告: 求解状态 = {status}")

        max_distance = W.x
        center_indices = [j for j in range(n) if y[j].x > 0.5]

        if len(center_indices) != self.k:
            print(f"    警告: 找到的中心点数量 ({len(center_indices)}) 不等于 k ({self.k})")

        centers = points[center_indices]

        center_dist_matrix = dist_matrix[center_indices, :]
        min_distances = np.min(center_dist_matrix, axis=0)
        actual_max_distance = np.max(min_distances)

        print(f"    模型目标值 W = {max_distance:.6f}")
        print(f"    实际最大最小距离 = {actual_max_distance:.6f}")

        return centers, max_distance, center_indices

    def check_feasibility(self, points: np.ndarray, radius: float, dist_matrix: Optional[np.ndarray] = None) -> Tuple[bool, Optional[List[int]]]:
        """
        检查在给定半径 R 下，是否存在 k 个中心覆盖全部节点。

        可行性模型:
        - 变量: y_j in {0,1}，表示节点 j 是否被选为中心
        - 约束1: sum(y_j) = k
        - 约束2: 对每个节点 i，sum(y_j for d_ij <= R) >= 1

        参数:
            points: 形状为 (n, 2) 的数组
            radius: 给定服务半径 R
            dist_matrix: 可选，预计算距离矩阵

        返回:
            (is_feasible, center_indices)
        """
        if not COPT_AVAILABLE:
            raise ImportError("COPT solver not available. Please install coptpy.")

        n = len(points)
        if n <= self.k:
            return True, list(range(n))

        if dist_matrix is None:
            dist_matrix = self.compute_distance_matrix(points)

        env = copt.Envr()
        model = env.createModel("K-Center Feasibility Check")

        y = {}
        for j in range(n):
            y[j] = model.addVar(vtype=copt.COPT.BINARY, name=f"y_{j}")

        model.addConstr(sum(y[j] for j in range(n)) == self.k, name="select_k_centers")

        for i in range(n):
            candidates = [j for j in range(n) if dist_matrix[i, j] <= radius]
            if not candidates:
                return False, None
            model.addConstr(sum(y[j] for j in candidates) >= 1, name=f"cover_node_{i}")

        model.setObjective(0, sense=copt.COPT.MINIMIZE)
        model.solve()

        status = model.status
        if status == copt.COPT.OPTIMAL:
            center_indices = [j for j in range(n) if y[j].x > 0.5]
            return True, center_indices
        elif status == copt.COPT.INFEASIBLE:
            return False, None
        else:
            return False, None

    def solve_binary_search_feasibility(self, points: np.ndarray,
                                       tolerance: float = 1e-6,
                                       max_iterations: int = 100) -> Tuple[np.ndarray, float, List[int]]:
        """
        使用二分半径 + 可行性模型求解 K-center 问题。

        参数:
            points: 形状为 (n, 2) 的数组，每行表示一个点的 (x, y)
            tolerance: 二分停止容差
            max_iterations: 最大迭代次数

        返回:
            centers: 选中的中心点坐标
            max_distance: 最优最大最小距离
            center_indices: 中心点索引列表
        """
        if not COPT_AVAILABLE:
            raise ImportError("COPT solver not available. Please install coptpy.")

        n = len(points)
        if n <= self.k:
            return points.copy(), 0.0, list(range(n))

        dist_matrix = self.compute_distance_matrix(points)

        all_distances = dist_matrix[dist_matrix > 0]
        if len(all_distances) == 0:
            return points.copy(), 0.0, list(range(n))

        _, greedy_max_distance, _ = self.solve_greedy(points)
        upper_bound = greedy_max_distance
        lower_bound = 0.0

        print(f"  二分搜索范围: [{lower_bound:.6f}, {upper_bound:.6f}]")
        print("  使用二分半径 + 可行性模型求解...")

        best_radius = upper_bound
        best_center_indices = None
        iteration = 0

        while (upper_bound - lower_bound) > tolerance and iteration < max_iterations:
            iteration += 1
            mid_radius = (lower_bound + upper_bound) / 2.0

            is_feasible, center_indices = self.check_feasibility(points, mid_radius, dist_matrix)

            if is_feasible:
                upper_bound = mid_radius
                best_radius = mid_radius
                best_center_indices = center_indices
                print(f"    迭代 {iteration}: R = {mid_radius:.6f} 可行，更新上界")
            else:
                lower_bound = mid_radius
                print(f"    迭代 {iteration}: R = {mid_radius:.6f} 不可行，更新下界")

        if best_center_indices is None:
            print("    警告: 未找到可行解，使用贪心算法结果作为上界")
            _, best_radius, best_center_indices = self.solve_greedy(points)

        centers = points[best_center_indices]

        center_dist_matrix = dist_matrix[best_center_indices, :]
        min_distances = np.min(center_dist_matrix, axis=0)
        actual_max_distance = np.max(min_distances)

        print(f"  二分搜索完成，迭代次数: {iteration}")
        print(f"  最优半径 R* = {best_radius:.6f}")
        print(f"  实际最大最小距离 = {actual_max_distance:.6f}")

        return centers, actual_max_distance, best_center_indices


def load_node_file(filepath: str) -> Tuple[np.ndarray, np.ndarray]:
    """
    加载节点 CSV 文件。

    参数:
        filepath: CSV 文件路径

    返回:
        points: 形状为 (n, 2) 的坐标数组
        node_ids: 节点 ID 数组
    """
    # 只读取前 3 列（node_id, x, y），忽略后续空列
    df = pd.read_csv(filepath, header=None, usecols=[0, 1, 2], names=['node_id', 'x', 'y'])

    if df[['x', 'y']].isna().any().any():
        nan_count = df[['x', 'y']].isna().sum().sum()
        print(f"警告: 检测到 {nan_count} 个 NaN 值在坐标列中")
        df = df.dropna(subset=['x', 'y'])
        if len(df) == 0:
            raise ValueError(f"文件 {filepath} 的坐标列全部为 NaN，无法继续")

    points = df[['x', 'y']].values.astype(float)
    node_ids = df['node_id'].values

    # 再次校验 points 中是否还有 NaN
    if np.isnan(points).any():
        nan_rows = np.where(np.isnan(points).any(axis=1))[0]
        print(f"警告: 转换后 points 数组中仍检测到 NaN，位于行: {nan_rows[:10]}...")
        valid_mask = ~np.isnan(points).any(axis=1)
        points = points[valid_mask]
        node_ids = node_ids[valid_mask]
        if len(points) == 0:
            raise ValueError(f"文件 {filepath} 的有效坐标为空，无法继续")

    return points, node_ids


def save_results(centers: np.ndarray, center_indices: List[int], node_ids: np.ndarray,
                output_path: str, max_distance: float):
    """
    保存中心点结果到 CSV 文件。

    参数:
        centers: 中心点坐标
        center_indices: 中心点索引
        node_ids: 原始节点 ID 数组
        output_path: 输出文件路径
        max_distance: 最大最小距离
    """
    center_node_ids = node_ids[center_indices]

    result_df = pd.DataFrame({
        'node_id': center_node_ids,
        'index': center_indices,
        'x': centers[:, 0],
        'y': centers[:, 1],
        'max_min_distance': max_distance
    })

    result_df.to_csv(output_path, index=False, encoding='utf-8-sig')
    print(f"结果已保存到: {output_path}")


