"""
Plot network with flow information - vertex entanglement importance + edge saturation.
Reads flow data from CSV files and visualizes saturation on edges using red gradient.
"""

import os
import sys
import numpy as np
import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd
from pathlib import Path
from typing import Optional, Dict, Tuple

# Add parent directory to path for imports
current_dir = Path(__file__).parent
parent_dir = current_dir.parent
sys.path.append(str(parent_dir))

from vertexentanglement_city_analysis import CityNetworkVertexEntanglementAnalyzer

def load_flow_data(flow_file_path: str) -> Dict[Tuple[int, int], float]:
    """
    Load flow data from CSV file and calculate saturation ratios.

    Args:
        flow_file_path: Path to flow CSV file

    Returns:
        Dictionary mapping (source, target) tuples to saturation ratios
    """
    edge_saturation = {}

    try:
        # Read CSV, skip first 2 lines (global stats)
        df = pd.read_csv(flow_file_path, header=None, skiprows=2)

        print(f"Loading flow data from {flow_file_path}")
        print(f"Found {len(df)} flow records")

        for idx, row in df.iterrows():
            try:
                source = int(row[0])  # Column 0: source node
                target = int(row[1])  # Column 1: target node
                capacity = float(row[3])  # Column 3: capacity
                traffic = float(row[8])  # Column 8: traffic

                # Calculate saturation ratio
                if capacity > 0:
                    saturation = traffic / capacity
                    # Store both directions (flow file has bidirectional data)
                    edge_saturation[(source, target)] = saturation
                    edge_saturation[(target, source)] = saturation
                else:
                    print(f"Warning: Zero capacity for edge ({source}, {target})")

            except (ValueError, IndexError) as e:
                print(f"Warning: Could not parse row {idx}: {e}")
                continue

        print(f"Successfully loaded saturation data for {len(edge_saturation)//2} unique edges")
        return edge_saturation

    except Exception as e:
        print(f"Error loading flow data: {e}")
        return {}

def visualize_network_with_flow(city_id: int, flow_file_path: str, top_k: int = 20,
                               save_path: Optional[str] = None, use_flow_weighting: bool = False,
                               flow_normalization: str = 'ratio', flow_data_path: str = None,
                               importance_method: str = 'vertex_entanglement'):
    """
    Visualize network with importance and edge flow saturation.

    Args:
        city_id: City ID to visualize
        flow_file_path: Path to flow CSV file
        top_k: Number of top important nodes to highlight
        save_path: Path to save the figure
        use_flow_weighting: Whether to use flow weighting in analysis
        flow_normalization: Flow normalization method ('ratio' or 'absolute')
        flow_data_path: Path to flow data directory for VertexEnt analysis
        importance_method: Importance calculation method ('vertex_entanglement' or 'edge_saturation_sum')
    """
    # Initialize appropriate analyzer based on importance method
    if importance_method == 'vertex_entanglement':
        analyzer = CityNetworkVertexEntanglementAnalyzer(
            use_flow_weighting=use_flow_weighting,
            flow_normalization=flow_normalization,
            flow_data_path=flow_data_path
        )
        title_suffix = "Vertex Entanglement"
    elif importance_method == 'edge_saturation_sum':
        from edge_saturation_importance import EdgeSaturationImportanceAnalyzer
        analyzer = EdgeSaturationImportanceAnalyzer(flow_data_path=flow_data_path)
        title_suffix = "Edge Saturation Sum"
    elif importance_method == 'weighted_closeness_centrality':
        from weighted_closeness_centrality import WeightedClosenessCentralityAnalyzer
        analyzer = WeightedClosenessCentralityAnalyzer(flow_data_path=flow_data_path, use_weighted=True)
        title_suffix = "Weighted Closeness Centrality"
    elif importance_method == 'closeness_centrality':
        from weighted_closeness_centrality import WeightedClosenessCentralityAnalyzer
        analyzer = WeightedClosenessCentralityAnalyzer(flow_data_path=flow_data_path, use_weighted=False)
        title_suffix = "Closeness Centrality"
    elif importance_method == 'betweenness_centrality':
        from betweenness_centrality import BetweennessCentralityAnalyzer
        analyzer = BetweennessCentralityAnalyzer(flow_data_path=flow_data_path)
        title_suffix = "Betweenness Centrality"
    else:
        raise ValueError(f"Unknown importance_method: {importance_method}")

    # Try to load saved results first
    if not analyzer.results:
        if not analyzer.load_results():
            print("未找到已保存的分析结果，将重新运行分析...")

    if city_id not in analyzer.results:
        print(f"City {city_id} analysis results not found. Running analysis...")
        # 根据 analyzer 类型调用不同的方法
        # When called from this plotting script, do NOT let analyzers create their own figures;
        # plot_flow.py will draw the visualization to ensure consistent styling.
        if importance_method in ['edge_saturation_sum', 'weighted_closeness_centrality']:
            result = analyzer.analyze_single_city(city_id, flow_file_path, max_nodes=2000)
        elif importance_method in ['closeness_centrality', 'betweenness_centrality']:
            result = analyzer.analyze_single_city(city_id, max_nodes=2000)
        else:
            result = analyzer.analyze_single_city(city_id, max_nodes=2000)
        if result is None:
            print(f"Failed to analyze city {city_id}")
            return
    else:
        result = analyzer.results[city_id]

    # 从结果配置中读取top_k参数，如果没有则使用默认值
    config_top_k = result.get('config', {}).get('top_k', top_k)
    if config_top_k != top_k:
        print(f"使用结果配置的top_k: {config_top_k}")
        top_k = config_top_k

    # Load flow data
    edge_saturation = load_flow_data(flow_file_path)
    if not edge_saturation:
        print("No flow data loaded, cannot create flow visualization")
        return

    # Extract data
    G_full = result['graph']
    node_importance = result.get('node_importance', {})
    label = result['label']

    # Prefer visualizing the Largest Connected Component (LCC) if available in results
    subG = result.get('lcc_subgraph', None)
    if subG is None:
        comps = list(nx.connected_components(G_full))
        if comps:
            lcc = max(comps, key=len)
            subG = G_full.subgraph(lcc).copy()
        else:
            subG = G_full

    # Use subG (LCC) as the graph for visualization to ensure consistency with analysis
    G = subG

    # Get node positions (for the LCC)
    pos = nx.get_node_attributes(G, 'pos')
    if not pos:
        pos = nx.spring_layout(G, seed=42)

    # Prepare node visualization
    importance_values = np.array(list(node_importance.values()))
    max_importance = np.max(importance_values) if len(importance_values) > 0 else 1.0

    # Get top k important nodes, restricted to nodes inside the LCC
    sorted_nodes_local = [pair for pair in result.get('sorted_nodes', []) if pair[0] in G.nodes()]
    top_nodes = [node for node, imp in sorted_nodes_local[:top_k]]

    # Node colors and sizes
    node_colors = []
    node_sizes = []

    for node in G.nodes():
        if node in node_importance:
            importance = node_importance[node]
            normalized_imp = importance / max_importance if max_importance > 0 else 0

            if node in top_nodes:
                # Important nodes: deeper red, larger size
                color_val = 0.6 + 0.4 * normalized_imp
                node_colors.append(plt.cm.Reds(color_val))
                node_sizes.append(60 + normalized_imp * 100)
            else:
                # Regular nodes: lighter blue
                color_val = 0.15 + 0.35 * normalized_imp
                node_colors.append(plt.cm.Blues(color_val))
                node_sizes.append(40 + normalized_imp * 80)
        else:
            node_colors.append('#d3d3d3')  # lightgray
            node_sizes.append(30)

    # Prepare edge colors based on saturation with robust lookup (handles 0/1-based and string ids)
    edge_colors = []
    edge_alphas = []
    saturation_values = []
    matched = 0
    unmatched = 0

    def _try_lookup(u, v):
        # direct tuples
        if (u, v) in edge_saturation:
            return edge_saturation[(u, v)]
        if (v, u) in edge_saturation:
            return edge_saturation[(v, u)]
        # try integer casts and 1-based/0-based adjustments
        try:
            ui = int(u)
            vi = int(v)
            if (ui, vi) in edge_saturation:
                return edge_saturation[(ui, vi)]
            if (vi, ui) in edge_saturation:
                return edge_saturation[(vi, ui)]
            if (ui + 1, vi + 1) in edge_saturation:
                return edge_saturation[(ui + 1, vi + 1)]
            if (ui - 1, vi - 1) in edge_saturation:
                return edge_saturation[(ui - 1, vi - 1)]
        except Exception:
            pass
        # try string keys
        try:
            us = str(u)
            vs = str(v)
            if (us, vs) in edge_saturation:
                return edge_saturation[(us, vs)]
            if (vs, us) in edge_saturation:
                return edge_saturation[(vs, us)]
        except Exception:
            pass
        return None

    # Iterate edges of the LCC only
    for u, v in G.edges():
        sat = _try_lookup(u, v)
        if sat is None:
            saturation_values.append(0.0)
            edge_colors.append('lightgray')
            edge_alphas.append(0.25)
            unmatched += 1
        else:
            saturation_values.append(float(sat))
            color_intensity = min(max(abs(float(sat)), 0.0), 1.0)
            edge_colors.append(plt.cm.Reds(color_intensity))
            edge_alphas.append(0.85)
            matched += 1

    # Calculate saturation statistics
    valid_saturations = [s for s in saturation_values if s > 0]
    total_edges = G.number_of_edges()
    print(f"Edge match summary: matched={matched}, unmatched={unmatched}, total_edges={total_edges}")
    if valid_saturations:
        avg_saturation = np.mean(valid_saturations)
        max_saturation = np.max(valid_saturations)
        oversaturated_count = sum(1 for s in valid_saturations if s > 1.0)
        print(f"  Max saturation: {max_saturation:.3f}")
        print(f"  Edges with saturation > 1.0: {oversaturated_count}")

    # Create figure
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(24, 10))

    # Left: Network with flow
    # Prepare valid edges and dynamic widths
    valid_edge_list = []
    valid_sats = []
    for (u, v), sat in zip(G.edges(), saturation_values):
        if sat is not None and sat > 0:
            valid_edge_list.append((u, v))
            valid_sats.append(sat)

    # Always draw base edges first (light gray) so edges without flow data remain visible.
    base_edgelist = list(G.edges())
    nx.draw_networkx_edges(G, pos, edgelist=base_edgelist, ax=ax1,
                           edge_color='lightgray', alpha=0.35, width=1.0)

    # Then overlay colored edges for those with valid saturation data
    if valid_sats:
        vmax = float(max(valid_sats))
        if vmax <= 0:
            vmax = 1.0
        cmap = plt.cm.Reds
        # Clip intensity to [0,1] as in original implementation
        mapped_colors = [cmap(min(max(abs(float(s)), 0.0), 1.0)) for s in valid_sats]
        mapped_widths = [0.8 + 4.0 * (min(s, vmax) / vmax) for s in valid_sats]
        nx.draw_networkx_edges(G, pos, edgelist=valid_edge_list, ax=ax1,
                               edge_color=mapped_colors, alpha=0.9, width=mapped_widths)

    nx.draw_networkx_nodes(G, pos, ax=ax1,
                          node_color=node_colors,
                          node_size=node_sizes,
                          alpha=0.8)

    ax1.set_title(f'{label} - Network with Flow Saturation\nTop {top_k} Important Nodes + Edge Saturation\n(Importance: {title_suffix})',
                 fontsize=16, fontweight='bold')
    ax1.axis('equal')

    # Legend for nodes
    node_legend_elements = [
        plt.Line2D([0], [0], marker='o', color='w',
                  markerfacecolor=plt.cm.Reds(0.95), markersize=12,
                  label=f'Top {top_k} Important Nodes'),
        plt.Line2D([0], [0], marker='o', color='w',
                  markerfacecolor=plt.cm.Blues(0.35), markersize=8,
                  label='Other Nodes')
    ]

    # Legend for edges (updated for dynamic widths)
    edge_legend_elements = [
        plt.Line2D([0], [0], color=plt.cm.Reds(0.3), linewidth=3, label='Low Saturation (0-0.3)'),
        plt.Line2D([0], [0], color=plt.cm.Reds(0.7), linewidth=3, label='Medium Saturation (0.3-0.7)'),
        plt.Line2D([0], [0], color=plt.cm.Reds(1.0), linewidth=3, label='High Saturation (0.7+)'),
        plt.Line2D([0], [0], color='lightgray', linewidth=2, alpha=0.3, label='No Flow Data')
    ]

    # Combine legends
    all_legend_elements = node_legend_elements + edge_legend_elements
    ax1.legend(handles=all_legend_elements, loc='upper right', fontsize=10)

    # Right: Saturation distribution histogram
    if valid_saturations:
        # Create histogram showing full saturation range
        bins = np.linspace(0, max_saturation, 50)
        ax2.hist(valid_saturations, bins=bins, alpha=0.7, color='firebrick', edgecolor='black')

        # Add vertical lines for statistics
        ax2.axvline(avg_saturation, color='blue', linestyle='--',
                   label=f'Mean: {avg_saturation:.3f}')
        ax2.axvline(1.0, color='red', linestyle=':',
                  label='Saturation = 1.0')

        ax2.set_xlabel('Saturation Ratio (Traffic/Capacity)', fontsize=12)
        ax2.set_ylabel('Number of Edges', fontsize=12)
        ax2.set_title('Edge Saturation Distribution', fontsize=14, fontweight='bold')
        ax2.legend()
        ax2.grid(True, alpha=0.3)
    else:
        ax2.text(0.5, 0.5, 'No valid saturation data',
                ha='center', va='center', transform=ax2.transAxes, fontsize=14)
        ax2.set_title('Edge Saturation Distribution', fontsize=14, fontweight='bold')

    plt.tight_layout()

    # Save figure
    if save_path is None:
        flow_dir = Path(flow_file_path).parent.name
        # save under the traffic_network_analysis/analysis_results folder next to this script
        script_dir = Path(__file__).parent
        # 在文件名中加入分析类型信息以区分版本
        if importance_method == 'vertex_entanglement':
            if use_flow_weighting:
                weight_suffix = f"flow_{flow_normalization}"
            else:
                weight_suffix = "topology"
        elif importance_method == 'edge_saturation_sum':
            # 对于边饱和度方法，包含流量强度信息
            if flow_data_path:
                from pathlib import Path as PathLib
                flow_strength = PathLib(flow_data_path).name
                weight_suffix = f"edge_saturation_sum_{flow_strength}"
            else:
                weight_suffix = "edge_saturation_sum"
        elif importance_method == 'weighted_closeness_centrality':
            # 对于带权接近中心性方法，包含流量强度信息
            if flow_data_path:
                from pathlib import Path as PathLib
                flow_strength = PathLib(flow_data_path).name
                weight_suffix = f"weighted_closeness_centrality_{flow_strength}"
            else:
                weight_suffix = "weighted_closeness_centrality"
        elif importance_method == 'closeness_centrality':
            # 普通接近中心性方法，包含强度信息
            if flow_data_path:
                from pathlib import Path as PathLib
                flow_strength = PathLib(flow_data_path).name
                weight_suffix = f"closeness_centrality_{flow_strength}"
            else:
                weight_suffix = "closeness_centrality"
        elif importance_method == 'betweenness_centrality':
            # 介数中心性方法，包含强度信息
            if flow_data_path:
                from pathlib import Path as PathLib
                flow_strength = PathLib(flow_data_path).name
                weight_suffix = f"betweenness_centrality_{flow_strength}"
            else:
                weight_suffix = "betweenness_centrality"
        else:
            weight_suffix = importance_method
        # 在文件名中加入 weight_suffix（例如 vertex_entanglement 无流量权重时为 topology）
        save_path = script_dir / "analysis_results" / "figures" / f"network_flow_City_{city_id}_{importance_method}_{weight_suffix}_{flow_dir}.png"

    # Ensure directory exists
    save_path.parent.mkdir(parents=True, exist_ok=True)

    plt.savefig(save_path, dpi=300, bbox_inches='tight')
    plt.close()

    print(f"Flow visualization saved: {save_path.resolve()}")
    return save_path

def main():
    """Main function - directly configure parameters in code"""
    print("网络流量可视化工具")
    print("=" * 50)

    # 在代码中直接设置参数
    flow_dir = str(current_dir.parent.parent / "flow")  # 流量数据文件夹
    top_k = 20  # 高亮显示前k个重要节点
    use_flow_weighting = True  # 是否使用流量权重 (仅用于vertex_entanglement方法)
    flow_normalization = 'ratio'  # 流量归一化方式: 'ratio' 或 'absolute' (仅用于vertex_entanglement方法)
    importance_method = 'vertex_entanglement'  # 重要性计算方法: 'vertex_entanglement', 'edge_saturation_sum', 'weighted_closeness_centrality', 'closeness_centrality', 或 'betweenness_centrality'

    print(f"重要性计算方法: {importance_method}")
    if importance_method == 'vertex_entanglement':
        print(f"分析模式: {'流量权重' if use_flow_weighting else '拓扑结构'}")
        if use_flow_weighting:
            print(f"流量归一化: {flow_normalization}")
    print(f"高亮节点数: {top_k}")
    print(f"流量数据文件夹: {flow_dir}")
    print("=" * 50)

    flow_dir_path = Path(flow_dir)
    if not flow_dir_path.exists():
        print(f"流量数据文件夹不存在: {flow_dir}")
        return

    # 定义所有流量强度
    # flow_strengths = [f'flow_{i}OD' for i in range(1, 11)]
    flow_strengths = ['flow_10OD']
    for flow_strength in flow_strengths:
        print(f"\n{'='*30} 处理流量强度: {flow_strength} {'='*30}")

        flow_subdir = flow_dir_path / flow_strength
        flow_data_path = str(flow_subdir)

        if not flow_subdir.exists():
            print(f"流量强度文件夹不存在: {flow_subdir}")
            continue

        # 根据重要性方法设置不同的 flow_data_path
        if importance_method == 'edge_saturation_sum':
            # 对于边饱和度方法，使用当前强度的路径
            analysis_flow_data_path = flow_data_path
        else:
            # 对于 vertex_entanglement 方法，使用固定的路径或当前路径
            analysis_flow_data_path = flow_data_path

        # 获取该强度下的所有CSV文件
        csv_files = sorted(flow_subdir.glob("*.csv"))
        if not csv_files:
            print(f"在 {flow_subdir} 中未找到CSV文件")
            continue

        print(f"找到 {len(csv_files)} 个流量文件")

        for csv_file in csv_files:
            # Try to infer city id from filename (e.g., "1_flow.csv" or "City_1_flow.csv")
            stem = csv_file.stem
            city_id = None
            # common pattern: leading integer
            try:
                import re
                m = re.match(r"^(\d+)", stem)
                if m:
                    city_id = int(m.group(1))
            except Exception:
                city_id = None

            try:
                print(f"\n处理流量文件: {csv_file.name} (推断城市ID={city_id})")
                visualize_network_with_flow(city_id=city_id if city_id is not None else -1,
                                            flow_file_path=str(csv_file),
                                            top_k=top_k,
                                            save_path=None,
                                            use_flow_weighting=use_flow_weighting,
                                            flow_normalization=flow_normalization,
                                            flow_data_path=analysis_flow_data_path,
                                            importance_method=importance_method)
            except Exception as e:
                print(f"处理 {csv_file} 时出错: {e}")
                continue

        print(f"\n流量强度 {flow_strength} 可视化完成！")

    print("\n" + "=" * 50)
    print("所有流量强度可视化完成！")
    print("=" * 50)

if __name__ == "__main__":
    main()
