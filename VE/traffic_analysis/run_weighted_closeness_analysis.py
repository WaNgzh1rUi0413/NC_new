"""
基于带权接近中心性的重要性分析运行脚本

批量处理所有城市的网络带权接近中心性分析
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
    print("城市网络接近中心性分析工具")
    print("=" * 50)

    # 配置参数
    top_k = 20  # 高亮显示前k个重要节点（用于可视化时）
    use_weighted = True  # 设置为 True 使用带权模式，False 使用普通模式

    mode_desc = "带权" if use_weighted else "普通"
    print(f"配置参数:")
    print(f"  高亮节点数 (top_k): {top_k}")
    print(f"  分析模式: {mode_desc}接近中心性")

    if use_weighted:
        print("开始批量分析所有城市和所有流量强度...")
        flow_strengths = [f'flow_{i}OD' for i in range(1, 11)]
    else:
        print("开始分析所有城市（普通接近中心性）...")
        flow_strengths = ['']  # 普通模式不需要流量强度

    print("=" * 50)

    base_flow_path = current_dir.parent.parent / "flow"

    for flow_strength in flow_strengths:
        if use_weighted:
            print(f"\n{'='*30} 处理流量强度: {flow_strength} {'='*30}")
            flow_dir = base_flow_path / flow_strength
            print(f"流量数据路径: {flow_dir}")
        else:
            print(f"\n{'='*30} 处理普通接近中心性 {'='*30}")
            flow_dir = None

        # 创建分析器
        analyzer = WeightedClosenessCentralityAnalyzer(flow_data_path=flow_dir, use_weighted=use_weighted, top_k=top_k)

        if use_weighted:
            # 准备城市ID和对应的流量文件路径
            city_ids = analyzer.city_ids  # 分析所有城市
            flow_file_paths = []

            for city_id in city_ids:
                flow_file_path = flow_dir / f"{city_id}_flow.csv"
                flow_file_paths.append(flow_file_path)

            # 检查流量文件是否存在
            valid_city_flow_pairs = []
            for city_id, flow_path in zip(city_ids, flow_file_paths):
                if Path(flow_path).exists():
                    valid_city_flow_pairs.append((city_id, flow_path))
                else:
                    print(f"警告: 城市 {city_id} 的流量文件不存在: {flow_path}")

            if not valid_city_flow_pairs:
                print(f"流量强度 {flow_strength} 没有有效的城市-流量文件配对，跳过")
                continue

            city_ids_to_analyze = [pair[0] for pair in valid_city_flow_pairs]
            flow_files_to_analyze = [str(pair[1]) for pair in valid_city_flow_pairs]
        else:
            # 普通模式不需要流量文件
            city_ids_to_analyze = analyzer.city_ids
            flow_files_to_analyze = [None] * len(city_ids_to_analyze)

        print(f"共需分析 {len(city_ids_to_analyze)} 个城市")
        print("这可能需要较长时间，请耐心等待...")
        print()

        # 运行完整分析
        analyzer.run_complete_analysis(
            city_ids=city_ids_to_analyze,
            flow_file_paths=flow_files_to_analyze,
            max_nodes=2000  # 允许较大网络，但会跳过过大的
        )

        if use_weighted:
            print(f"\n流量强度 {flow_strength} 分析完成！")
        else:
            print("\n普通接近中心性分析完成！")

    print("\n" + "=" * 50)
    print("所有流量强度带权接近中心性分析完成！")
    print("=" * 50)
    out_dir = Path(__file__).parent / "analysis_results"
    print(f"结果保存在 {out_dir.resolve()} 文件夹中")


if __name__ == "__main__":
    main()
