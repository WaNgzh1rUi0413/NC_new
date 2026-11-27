from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import numpy as np
import matplotlib.pyplot as plt
import pandas as pd
import networkx as nx
from matplotlib.colors import LinearSegmentedColormap, ListedColormap
from matplotlib.transforms import Bbox
from scipy.ndimage import gaussian_filter
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

# ---------- 参数配置区 ----------（用户可自行调整）
ROTATION_ANGLE = 0  # 坐标系旋转角度（保持原图设置）
GRID_SIZE = 16  # 热力图网格分辨率（越小越精细）
SMOOTH_SIGMA = 1.2  # 高斯平滑系数（0为不光滑）
ALPHA_SURFACE = 0.7  # 三维表面图透明度
VIEW_ELEV, VIEW_AZIM = 49, -91  # 根据投稿 Figure 1c 的路网轮廓估计

# ---------- 文件路径配置 ----------
HERE = Path(__file__).resolve().parent
NODE_FILE_PATH = HERE / '17new_node.csv'
LINK_FILE_PATH = HERE / 'updated_17_flow.csv'
OUTPUT_DIR = HERE.parents[1] / 'figures/submission_check/Figure1'
WARM_GOLD = LinearSegmentedColormap.from_list('warm_gold', [
    '#fff2de', '#edc897', '#eaa354', '#da7739', '#aa4b27', '#6e291b'
])

# ---------- 数据读取函数 ----------
def read_nodes(file_path):
    nodes_df = pd.read_csv(file_path, header=None, names=['id', 'x', 'y'])
    return {row['id']: (row['x'], row['y']) for _, row in nodes_df.iterrows()}

def read_links(file_path):
    column_mapping = {'DID': 'tail', 'OID': 'head', '路段碳排放（kg）': 'emission'}
    links_df = pd.read_csv(file_path, usecols=column_mapping.keys())
    return links_df.rename(columns=column_mapping)

# ---------- 网络处理函数 ----------
def create_network(nodes, links):
    G = nx.Graph()
    G.add_nodes_from(nodes.keys())
    for _, row in links.iterrows():
        G.add_edge(row['tail'], row['head'], emission=row['emission'])
    return G

def remove_outliers(G, nodes):
    return G.subgraph([
        n for n, (x, y) in nodes.items()
        if 250 <= x <= 5000 and 0 <= y <= 6000
    ])

# 绘制路网函数
def plot_road_network_3d(ax, G, nodes, rounded=False):
    def rotate(x, y, angle):
        theta = np.radians(angle)
        return x * np.cos(theta) + y * np.sin(theta), -x * np.sin(theta) + y * np.cos(theta)

    pos = {n: rotate(*nodes[n], ROTATION_ANGLE) for n in G.nodes}

    # 绘制3D路网，颜色设置为深灰色（#404040）
    for u, v in G.edges:
        x1, y1 = pos[u]
        x2, y2 = pos[v]
        ax.plot([x1, x2], [y1, y2], [0, 0], color='#404040',
                linewidth=0.8 if rounded else 1, alpha=0.43 if rounded else 0.6)

    return pos

# ---------- 可视化核心函数 ----------
def add_relief(ax, X, Y, Z, z_limit):
    points = np.stack((X, Y, Z), axis=-1)
    faces = np.stack((points[:-1, :-1], points[:-1, 1:],
                      points[1:, 1:], points[1:, :-1]), axis=2)
    height = faces[..., 2].mean(axis=2)
    # Exclude visually transparent cells, not data from the emission grid.
    visible = height > 0.04
    faces, height = faces[visible], height[visible]
    scale = ax.get_box_aspect() / [np.ptp(X), np.ptp(Y), z_limit]
    normals = np.cross((faces[:, 2] - faces[:, 0]) * scale,
                       (faces[:, 3] - faces[:, 1]) * scale)
    normals /= np.linalg.norm(normals, axis=1, keepdims=True)
    light = np.array([-0.68, -0.47, 0.56])
    intensity = normals @ (light / np.linalg.norm(light))
    level = height / Z.max()
    rgba = WARM_GOLD(level)
    rgba[:, :3] *= 0.91 + 0.09 * intensity[:, None]
    rgba[:, 3] = 0.93 * -np.expm1(-level / 0.075)
    ax.add_collection3d(Poly3DCollection(faces, facecolors=rgba,
                        edgecolors='none', linewidths=0, antialiased=False))


def plot_combined_3d_map(G, nodes, rounded):
    """生成三维立体热力图，保留底图"""

    # --- 热力图数据准备 ---
    mids, ems = [], []
    for u, v in G.edges:
        x1, y1 = nodes[u]
        x2, y2 = nodes[v]
        mids.append([(x1 + x2) / 2, (y1 + y2) / 2])
        ems.append(G[u][v]['emission'])
    mids, ems = np.array(mids), np.array(ems)

    x_grid = np.arange(mids[:, 0].min() - GRID_SIZE, mids[:, 0].max() + GRID_SIZE, GRID_SIZE)
    y_grid = np.arange(mids[:, 1].min() - GRID_SIZE, mids[:, 1].max() + GRID_SIZE, GRID_SIZE)
    heatmap, _, _ = np.histogram2d(mids[:, 0], mids[:, 1], bins=(x_grid, y_grid), weights=ems)
    heatmap = gaussian_filter(heatmap, sigma=3.6 if rounded else SMOOTH_SIGMA)

    # --- 三维绘图逻辑 ---
    fig = plt.figure(figsize=(16, 14), dpi=150)  # 调整图像尺寸
    ax = fig.add_subplot(111, projection='3d')

    # 绘制3D路网
    plot_road_network_3d(ax, G, nodes, rounded=rounded)

    # 创建网格坐标
    X, Y = np.meshgrid(x_grid[:-1], y_grid[:-1])
    Z = heatmap.T

    # 绘制三维表面图
    # 零值透明，低值平滑淡出，避免平坦网格显出方块；不改变峰高。
    z_limit = Z.max() * (2.45 if rounded else 2)
    if rounded:
        add_relief(ax, X, Y, Z, z_limit)
    else:
        colors = WARM_GOLD(np.linspace(0, 1, WARM_GOLD.N))
        colors[:, 3] = ALPHA_SURFACE * np.clip(np.linspace(0, 100, WARM_GOLD.N) / 5, 0, 1)
        ax.plot_surface(
            X, Y, Z, cmap=ListedColormap(colors), vmin=0, vmax=100,
            edgecolor='none', linewidth=0, antialiased=True
        )

    # 设置视角
    ax.view_init(elev=VIEW_ELEV, azim=VIEW_AZIM)

    # 调整坐标轴范围
    ax.set_xlim3d(X.min(), X.max())
    ax.set_ylim3d(Y.min(), Y.max())
    ax.set_zlim3d(0, z_limit)

    # 隐藏坐标轴
    ax.set_axis_off()

    # 添加标题
    # plt.title('Suzhou Emission Heatmap', fontsize=16, pad=20)

    # 保存输出
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    fig.patch.set_alpha(0)
    ax.patch.set_alpha(0)
    fig.canvas.draw()
    alpha = np.asarray(fig.canvas.buffer_rgba())[:, :, 3]
    ys, xs = np.nonzero(alpha)
    h = alpha.shape[0]
    bounds = Bbox.from_extents(xs.min(), h - ys.max() - 1, xs.max() + 1, h - ys.min())
    crop = bounds.transformed(fig.dpi_scale_trans.inverted()).padded(0.04)
    stem = '珊瑚形' if rounded else '原图'
    for suffix, background in [('', '#fbf5ee'), ('无底图', 'none')]:
        output = OUTPUT_DIR / f'{stem}{suffix}.svg'
        fig.patch.set_alpha(0 if background == 'none' else 1)
        fig.savefig(output, bbox_inches=crop, facecolor=background,
                    transparent=background == 'none', format='svg')
    plt.close(fig)


def main():
    nodes = read_nodes(NODE_FILE_PATH)
    graph = remove_outliers(create_network(nodes, read_links(LINK_FILE_PATH)), nodes)
    for rounded in (False, True):
        plot_combined_3d_map(graph, nodes, rounded)


if __name__ == '__main__':
    main()
