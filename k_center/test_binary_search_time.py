"""测试二分半径可行性算法在不同K值下的求解时间。"""

from __future__ import annotations

import time
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from k_center_solver import KCenterSolver, load_node_file

matplotlib.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "Arial Unicode MS"]
matplotlib.rcParams["axes.unicode_minus"] = False

NETWORK_NAME = "88"
K_VALUES = list(range(10, 101, 10))
TOLERANCE = 1e-6
RANDOM_SEED = 42

PROJECT_ROOT = Path(__file__).parent.parent
NETWORK_DIR = PROJECT_ROOT / "network"
OUTPUT_DIR = Path(__file__).parent / "results"
FIGURES_DIR = Path(__file__).parent / "figures"

OUTPUT_DIR.mkdir(exist_ok=True)
FIGURES_DIR.mkdir(exist_ok=True)


def test_binary_search_time() -> None:
    """测试K从10到100时的求解耗时与最优半径变化。"""
    print("=" * 60)
    print("二分半径算法求解时间测试")
    print(f"测试网络: {NETWORK_NAME}")
    print(f"K值范围: {K_VALUES}")
    print("=" * 60)

    node_file = NETWORK_DIR / f"{NETWORK_NAME}-original_node.csv"
    if not node_file.exists():
        print(f"错误：网络文件不存在: {node_file}")
        return

    print(f"\n加载网络文件: {node_file}")
    load_start = time.time()
    try:
        points, node_ids = load_node_file(str(node_file))
        del node_ids
        load_time = time.time() - load_start
        print(f"加载完成: {len(points)} 个节点, 耗时 {load_time:.2f}s")
    except Exception as e:
        print(f"错误：无法加载文件 - {e}")
        return

    k_values_list = []
    solve_times = []
    max_distances = []

    for k in K_VALUES:
        print(f"\n{'=' * 60}")
        print(f"测试 K = {k}")
        print(f"{'=' * 60}")

        if k >= len(points):
            print(f"警告: K={k} 大于等于节点数 {len(points)}，跳过")
            continue

        solver = KCenterSolver(k=k, random_seed=RANDOM_SEED)
        solve_start = time.time()
        try:
            optimal_solutions = solver.find_optimal_solutions(
                points,
                n_runs=1,
                tolerance=TOLERANCE,
                use_exhaustive=False,
                use_milp=False,
                use_binary_search=True,
            )
            solve_time = time.time() - solve_start

            if optimal_solutions:
                _, max_distance, _ = optimal_solutions[0]
                k_values_list.append(k)
                solve_times.append(solve_time)
                max_distances.append(max_distance)
                print(f"K = {k}: 求解时间 = {solve_time:.2f}s, 最大最小距离 = {max_distance:.6f}")
            else:
                print(f"K = {k}: 未找到解")
        except Exception as e:
            print(f"K = {k}: 求解失败 - {e}")

    if len(k_values_list) == 0:
        print("\n警告：没有成功完成任何测试")
        return

    print(f"\n{'=' * 60}")
    print("绘制结果曲线")
    print(f"{'=' * 60}")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

    ax1.plot(k_values_list, solve_times, "o-", linewidth=2, markersize=8, color="blue")
    ax1.set_xlabel("K值", fontsize=12, fontweight="bold")
    ax1.set_ylabel("求解时间 (秒)", fontsize=12, fontweight="bold")
    ax1.set_title(f"二分半径算法求解时间 vs K值\n网络: {NETWORK_NAME}", fontsize=13, fontweight="bold")
    ax1.grid(True, alpha=0.3)
    ax1.set_xticks(k_values_list)
    for k, t in zip(k_values_list, solve_times):
        ax1.annotate(f"{t:.2f}s", (k, t), textcoords="offset points", xytext=(0, 10), ha="center", fontsize=9)

    ax2.plot(k_values_list, max_distances, "s-", linewidth=2, markersize=8, color="red")
    ax2.set_xlabel("K值", fontsize=12, fontweight="bold")
    ax2.set_ylabel("最大最小距离", fontsize=12, fontweight="bold")
    ax2.set_title(f"最优解最大最小距离 vs K值\n网络: {NETWORK_NAME}", fontsize=13, fontweight="bold")
    ax2.grid(True, alpha=0.3)
    ax2.set_xticks(k_values_list)
    for k, d in zip(k_values_list, max_distances):
        ax2.annotate(f"{d:.2f}", (k, d), textcoords="offset points", xytext=(0, 10), ha="center", fontsize=9)

    plt.tight_layout()
    output_fig = FIGURES_DIR / f"{NETWORK_NAME}_binary_search_time_vs_k.png"
    plt.savefig(output_fig, dpi=300, bbox_inches="tight")
    print(f"结果曲线已保存到: {output_fig}")
    plt.close()

    result_df = pd.DataFrame({
        "K": k_values_list,
        "求解时间(秒)": solve_times,
        "最大最小距离": max_distances,
    })
    output_csv = OUTPUT_DIR / f"{NETWORK_NAME}_binary_search_time_vs_k.csv"
    result_df.to_csv(output_csv, index=False, encoding="utf-8-sig")
    print(f"结果数据已保存到: {output_csv}")

    print(f"\n{'=' * 60}")
    print("测试汇总")
    print(f"{'=' * 60}")
    print(f"测试网络: {NETWORK_NAME}")
    print(f"节点数: {len(points)}")
    print(f"测试的K值: {k_values_list}")
    print(f"最短求解时间: {min(solve_times):.2f}s (K={k_values_list[np.argmin(solve_times)]})")
    print(f"最长求解时间: {max(solve_times):.2f}s (K={k_values_list[np.argmax(solve_times)]})")
    print(f"平均求解时间: {np.mean(solve_times):.2f}s")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    test_binary_search_time()


