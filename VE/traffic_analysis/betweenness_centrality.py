"""
基于介数中心性的重要性分析

使用介数中心性评估节点在网络中的桥梁作用
介数中心性反映了节点控制网络流量的重要性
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


class BetweennessCentralityAnalyzer:
    """基于介数中心性的重要性分析器"""

    def __init__(self, data_path: str = None, flow_data_path: str = None, top_k: int = 20):
        """
        初始化分析器

        Args:
            data_path: 预处理数据文件路径，如果为None则自动寻找
            flow_data_path: 流量数据文件夹路径，用于确定流量强度（用于文件名）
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

    def compute_betweenness_centrality(self, G: nx.Graph) -> Dict[int, float]:
        """
        计算介数中心性

        Args:
            G: NetworkX 图

        Returns:
            节点介数中心性字典 {node_id: betweenness_value}
        """
        print("计算介数中心性...")

        # 使用NetworkX内置的betweenness_centrality函数
        # normalized=False 表示不进行标准化，直接返回原始计数
        betweenness = nx.betweenness_centrality(G, normalized=True, weight=None)

        print(f"介数中心性计算完成，处理了 {len(betweenness)} 个节点")

        return betweenness

    def analyze_single_city(self, city_id: int, flow_file_path: str = None, max_nodes: int = 1000) -> Optional[Dict]:
        """
        分析单个城市的介数中心性

        Args:
            city_id: 城市ID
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

        # 检查网络连通性
        if not nx.is_connected(G):
            print(f"城市 {label} 网络不连通，介数中心性将在各连通分量内分别计算")

        # 检查是否有孤立节点
        isolated_nodes = list(nx.isolates(G))
        if isolated_nodes:
            print(f"城市 {label} 发现 {len(isolated_nodes)} 个孤立节点，这些节点的介数中心性将为0")

        try:
            # 计算介数中心性
            node_importance = self.compute_betweenness_centrality(G)

            # 按重要性排序（降序排列）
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
                        'is_connected': nx.is_connected(G),
                        'num_components': nx.number_connected_components(G),
                        'isolated_nodes': len(isolated_nodes)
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
                'lcc_nodes': list(max(nx.connected_components(G), key=len)) if G.nodes() else [],
                'lcc_subgraph': G.subgraph(max(nx.connected_components(G), key=len)) if G.nodes() else G,
                'node_importance': node_importance,
                'sorted_nodes': sorted_nodes,
                'statistics': stats,
                'analysis_type': 'betweenness_centrality',
                'config': {
                    'top_k': self.top_k
                }
            }

            self.results[city_id] = result
            print(f"城市 {label} 分析完成")
            return result

        except Exception as e:
            print(f"分析城市 {label} 时出现未知错误: {e}")
            print(f"错误类型: {type(e).__name__}")
            return None

    def analyze_multiple_cities(self, city_ids: List[int] = None, max_nodes: int = 1000):
        """
        分析多个城市的介数中心性

        Args:
            city_ids: 要分析的城市ID列表
            max_nodes: 最大节点数限制
        """
        if city_ids is None:
            city_ids = self.city_ids[:5]  # 默认分析前5个城市

        print(f"开始分析 {len(city_ids)} 个城市...")

        successful_analyses = 0
        for city_id in city_ids:
            result = self.analyze_single_city(city_id, max_nodes)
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

        ax1.set_title(f'{label} - Network with Betweenness Centrality\nTop {top_k} nodes highlighted',
                     fontsize=14, fontweight='bold')
        ax1.axis('equal')

        # 添加图例
        legend_elements = [
            plt.Line2D([0], [0], marker='o', color='w',
                      markerfacecolor=plt.cm.Reds(0.95), markersize=12,
                      label=f'Top {top_k} Important Nodes'),
            plt.Line2D([0], [0], marker='o', color='w',
                      markerfacecolor=plt.cm.Blues(0.4), markersize=8,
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
        ax2.set_xlabel('Betweenness Centrality Value')
        ax2.set_ylabel('Frequency')
        ax2.set_title('Distribution of Betweenness Centrality Values')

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
            save_path = self.figures_dir / f"network_importance_City_{city_id}_betweenness_centrality{flow_suffix}.png"

        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.close()

        print(f"Betweenness centrality visualization saved: {save_path}")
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
                save_path = self.output_dir / f"betweenness_centrality_results_{flow_strength}.pkl"
            else:
                save_path = self.output_dir / "betweenness_centrality_results.pkl"

        try:
            import pickle
            with open(save_path, 'wb') as f:
                pickle.dump(self.results, f)
            print(f"介数中心性分析结果已保存: {save_path}")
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
                candidates.append(self.output_dir / f"betweenness_centrality_results_{flow_strength}.pkl")

            # 回退到通用文件名
            candidates.append(self.output_dir / "betweenness_centrality_results.pkl")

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
            print(f"介数中心性分析结果已加载: {load_path}")
            print(f"加载了 {len(self.results)} 个城市的分析结果")
            return True
        except Exception as e:
            print(f"加载结果时出错: {e}")
            return False

    def run_complete_analysis(self, city_ids: List[int] = None, max_nodes: int = 1000):
        """
        运行完整分析流程

        Args:
            city_ids: 要分析的城市ID列表
            max_nodes: 最大节点数限制
        """
        print("="*60)
        print("城市网络介数中心性分析")
        print("="*60)

        # 1. 分析城市
        self.analyze_multiple_cities(city_ids, max_nodes)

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
        print("- betweenness_centrality_results_*.pkl: 分析结果数据")


def main():
    """主函数"""
    # 创建分析器
    analyzer = BetweennessCentralityAnalyzer()

    # 运行完整分析（默认分析前5个城市）
    analyzer.run_complete_analysis()


if __name__ == "__main__":
    main()
