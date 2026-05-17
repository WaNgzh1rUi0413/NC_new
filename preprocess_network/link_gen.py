import json
import os
import pandas as pd
import osmnx as ox
import networkx as nx
from shapely.geometry import Polygon
import numpy as np


def load_polygon_data():
    config_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "config.json"))
    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)
    polygon_data = config.get("polygon_data")
    if not polygon_data:
        raise ValueError("polygon_data not found in config.json")
    return polygon_data


def calculate_capacity_speed(lanes_val):
    if lanes_val == 1:
        Maxspeed_mps = 11.11  # ≈40 km/h
        capacity_per_lane = 1300  # 非快速路，设计速度40km/h时的设计通行能力
    elif lanes_val == 2:
        Maxspeed_mps = 16.67  # ≈60 km/h
        capacity_per_lane = 1400  # 快速路，设计速度60km/h时的设计通行能力
    else:
        Maxspeed_mps = 22.22  # ≈80 km/h
        capacity_per_lane = 1750  # 快速路，设计速度80km/h时的设计通行能力

    Capacity = capacity_per_lane * lanes_val  # veh/h

    return Capacity, Maxspeed_mps


def generateLinkFile(NO, polygon, tolerance):
    # 1.下载路网并简化
    G = ox.graph_from_polygon(polygon, network_type='drive', simplify=True)
    G_proj = ox.project_graph(G)
    G2 = ox.consolidate_intersections(G_proj, rebuild_graph=True, tolerance=tolerance, dead_ends=False)
    G3 = nx.MultiGraph(G2).to_undirected()
    # 2.提取道路原始属性
    edges_raw = []
    for u, v, data in G3.edges(data=True):
        length = data.get('length', 0)
        # 获取车道数
        lanes_raw = data.get('lanes')
        if isinstance(lanes_raw, list):
            lanes_raw = lanes_raw[0]
        try:
            lanes = int(lanes_raw)
        except (TypeError, ValueError):
            lanes = np.nan
        edges_raw.append([u, v, length, lanes])
    df_edges = pd.DataFrame(edges_raw, columns=['source', 'target', 'length_m', 'lanes'])
    # 3.缺失值填补，车道数用众数，若全部缺失则用两车道
    fill_lanes = int(df_edges['lanes'].mode()[0]) if not df_edges['lanes'].isna().all() else 2
    df_edges['lanes'] = df_edges['lanes'].fillna(fill_lanes).astype(int)
    # 4.根据车道数计算通行能力、限速(自由流)、fft
    edges_final = []
    for _, row in df_edges.iterrows():
        u, v, length_m, lanes = row['source'], row['target'], row['length_m'], row['lanes']
        capacity, maxspeed_mps = calculate_capacity_speed(lanes)
        fft = round(length_m / maxspeed_mps / 3600, 10)  # 小时
        edges_final.append([
            u, v,  # source, target
            round(length_m, 10),  # weight
            capacity,  # capacity
            fft,  # fft
            maxspeed_mps,  # max_speed (m/s)
            0.15,  # constant_1
            4,  # constant_2
        ])
    # 5.生成DataFrame并保存输出为link.csv文件
    df_final = pd.DataFrame(edges_final, columns=['source', 'target', 'weight', 'capacity',
                                                  'fft', 'max_speed', 'constant_1', 'constant_2'])

    output_dir = 'output links'
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, f'{NO}-original_link.csv')
    df_final.to_csv(output_path, index=False, header=False)
    print(f'已生成{NO}-original_link.csv')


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
        generateLinkFile(i+1, polygon_i, tolerance_i)
