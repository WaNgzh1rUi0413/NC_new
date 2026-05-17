"""
基于普通接近中心性的重要性分析运行脚本

批量处理所有城市的网络普通接近中心性分析
"""

import sys
import os
from pathlib import Path

# 添加项目路径
current_dir = Path(__file__).parent
parent_dir = current_dir.parent
sys.path.append(str(parent_dir))

from weighted_closeness_centrality import WeightedClosenessCentralityAnalyzer


def main():
    """主函数"""
    print("城市网络普通接近中心性分析工具")
    print("=" * 50)

    # 配置参数
    top_k = 20  # 高亮显示前k个重要节点（用于可视化时）

    print(f"配置参数:")
    print(f"  高亮节点数 (top_k): {top_k}")
    print("开始分析所有城市（普通接近中心性）...")
    print("注意：普通接近中心性不依赖流量数据，只需计算一次")
    print("=" * 50)

    # 普通接近中心性不依赖流量强度，只需要计算一次
    # 但为了保持文件命名一致性，我们为所有强度生成结果

    # 创建分析器（普通模式）
    analyzer = WeightedClosenessCentralityAnalyzer(use_weighted=False, top_k=top_k)

    # 分析所有城市（只计算一次）
    city_ids_to_analyze = analyzer.city_ids

    print(f"共需分析 {len(city_ids_to_analyze)} 个城市")
    print("这可能需要较长时间，请耐心等待...")
    print()

    # 运行完整分析（只计算一次）
    analyzer.run_complete_analysis(
        city_ids=city_ids_to_analyze,
        flow_file_paths=None,  # 普通模式不需要流量文件
        max_nodes=2000  # 允许较大网络，但会跳过过大的
    )

    # 为所有流量强度创建结果文件的副本（保持命名一致性）
    flow_strengths = [f'flow_{i}OD' for i in range(1, 11)]

    print("\n正在为所有流量强度创建结果文件副本...")
    for flow_strength in flow_strengths:
        # 为每个强度创建分析器的副本，并设置不同的flow_data_path
        strength_analyzer = WeightedClosenessCentralityAnalyzer(
            use_weighted=False,
            flow_data_path=str(current_dir.parent.parent / "flow" / flow_strength),
            top_k=top_k
        )

        # 复制计算结果
        strength_analyzer.results = analyzer.results.copy()

        # 保存到对应强度的文件
        strength_analyzer.save_results()

        print(f"强度标识 {flow_strength} 文件创建完成！")

    print("\n" + "=" * 50)
    print("所有城市普通接近中心性分析完成！")
    print("已为所有流量强度创建了结果文件和可视化")
    print("=" * 50)
    out_dir = Path(__file__).parent / "analysis_results"
    print(f"结果保存在 {out_dir.resolve()} 文件夹中")


if __name__ == "__main__":
    main()
