import copy
import pandas as pd
from pathlib import Path

import networkx as nx
import numpy as np
from tqdm import tqdm
from utils.graphUtils import *
from utils import fileUtils
import os
import argparse
from src.reinsertion import reinsertion, get_gcc

def load_flow_data_from_csv(flow_data_path: str, city_id: int) -> dict:
    """
    从外部CSV文件加载流量数据

    Args:
        flow_data_path: 流量数据文件夹路径
        city_id: 城市ID

    Returns:
        字典 {(source, target): flow_value}
    """
    flow_data = {}

    # 在指定的目录中寻找对应的城市文件
    flow_path = Path(flow_data_path)
    if not flow_path.exists():
        print(f"流量数据路径不存在: {flow_data_path}")
        return flow_data

    # 直接在指定目录中寻找城市文件
    city_flow_file = flow_path / f"{city_id}_flow.csv"
    if not city_flow_file.exists():
        print(f"未找到城市 {city_id} 的流量文件: {city_flow_file}")
        return flow_data

    try:
        # 读取CSV文件，跳过前两行统计信息
        df = pd.read_csv(city_flow_file, header=None, skiprows=2)

        for idx, row in df.iterrows():
            try:
                source = int(row[0])  # 第1列：源节点
                target = int(row[1])  # 第2列：目标节点
                flow = float(row[8])  # 第9列：流量

                # 存储双向流量
                flow_data[(source, target)] = flow
                flow_data[(target, source)] = flow

            except (ValueError, IndexError) as e:
                print(f"解析行 {idx} 时出错: {e}")
                continue

        print(f"从 {city_flow_file} 加载了 {len(flow_data)//2} 条边的流量数据")

    except Exception as e:
        print(f"读取流量文件出错: {e}")

    return flow_data

def generate_Belta(eigValue):
    # eigValue 从小到大排序后的特征值
    gap = 100
    a = list(np.linspace(eigValue[0], 5/eigValue[1], gap))
    b = list(np.linspace(a[-1], 10/eigValue[1], gap))
    return a[0:-1] + b

def new_generate_beta(lambda2):
    # you could set a small gap to aacclerate computing!
    gap = 100
    a = list(np.linspace(0, 5 / lambda2, gap))
    #a = list(np.linspace(0, 1 / lambda2, gap*50))
    b = list(np.linspace(a[-1], 10 / lambda2, gap))
    return a[0:-1] + b

def VertexEnt(G, belta=None, perturb_strategy='default', printLog=False,
              use_flow_weighting=False, flow_attr='flow', capacity_attr='capacity',
              flow_normalization='ratio', flow_data_path=None, city_id=None,
              original_node_ids=None):
    """
    近似计算的方法计算节点纠缠度
    :param G: NetworkX 图
    :param belta: beta 参数
    :param perturb_strategy: 扰动策略 ('default' 或 'remove')
    :param printLog: 是否打印日志
    :param use_flow_weighting: 是否使用流量权重矩阵替代二元邻接矩阵
    :param flow_attr: 流量属性名 (默认 'flow')
    :param capacity_attr: 容量属性名 (默认 'capacity')
    :param flow_normalization: 流量归一化方式 ('ratio' 表示 flow/capacity, 'absolute' 表示 flow)
    :param flow_data_path: 流量数据文件夹路径 (当 use_flow_weighting=True 时需要)
    :param city_id: 城市ID (用于查找对应的流量文件)
    :return: 顶点纠缠值数组
    """
    # 构建权重矩阵
    nodelist = sorted(G.nodes())
    N = len(nodelist)
    node_to_idx = {node: i for i, node in enumerate(nodelist)}

    if use_flow_weighting:
        # 构建流权重矩阵 W
        W = np.zeros((N, N))

        if flow_data_path and city_id is not None:
            # 从外部CSV文件加载流量数据
            external_flow_data = load_flow_data_from_csv(flow_data_path, city_id)
            if external_flow_data:
                # 使用外部流量数据
                for u, v in G.edges():
                    i, j = node_to_idx[u], node_to_idx[v]

                    # 使用原始节点ID来匹配流量数据
                    if original_node_ids is not None:
                        # original_node_ids是原始节点ID的有序列表
                        orig_u = original_node_ids[u] if u < len(original_node_ids) else u
                        orig_v = original_node_ids[v] if v < len(original_node_ids) else v
                    else:
                        # 如果没有提供原始节点ID，使用当前节点ID
                        orig_u, orig_v = u, v

                    flow = external_flow_data.get((orig_u, orig_v), 0)

                    if flow_normalization == 'ratio':
                        # 获取边的容量数据
                        edge_data = G.get_edge_data(u, v, {})
                        capacity = edge_data.get(capacity_attr, 1)  # 避免除零
                        if capacity > 0 and flow > 0:
                            # 使用谱友好的变换：直接用倒数而不是log变换
                            weight = flow / capacity
                        else:
                            weight = 0.0  # 对于无效边，设为0
                    elif flow_normalization == 'absolute':
                        weight = flow
                    else:
                        raise ValueError("flow_normalization 必须是 'ratio' 或 'absolute'")

                    W[i, j] = weight
                    W[j, i] = weight  # 无向图，对称

            # 注意：不进行行归一化以保持矩阵对称性
            # 权重矩阵已经是按度数缩放的，数值范围应该合适

            if printLog:
                print(f"使用外部流量文件数据，归一化方式: {flow_normalization}")
                print(f"权重矩阵密度: {np.count_nonzero(W) / (N*N):.4f}")
        else:
            print("无法加载外部流量数据，回退到图属性数据")
            # 回退到使用图的边属性
            for u, v, data in G.edges(data=True):
                i, j = node_to_idx[u], node_to_idx[v]
                flow = data.get(flow_attr, 0)
                if flow_normalization == 'ratio':
                    capacity = data.get(capacity_attr, 1)
                    if capacity > 0 and flow > 0:
                        # 使用谱友好的变换：直接用倒数
                        weight = flow / capacity
                    else:
                        weight = 0.0  # 对于无效边，设为0
                elif flow_normalization == 'absolute':
                    weight = flow
                else:
                    raise ValueError("flow_normalization 必须是 'ratio' 或 'absolute'")

                W[i, j] = weight
                W[j, i] = weight

            # 注意：不进行行归一化以保持矩阵对称性
            # 权重矩阵已经是按度数缩放的，数值范围应该合适

        A = W
    else:
        # 传统二元邻接矩阵，明确指定不使用权重
        A = nx.adjacency_matrix(G, nodelist=nodelist, weight=None).todense()
    assert 0 in G, "Node 0 should be in the input graph!"
    assert np.allclose(A, A.T), "adjacency matrix should be symmetric"
    # 拉普拉斯矩阵
    L = np.diag(np.array(sum(A)).flatten()) - A
    N = G.number_of_nodes()


    eigValue,eigVector = np.linalg.eigh(L)
    print("Finish calucating eigen values!")
    eigValue = eigValue.real
    eigVector = eigVector.real#每个特征向量一列

    # sort_idx = np.argsort(eigValue)
    # eigValue=eigValue[sort_idx]
    # eigVector=eigVector[:,sort_idx]

    if printLog:
        print(eigValue)

    if belta is None:
        #belta = generate_Belta(eigValue)
        num_components = nx.number_connected_components(G)
        print(f"Tere are {num_components} components.")
        belta = new_generate_beta(eigValue[num_components])

    # %%
    S = np.zeros(len(belta))
    for i in range(0, len(belta)):
        b = belta[i]
        Z_ = np.sum(np.exp(eigValue * -b))
        t = -b * eigValue
        S[i] = -sum(np.exp(t) * (t / np.log(2) - np.log2(Z_)) / Z_)

    print("Finish calucating spectral entropy!")
    if printLog:
        print(S)


    #%%
    lambda_ral = np.zeros((N,N))
    if perturb_strategy == 'default':
        for v_id in tqdm(range(0, N), desc="Computing eigenValues", unit="node"):
            #dA=np.zeros((N,N))
            neibour = list(G.neighbors(v_id))
            kx = G.degree(v_id)
            A_loc = A[neibour][:,neibour]
            N_loc = kx+np.sum(A_loc)/2
            weight=2*N_loc/kx/(kx+1)
            if weight == 1:
                lambda_ral[v_id] = eigValue
            else:
                neibour.append(v_id)
                neibour = sorted(neibour)
                dA = weight-A[neibour][:,neibour]
                dA = dA - np.diag([weight]*(kx+1))
                dL = np.diag(np.array(sum(dA)).flatten()) - dA
                for j in range(0,N):
                    t__= eigVector[neibour,j].T@dL@eigVector[neibour,j]
                    if isinstance(t__, float):
                        lambda_ral[v_id, j] = eigValue[j] + t__
                    else:
                        lambda_ral[v_id, j] = eigValue[j] + t__[0,0]
    elif perturb_strategy == 'remove':
        for v_id in tqdm(range(0, N), desc="Computing eigenValues for removed networks", unit="node"):
            neibour = list(G.neighbors(v_id))
            if len(neibour) == 0:
                # Isolated node - no perturbation needed
                lambda_ral[v_id, :] = eigValue
                continue

            pt_A = copy.deepcopy(A)
            pt_A[v_id, :] = 0
            pt_A[:, v_id] = 0
            dA = pt_A - A
            dA = dA[neibour][:,neibour]
            dL = np.diag(np.array(sum(dA)).flatten()) - dA
            for j in range(0, N):
                result = eigVector[neibour, j].T @ dL @ eigVector[neibour, j]
                # Handle both scalar and array results
                if np.isscalar(result) or result.ndim == 0:
                    perturbation = float(result)
                else:
                    perturbation = result[0, 0]
                lambda_ral[v_id, j] = eigValue[j] + perturbation



    #%%
    E=np.zeros((len(belta),N))
    for x in tqdm(range(0, N), desc="Searching minium entanglement", unit="node"):
        xl_=lambda_ral[x,:]
        for i in range(0,len(belta)):
            b=belta[i]
            Z_=np.sum(np.exp(-b*xl_))
            t = -b *xl_
            E[i,x] = -sum(np.exp(t) * (t / np.log(2) - np.log2(Z_)) / Z_) - S[i]

    VE = np.min(E, axis=0)
    mean_tau = np.mean(np.array(belta)[np.argmin(E, axis=0)])
    print(f"VE mean_tau={mean_tau}")
    return VE

def get_ve_nodeList(graph:nx, VE:np, dismantling_threshold=0.01):
    """
    当网络中有较多相同的VE值时用该函数更合适，否则建议使用 get_ve_nodeList_quick 函数
    :param graph: Note that nodes should be numbered starting from 0 #注意graph中要求节点从0开始编号
    :param VE:
    :param dismantling_threshold:
    :return:
    """
    assert graph.has_node(0), "Nodes should be numbered starting from 0!"
    G = copy.deepcopy(graph)
    target_size = int(dismantling_threshold * G.number_of_nodes())
    if target_size <= 2:
        target_size = 2

    delque = np.argsort(VE) #对VE从小到大进行排序，并获取排序后的索引列表

    index_lists = [] #用于存储相同元素的索引
    # 遍历排序后的索引列表
    for i, index in enumerate(delque):
        if i == 0 or VE[index] != VE[delque[i - 1]]:
            # 若当前元素与前一个元素不相同，则创建新的索引列表
            index_lists.append([index])
        else:
            # 若当前元素与前一个元素相同，则将索引添加到当前列表中
            index_lists[-1].append(index)

    remove_list = [] #最终的移除顺序
    gcc_list = []
    for same_VE_list in index_lists:
        while len(same_VE_list)>0:
            max_index = np.argmax([G.degree[v] for v in same_VE_list])
            remove_node = same_VE_list[max_index]
            G.remove_node(remove_node)
            temp_gcc = get_gcc(G)
            if temp_gcc <= target_size:
                break
            remove_list.append(remove_node+1) #+1是因为 G中节点从0开始，而输出结果节点从1开始
            gcc_list.append(temp_gcc)
            del same_VE_list[max_index]

    return remove_list, gcc_list

def get_ve_nodeList_quick(graph:nx, VE:np, dismantling_threshold=0.01):
    """ quick version """
    assert graph.has_node(0), "Nodes should be numbered starting from 0!"
    G = copy.deepcopy(graph)
    target_size = int(dismantling_threshold * G.number_of_nodes())
    if target_size <= 2:
        target_size = 2

    ds = np.array([G.degree(v) for v in range(G.number_of_nodes())])
    delque = np.argsort(VE - ds / 100000) # 对VE从小到大进行排序，并获取排序后的索引列表
    remove_list = []  # 最终的移除顺序
    gcc_list = []

    for v in tqdm(delque, desc="Computing gcc", unit="node"):
        G.remove_node(v)
        temp_gcc = get_gcc(G)
        if temp_gcc <= target_size:
            break
        remove_list.append(v + 1)
        gcc_list.append(temp_gcc)

    return remove_list, gcc_list

def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument('--net', default='crime', help='graph name')
    parser.add_argument('--dth', default=0.01, help='dismantling_threshold')
    parser.add_argument('--sort_strategy', default='default', choices=['default','quick']) #从VE值获取节点序列的策略
    parser.add_argument('--perturb_strategy', default='default', choices=['default','remove']) #网络扰动策略
    parser.add_argument('--belta', default=None)
    args = parser.parse_args()

    assert args.dth < 1.0 and args.dth>0.0, 'Dismantling threshold be be less than 1.0!'
    return args

if __name__ == '__main__':

    args = parse_args()
    # args.perturb_strategy = 'remove'
    # netname = args.net

    for netname in ['Crime']:#'collaboration','grid','GrQC','facebook','figeys','ham','hep'，'hepth','RU','ES','lastfm','FR','DE','ENGB',
        path = os.path.join('..', 'results', netname)
        edge_path = os.path.join('..', 'data', netname,'edges.txt')
        os.makedirs(path, exist_ok=True)

        G = fileUtils.read_edgeList(edge_path)
        N = G.number_of_nodes()
        print("===================================================")
        print(f"There are {N} nodes and {G.number_of_edges()} edges in {netname}")

        if args.perturb_strategy == 'default':
            ve_value_path = os.path.join(path, 'VE_value.txt')
        elif args.perturb_strategy == 'remove':
            ve_value_path = os.path.join(path, 'VE_remove_value.txt')

        if not os.path.exists(ve_value_path):
            VE = VertexEnt(G, belta=args.belta, perturb_strategy=args.perturb_strategy)
            #np.savetxt(ve_value_path, VE, fmt='%.16f')
        else:
            VE = np.loadtxt(ve_value_path).tolist()

        if args.sort_strategy == 'default':
            remove_list, gcc_list = get_ve_nodeList(G, VE, args.dth)
        elif args.sort_strategy == 'quick':
            remove_list, gcc_list = get_ve_nodeList_quick(G, VE, args.dth)

        if args.perturb_strategy == 'default':
            np.savetxt(os.path.join(path, 'VE_nodelist.txt'), remove_list, fmt='%d')
            np.savetxt(os.path.join(path, 'VE_gcc.txt'), gcc_list, fmt='%d')
            print(f"Number of attacked nodes:{len(gcc_list)}, R:{np.sum(gcc_list) / N / N}")

            edges = np.loadtxt(edge_path, delimiter=' ', dtype=int)  # 边列表
            graph = nx.Graph()
            graph.add_edges_from(edges)
            reinsertion(graph, remove_list, args.dth, metric='VER', rel_path=path)
        elif args.perturb_strategy == 'remove':
            np.savetxt(os.path.join(path, 'VE_remove_nodelist.txt'), remove_list, fmt='%d')
            np.savetxt(os.path.join(path, 'VE_remove_gcc.txt'), gcc_list, fmt='%d')
            print(f"(remove) Number of attacked nodes:{len(gcc_list)}, R:{np.sum(gcc_list) / N / N}")

            edges = np.loadtxt(edge_path, delimiter=' ', dtype=int)  # 边列表
            graph = nx.Graph()
            graph.add_edges_from(edges)
            reinsertion(graph, remove_list, args.dth, metric='VER_remove', rel_path=path)
