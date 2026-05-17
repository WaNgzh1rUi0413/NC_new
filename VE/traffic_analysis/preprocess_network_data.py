"""
网络数据预处理脚本 - 为vertexentanglement项目准备数据

该脚本将原始的link和node CSV文件转换为vertexentanglement可以接受的格式：
1. NetworkX图对象
2. 邻接矩阵
3. 边列表
"""

import pandas as pd
import numpy as np
import networkx as nx
import os
import pickle
from typing import Dict, List, Tuple, Optional
from pathlib import Path
import warnings

warnings.filterwarnings('ignore')


class NetworkPreprocessor:
    """网络数据预处理器"""

    def __init__(self, network_dir: Optional[str] = None):
        """
        初始化预处理器

        Args:
            network_dir: 网络数据文件夹路径
        """
        # Resolve network directory relative to project root when not provided
        if network_dir is None:
            # project root is two levels up from this script
            project_root = Path(__file__).parents[2]
            self.network_dir = project_root / "network"
        else:
            nd = Path(network_dir)
            if not nd.exists():
                # try relative to project root
                project_root = Path(__file__).parents[2]
                candidate = project_root / network_dir
                if candidate.exists():
                    nd = candidate
            self.network_dir = nd
        self.processed_data = {}

    def load_city_network(self, city_id: int) -> Optional[Tuple[pd.DataFrame, pd.DataFrame]]:
        """
        加载单个城市的网络数据

        Args:
            city_id: 城市ID

        Returns:
            (link_df, node_df) 或 None（如果文件不存在）
        """
        try:
            link_file = os.path.join(self.network_dir, f"{city_id}-original_link.csv")
            node_file = os.path.join(self.network_dir, f"{city_id}-original_node.csv")

            link_df = pd.read_csv(link_file, header=None,
                                names=['source', 'target', 'length', 'capacity',
                                       'flow', 'speed', 'density', 'lanes'])

            node_df = pd.read_csv(node_file, header=None,
                                names=['node_id', 'x', 'y'])

            return link_df, node_df

        except FileNotFoundError:
            print(f"警告: 城市 {city_id} 的网络文件不存在")
            return None
        except Exception as e:
            print(f"读取城市 {city_id} 数据时出错: {e}")
            return None

    def create_networkx_graph(self, link_df: pd.DataFrame, node_df: pd.DataFrame) -> nx.Graph:
        """
        从link和node数据创建NetworkX图

        Args:
            link_df: 边数据
            node_df: 节点数据

        Returns:
            NetworkX图对象
        """
        G = nx.Graph()

        # 添加节点及其属性
        for _, row in node_df.iterrows():
            G.add_node(int(row['node_id']),
                      pos=(row['x'], row['y']))

        # 添加边及其属性
        for _, row in link_df.iterrows():
            source = int(row['source'])
            target = int(row['target'])

            # 计算欧几里得距离作为权重（如果需要）
            if source in G.nodes and target in G.nodes:
                pos_source = G.nodes[source]['pos']
                pos_target = G.nodes[target]['pos']
                euclidean_dist = np.sqrt((pos_source[0] - pos_target[0])**2 +
                                       (pos_source[1] - pos_target[1])**2)

                G.add_edge(source, target,
                          length=row['length'],
                          capacity=row['capacity'],
                          flow=row['flow'],
                          speed=row['speed'],
                          density=row['density'],
                          lanes=row['lanes'],
                          weight=row['length'],  # 主要权重
                          euclidean_dist=euclidean_dist)

        return G

    def create_adjacency_matrix(self, G: nx.Graph) -> np.ndarray:
        """
        创建邻接矩阵

        Args:
            G: NetworkX图

        Returns:
            邻接矩阵
        """
        return nx.adjacency_matrix(G).toarray()

    def create_edge_list(self, G: nx.Graph) -> List[Tuple[int, int]]:
        """
        创建边列表

        Args:
            G: NetworkX图

        Returns:
            边列表 [(source, target), ...]
        """
        return list(G.edges())

    def process_all_cities(self, save_dir: str = "processed_networks") -> Dict[int, Dict]:
        """
        处理所有城市的网络数据

        Args:
            save_dir: 保存处理后数据的目录

        Returns:
            处理后的数据字典
        """
        os.makedirs(save_dir, exist_ok=True)

        processed_data = {}

        for city_id in range(1, 91):  # 1-90个城市
            print(f"处理城市 {city_id}...")

            # 加载原始数据
            data = self.load_city_network(city_id)
            if data is None:
                continue

            link_df, node_df = data
            # --- Validate node and link CSV integrity before building graph ---
            # Ensure node_id are integers
            try:
                node_df['node_id'] = node_df['node_id'].astype(int)
            except Exception:
                # try coercing floats to int where appropriate
                node_df['node_id'] = pd.to_numeric(node_df['node_id'], errors='coerce')
                if node_df['node_id'].isnull().any():
                    print(f"Warning: city {city_id} node_id contains non-numeric entries; dropping invalid nodes")
                    node_df = node_df.dropna(subset=['node_id'])
                node_df['node_id'] = node_df['node_id'].astype(int)

            # Ensure coordinates are finite numbers
            coord_mask = node_df[['x', 'y']].applymap(np.isfinite).all(axis=1)
            if not coord_mask.all():
                nbad = (~coord_mask).sum()
                print(f"Warning: city {city_id} has {nbad} nodes with invalid coordinates; dropping them")
                node_df = node_df[coord_mask].copy()

            # Remove duplicate node entries if any
            if node_df['node_id'].duplicated().any():
                dup_count = node_df['node_id'].duplicated().sum()
                print(f"Warning: city {city_id} has {dup_count} duplicate node_id entries; keeping first occurrence")
                node_df = node_df.drop_duplicates(subset=['node_id'], keep='first')

            # Normalize link endpoints to int where possible
            for col in ['source', 'target']:
                link_df[col] = pd.to_numeric(link_df[col], errors='coerce')
            # Drop links with non-numeric endpoints
            valid_endpoints_mask = link_df[['source', 'target']].notnull().all(axis=1)
            if not valid_endpoints_mask.all():
                ndrop = (~valid_endpoints_mask).sum()
                print(f"Warning: city {city_id} has {ndrop} links with non-numeric endpoints; dropping them")
                link_df = link_df[valid_endpoints_mask].copy()

            link_df['source'] = link_df['source'].astype(int)
            link_df['target'] = link_df['target'].astype(int)

            # Filter links to those referencing existing nodes
            node_ids = set(node_df['node_id'].tolist())
            mask_refs = link_df['source'].isin(node_ids) & link_df['target'].isin(node_ids)
            if not mask_refs.all():
                nref = (~mask_refs).sum()
                print(f"Warning: city {city_id} has {nref} links referencing missing nodes; dropping them")
                link_df = link_df[mask_refs].copy()

            # Remove self-loops
            self_loops = (link_df['source'] == link_df['target']).sum()
            if self_loops > 0:
                print(f"Warning: city {city_id} has {self_loops} self-loop(s); removing them")
                link_df = link_df[link_df['source'] != link_df['target']].copy()

            # Remove duplicate undirected edges (keep first)
            # represent edges as sorted tuples to deduplicate undirected duplicates
            edge_pairs = link_df.apply(lambda r: tuple(sorted((int(r['source']), int(r['target'])))), axis=1)
            link_df['_pair'] = edge_pairs
            if link_df['_pair'].duplicated().any():
                nd = link_df['_pair'].duplicated().sum()
                print(f"Warning: city {city_id} has {nd} duplicate edges; keeping first occurrence")
                link_df = link_df.drop_duplicates(subset=['_pair'], keep='first')
            link_df = link_df.drop(columns=['_pair'])

            # 创建NetworkX图
            G = self.create_networkx_graph(link_df, node_df)

            # 创建不同的数据格式
            adj_matrix = self.create_adjacency_matrix(G)
            edge_list = self.create_edge_list(G)

            # 计算基本网络统计信息
            stats = {
                'num_nodes': G.number_of_nodes(),
                'num_edges': G.number_of_edges(),
                'avg_degree': np.mean([d for n, d in G.degree()]),
                'density': nx.density(G),
                'avg_clustering': nx.average_clustering(G),
                'is_connected': nx.is_connected(G)
            }

            city_data = {
                'graph': G,
                'adjacency_matrix': adj_matrix,
                'edge_list': edge_list,
                'statistics': stats,
                'link_df': link_df,
                'node_df': node_df
            }

            processed_data[city_id] = city_data

            # 保存处理后的数据
            save_path = os.path.join(save_dir, f"city_{city_id}_processed.pkl")
            with open(save_path, 'wb') as f:
                pickle.dump(city_data, f)

            print(f"城市 {city_id}: {stats['num_nodes']} 节点, {stats['num_edges']} 边")

        # 保存汇总统计
        self.save_summary_statistics(processed_data, save_dir)

        return processed_data

    def save_summary_statistics(self, processed_data: Dict, save_dir: str):
        """
        保存汇总统计信息

        Args:
            processed_data: 处理后的数据
            save_dir: 保存目录
        """
        # 如果没有处理到任何城市，跳过生成汇总
        if not processed_data:
            print("\n没有处理到任何城市的数据，跳过汇总统计保存。")
            return

        summary_stats = []
        for city_id, data in processed_data.items():
            stats = data.get('statistics', {})
            # ensure required keys exist with sensible defaults
            summary_stats.append({
                'city_id': city_id,
                'num_nodes': stats.get('num_nodes', np.nan),
                'num_edges': stats.get('num_edges', np.nan),
                'avg_degree': stats.get('avg_degree', np.nan),
                'density': stats.get('density', np.nan),
                'avg_clustering': stats.get('avg_clustering', np.nan),
                'is_connected': stats.get('is_connected', False)
            })

        summary_df = pd.DataFrame(summary_stats)
        summary_path = os.path.join(save_dir, "network_summary_statistics.csv")
        summary_df.to_csv(summary_path, index=False)

        print(f"\n汇总统计已保存到: {summary_path}")

        # 打印基本统计信息（忽略缺失值）
        print("\n网络统计汇总:")
        print(f"总城市数: {len(processed_data)}")
        try:
            print(f"平均节点数: {summary_df['num_nodes'].mean():.1f}")
            print(f"平均边数: {summary_df['num_edges'].mean():.1f}")
            print(f"平均度: {summary_df['avg_degree'].mean():.2f}")
            print(f"平均密度: {summary_df['density'].mean():.4f}")
            print(f"平均聚类系数: {summary_df['avg_clustering'].mean():.4f}")
            print(f"连通图比例: {summary_df['is_connected'].mean():.2%}")
        except Exception:
            print("部分统计数据缺失，无法计算完整汇总。")

    def prepare_vertexentanglement_input(self, processed_data: Dict,
                                       save_dir: str = "processed_networks") -> str:
        """
        准备vertexentanglement项目的输入数据

        Args:
            processed_data: 处理后的数据
            save_dir: 保存目录

        Returns:
            保存的文件路径
        """
        os.makedirs(save_dir, exist_ok=True)

        # 为vertexentanglement创建输入格式
        # vertexentanglement通常需要NetworkX图对象的列表或字典

        graphs_dict = {}
        adjacency_matrices = {}

        for city_id, data in processed_data.items():
            graphs_dict[city_id] = data['graph']
            adjacency_matrices[city_id] = data['adjacency_matrix']

        # 保存为vertexentanglement可以读取的格式
        input_data = {
            'graphs': graphs_dict,
            'adjacency_matrices': adjacency_matrices,
            'city_ids': list(processed_data.keys()),
            'metadata': {
                'description': '90个城市的交通网络数据，为vertexentanglement分析准备',
                'data_source': 'original_link.csv 和 original_node.csv',
                'processing_date': pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')
            }
        }

        save_path = os.path.join(save_dir, "vertexentanglement_network_input.pkl")
        with open(save_path, 'wb') as f:
            pickle.dump(input_data, f)

        print(f"vertexentanglement输入数据已保存到: {save_path}")

        return save_path


def main():
    """主函数"""
    print("开始预处理网络数据...")

    # 初始化预处理器
    preprocessor = NetworkPreprocessor()

    # 处理所有城市的数据
    processed_data = preprocessor.process_all_cities()

    # 准备vertexentanglement输入
    input_path = preprocessor.prepare_vertexentanglement_input(processed_data)

    print(f"\n预处理完成!")
    print(f"处理了 {len(processed_data)} 个城市的网络数据")
    print(f"vertexentanglement输入文件: {input_path}")


if __name__ == "__main__":
    main()
