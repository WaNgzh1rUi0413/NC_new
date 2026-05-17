"""
顶点纠缠分析 - 城市交通网络重要节点检测和可视化

该脚本使用VertexEntanglement算法分析城市交通网络中的重要节点，
并提供丰富的可视化功能。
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
try:
    from src.VE import VertexEnt
    VERTEX_ENTANGLEMENT_AVAILABLE = True
except Exception as e:
    print("Warning: failed to import VertexEntanglement module:", e)
    VERTEX_ENTANGLEMENT_AVAILABLE = False


class CityNetworkVertexEntanglementAnalyzer:
    """城市网络顶点纠缠分析器"""

    def __init__(self, data_path: str = None, use_flow_weighting: bool = False,
                 flow_normalization: str = 'ratio', flow_data_path: str = None,
                 top_k: int = 20):
        """
        初始化分析器

        Args:
            data_path: 预处理数据文件路径，如果为None则自动寻找
            use_flow_weighting: 是否使用流量权重矩阵替代二元邻接矩阵
            flow_normalization: 流量归一化方式 ('ratio' 表示 flow/capacity, 'absolute' 表示 flow)
            flow_data_path: 流量数据文件夹路径（当 use_flow_weighting=True 时需要）
            top_k: 高亮显示前k个重要节点（用于可视化）
        """
        self.use_flow_weighting = use_flow_weighting
        self.flow_normalization = flow_normalization
        self.flow_data_path = flow_data_path
        self.top_k = top_k
        if data_path is None:
            # 自动寻找数据文件（相对于脚本位置）
            script_dir = Path(__file__).parent
            default_path = script_dir / "vertexentanglement_ready_data.pkl"
            self.data_path = str(default_path)
        else:
            self.data_path = data_path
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
        分析单个城市的顶点纠缠

        Args:
            city_id: 城市ID
            max_nodes: 最大节点数限制（避免计算过大网络）

        Returns:
            分析结果字典
        """
        if not VERTEX_ENTANGLEMENT_AVAILABLE:
            print("VertexEntanglement不可用，跳过分析")
            return None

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
            print(f"城市 {label} 网络不连通，可能影响分析结果")

        # 检查是否有孤立节点
        isolated_nodes = list(nx.isolates(G))
        if isolated_nodes:
            print(f"城市 {label} 发现 {len(isolated_nodes)} 个孤立节点: {isolated_nodes[:5]}...")

        try:
            # Compute vertex entanglement on the Largest Connected Component (LCC)
            print("Computing vertex entanglement on Largest Connected Component (LCC)...")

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

            # Use NetworkX stable relabel to integers (ordering='sorted') for robust mapping
            original_nodes_sorted = sorted(subG.nodes())
            print(f"LCC info before VE: nodes={len(original_nodes_sorted)}, edges={subG.number_of_edges()}")
            subG_int = nx.convert_node_labels_to_integers(subG, first_label=0, ordering='sorted')
            print(f"LCC integer-mapped: nodes={subG_int.number_of_nodes()}, edges={subG_int.number_of_edges()}")

            # run VE on integer-labeled LCC
            node_importance = {n: 0.0 for n in G.nodes()}  # default 0 for nodes outside LCC
            try:
                vertex_entanglement = VertexEnt(subG_int,
                                              use_flow_weighting=self.use_flow_weighting,
                                              flow_normalization=self.flow_normalization,
                                              flow_data_path=self.flow_data_path,
                                              city_id=city_id,
                                              original_node_ids=original_nodes_sorted)
                print(f"VE returned length: {len(vertex_entanglement)}")
                if self.use_flow_weighting:
                    print(f"使用流量权重矩阵，归一化方式: {self.flow_normalization}")
                # Map VE values back to original node labels using sorted mapping
                mapping = {orig: i for i, orig in enumerate(original_nodes_sorted)}
                inv_mapping = {v: k for k, v in mapping.items()}
                for i in range(len(original_nodes_sorted)):
                    orig_node = inv_mapping.get(i)
                    if orig_node is None:
                        continue
                    if i < len(vertex_entanglement):
                        importance = vertex_entanglement[i]
                        if np.isnan(importance) or np.isinf(importance):
                            importance = 0.0
                        node_importance[orig_node] = float(importance)
                    else:
                        node_importance[orig_node] = 0.0
            except Exception as e:
                # Fallback: if VE fails on the LCC, attempt VE on entire graph as before
                print(f"VE failed on LCC for city {label}: {e}")
                print("Falling back to VE on entire graph and per-component computation...")
                # Try whole graph integer relabeling
                try:
                    # Normalize whole graph and relabel
                    G_norm = nx.Graph(G)
                    G_norm.remove_edges_from(nx.selfloop_edges(G_norm))
                    all_nodes_sorted = sorted(G_norm.nodes())
                    print(f"Whole-graph attempt: nodes={len(all_nodes_sorted)}, edges={G_norm.number_of_edges()}")
                    G_int = nx.convert_node_labels_to_integers(G_norm, first_label=0, ordering='sorted')
                    print(f"Whole-graph integer-mapped: nodes={G_int.number_of_nodes()}, edges={G_int.number_of_edges()}")
                    vertex_entanglement = VertexEnt(G_int,
                                                  use_flow_weighting=self.use_flow_weighting,
                                                  flow_normalization=self.flow_normalization,
                                                  flow_data_path=self.flow_data_path,
                                                  city_id=city_id)
                    print(f"VE (whole) returned length: {len(vertex_entanglement)}")
                    inv_mapping_all = {v: k for k, v in {orig: i for i, orig in enumerate(all_nodes_sorted)}.items()}
                    for i in range(len(all_nodes_sorted)):
                        orig_node = inv_mapping_all.get(i)
                        if orig_node is None:
                            continue
                        if i < len(vertex_entanglement):
                            importance = vertex_entanglement[i]
                            if np.isnan(importance) or np.isinf(importance):
                                importance = 0.0
                            node_importance[orig_node] = float(importance)
                        else:
                            node_importance[orig_node] = 0.0
                except Exception as e2:
                    print(f"VE failed on whole graph for city {label}: {e2}")
                    print("Falling back to per-component VE computation...")
                    for comp in nx.connected_components(G):
                        comp = sorted(comp)
                        if len(comp) == 0:
                            continue
                        # build subgraph and integer-map with normalization
                        comp_subG = G.subgraph(comp).copy()
                        comp_subG = nx.Graph(comp_subG)
                        comp_subG.remove_edges_from(nx.selfloop_edges(comp_subG))
                        comp_nodes_sorted = sorted(comp_subG.nodes())
                        comp_int = nx.convert_node_labels_to_integers(comp_subG, first_label=0, ordering='sorted')
                        try:
                            sub_ve = VertexEnt(comp_int,
                                             use_flow_weighting=self.use_flow_weighting,
                                             flow_normalization=self.flow_normalization,
                                             flow_data_path=self.flow_data_path,
                                             city_id=city_id)
                            # map sub_ve back
                            inv_sub = {v: k for k, v in {orig: i for i, orig in enumerate(comp_nodes_sorted)}.items()}
                            for idx in range(len(sub_ve)):
                                orig_node = inv_sub.get(idx)
                                if orig_node is not None:
                                    val = sub_ve[idx]
                                    if np.isnan(val) or np.isinf(val):
                                        val = 0.0
                                    node_importance[orig_node] = float(val)
                        except Exception as e3:
                            print(f"VE failed on component (size {len(comp)}) of city {label}: {e3}")
                            # leave those nodes as 0.0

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
                        'lcc_size': lcc_size if 'lcc_size' in locals() else G.number_of_nodes(),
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
                'lcc_nodes': list(lcc) if 'lcc' in locals() else list(G.nodes()),
                'lcc_subgraph': subG if 'subG' in locals() else G,
                'vertex_entanglement': vertex_entanglement if 'vertex_entanglement' in locals() else None,
                'node_importance': node_importance,
                'sorted_nodes': sorted_nodes,
                'statistics': stats,
                'config': {
                    'top_k': self.top_k
                }
            }

            self.results[city_id] = result
            print(f"城市 {label} 分析完成")
            return result

        except np.linalg.LinAlgError as e:
            print(f"分析城市 {label} 时出现线性代数错误: {e}")
            print("这通常是由于网络结构问题（如奇异矩阵）导致的")
            return None
        except ValueError as e:
            if "broadcast" in str(e).lower():
                print(f"分析城市 {label} 时出现广播错误: {e}")
                print("这通常是由于矩阵维度不匹配导致的，可能是网络结构问题")
                return None
            else:
                print(f"分析城市 {label} 时出现数值错误: {e}")
                return None
        except MemoryError as e:
            print(f"分析城市 {label} 时出现内存错误: {e}")
            print("网络可能过大，请考虑增加max_nodes限制或使用更多内存")
            return None
        except Exception as e:
            print(f"分析城市 {label} 时出现未知错误: {e}")
            print(f"错误类型: {type(e).__name__}")
            return None

    def analyze_multiple_cities(self, city_ids: List[int] = None, max_nodes: int = 1000):
        """
        分析多个城市的顶点纠缠

        Args:
            city_ids: 要分析的城市ID列表，默认分析所有城市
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
        max_importance = np.max(importance_values)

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

        ax1.set_title(f'{label} - Network with Vertex Entanglement\nTop {top_k} nodes highlighted',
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
        ax2.set_xlabel('Vertex Entanglement Value')
        ax2.set_ylabel('Frequency')
        ax2.set_title('Distribution of Vertex Entanglement Values')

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
            safe_label = str(label).replace(' ', '_')
            # 在文件名中加入流量权重信息以区分版本，若有具体强度目录则加入强度后缀
            if self.use_flow_weighting:
                # 使用流量权重，区分是使用外部文件还是图属性
                data_source = "external" if self.flow_data_path else "graph_attr"
                weight_suffix = f"{data_source}_flow_{self.flow_normalization}"
                try:
                    from pathlib import Path as _P
                    if getattr(self, 'flow_data_path', None):
                        flow_strength = _P(self.flow_data_path).name
                        weight_suffix = f"{weight_suffix}_{flow_strength}"
                except Exception:
                    # 忽略路径解析错误，继续使用基础后缀
                    pass
            else:
                weight_suffix = "topology"
            # 统一文件名格式，包含权重信息
            if self.use_flow_weighting:
                data_source = "external" if self.flow_data_path else "graph_attr"
                weight_suffix = f"_vertex_entanglement_{data_source}_flow_{self.flow_normalization}"
                try:
                    from pathlib import Path as _P
                    if getattr(self, 'flow_data_path', None):
                        flow_strength = _P(self.flow_data_path).name
                        weight_suffix = f"{weight_suffix}_{flow_strength}"
                except Exception:
                    pass
            else:
                weight_suffix = "_vertex_entanglement_topology"
            save_path = self.figures_dir / f"network_importance_City_{city_id}{weight_suffix}.png"

        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.close()

        print(f"Network visualization saved: {save_path}")
        return str(save_path)

    def visualize_importance_comparison(self, city_ids: List[int] = None,
                                       save_path: Optional[str] = None):
        """
        可视化多个城市的重要节点对比

        Args:
            city_ids: 要比较的城市ID列表
            save_path: 保存路径
        """
        if city_ids is None:
            city_ids = list(self.results.keys())[:5]  # 默认比较前5个

        available_cities = [cid for cid in city_ids if cid in self.results]
        if not available_cities:
            print("没有可用的分析结果")
            return

        # 准备数据
        city_labels = []
        top_10_importance = []

        for city_id in available_cities:
            result = self.results[city_id]
            city_labels.append(result['label'])

            # 获取前10个重要节点的重要性值
            top_10 = [imp for node, imp in result['sorted_nodes'][:10]]
            top_10_importance.append(top_10)

        # 创建箱线图
        fig, ax = plt.subplots(figsize=(12, 8))

        bp = ax.boxplot(top_10_importance, labels=city_labels, patch_artist=True)

        # 美化箱线图
        colors = plt.cm.Set3(np.linspace(0, 1, len(city_labels)))
        for patch, color in zip(bp['boxes'], colors):
            patch.set_facecolor(color)
            patch.set_alpha(0.7)

        for median in bp['medians']:
            median.set(color='black', linewidth=2)

        ax.set_ylabel('Vertex Entanglement Value')
        ax.set_title('Comparison of Top 10 Important Nodes Across Cities')
        ax.grid(True, alpha=0.3)

        plt.xticks(rotation=45)
        plt.tight_layout()


        print(f"Importance comparison saved: {save_path}")
        return str(save_path)

    def generate_analysis_report(self, save_path: Optional[str] = None):
        """
        生成分析报告

        Args:
            save_path: 保存路径
        """
        if save_path is None:
            # 在报告文件名中加入流量权重信息以区分版本，若有具体强度目录则加入强度后缀
            if getattr(self, 'use_flow_weighting', False):
                data_source = "external" if getattr(self, 'flow_data_path', None) else "graph_attr"
                weight_suffix = f"{data_source}_flow_{self.flow_normalization}"
                try:
                    from pathlib import Path as _P
                    if getattr(self, 'flow_data_path', None):
                        flow_strength = _P(self.flow_data_path).name
                        save_path = self.output_dir / f"vertex_entanglement_report_{weight_suffix}_{flow_strength}.html"
                    else:
                        save_path = self.output_dir / f"vertex_entanglement_report_{weight_suffix}.html"
                except Exception:
                    save_path = self.output_dir / f"vertex_entanglement_report_{weight_suffix}.html"
            else:
                save_path = self.output_dir / "vertex_entanglement_report_topology.html"

        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Vertex Entanglement Analysis Report</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 40px; }}
                h1, h2 {{ color: #2c3e50; }}
                table {{ border-collapse: collapse; width: 100%; margin: 20px 0; }}
                th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
                th {{ background-color: #f2f2f2; }}
                tr:nth-child(even) {{ background-color: #f9f9f9; }}
                .summary {{ background-color: #e8f4f8; padding: 15px; border-radius: 5px; }}
            </style>
        </head>
        <body>
            <h1>Vertex Entanglement Analysis Report</h1>
            <div class="summary">
                <h2>Summary</h2>
                <p>Total analyzed city networks: {len(self.results)}</p>
                <p>Analysis time: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            </div>

            <h2>City Analysis Results</h2>
            <table>
                <tr>
                    <th>City ID</th>
                    <th>City Label</th>
                    <th># Nodes</th>
                    <th># Edges</th>
                    <th>Mean Importance</th>
                    <th>Max Importance</th>
                    <th>Top 5 Nodes</th>
                </tr>
        """

        for city_id, result in self.results.items():
            stats = result['statistics']
            top_5_nodes = [str(node) for node, imp in result['sorted_nodes'][:5]]

            html_content += f"""
                <tr>
                    <td>{city_id}</td>
                    <td>{result['label']}</td>
                    <td>{result['graph'].number_of_nodes()}</td>
                    <td>{result['graph'].number_of_edges()}</td>
                    <td>{stats['mean_importance']:.4f}</td>
                    <td>{stats['max_importance']:.4f}</td>
                    <td>{', '.join(top_5_nodes)}</td>
                </tr>
            """

        html_content += """
            </table>

            <h2>Notes</h2>
            <ul>
                <li><strong>Vertex Entanglement Value</strong>: measures node importance; higher means more important.</li>
                <li><strong>Important Nodes</strong>: typically located at critical positions affecting connectivity and flow.</li>
                <li><strong>Applications</strong>: transport planning, emergency response, infrastructure optimization.</li>
            </ul>
        </body>
        </html>
        """

        with open(save_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

        print(f"分析报告已生成: {save_path}")

    def save_results(self, save_path: Optional[str] = None):
        """
        保存分析结果到文件

        Args:
            save_path: 保存路径，如果为None则自动生成
        """
        if save_path is None:
            # 在文件名中加入流量权重信息以区分版本，若有具体强度目录则加入强度后缀
            if hasattr(self, 'use_flow_weighting') and self.use_flow_weighting:
                data_source = "external" if getattr(self, 'flow_data_path', None) else "graph_attr"
                weight_suffix = f"{data_source}_flow_{self.flow_normalization}"
                try:
                    from pathlib import Path as _P
                    if getattr(self, 'flow_data_path', None):
                        flow_strength = _P(self.flow_data_path).name
                        save_path = self.output_dir / f"vertex_entanglement_results_{weight_suffix}_{flow_strength}.pkl"
                    else:
                        save_path = self.output_dir / f"vertex_entanglement_results_{weight_suffix}.pkl"
                except Exception:
                    save_path = self.output_dir / f"vertex_entanglement_results_{weight_suffix}.pkl"
            else:
                save_path = self.output_dir / "vertex_entanglement_results_topology.pkl"

        try:
            import pickle
            with open(save_path, 'wb') as f:
                pickle.dump(self.results, f)
            print(f"分析结果已保存: {save_path}")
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
            # 根据当前配置构造最匹配的文件名
            candidates = []
            flow_strength = None
            try:
                from pathlib import Path as _P
                if getattr(self, 'flow_data_path', None):
                    flow_strength = _P(self.flow_data_path).name
            except Exception:
                flow_strength = None

            # 优先尝试基于当前配置的文件名
            if hasattr(self, 'use_flow_weighting') and self.use_flow_weighting:
                data_source = "external" if getattr(self, 'flow_data_path', None) else "graph_attr"
                weight_suffix = f"{data_source}_flow_{self.flow_normalization}"
                if flow_strength:
                    candidates.append(self.output_dir / f"vertex_entanglement_results_{weight_suffix}_{flow_strength}.pkl")
                candidates.append(self.output_dir / f"vertex_entanglement_results_{weight_suffix}.pkl")
            else:
                candidates.append(self.output_dir / "vertex_entanglement_results_topology.pkl")

            # 回退到其他可能的格式（为了向后兼容）
            fallback_suffixes = ["topology", "external_flow_ratio", "external_flow_absolute",
                               "graph_attr_flow_ratio", "graph_attr_flow_absolute",
                               "flow_ratio", "flow_absolute"]
            for suffix in fallback_suffixes:
                if flow_strength:
                    candidates.append(self.output_dir / f"vertex_entanglement_results_{suffix}_{flow_strength}.pkl")
                candidates.append(self.output_dir / f"vertex_entanglement_results_{suffix}.pkl")

            # pick first existing candidate
            for p in candidates:
                if p.exists():
                    load_path = p
                    break

        if load_path is None or not Path(load_path).exists():
            print(f"找不到分析结果文件: {load_path}")
            return False

        try:
            import pickle
            with open(load_path, 'rb') as f:
                self.results = pickle.load(f)
            print(f"分析结果已加载: {load_path}")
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
        print("城市网络顶点纠缠分析")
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

        # 3. 生成对比图
        if len(self.results) > 1:
            self.visualize_importance_comparison()

        # 4. 保存分析结果
        self.save_results()

        # 5. 生成报告
        self.generate_analysis_report()

        print(f"\n分析完成！结果保存在 {self.output_dir} 文件夹中")
        print("包含文件:")
        print("- figures/ 目录: 可视化图像")
        print("- vertex_entanglement_results_*.pkl: 分析结果数据")
        print("- vertex_entanglement_report_*.html: 详细分析报告")


def main(use_flow_weighting=False, flow_normalization='ratio'):
    """主函数"""
    # 创建分析器
    analyzer = CityNetworkVertexEntanglementAnalyzer(
        use_flow_weighting=use_flow_weighting,
        flow_normalization=flow_normalization
    )

    # 运行完整分析（默认分析前5个城市）
    analyzer.run_complete_analysis()


if __name__ == "__main__":
    main()
