import json
import os
import osmnx as ox
import networkx as nx
from shapely.geometry import Polygon


def load_polygon_data():
    config_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "config.json"))
    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)
    polygon_data = config.get("polygon_data")
    if not polygon_data:
        raise ValueError("polygon_data not found in config.json")
    return polygon_data


def generateNodeFile(NO, polygon, tolerance):
    # 1.下载路网并简化
    G = ox.graph_from_polygon(polygon, network_type='drive', simplify=True)
    G_proj = ox.project_graph(G)
    G2 = ox.consolidate_intersections(G_proj, rebuild_graph=True, tolerance=tolerance, dead_ends=False)
    G3 = nx.MultiGraph(G2).to_undirected()
    # 2.获取简化后图的所有节点
    nodes, edges = ox.graph_to_gdfs(G3, nodes=True, edges=True)
    nodes_df = nodes[['x', 'y']].reset_index()  # 节点几何默认是 Point，可直接读取 x, y
    nodes_df.columns = ['node_id', 'x', 'y']  # 统一列名
    # 3.保存输出为node.csv文件
    output_dir = 'output nodes'
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, f'{NO}-original_node.csv')
    nodes_df.to_csv(output_path, index=False, header=False)
    print(f"已生成{NO}-original_node.csv")


if __name__ == "__main__":
    polygon_data = load_polygon_data()
    for i, polygon_points in enumerate(polygon_data):
        # 确定城市多边形
        polygon_i = Polygon(polygon_points)
        # 确定tolerance参数
        if (i+1) in [31, 38, 39, 40, 42, 43, 44, 46, 52, 54, 59, 64, 78, 79]:
            tolerance_i = 15
        elif (i+1) == 88:
            tolerance_i = 20
        elif (i+1) >= 91:
            tolerance_i = 15
        else:
            tolerance_i = 30
        # 执行文件生成函数
        generateNodeFile(i+1, polygon_i, tolerance_i)
