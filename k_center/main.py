"""
K-center问题主程序。
批量处理网络文件，求解K-center，输出结果与可视化。
"""
# python k_center/main.py --mode revised --all-cities --skip-existing
from __future__ import annotations

import argparse
import logging
import time
from pathlib import Path
from typing import List, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from evaluation import evaluate_and_report
from k_center_solver import KCenterSolver, load_node_file, save_results

matplotlib.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "Arial Unicode MS"]
matplotlib.rcParams["axes.unicode_minus"] = False

K = 10
N_RUNS = 200
TOLERANCE = 1e-6
RANDOM_SEED = 42

# 可选: 'greedy_exhaustive', 'greedy_random', 'milp', 'binary_search'
SOLUTION_METHOD = "binary_search"

PROJECT_ROOT = Path(__file__).parent.parent
NETWORK_DIR = PROJECT_ROOT / "network"
REVISED_NETWORK_DIR = PROJECT_ROOT / "revised_network"
OUTPUT_DIR = Path(__file__).parent / "results"
FIGURES_DIR = Path(__file__).parent / "figures"

OUTPUT_DIR.mkdir(exist_ok=True)
FIGURES_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def visualize_solution(
    points: np.ndarray,
    solutions: List[Tuple[np.ndarray, float, List[int]]],
    node_ids: np.ndarray,
    network_name: str,
    output_path: str,
) -> None:
    """可视化K-center解。"""
    del node_ids
    n_solutions = len(solutions)

    if n_solutions == 1:
        _, ax = plt.subplots(1, 1, figsize=(12, 10))
        axes = [ax]
    else:
        cols = min(3, n_solutions)
        rows = (n_solutions + cols - 1) // cols
        _, axes = plt.subplots(rows, cols, figsize=(6 * cols, 5 * rows))
        axes = axes.flatten() if rows > 1 else ([axes] if cols == 1 else axes)

    for idx, (centers, max_distance, center_indices) in enumerate(solutions):
        ax = axes[idx] if n_solutions > 1 else axes[0]

        ax.scatter(points[:, 0], points[:, 1], c="lightblue", s=10, alpha=0.5, label="所有节点", zorder=1)
        ax.scatter(
            centers[:, 0],
            centers[:, 1],
            c="red",
            s=100,
            marker="*",
            edgecolors="darkred",
            linewidths=1.5,
            label="中心点",
            zorder=3,
        )

        from scipy.spatial.distance import cdist

        dist_matrix = cdist(points, centers, metric="euclidean")
        nearest_center_indices = np.argmin(dist_matrix, axis=1)

        colors = plt.cm.tab20(np.linspace(0, 1, len(centers)))
        for i, _ in enumerate(center_indices):
            cluster_points = points[nearest_center_indices == i]
            if len(cluster_points) > 0:
                ax.scatter(cluster_points[:, 0], cluster_points[:, 1], c=[colors[i]], s=8, alpha=0.4, zorder=1)

        max_distances = np.min(dist_matrix, axis=1)
        far_points_mask = max_distances > np.percentile(max_distances, 90)
        far_points = points[far_points_mask]
        far_nearest = nearest_center_indices[far_points_mask]

        for i, (point, nearest_idx) in enumerate(zip(far_points, far_nearest)):
            if i % 10 == 0:
                center = centers[nearest_idx]
                ax.plot([point[0], center[0]], [point[1], center[1]], "gray", alpha=0.2, linewidth=0.5, zorder=0)

        for center in centers:
            circle = plt.Circle(center, max_distance, fill=False, linestyle="--", color="orange", linewidth=1.5, alpha=0.7)
            ax.add_patch(circle)

        title = f"{network_name} - K-center"
        if n_solutions > 1:
            title += f" (解 {idx + 1}/{n_solutions})"
        title += f"\nK={len(centers)}, 最大最小距离={max_distance:.2f}"
        ax.set_title(title, fontsize=12, fontweight="bold")
        ax.set_xlabel("X坐标", fontsize=10)
        ax.set_ylabel("Y坐标", fontsize=10)
        ax.legend(loc="upper right", fontsize=8)
        ax.grid(True, alpha=0.3)
        ax.set_aspect("equal", adjustable="box")

    if n_solutions > 1:
        for idx in range(n_solutions, len(axes)):
            axes[idx].axis("off")

    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches="tight")
    print(f"可视化结果已保存到: {output_path}")
    plt.close()


def get_network_name(node_file_path: Path, include_variant: bool) -> str:
    stem = node_file_path.stem
    if stem.endswith("_node"):
        stem = stem[:-5]
    if stem.endswith("-node"):
        stem = stem[:-5]

    if not include_variant:
        for suffix in ["-original", "_original"]:
            if suffix in stem:
                stem = stem.replace(suffix, "")
    return stem


def process_network_file(
    node_file_path: Path,
    name_suffix: str = "",
    include_variant: bool = False,
    output_dir: Path = OUTPUT_DIR,
    figures_dir: Path = FIGURES_DIR,
    generate_figures: bool = True,
    generate_evaluation: bool = True,
) -> None:
    """处理单个网络文件。"""
    network_start_time = time.time()
    logger.info(f"开始处理网络文件: {node_file_path.name}")
    print(f"\n处理文件: {node_file_path}")

    network_name = get_network_name(node_file_path, include_variant)

    load_start_time = time.time()
    try:
        points, node_ids = load_node_file(str(node_file_path))
        load_time = time.time() - load_start_time
        logger.info(f"  [{network_name}] 加载节点完成: {len(points)} 个节点, 耗时 {load_time:.2f}s")
        print(f"  加载了 {len(points)} 个节点")
    except Exception as e:
        logger.error(f"  [{network_name}] 加载失败: {e}")
        print(f"  错误：无法加载文件 - {e}")
        return

    solver = KCenterSolver(k=K, random_seed=RANDOM_SEED)

    solve_start_time = time.time()
    if SOLUTION_METHOD == "milp":
        logger.info(f"  [{network_name}] 开始求解 (K={K}, 方法=MILP)")
        print(f"  运行K-center算法 (K={K}, 方法=MILP)...")
        use_milp, use_exhaustive, use_binary_search = True, False, False
    elif SOLUTION_METHOD == "binary_search":
        logger.info(f"  [{network_name}] 开始求解 (K={K}, 方法=二分半径+可行性模型)")
        print(f"  运行K-center算法 (K={K}, 方法=二分半径+可行性模型)...")
        use_milp, use_exhaustive, use_binary_search = False, False, True
    elif SOLUTION_METHOD == "greedy_exhaustive":
        logger.info(f"  [{network_name}] 开始求解 (K={K}, 方法=贪心遍历初始点)")
        print(f"  运行K-center算法 (K={K}, 方法=贪心遍历初始点)...")
        use_milp, use_exhaustive, use_binary_search = False, True, False
    else:
        logger.info(f"  [{network_name}] 开始求解 (K={K}, 方法=贪心随机多次, 运行次数={N_RUNS})")
        print(f"  运行K-center算法 (K={K}, 方法=贪心随机多次, 运行次数={N_RUNS})...")
        use_milp, use_exhaustive, use_binary_search = False, False, False

    optimal_solutions = solver.find_optimal_solutions(
        points,
        n_runs=N_RUNS,
        tolerance=TOLERANCE,
        use_exhaustive=use_exhaustive,
        use_milp=use_milp,
        use_binary_search=use_binary_search,
    )
    solve_time = time.time() - solve_start_time

    if not optimal_solutions:
        logger.warning(f"  [{network_name}] 未找到可行解")
        print("  警告：未找到解")
        return

    logger.info(f"  [{network_name}] 求解完成: {len(optimal_solutions)} 个最优解, 耗时 {solve_time:.2f}s")
    print(f"  找到 {len(optimal_solutions)} 个最优解")
    best_solution = optimal_solutions[0]
    logger.info(f"  [{network_name}] 最优最大最小距离: {best_solution[1]:.2f}")
    print(f"  最优最大最小距离: {best_solution[1]:.2f}")

    suffix = name_suffix if name_suffix else ""

    save_start_time = time.time()
    for idx, (centers, max_distance, center_indices) in enumerate(optimal_solutions):
        if len(optimal_solutions) == 1:
            output_csv = output_dir / f"{network_name}_kcenter_k{K}_{SOLUTION_METHOD}{suffix}.csv"
        else:
            output_csv = output_dir / f"{network_name}_kcenter_k{K}_{SOLUTION_METHOD}_solution{idx + 1}{suffix}.csv"
        save_results(centers, center_indices, node_ids, str(output_csv), max_distance)
    save_time = time.time() - save_start_time
    logger.info(f"  [{network_name}] 保存结果完成, 耗时 {save_time:.2f}s")

    viz_time = 0.0
    if generate_figures:
        viz_start_time = time.time()
        if len(optimal_solutions) == 1:
            output_fig = figures_dir / f"{network_name}_kcenter_k{K}_{SOLUTION_METHOD}{suffix}.png"
        else:
            output_fig = figures_dir / f"{network_name}_kcenter_k{K}_{SOLUTION_METHOD}_all_solutions{suffix}.png"
        visualize_solution(points, optimal_solutions, node_ids, network_name, str(output_fig))
        viz_time = time.time() - viz_start_time
        logger.info(f"  [{network_name}] 可视化完成, 耗时 {viz_time:.2f}s")

    eval_time = 0.0
    if generate_evaluation:
        eval_start_time = time.time()
        best_centers, _, best_center_indices = best_solution
        evaluate_and_report(
            points,
            best_centers,
            best_center_indices,
            node_ids,
            network_name,
            K,
            SOLUTION_METHOD,
            output_dir,
            figures_dir,
            name_suffix=suffix,
        )
        eval_time = time.time() - eval_start_time
        logger.info(f"  [{network_name}] 评估完成, 耗时 {eval_time:.2f}s")

    total_time = time.time() - network_start_time
    logger.info(
        f"  [{network_name}] 处理完成, 总耗时: {total_time:.2f}s "
        f"(加载: {load_time:.2f}s, 求解: {solve_time:.2f}s, 保存: {save_time:.2f}s, 可视化: {viz_time:.2f}s, 评估: {eval_time:.2f}s)"
    )
    print(f"  处理完成，总耗时: {total_time:.2f}s")


def main() -> None:
    """主函数。"""
    parser = argparse.ArgumentParser(description="Batch solve K-center networks.")
    parser.add_argument("--mode", choices=["original", "revised"], help="Network source. If omitted, prompt interactively.")
    parser.add_argument("--city-ids", help="Comma-separated city IDs and ranges, for example: 1,3,5-10.")
    parser.add_argument("--all-cities", action="store_true", help="Process every available network without prompting.")
    parser.add_argument(
        "--scenario",
        choices=["modified_density", "modified_degree", "modified_capacity", "modified_speed_limit"],
        help="Restrict revised networks to one scenario.",
    )
    parser.add_argument("--experiment-group", help="Restrict revised networks to one neighbor-seed experiment group.")
    parser.add_argument("--skip-figures", action="store_true", help="Skip K-center solution figures.")
    parser.add_argument("--skip-evaluation", action="store_true", help="Skip evaluation reports and figures.")
    parser.add_argument("--skip-existing", action="store_true", help="Skip networks with an existing primary result CSV.")
    args = parser.parse_args()
    if args.city_ids and args.all_cities:
        parser.error("--city-ids and --all-cities cannot be used together")

    main_start_time = time.time()
    logger.info("=" * 60)
    logger.info("K-center问题求解器启动")
    logger.info(f"K = {K}")
    logger.info(f"求解方法 = {SOLUTION_METHOD}")
    if SOLUTION_METHOD == "greedy_random":
        logger.info(f"运行次数 = {N_RUNS}")
    logger.info("=" * 60)

    print("=" * 60)
    print("K-center问题求解器")
    print(f"K = {K}")
    print(f"求解方法 = {SOLUTION_METHOD}")
    if SOLUTION_METHOD == "greedy_random":
        print(f"运行次数 = {N_RUNS}")
    print("=" * 60)

    if args.mode == "original":
        choice = "1"
    elif args.mode == "revised":
        choice = "2"
    else:
        print("请选择要处理的网络文件夹：")
        print("  1) 原始网络: network")
        print("  2) 修正后网络: revised_network")
        choice = input("请输入选项编号 [1/2]（默认1）: ").strip()
    if choice in ("", "1"):
        target_dir = NETWORK_DIR
        target_dir_name = "network"
        name_suffix = ""
        include_variant = False
    elif choice == "2":
        target_dir = REVISED_NETWORK_DIR
        target_dir_name = "revised_network"
        name_suffix = "_revised"
        include_variant = True
    else:
        print("无效输入，仅接受 1 或 2，程序退出。")
        return

    if target_dir_name == "revised_network":
        node_files = [
            path
            for path in target_dir.glob("neighbor_seed_*/*_node.csv")
            if "traffic_assignment_input" not in path.parts
        ]
    else:
        node_files = list(target_dir.glob("*node.csv")) if target_dir.exists() else []
    if args.scenario:
        node_files = [path for path in node_files if path.stem.endswith(f"-{args.scenario}_node")]
    if args.experiment_group:
        node_files = [path for path in node_files if path.parent.name == args.experiment_group]
    if not node_files:
        logger.error(f"在 {target_dir} 中未找到节点文件 *node.csv")
        print(f"错误：在 {target_dir} 中未找到节点文件 *node.csv")
        return

    def parse_city_ids(raw: str) -> List[int]:
        ids: List[int] = []
        for part in raw.split(","):
            part = part.strip()
            if not part:
                continue
            if "-" in part:
                start_str, end_str = part.split("-", 1)
                try:
                    start = int(start_str.strip())
                    end = int(end_str.strip())
                except ValueError:
                    continue
                if start <= end:
                    ids.extend(range(start, end + 1))
                else:
                    ids.extend(range(end, start + 1))
            else:
                try:
                    ids.append(int(part))
                except ValueError:
                    continue
        return sorted(set(ids))

    city_input = "" if args.all_cities else args.city_ids
    if city_input is None:
        city_input = input("请输入要处理的城市ID（如 1,3,5-10，留空表示全部）: ").strip()
    if city_input:
        selected_ids = parse_city_ids(city_input)
        if not selected_ids:
            print("未解析到有效城市ID，默认处理全部。")
        else:
            def extract_city_id(path: Path) -> int | None:
                stem = path.stem
                for suffix in ["-original_node", "_original_node", "-node", "_node", "-original", "_original"]:
                    if stem.endswith(suffix):
                        stem = stem[: -len(suffix)]
                        break
                try:
                    return int(stem.split("-")[0])
                except ValueError:
                    return None

            selected_set = set(selected_ids)
            node_files = [f for f in node_files if (extract_city_id(f) in selected_set)]

    if args.skip_existing:
        node_files = [
            node_file
            for node_file in node_files
            if not (
                OUTPUT_DIR
                / node_file.parent.relative_to(target_dir)
                / f"{get_network_name(node_file, include_variant)}_kcenter_k{K}_{SOLUTION_METHOD}{name_suffix}.csv"
            ).exists()
        ]

    logger.info(f"将在目录 {target_dir_name} 中处理 {len(node_files)} 个网络文件")
    print(f"\n选择的目录：{target_dir_name} ({target_dir})")
    print(f"找到 {len(node_files)} 个网络文件")
    for file_path in node_files:
        print(f"  - {file_path.name}")

    for idx, node_file in enumerate(sorted(node_files), 1):
        logger.info(f"处理进度: {idx}/{len(node_files)}")
        if target_dir_name == "network":
            relative_parent = Path("original")
        else:
            relative_parent = node_file.parent.relative_to(target_dir)
        output_dir = OUTPUT_DIR / relative_parent
        figures_dir = FIGURES_DIR / relative_parent
        output_dir.mkdir(parents=True, exist_ok=True)
        figures_dir.mkdir(parents=True, exist_ok=True)
        process_network_file(
            node_file,
            name_suffix=name_suffix,
            include_variant=include_variant,
            output_dir=output_dir,
            figures_dir=figures_dir,
            generate_figures=not args.skip_figures,
            generate_evaluation=not args.skip_evaluation,
        )

    total_time = time.time() - main_start_time
    logger.info("=" * 60)
    logger.info("全部处理完成")
    logger.info(f"总耗时: {total_time:.2f}s ({total_time / 60:.2f} 分钟)")
    logger.info(f"结果保存到: {OUTPUT_DIR}")
    logger.info(f"图片保存到: {FIGURES_DIR}")
    logger.info("=" * 60)



if __name__ == "__main__":
    main()


