#!/usr/bin/env python3
"""
检查图数据的连通性
"""

import pickle
import networkx as nx
from pathlib import Path

def check_graph_connectivity():
    # 加载图数据
    data_path = Path(__file__).parent / "vertexentanglement_ready_data.pkl"

    try:
        with open(data_path, 'rb') as f:
            data = pickle.load(f)

        graphs = data['graphs']
        labels = data['labels']
        city_ids = data['city_ids']

        print("检查图数据的连通性:")
        print("=" * 50)

        # 检查出现孤立节点问题的城市
        target_cities = [66, 67]  # 从输出中看到的城市ID
        for idx, (G, label, city_id) in enumerate(zip(graphs, labels, city_ids)):
            if city_id not in target_cities:
                continue

            print(f"\n城市 {label} (ID: {city_id}):")
            print(f"  节点数: {G.number_of_nodes()}")
            print(f"  边数: {G.number_of_edges()}")

            # 检查连通性
            if nx.is_connected(G):
                print("  网络连通性: 连通")
            else:
                print("  网络连通性: 不连通")
                components = list(nx.connected_components(G))
                print(f"  连通分量数: {len(components)}")
                component_sizes = [len(comp) for comp in components]
                component_sizes.sort(reverse=True)
                print(f"  连通分量大小: {component_sizes[:5]}...")  # 只显示前5个最大的

            # 检查孤立节点
            isolated_nodes = list(nx.isolates(G))
            if isolated_nodes:
                print(f"  孤立节点数: {len(isolated_nodes)}")
                print(f"  孤立节点示例: {isolated_nodes[:5]}")
            else:
                print("  孤立节点数: 0")

        print("\n" + "=" * 50)
        print("检查完成")

    except Exception as e:
        print(f"检查出错: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    check_graph_connectivity()
