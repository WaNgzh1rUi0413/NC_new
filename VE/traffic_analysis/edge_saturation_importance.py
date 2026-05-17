"""
基于边饱和度求和的重要性节点分析

该脚本使用节点连接的所有边的饱和度总和作为重要性指标，
对网络中的重要节点进行排序和分析。
"""

import pickle
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import networkx as nx
import seaborn as sns
from typing import Dict, List, Tuple, Optional
import pandas as pd
import os
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')

# Plot fonts: prefer DejaVu Sans (ASCII) to avoid Chinese in figures
plt.rcParams['font.sans-serif'] = ['DejaVu Sans', 'Arial']
plt.rcParams['axes.unicode_minus'] = False

# 导入VertexEntanglement相关模块
import sys
from pathlib import Path as _Path
# Ensure the VertexEntanglement package root is on sys.path so src and utils can be imported
_pkg_root = _Path(__file__).resolve().parents[1]  # VertexEntanglement/
_src_dir = _pkg_root / 'src'
_utils_dir = _pkg_root / 'utils'
if str(_pkg_root) not in sys.path:
    sys.path.insert(0, str(_pkg_root))
if str(_src_dir) not in sys.path:
    sys.path.insert(0, str(_src_dir))
if str(_utils_dir) not in sys.path:
    sys.path.insert(0, str(_utils_dir))

from plot_flow import load_flow_data


class EdgeSaturationImportanceAnalyzer:
    """基于边饱和度求和的重要性节点分析器"""

    def __init__(self, data_path: str = None, flow_data_path: str = None, top_k: int = 20):
        """
        初始化分析器

        Args:
            data_path: 预处理数据文件路径，如果为None则自动寻找
            flow_data_path: 流量数据文件夹路径，用于确定流量强度
            top_k: 高亮显示前k个重要节点（用于可视化）
        """
        if data_path is None:
            # 自动寻找数据文件（相对于脚本位置）
            script_dir = Path(__file__).parent
            default_path = script_dir / "vertexentanglement_ready_data.pkl"
            self.data_path = str(default_path)
        else:
            self.data_path = data_path

        self.flow_data_path = flow_data_path
        self.top_k = top_k
        self.data = None
        self.graphs = {}
        self.labels = []
        self.city_ids = []
        self.results = {}

        # 创建输出目录（放在本脚本同级的 analysis_results 下）
        script_dir = Path(__file__).parent
        self.output_dir = script_dir / "analysis_results"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.figures_dir = self.output_dir / "figures"
        self.figures_dir.mkdir(parents=True, exist_ok=True)

        # 加载数据
        self.load_data()

    def load_data(self):
        """加载预处理后的城市网络数据"""
        try:
            with open(self.data_path, 'rb') as f:
                self.data = pickle.load(f)

            self.graphs = self.data['graphs']
            self.labels = self.data['labels']
            self.city_ids = self.data['city_ids']

            print(f"成功加载 {len(self.graphs)} 个城市的网络数据")

        except FileNotFoundError:
            print(f"错误: 找不到数据文件 {self.data_path}")
        except Exception as e:
            print(f"加载数据时出错: {e}")

    def analyze_single_city(self, city_id: int, flow_file_path: str = None, max_nodes: int = 1000) -> Optional[Dict]:
        """
        分析单个城市的边饱和度重要性

        Args:
            city_id: 城市ID
            flow_file_path: 流量数据文件路径
            max_nodes: 最大节点数限制（避免计算过大网络）

        Returns:
            分析结果字典
        """
        if city_id not in self.city_ids:
            print(f"城市 {city_id} 不存在")
            return None

        idx = self.city_ids.index(city_id)
        G = self.graphs[idx]
        label = self.labels[idx]

        print(f"开始分析城市 {label} (节点数: {G.number_of_nodes()})")

        # 检查节点数
        if G.number_of_nodes() > max_nodes:
            print(f"城市 {label} 节点数过多 ({G.number_of_nodes()})，跳过分析")
            return None

        # 检查网络基本属性
        if G.number_of_nodes() == 0:
            print(f"城市 {label} 没有节点，跳过分析")
            return None

        # 加载流量数据
        edge_saturation = load_flow_data(flow_file_path)
        if not edge_saturation:
            print(f"无法加载城市 {label} 的流量数据")
            return None

        # 检查网络连通性
        if not nx.is_connected(G):
            print(f"城市 {label} 网络不连通，可能影响分析结果")

        # 检查是否有孤立节点
        isolated_nodes = list(nx.isolates(G))
        if isolated_nodes:
            print(f"城市 {label} 发现 {len(isolated_nodes)} 个孤立节点: {isolated_nodes[:5]}...")

        try:
            # Compute Largest Connected Component (LCC)
            print("Computing Largest Connected Component (LCC)...")

            comps = list(nx.connected_components(G))
            if not comps:
                print(f"City {label} has no connected components")
                return None
            # choose largest connected component
            lcc = max(comps, key=len)
            lcc_size = len(lcc)
            # if the LCC is the whole graph, subG == G; otherwise extract subgraph
            subG = G.subgraph(lcc).copy()

            # Normalize subG: ensure simple Graph, remove self-loops and isolates
            subG = nx.Graph(subG)
            subG.remove_edges_from(nx.selfloop_edges(subG))
            # remove isolated nodes if any (shouldn't exist in LCC, but safe)
            isolated_sub = list(nx.isolates(subG))
            if isolated_sub:
                subG.remove_nodes_from(isolated_sub)

            # 计算节点重要性：基于连接边的饱和度总和
            node_importance = {n: 0.0 for n in G.nodes()}  # default 0 for nodes outside LCC

            # 计算每个节点的饱和度总和
            for node in subG.nodes():
                total_saturation = 0.0
                connected_edges = 0

                # 遍历节点的所有邻居边
                for neighbor in subG.neighbors(node):
                    # 检查边是否在流量数据中
                    saturation = edge_saturation.get((node, neighbor), 0.0)
                    if saturation > 0:
                        total_saturation += saturation
                        connected_edges += 1

                # 如果节点没有有效的饱和度数据，设为0
                if connected_edges > 0:
                    # 可以选择平均饱和度或总和，这里使用总和
                    node_importance[node] = total_saturation
                else:
                    node_importance[node] = 0.0

            print(f"LCC 节点重要性计算完成，共 {len([n for n, imp in node_importance.items() if imp > 0])} 个节点有有效饱和度")

            # 按重要性排序（仅包含在 node_importance 中的节点，LCC 外的节点通常为0）
            sorted_nodes = sorted(node_importance.items(), key=lambda x: x[1], reverse=True)

            # 计算统计信息
            importance_values = list(node_importance.values())
            if importance_values:
                stats = {
                    'mean_importance': np.mean(importance_values),
                    'std_importance': np.std(importance_values),
                    'max_importance': np.max(importance_values),
                    'min_importance': np.min(importance_values),
                    'top_10_nodes': sorted_nodes[:10],
                    'top_20_percent': sorted_nodes[:int(len(sorted_nodes) * 0.2)],
                    'network_info': {
                        'num_nodes': G.number_of_nodes(),
                        'num_edges': G.number_of_edges(),
                        'lcc_size': lcc_size,
                        'is_connected': nx.is_connected(G),
                        'num_components': nx.number_connected_components(G),
                        'isolated_nodes': len(isolated_nodes)
                    },
                    'saturation_stats': {
                        'total_edges_with_flow': len([s for s in edge_saturation.values() if s > 0]) // 2,  # 双向边
                        'avg_saturation': np.mean(list(edge_saturation.values())),
                        'max_saturation': max(edge_saturation.values()) if edge_saturation else 0
                    }
                }
            else:
                print(f"警告: 城市 {label} 没有有效的节点重要性数据")
                return None

            result = {
                'city_id': city_id,
                'label': label,
                'graph': G,
                # provide lcc subgraph and nodes for downstream visualization/analysis
                'lcc_nodes': list(lcc),
                'lcc_subgraph': subG,
                'node_importance': node_importance,
                'sorted_nodes': sorted_nodes,
                'statistics': stats,
                'flow_file': flow_file_path,
                'config': {
                    'top_k': self.top_k
                },
                'analysis_type': 'edge_saturation_sum'
            }

            self.results[city_id] = result
            print(f"城市 {label} 分析完成")
            return result

        except Exception as e:
            print(f"分析城市 {label} 时出现未知错误: {e}")
            print(f"错误类型: {type(e).__name__}")
            return None

    def analyze_multiple_cities(self, city_ids: List[int] = None, flow_file_paths: List[str] = None, max_nodes: int = 1000):
        """
        分析多个城市的边饱和度重要性

        Args:
            city_ids: 要分析的城市ID列表
            flow_file_paths: 对应的流量文件路径列表
            max_nodes: 最大节点数限制
        """
        if city_ids is None:
            city_ids = self.city_ids[:5]  # 默认分析前5个城市

        if flow_file_paths is None:
            # 尝试自动推断流量文件路径
            flow_file_paths = []
            for city_id in city_ids:
                # 这里需要根据实际情况调整路径
                flow_file_paths.append(f"flow/flow_1OD/{city_id}_flow.csv")

        if len(city_ids) != len(flow_file_paths):
            print("城市ID数量与流量文件路径数量不匹配")
            return

        print(f"开始分析 {len(city_ids)} 个城市...")

        successful_analyses = 0
        for city_id, flow_file in zip(city_ids, flow_file_paths):
            result = self.analyze_single_city(city_id, flow_file, max_nodes)
            if result is not None:
                successful_analyses += 1

        print(f"分析完成，成功分析 {successful_analyses}/{len(city_ids)} 个城市")

    def visualize_network_with_importance(self, city_id: int, top_k: int = 20,
                                         save_path: Optional[str] = None):
        """
        可视化网络并高亮显示重要节点

        Args:
            city_id: 城市ID
            top_k: 显示前k个重要节点
            save_path: 保存路径
        """
        if city_id not in self.results:
            print(f"城市 {city_id} 的分析结果不存在")
            return

        result = self.results[city_id]
        G = result['graph']
        node_importance = result.get('node_importance', {})
        label = result['label']

        # Prefer visualizing only the Largest Connected Component (LCC) if available
        subG = result.get('lcc_subgraph', None)
        if subG is None:
            # fallback: use LCC computed on the fly
            comps = list(nx.connected_components(G))
            if comps:
                lcc = max(comps, key=len)
                subG = G.subgraph(lcc).copy()
            else:
                subG = G

        # 获取节点位置（基于 LCC 子图）
        pos = nx.get_node_attributes(subG, 'pos')
        # 如果没有位置信息，使用spring布局
        if not pos:
            pos = nx.spring_layout(subG, seed=42)

        # 准备节点颜色和大小
        importance_values = np.array(list(node_importance.values()))
        max_importance = np.max(importance_values) if len(importance_values) > 0 else 1.0

        # 获取前k个重要节点，但限制在 LCC 子图内
        sorted_nodes = [pair for pair in result.get('sorted_nodes', []) if pair[0] in subG.nodes()]
        top_nodes = [node for node, imp in sorted_nodes[:top_k]]

        # 创建颜色映射
        node_colors = []
        node_sizes = []

        for node in subG.nodes():
            if node in node_importance:
                importance = node_importance[node]
                # 归一化重要性到0-1范围
                normalized_imp = importance / max_importance if max_importance > 0 else 0

                if node in top_nodes:
                    # 重要节点使用更深的红色并放大
                    # 使用偏向深色的取值范围，避免被极小最大值压扁
                    color_val = 0.6 + 0.4 * normalized_imp  # range [0.6,1.0]
                    node_colors.append(plt.cm.Reds(color_val))
                    node_sizes.append(60 + normalized_imp * 100)  # 更大的节点
                else:
                    # 普通节点使用较浅的蓝色
                    color_val = 0.15 + 0.35 * normalized_imp  # range [0.15,0.5]
                    node_colors.append(plt.cm.Blues(color_val))
                    node_sizes.append(40 + normalized_imp * 80)
            else:
                node_colors.append('#d3d3d3')  # lightgray hex
                node_sizes.append(30)

        # 创建图形
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(20, 8))

        # 左侧: 仅绘制 LCC 子图以聚焦于连通主干
        nx.draw(subG, pos, ax=ax1,
                node_color=node_colors,
                node_size=node_sizes,
                edge_color='gray',
                alpha=0.7,
                width=0.5,
                with_labels=False)

        ax1.set_title(f'{label} - Network with Edge Saturation Importance\nTop {top_k} nodes highlighted (Edge Saturation Sum)',
                     fontsize=14, fontweight='bold')
        ax1.axis('equal')

        # 添加图例
        legend_elements = [
            plt.Line2D([0], [0], marker='o', color='w',
                      markerfacecolor=plt.cm.Reds(0.95), markersize=12,
                      label=f'Top {top_k} Important Nodes'),
            plt.Line2D([0], [0], marker='o', color='w',
                      markerfacecolor=plt.cm.Blues(0.35), markersize=8,
                      label='Other Nodes')
        ]
        ax1.legend(handles=legend_elements, loc='upper right')

        # 右侧: 重要性分布直方图
        # 右侧直方图仅显示 LCC 内的节点重要性分布
        importance_vals = [node_importance.get(n, 0.0) for n in subG.nodes()]

        # 自适应bins数量：固定bins数量，使用max-min/bin数确定区间大小
        if len(importance_vals) > 0 and len(set(importance_vals)) > 1:
            data_range = np.ptp(importance_vals)  # peak-to-peak (max - min)

            if data_range > 0:
                # 固定bins数量为20，然后根据数据范围调整
                n_bins = 20

                # 如果数据范围很小，确保至少有足够的bins来显示分布
                min_range_threshold = 1e-10  # 最小范围阈值
                if data_range < min_range_threshold:
                    # 对于极小范围的数据，使用更少的bins
                    n_bins = max(5, int(len(importance_vals) / 20))  # 至少5个bins
            else:
                # 如果所有值相同，使用单个bin
                n_bins = 1
        else:
            n_bins = 10

        ax2.hist(importance_vals, bins=n_bins, alpha=0.7, color='skyblue', edgecolor='black')
        ax2.set_xlabel('Edge Saturation Sum Value')
        ax2.set_ylabel('Frequency')
        ax2.set_title('Distribution of Edge Saturation Sum Values')

        # 动态格式化均值标签
        mean_val = np.mean(importance_vals)
        if abs(mean_val) < 1e-3:
            mean_label = f'Mean: {mean_val:.2e}'
        else:
            mean_label = f'Mean: {mean_val:.4f}'

        ax2.axvline(mean_val, color='red', linestyle='--', label=mean_label)
        ax2.legend()

        plt.tight_layout()

        # 保存图像（文件名中使用安全字符）
        if save_path is None:
            # 统一文件名格式
            flow_suffix = ""
            try:
                from pathlib import Path as PathLib
                if self.flow_data_path:
                    flow_suffix = f"_{PathLib(self.flow_data_path).name}"
            except Exception:
                pass
            save_path = self.figures_dir / f"network_importance_City_{city_id}_edge_saturation_sum{flow_suffix}.png"

        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.close()

        print(f"Edge saturation importance visualization saved: {save_path}")
        return str(save_path)

    def save_results(self, save_path: Optional[str] = None):
        """
        保存分析结果到文件

        Args:
            save_path: 保存路径，如果为None则自动生成
        """
        if save_path is None:
            # 在文件名中加入流量强度信息以区分版本
            if self.flow_data_path:
                from pathlib import Path as PathLib
                flow_strength = PathLib(self.flow_data_path).name
                save_path = self.output_dir / f"edge_saturation_importance_results_{flow_strength}.pkl"
            else:
                save_path = self.output_dir / "edge_saturation_importance_results.pkl"

        try:
            import pickle
            with open(save_path, 'wb') as f:
                pickle.dump(self.results, f)
            print(f"边饱和度重要性分析结果已保存: {save_path}")
            return save_path
        except Exception as e:
            print(f"保存结果时出错: {e}")
            return None

    def load_results(self, load_path: Optional[str] = None):
        """
        从文件加载分析结果

        Args:
            load_path: 加载路径，如果为None则自动寻找
        """
        if load_path is None:
            # 尝试加载包含流量强度信息的文件
            candidates = []
            if self.flow_data_path:
                from pathlib import Path as PathLib
                flow_strength = PathLib(self.flow_data_path).name
                candidates.append(self.output_dir / f"edge_saturation_importance_results_{flow_strength}.pkl")

            # 回退到通用文件名
            candidates.append(self.output_dir / "edge_saturation_importance_results.pkl")

            # 选择第一个存在的文件
            load_path = None
            for candidate in candidates:
                if candidate.exists():
                    load_path = candidate
                    break

        if load_path is None or not Path(load_path).exists():
            print(f"找不到分析结果文件: {load_path}")
            return False

        try:
            import pickle
            with open(load_path, 'rb') as f:
                self.results = pickle.load(f)
            print(f"边饱和度重要性分析结果已加载: {load_path}")
            print(f"加载了 {len(self.results)} 个城市的分析结果")
            return True
        except Exception as e:
            print(f"加载结果时出错: {e}")
            return False

    def run_complete_analysis(self, city_ids: List[int] = None, flow_file_paths: List[str] = None, max_nodes: int = 1000):
        """
        运行完整分析流程

        Args:
            city_ids: 要分析的城市ID列表
            flow_file_paths: 对应的流量文件路径列表
            max_nodes: 最大节点数限制
        """
        print("="*60)
        print("城市网络边饱和度重要性分析")
        print("="*60)

        # 1. 分析城市
        self.analyze_multiple_cities(city_ids, flow_file_paths, max_nodes)

        if not self.results:
            print("没有成功的分析结果")
            return

        # 2. 生成可视化（为每个成功分析的城市都保存可视化图）
        print("\nGenerating visualizations for all analyzed cities...")
        for city_id in list(self.results.keys()):
            try:
                saved = self.visualize_network_with_importance(city_id)
                # optionally log or store saved path
            except Exception as e:
                print(f"Error saving visualization for city {city_id}: {e}")

        # 3. 保存分析结果
        self.save_results()

        print(f"\n分析完成！结果保存在 {self.output_dir} 文件夹中")
        print("包含文件:")
        print("- figures/ 目录: 可视化图像")
        print("- edge_saturation_importance_results.pkl: 分析结果数据")


def main():
    """主函数"""
    # 创建分析器
    analyzer = EdgeSaturationImportanceAnalyzer()

    # 运行完整分析（默认分析前5个城市）
    analyzer.run_complete_analysis()


if __name__ == "__main__":
    main()
