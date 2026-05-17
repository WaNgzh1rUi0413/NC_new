"""
K-center解评估模块
评估解的均匀性：分析节点到最近center的距离分布
"""

from pathlib import Path
from typing import List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist

matplotlib.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "Arial Unicode MS"]
matplotlib.rcParams["axes.unicode_minus"] = False


def compute_node_distances(points: np.ndarray, centers: np.ndarray) -> np.ndarray:
    """
    计算每个节点到最近center的距离

    参数:
        points: 所有节点的坐标，形状为 (n, 2)
        centers: 中心点坐标，形状为 (k, 2)

    返回:
        distances: 每个节点到最近center的距离，形状为 (n,)
    """
    dist_matrix = cdist(points, centers, metric="euclidean")
    min_distances = np.min(dist_matrix, axis=1)
    return min_distances


def evaluate_solution(points: np.ndarray, centers: np.ndarray) -> dict:
    """
    评估K-center解的质量

    参数:
        points: 所有节点的坐标，形状为 (n, 2)
        centers: 中心点坐标，形状为 (k, 2)

    返回:
        评估结果字典
    """
    distances = compute_node_distances(points, centers)

    finite_mask = np.isfinite(distances)
    finite_distances = distances[finite_mask]
    n_invalid = len(distances) - len(finite_distances)

    if n_invalid > 0:
        print(f"警告: 检测到 {n_invalid} 个无效距离值（NaN/Inf），将使用有限值进行统计")

    if len(finite_distances) == 0:
        return {
            "distances": distances,
            "mean": np.nan,
            "std": np.nan,
            "variance": np.nan,
            "min": np.nan,
            "max": np.nan,
            "p50": np.nan,
            "p90": np.nan,
            "p95": np.nan,
            "p99": np.nan,
            "cv": 0.0,
            "n_nodes": len(points),
            "n_centers": len(centers),
            "n_invalid": n_invalid,
        }

    mean_dist = float(np.mean(finite_distances))
    std_dist = float(np.std(finite_distances))
    var_dist = float(np.var(finite_distances))
    min_dist = float(np.min(finite_distances))
    max_dist = float(np.max(finite_distances))
    p50 = float(np.percentile(finite_distances, 50))
    p90 = float(np.percentile(finite_distances, 90))
    p95 = float(np.percentile(finite_distances, 95))
    p99 = float(np.percentile(finite_distances, 99))
    cv = float(std_dist / mean_dist) if mean_dist > 0 else 0.0

    return {
        "distances": distances,
        "mean": mean_dist,
        "std": std_dist,
        "variance": var_dist,
        "min": min_dist,
        "max": max_dist,
        "p50": p50,
        "p90": p90,
        "p95": p95,
        "p99": p99,
        "cv": cv,
        "n_nodes": len(points),
        "n_centers": len(centers),
        "n_invalid": n_invalid,
    }


def print_evaluation_report(eval_result: dict, network_name: str):
    """
    打印评估报告

    参数:
        eval_result: evaluate_solution返回的评估结果
        network_name: 网络名称
    """
    print(f"\n{'=' * 60}")
    print(f"【{network_name}】K-center 解评估报告")
    print(f"{'=' * 60}")
    print(f"节点数量: {eval_result['n_nodes']}")
    print(f"中心点数量: {eval_result['n_centers']}")
    if eval_result.get("n_invalid", 0) > 0:
        print(f"无效距离数量(NaN/Inf): {eval_result['n_invalid']}")

    if not np.isfinite(eval_result["mean"]):
        print("\n警告: 所有距离值都是 NaN/Inf，无法进行统计计算")
        print("可能原因:")
        print("  1. CSV文件包含空列导致坐标读取错误")
        print("  2. points 或 centers 中包含 NaN/Inf")
        print("  3. 求解器返回了无效的中心点坐标")
        print(f"{'=' * 60}\n")
        return

    print("\n距离统计:")
    print(f"  均值:     {eval_result['mean']:.4f}")
    print(f"  标准差:   {eval_result['std']:.4f}")
    print(f"  方差:     {eval_result['variance']:.4f}")
    print(f"  最小值:   {eval_result['min']:.4f}")
    print(f"  最大值:   {eval_result['max']:.4f}")

    print("\n分位数:")
    print(f"  中位数(50%): {eval_result['p50']:.4f}")
    print(f"  90%分位数:   {eval_result['p90']:.4f}")
    print(f"  95%分位数:   {eval_result['p95']:.4f}")
    print(f"  99%分位数:   {eval_result['p99']:.4f}")

    print("\n均匀性指标:")
    print(f"  变异系数 (CV): {eval_result['cv']:.4f}")

    print("\n【解读】")
    if eval_result["cv"] < 0.3:
        uniformity = "非常均匀"
    elif eval_result["cv"] < 0.5:
        uniformity = "较为均匀"
    elif eval_result["cv"] < 0.7:
        uniformity = "中等均匀"
    else:
        uniformity = "不够均匀"
    print(f"  覆盖均匀性: {uniformity} (CV={eval_result['cv']:.4f})")

    range_ratio = (
        (eval_result["p95"] - eval_result["p50"]) / eval_result["p50"]
        if eval_result["p50"] > 0
        else 0
    )
    if range_ratio < 0.5:
        concentration = "分布非常集中"
    elif range_ratio < 1.0:
        concentration = "分布较为集中"
    else:
        concentration = "分布较为分散"
    print(f"  分布集中度: {concentration} (95%分位数/中位数 = {range_ratio:.2f})")

    outlier_ratio = np.sum(eval_result["distances"] > eval_result["p95"]) / len(
        eval_result["distances"]
    )
    if outlier_ratio < 0.05:
        print(f"  异常区域: 无明显被冷落的区域 (约{outlier_ratio * 100:.1f}%的节点距离较远)")
    else:
        print(f"  异常区域: 存在被冷落的区域 (约{outlier_ratio * 100:.1f}%的节点距离较远)")

    print(f"{'=' * 60}\n")


def visualize_distance_distribution(eval_result: dict, network_name: str, output_path: str, k: int):
    """
    可视化距离分布

    参数:
        eval_result: evaluate_solution返回的评估结果
        network_name: 网络名称
        output_path: 输出图片路径
        k: 中心点数量
    """
    distances = eval_result["distances"]
    finite_distances = distances[np.isfinite(distances)]

    if len(finite_distances) == 0:
        fig = plt.figure(figsize=(10, 6))
        plt.axis("off")
        plt.text(
            0.5,
            0.5,
            f"{network_name}\n无有效距离数据可供可视化",
            ha="center",
            va="center",
            fontsize=16,
            color="red",
        )
        plt.tight_layout()
        plt.savefig(output_path, dpi=300, bbox_inches="tight")
        plt.close()
        return

    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    axes = axes.flatten()

    axes[0].hist(finite_distances, bins=30, color="#4C72B0", alpha=0.8, edgecolor="white")
    axes[0].set_title("Distance Histogram")
    axes[0].set_xlabel("Distance")
    axes[0].set_ylabel("Frequency")

    axes[1].boxplot(finite_distances, vert=True, patch_artist=True)
    axes[1].set_title("Distance Boxplot")
    axes[1].set_ylabel("Distance")

    sorted_distances = np.sort(finite_distances)
    cdf = np.arange(1, len(sorted_distances) + 1) / len(sorted_distances)
    axes[2].plot(sorted_distances, cdf, color="#DD8452", linewidth=2)
    axes[2].set_title("Empirical CDF")
    axes[2].set_xlabel("Distance")
    axes[2].set_ylabel("CDF")
    axes[2].grid(True, alpha=0.3)

    stats_text = (
        f"Network: {network_name}\n"
        f"K = {k}\n"
        f"Mean = {eval_result['mean']:.4f}\n"
        f"Std = {eval_result['std']:.4f}\n"
        f"CV = {eval_result['cv']:.4f}\n"
        f"Max = {eval_result['max']:.4f}\n"
        f"P95 = {eval_result['p95']:.4f}"
    )
    axes[3].axis("off")
    axes[3].text(0.02, 0.98, stats_text, va="top", ha="left", fontsize=12)

    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"评估图已保存到: {output_path}")


def save_evaluation_csv(eval_result: dict, node_ids: np.ndarray, output_path: str):
    """
    保存评估结果到CSV

    参数:
        eval_result: evaluate_solution返回的评估结果
        node_ids: 节点ID数组
        output_path: 输出文件路径
    """
    result_df = pd.DataFrame(
        {
            "Node_ID": node_ids,
            "Distance_to_Nearest_Center": eval_result["distances"],
        }
    )
    result_df.to_csv(output_path, index=False, encoding="utf-8-sig")
    print(f"评估结果已保存到: {output_path}")


def evaluate_and_report(
    points: np.ndarray,
    centers: np.ndarray,
    center_indices: List[int],
    node_ids: np.ndarray,
    network_name: str,
    k: int,
    solution_method: str,
    output_dir: Path,
    figures_dir: Path,
    name_suffix: str = "",
):
    """
    完整的评估流程：评估、打印报告、保存结果、可视化

    参数:
        points: 所有节点的坐标
        centers: 中心点坐标
        center_indices: 中心点索引
        node_ids: 节点ID数组
        network_name: 网络名称
        k: 中心点数量
        solution_method: 求解方法名称
        output_dir: 输出目录
        figures_dir: 图片目录
        name_suffix: 可选文件名后缀
    """
    del center_indices

    eval_result = evaluate_solution(points, centers)
    print_evaluation_report(eval_result, network_name)

    suffix = name_suffix if name_suffix else ""
    eval_csv_path = output_dir / f"{network_name}_evaluation_k{k}_{solution_method}{suffix}.csv"
    save_evaluation_csv(eval_result, node_ids, str(eval_csv_path))

    eval_fig_path = figures_dir / f"{network_name}_evaluation_k{k}_{solution_method}{suffix}.png"
    visualize_distance_distribution(eval_result, network_name, str(eval_fig_path), k)

    return eval_result
