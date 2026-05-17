"""
相关系数矩阵分析和可视化脚本
用于计算变量间的相关性并生成热图
"""

import os
import warnings
import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

# 设置matplotlib参数
matplotlib.rcParams['axes.unicode_minus'] = False
matplotlib.rcParams['font.family'] = 'Times New Roman'
matplotlib.rcParams['font.serif'] = 'Times New Roman'
plt.rcParams.update({'font.size': 25})

warnings.filterwarnings('ignore')

# 常量定义
kind = '2OD'
DATA_PATH = "data/数据_0307.xlsx"
OUTPUT_DIR = "./output"
OUTPUT_CSV = os.path.join(OUTPUT_DIR, f"correlation_matrix_{kind}.csv")


def load_data(data_path: str) -> pd.DataFrame:
    """
    加载并预处理数据
    
    Args:
        data_path: Excel数据文件路径
        
    Returns:
        处理后的数据框
    """
    df = pd.read_excel(data_path,sheet_name='Sheet3')
    df = df.drop(columns=['NO'])
    
    # 选择需要的列
    selected_columns = [
        'Average degree',
        'Clustering coefficient',
        'Transitivity',
        'Density',
        'Node Num',
        'Pearson degree correlation',
        'Characteristic path length',
        'Average node strength',
        'Efficiency',
        'Average capacity',
        'Average speed limit',
        f'Normalized carbon emissions_{kind}',


    ]
    df = df[selected_columns]
    
    return df


def calculate_correlation_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """
    计算相关系数矩阵
    
    Args:
        df: 输入数据框
        
    Returns:
        相关系数矩阵
    """
    return df.corr()


def save_correlation_matrix(corrmat: pd.DataFrame, output_path: str) -> None:
    """
    保存相关性矩阵到CSV文件
    
    Args:
        corrmat: 相关性矩阵
        output_path: 输出文件路径
    """
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    corrmat.to_csv(output_path, encoding='utf-8-sig')
    print(f"相关性矩阵已保存到 {output_path}")


def plot_heatmap(corrmat: pd.DataFrame, figsize: tuple = (25, 20)) -> None:
    """
    绘制相关性矩阵热图
    
    Args:
        corrmat: 相关性矩阵
        figsize: 图形大小
    """
    fig = plt.figure(figsize=figsize)
    sns.heatmap(
        corrmat,
        annot=True,
        xticklabels=corrmat.columns,
        yticklabels=corrmat.index
    )
    plt.xticks(fontsize=30)
    plt.yticks(fontsize=30)
    plt.tight_layout()
    plt.show()


def main():
    """主函数"""
    # 加载数据
    df = load_data(DATA_PATH)
    
    # 数据描述性统计
    print("数据描述性统计:")
    print(df.describe())
    print("\n" + "="*50 + "\n")
    
    # 计算相关系数矩阵
    corrmat = calculate_correlation_matrix(df)
    print("相关系数矩阵:")
    print(corrmat)
    print("\n" + "="*50 + "\n")
    
    # 保存相关性矩阵
    save_correlation_matrix(corrmat, OUTPUT_CSV)
    
    # 绘制热图
    plot_heatmap(corrmat)

    abs_cor = abs(corrmat)
    sum_pear = abs_cor.sum(axis=1)
    sum_pear = sum_pear.sort_values(ascending=False)
    sum_pear.to_csv(f'output/sum_pear_{kind}.csv')

if __name__ == "__main__":
    main()
