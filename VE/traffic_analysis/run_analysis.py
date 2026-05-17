"""
顶点纠缠分析运行脚本

批量处理所有城市的网络顶点纠缠分析
"""

import sys
import os
from pathlib import Path

# 添加项目路径
current_dir = Path(__file__).parent
parent_dir = current_dir.parent
sys.path.append(str(parent_dir))

from vertexentanglement_city_analysis import CityNetworkVertexEntanglementAnalyzer


def main():
    """主函数"""
    print("城市网络顶点纠缠分析工具")
    print("=" * 50)
    print("开始批量分析所有城市和所有流量强度...")
    print("=" * 50)

    # 在代码中直接设置参数
    top_k = 20  # 高亮显示前k个重要节点（用于可视化时）
    use_flow_weighting = False  # 设置为 True 使用流量权重，False 使用拓扑结构
    flow_normalization = 'ratio'  # 'ratio' 表示 flow/capacity, 'absolute' 表示 flow

    print(f"配置参数:")
    print(f"  高亮节点数 (top_k): {top_k}")
    print(f"  分析模式: {'流量权重' if use_flow_weighting else '拓扑结构'}")
    if use_flow_weighting:
        print(f"  流量归一化: {flow_normalization}")

    # 定义所有流量强度
    flow_strengths = [f'flow_{i}OD' for i in range(1, 11)]

    base_flow_path = current_dir.parent.parent / "flow"

    if use_flow_weighting:
        # 使用流量权重模式，需要为每个强度分别分析
        for flow_strength in flow_strengths:
            print(f"\n{'='*30} 处理流量强度: {flow_strength} {'='*30}")

            flow_data_path = str(base_flow_path / flow_strength)

            print(f"流量数据路径: {flow_data_path}")

            # 创建分析器
            analyzer = CityNetworkVertexEntanglementAnalyzer(
                use_flow_weighting=use_flow_weighting,
                flow_normalization=flow_normalization,
                flow_data_path=flow_data_path,
                top_k=top_k
            )

            # 执行批量分析所有城市
            print(f"共需分析 {len(analyzer.city_ids)} 个城市")
            print("这可能需要较长时间，请耐心等待...")
            print()

            # 运行完整分析（所有城市）
            analyzer.run_complete_analysis(
                city_ids=analyzer.city_ids,  # 所有城市
                max_nodes=2000  # 允许较大网络，但会跳过过大的
            )

            print(f"\n流量强度 {flow_strength} 分析完成！")

        print("\n" + "=" * 50)
        print("所有流量强度分析完成！")
        print("=" * 50)
    else:
        # 拓扑结构模式，只需要分析一次
        print(f"\n{'='*30} 拓扑结构模式分析 {'='*30}")

        # 创建分析器（不传入flow_data_path）
        analyzer = CityNetworkVertexEntanglementAnalyzer(
            use_flow_weighting=use_flow_weighting,
            flow_normalization=flow_normalization,
            flow_data_path=None,
            top_k=top_k
        )

        # 执行批量分析所有城市
        print(f"共需分析 {len(analyzer.city_ids)} 个城市")
        print("这可能需要较长时间，请耐心等待...")
        print()

        # 运行完整分析（所有城市）
        analyzer.run_complete_analysis(
            city_ids=analyzer.city_ids,  # 所有城市
            max_nodes=2000  # 允许较大网络，但会跳过过大的
        )

        print(f"\n拓扑结构分析完成！")

        print("\n" + "=" * 50)
        print("拓扑结构分析完成！")
        print("=" * 50)
    out_dir = Path(__file__).parent / "analysis_results"
    print(f"结果保存在 {out_dir.resolve()} 文件夹中")


if __name__ == "__main__":
    main()
