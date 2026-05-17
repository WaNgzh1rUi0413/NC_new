"""
可视化模块 - 碳排放与GDP关系可视化

该模块负责：
1. 绘制碳排放值与GDP的散点图
2. 绘制敏感性分析与GDP的关系图
3. 绘制相关性热力图
4. 保存分析图表
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib
import seaborn as sns
from scipy import stats
from typing import Optional, List
import os
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# 设置中文字体支持
matplotlib.rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans', 'Arial Unicode MS', 'sans-serif']
matplotlib.rcParams['axes.unicode_minus'] = False


class Visualizer:
    """可视化分析类"""
    
    def __init__(self, data: pd.DataFrame, output_dir: str = './output'):
        """
        初始化可视化器
        
        Args:
            data: 分析数据
            output_dir: 输出目录
        """
        self.data = data.copy()
        self.output_dir = output_dir
        
        # 创建输出目录
        os.makedirs(output_dir, exist_ok=True)
        
        # 设置图表风格
        plt.style.use('seaborn-v0_8-whitegrid')
    
    def plot_emission_vs_gdp(self, save: bool = True) -> plt.Figure:
        """
        绘制碳排放值与人均GDP的关系图
        
        Args:
            save: 是否保存图表
            
        Returns:
            matplotlib Figure对象
        """
        fig, axes = plt.subplots(2, 5, figsize=(20, 8))
        axes = axes.flatten()
        
        od_cols = [col for col in self.data.columns if 'Normalized carbon emissions' in col]
        
        for idx, col in enumerate(od_cols):
            ax = axes[idx]
            
            # 绘制散点图
            ax.scatter(self.data[col], self.data['GDP_Per_Capita_USD'], 
                      alpha=0.7, s=60, c='steelblue', edgecolors='white')
            
            # 添加回归线
            valid_data = self.data[[col, 'GDP_Per_Capita_USD']].dropna()
            if len(valid_data) > 2:
                slope, intercept, r_value, p_value, _ = stats.linregress(
                    valid_data[col], valid_data['GDP_Per_Capita_USD']
                )
                x_line = np.linspace(valid_data[col].min(), valid_data[col].max(), 100)
                y_line = slope * x_line + intercept
                ax.plot(x_line, y_line, 'r--', linewidth=2, alpha=0.8)
                
                # 添加城市标签（选择部分高值城市）
                top_cities = valid_data.nlargest(3, 'GDP_Per_Capita_USD')
                for _, row in top_cities.iterrows():
                    ax.annotate(row['City'] if 'City' in valid_data.columns else '', 
                               (row[col], row['GDP_Per_Capita_USD']),
                               fontsize=8, alpha=0.7)
            
            # 设置标题和标签
            od_level = col.replace('Normalized carbon emissions_', '').replace('OD', '')
            ax.set_title(f'{od_level}OD Carbon Emissions vs GDP per Capita', fontsize=11)
            ax.set_xlabel('Normalized Carbon Emissions', fontsize=9)
            ax.set_ylabel('GDP per Capita (10k USD)', fontsize=9)
        
        plt.tight_layout()
        
        if save:
            fig.savefig(os.path.join(self.output_dir, 'emission_vs_gdp.png'), 
                       dpi=1000, bbox_inches='tight')
        
        return fig
    
    def plot_sensitivity_vs_gdp(self, save: bool = True) -> plt.Figure:
        """
        绘制敏感性（增长率）与人均GDP的关系图
        
        Args:
            save: 是否保存图表
            
        Returns:
            matplotlib Figure对象
        """
        fig, axes = plt.subplots(1, 2, figsize=(14, 6))
        
        # 总增长率 vs GDP
        ax1 = axes[0]
        ax1.scatter(self.data['Emission_Growth_Rate'], self.data['GDP_Per_Capita_USD'],
                   alpha=0.7, s=80, c='coral', edgecolors='white')
        
        # 回归线
        valid_data = self.data[['Emission_Growth_Rate', 'GDP_Per_Capita_USD', 'City']].dropna()
        if len(valid_data) > 2:
            slope, intercept, r_value, p_value, _ = stats.linregress(
                valid_data['Emission_Growth_Rate'], valid_data['GDP_Per_Capita_USD']
            )
            x_line = np.linspace(valid_data['Emission_Growth_Rate'].min(), 
                                valid_data['Emission_Growth_Rate'].max(), 100)
            y_line = slope * x_line + intercept
            ax1.plot(x_line, y_line, 'r--', linewidth=2, alpha=0.8)
            
            # 添加城市标签
            for _, row in valid_data.iterrows():
                ax1.annotate(row['City'], (row['Emission_Growth_Rate'], row['GDP_Per_Capita_USD']),
                           fontsize=7, alpha=0.7, xytext=(3, 3), textcoords='offset points')
        
        ax1.set_title('Emission Growth Rate vs GDP per Capita', fontsize=12)
        ax1.set_xlabel('Emission Growth Rate (10OD/1OD - 1)', fontsize=10)
        ax1.set_ylabel('GDP per Capita (10k USD)', fontsize=10)
        
        # 边际增长率 vs GDP
        ax2 = axes[1]
        ax2.scatter(self.data['Avg_Marginal_Growth'], self.data['GDP_Per_Capita_USD'],
                   alpha=0.7, s=80, c='mediumseagreen', edgecolors='white')
        
        valid_data = self.data[['Avg_Marginal_Growth', 'GDP_Per_Capita_USD', 'City']].dropna()
        if len(valid_data) > 2:
            slope, intercept, r_value, p_value, _ = stats.linregress(
                valid_data['Avg_Marginal_Growth'], valid_data['GDP_Per_Capita_USD']
            )
            x_line = np.linspace(valid_data['Avg_Marginal_Growth'].min(), 
                                valid_data['Avg_Marginal_Growth'].max(), 100)
            y_line = slope * x_line + intercept
            ax2.plot(x_line, y_line, 'r--', linewidth=2, alpha=0.8)
            
            for _, row in valid_data.iterrows():
                ax2.annotate(row['City'], (row['Avg_Marginal_Growth'], row['GDP_Per_Capita_USD']),
                           fontsize=7, alpha=0.7, xytext=(3, 3), textcoords='offset points')
        
        ax2.set_title('Avg Marginal Growth vs GDP per Capita', fontsize=12)
        ax2.set_xlabel('Average Marginal Growth (per OD level)', fontsize=10)
        ax2.set_ylabel('GDP per Capita (10k USD)', fontsize=10)
        
        plt.tight_layout()
        
        if save:
            fig.savefig(os.path.join(self.output_dir, 'sensitivity_vs_gdp.png'),
                       dpi=1000, bbox_inches='tight')
        
        return fig
    
    def plot_correlation_heatmap(self, save: bool = True) -> plt.Figure:
        """
        绘制相关性热力图
        
        Args:
            save: 是否保存图表
            
        Returns:
            matplotlib Figure对象
        """
        # 经济指标
        economic_cols = ['GDP_Per_Capita_USD', 'Population']
        
        # 碳排放指标 - 按OD强度排序
        od_cols = [col for col in self.data.columns if 'Normalized carbon emissions' in col]
        od_cols = sorted(od_cols, key=lambda x: int(x.split('_')[-1].replace('OD', '')) if x.split('_')[-1].replace('OD', '').isdigit() else 1)
        
        # 敏感性指标
        sensitivity_cols = []
        if 'Emission_Growth_Rate' in self.data.columns:
            sensitivity_cols.append('Emission_Growth_Rate')
        if 'Avg_Marginal_Growth' in self.data.columns:
            sensitivity_cols.append('Avg_Marginal_Growth')
        
        # 按顺序组合列：经济指标 -> 碳排放指标 -> 敏感性指标
        cols = economic_cols + od_cols + sensitivity_cols
        
        # 计算相关矩阵
        corr_matrix = self.data[cols].corr()
        
        # 简化列名 - 经济指标
        new_col_names = {
            'GDP_Per_Capita_USD': 'GDP per Capita',
            'Population': 'Population',
        }
        
        # 碳排放指标使用完整名称
        for col in od_cols:
            od_level = col.split('_')[-1].replace('OD', '')
            od_level = '1' if od_level == '' else od_level
            new_col_names[col] = f'Carbon Emissions ({od_level}OD)'
        
        # 敏感性指标
        new_col_names['Emission_Growth_Rate'] = 'Emission Growth Rate'
        new_col_names['Avg_Marginal_Growth'] = 'Avg Marginal Growth'
        
        corr_matrix = corr_matrix.rename(index=new_col_names, columns=new_col_names)
        
        # 按新的列名重新排列：经济 -> 碳排 -> 敏感
        economic_names = ['GDP per Capita', 'Population']
        carbon_names = [new_col_names[c] for c in od_cols]
        sensitivity_names = [new_col_names[c] for c in sensitivity_cols]
        
        ordered_cols = economic_names + carbon_names + sensitivity_names
        corr_matrix = corr_matrix.loc[ordered_cols, ordered_cols]
        
        # 使用 seaborn 绘制热力图
        fig, ax = plt.subplots(figsize=(14, 12))
        
        sns.heatmap(
            corr_matrix,
            annot=True,           # 显示数值
            fmt='.2f',           # 数值格式
            cmap='RdYlBu_r',     # 颜色映射
            vmin=-1,             # 最小值
            vmax=1,              # 最大值
            center=0,            # 中心值
            square=True,         # 正方形格子
            linewidths=0.5,      # 格子边框宽度
            cbar_kws={'label': 'Correlation Coefficient', 'shrink': 0.8},
            ax=ax
        )
        
        ax.set_title('Correlation Heatmap: Carbon Emissions vs GDP', fontsize=13, pad=15)
        ax.set_xticklabels(ax.get_xticklabels(), rotation=45, ha='right', fontsize=9)
        ax.set_yticklabels(ax.get_yticklabels(), rotation=0, fontsize=9)
        
        plt.tight_layout()
        
        if save:
            fig.savefig(os.path.join(self.output_dir, 'correlation_heatmap.png'),
                       dpi=1000, bbox_inches='tight')
        
        return fig
    
    def plot_od_progression(self, cities: Optional[List[str]] = None, save: bool = True) -> plt.Figure:
        """
        绘制不同城市碳排放随OD强度变化的曲线
        
        Args:
            cities: 要展示的城市列表，None则展示所有
            save: 是否保存图表
            
        Returns:
            matplotlib Figure对象
        """
        # 获取实际的OD列名
        actual_od_cols = [col for col in self.data.columns if 'Normalized carbon emissions' in col and 'OD' in col]
        
        # 按OD级别排序
        def get_od_level(col_name):
            try:
                # 处理 '_OD' -> 1, '_2OD' -> 2 等情况
                parts = col_name.split('_')
                for p in parts:
                    if 'OD' in p:
                        od_num = p.replace('OD', '')
                        return int(od_num) if od_num else 1
                return 0
            except:
                return 0
        
        actual_od_cols = sorted(actual_od_cols, key=get_od_level)
        
        if not actual_od_cols:
            print("Warning: No OD columns found")
            return plt.Figure()
        
        od_levels = [get_od_level(col) for col in actual_od_cols]
        
        # 如果没有指定城市，选择不同GDP水平的城市（按十分位选取）
        if cities is None:
            self.data_sorted = self.data.sort_values('GDP_Per_Capita_USD', ascending=False)
            n_cities = len(self.data_sorted)
            # 选择每十分位的代表城市
            cities = []
            for i in range(10):  # 0-9 十分位
                idx = int(n_cities * (i + 0.5) / 10)
                if idx < n_cities:
                    city = self.data_sorted.iloc[idx]['City']
                    if city not in cities:
                        cities.append(city)
        
        # 创建图表
        fig, axes = plt.subplots(1, 2, figsize=(16, 10))
        
        # 左图：按城市展示
        ax1 = axes[0]
        colors = plt.cm.tab20(np.linspace(0, 1, len(cities)))
        
        for idx, city in enumerate(cities):
            city_data = self.data[self.data['City'] == city]
            if len(city_data) > 0:
                emissions = city_data[actual_od_cols].values.flatten()
                ax1.plot(od_levels, emissions, 'o-', label=city, 
                        color=colors[idx], linewidth=2, markersize=6)
        
        ax1.set_xlabel('OD Intensity', fontsize=12)
        ax1.set_ylabel('Normalized Carbon Emissions', fontsize=12)
        ax1.set_title('Carbon Emissions by OD Level (Selected Cities)', fontsize=13)
        ax1.legend(bbox_to_anchor=(1.02, 1), loc='upper left', fontsize=8)
        ax1.set_xticks(od_levels)
        ax1.grid(True, alpha=0.3)
        
        # 右图：按敏感性分组展示（高/中/低）
        ax2 = axes[1]
        
        # 按敏感性分组
        sens_quantiles = self.data['Emission_Growth_Rate'].quantile([0.33, 0.66])
        high_sens = self.data[self.data['Emission_Growth_Rate'] >= sens_quantiles[0.66]]
        mid_sens = self.data[(self.data['Emission_Growth_Rate'] > sens_quantiles[0.33]) & 
                            (self.data['Emission_Growth_Rate'] < sens_quantiles[0.66])]
        low_sens = self.data[self.data['Emission_Growth_Rate'] <= sens_quantiles[0.33]]
        
        # 计算每组的平均值和标准差
        def get_group_stats(group_df):
            means = group_df[actual_od_cols].mean()
            stds = group_df[actual_od_cols].std()
            return means.values.flatten(), stds.values.flatten()
        
        if len(high_sens) > 0:
            means, stds = get_group_stats(high_sens)
            ax2.plot(od_levels, means, 'o-', label=f'High Sensitivity (n={len(high_sens)})', 
                    color='red', linewidth=3, markersize=8)
            ax2.fill_between(od_levels, means - stds, means + stds, alpha=0.2, color='red')
        
        if len(mid_sens) > 0:
            means, stds = get_group_stats(mid_sens)
            ax2.plot(od_levels, means, 's-', label=f'Medium Sensitivity (n={len(mid_sens)})', 
                    color='orange', linewidth=3, markersize=8)
            ax2.fill_between(od_levels, means - stds, means + stds, alpha=0.2, color='orange')
        
        if len(low_sens) > 0:
            means, stds = get_group_stats(low_sens)
            ax2.plot(od_levels, means, '^-', label=f'Low Sensitivity (n={len(low_sens)})', 
                    color='green', linewidth=3, markersize=8)
            ax2.fill_between(od_levels, means - stds, means + stds, alpha=0.2, color='green')
        
        ax2.set_xlabel('OD Intensity', fontsize=12)
        ax2.set_ylabel('Normalized Carbon Emissions', fontsize=12)
        ax2.set_title('Carbon Emissions by Sensitivity Group', fontsize=13)
        ax2.legend(loc='upper left', fontsize=10)
        ax2.set_xticks(od_levels)
        ax2.grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        if save:
            fig.savefig(os.path.join(self.output_dir, 'od_progression.png'),
                       dpi=1000, bbox_inches='tight')
        
        return fig
    
    def plot_city_ranking(self, metric: str = 'GDP_Per_Capita_USD', save: bool = True) -> plt.Figure:
        """
        绘制城市排名图（静态PNG版本）
        
        Args:
            metric: 排名的指标
            save: 是否保存图表
            
        Returns:
            matplotlib Figure对象
        """
        # 增加图表高度以减少拥挤
        fig, axes = plt.subplots(1, 2, figsize=(16, 20))
        
        # 按GDP人均排序
        ax1 = axes[0]
        sorted_data = self.data.sort_values('GDP_Per_Capita_USD', ascending=True)
        n_cities = len(sorted_data)
        y_pos = np.arange(n_cities)
        bar_height = 0.8  # 柱子高度
        
        ax1.barh(y_pos, sorted_data['GDP_Per_Capita_USD'], height=bar_height, color=plt.cm.RdYlGn(np.linspace(0.2, 0.8, n_cities)))
        ax1.set_yticks(y_pos)
        ax1.set_yticklabels(sorted_data['City'], fontsize=7)
        ax1.set_xlabel('GDP per Capita (10k USD)', fontsize=11)
        ax1.set_title('Cities Ranked by GDP per Capita', fontsize=12)
        
        # 按敏感性排序
        ax2 = axes[1]
        sorted_data = self.data.sort_values('Emission_Growth_Rate', ascending=True)
        n_cities = len(sorted_data)
        y_pos = np.arange(n_cities)
        
        ax2.barh(y_pos, sorted_data['Emission_Growth_Rate'], height=bar_height, color=plt.cm.RdYlBu_r(np.linspace(0.2, 0.8, n_cities)))
        ax2.set_yticks(y_pos)
        ax2.set_yticklabels(sorted_data['City'], fontsize=7)
        ax2.set_xlabel('Emission Growth Rate', fontsize=11)
        ax2.set_title('Cities Ranked by Emission Sensitivity', fontsize=12)
        
        plt.tight_layout()
        
        if save:
            fig.savefig(os.path.join(self.output_dir, 'city_ranking.png'),
                       dpi=1000, bbox_inches='tight')
        
        return fig
    
    def plot_city_ranking_interactive(self, save: bool = True):
        """
        绘制城市排名交互式HTML图表
        
        Args:
            save: 是否保存图表
            
        Returns:
            plotly Figure对象
        """
        # 创建两个子图
        fig = make_subplots(
            rows=1, cols=2,
            subplot_titles=('Cities Ranked by GDP per Capita', 'Cities Ranked by Emission Sensitivity'),
            horizontal_spacing=0.08
        )
        
        # 统一使用 Viridis 色系
        unified_colorscale = 'RdYlBu_r'  # 蓝低红高
        
        # 按GDP人均排序
        sorted_gdp = self.data.sort_values('GDP_Per_Capita_USD', ascending=True)
        
        fig.add_trace(
            go.Bar(
                y=sorted_gdp['City'],
                x=sorted_gdp['GDP_Per_Capita_USD'],
                orientation='h',
                marker=dict(
                    color=sorted_gdp['GDP_Per_Capita_USD'],
                    colorscale=unified_colorscale,
                    showscale=True,
                    colorbar=dict(title='GDP per Capita', x=0.43, len=0.4, y=0.7)
                ),
                text=sorted_gdp['GDP_Per_Capita_USD'].round(2),
                textposition='outside',
                hoverinfo='text+y+x',
                name='GDP per Capita'
            ),
            row=1, col=1
        )
        
        # 按敏感性排序 - 使用相同的色系（按值归一化后映射到同一色系）
        sorted_sens = self.data.sort_values('Emission_Growth_Rate', ascending=True)
        
        fig.add_trace(
            go.Bar(
                y=sorted_sens['City'],
                x=sorted_sens['Emission_Growth_Rate'],
                orientation='h',
                marker=dict(
                    color=sorted_sens['Emission_Growth_Rate'],
                    colorscale=unified_colorscale,
                    showscale=True,
                    colorbar=dict(title='Emission Growth Rate', x=1.02, len=0.4, y=0.7)
                ),
                text=sorted_sens['Emission_Growth_Rate'].round(3),
                textposition='outside',
                hoverinfo='text+y+x',
                name='Emission Growth Rate'
            ),
            row=1, col=2
        )
        
        # 更新布局
        fig.update_layout(
            title=dict(
                text='City Ranking: GDP per Capita vs Emission Sensitivity',
                font=dict(size=18),
                x=0.5
            ),
            height=1800,  # 增加高度以适应所有城市
            showlegend=False,
            template='plotly_white'
        )
        
        # 更新轴标签
        fig.update_xaxes(title_text='GDP per Capita (10k USD)', row=1, col=1)
        fig.update_xaxes(title_text='Emission Growth Rate (10OD/1OD - 1)', row=1, col=2)
        
        if save:
            html_path = os.path.join(self.output_dir, 'city_ranking.html')
            fig.write_html(html_path, include_plotlyjs=True, full_html=True)
            print(f"Interactive HTML saved to: {html_path}")
        
        return fig
    
    def plot_od_progression_interactive(self, save: bool = True):
        """
        绘制所有城市碳排放随OD强度变化的交互式HTML图表
        
        Args:
            save: 是否保存图表
            
        Returns:
            plotly Figure对象
        """
        # 获取实际的OD列名
        actual_od_cols = [col for col in self.data.columns if 'Normalized carbon emissions' in col and 'OD' in col]
        
        # 按OD级别排序
        def get_od_level(col_name):
            try:
                parts = col_name.split('_')
                for p in parts:
                    if 'OD' in p:
                        od_num = p.replace('OD', '')
                        return int(od_num) if od_num else 1
                return 0
            except:
                return 0
        
        actual_od_cols = sorted(actual_od_cols, key=get_od_level)
        
        if not actual_od_cols:
            print("Warning: No OD columns found")
            return None
        
        od_levels = [get_od_level(col) for col in actual_od_cols]
        
        # 获取所有城市
        all_cities = self.data['City'].tolist()
        
        # 使用颜色映射 - 按敏感性排序
        sorted_data = self.data.sort_values('Emission_Growth_Rate', ascending=False)
        
        # 创建单图
        fig = go.Figure()
        
        # 为每个城市添加一条线
        for idx, row in sorted_data.iterrows():
            city = row['City']
            emissions = row[actual_od_cols].values.flatten()
            sensitivity = row['Emission_Growth_Rate']
            
            fig.add_trace(
                go.Scatter(
                    x=od_levels,
                    y=emissions,
                    mode='lines',
                    name=city,
                    line=dict(width=1.5),
                    hovertemplate='<b>' + city + '</b><br>OD: %{x}<br>Emission: %{y:.4f}<extra></extra>',
                    visible=True,
                    showlegend=True
                )
            )
        
        # 添加颜色条指示敏感性
        fig.update_traces(
            marker=dict(
                color=sorted_data['Emission_Growth_Rate'].values,
                colorscale='RdYlBu_r',
                showscale=True,
                colorbar=dict(
                    title='Emission<br>Sensitivity',
                    x=1.02,
                    len=0.8
                ),
                size=6
            ),
            selector=dict(mode='lines+markers')
        )
        
        # 更新布局
        fig.update_layout(
            title=dict(
                text='Carbon Emissions vs OD Intensity (All Cities)',
                font=dict(size=18),
                x=0.5
            ),
            xaxis=dict(title='OD Intensity', tickvals=od_levels),
            yaxis=dict(title='Normalized Carbon Emissions'),
            height=900,
            width=900,
            template='plotly_white',
            hovermode='closest',
            legend=dict(
                orientation='v',
                yanchor='top',
                y=0.99,
                xanchor='left',
                x=1.02,
                font=dict(size=8)
            )
        )
        
        if save:
            html_path = os.path.join(self.output_dir, 'od_progression.html')
            fig.write_html(html_path, include_plotlyjs=True, full_html=True)
            print(f"Interactive HTML saved to: {html_path}")
        
        return fig
    
    def save_all_plots(self):
        """保存所有图表"""
        self.plot_emission_vs_gdp()
        self.plot_sensitivity_vs_gdp()
        self.plot_correlation_heatmap()
        self.plot_od_progression()
        self.plot_city_ranking()
        
        # 生成交互式HTML图表
        self.plot_city_ranking_interactive()
        self.plot_od_progression_interactive()
        
        print(f"All plots saved to {self.output_dir}")


def main():
    """测试函数"""
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    
    from data_processor import DataProcessor
    
    # 加载和处理数据
    file_path = 'E:/PycharmProjects/NC_new/correlation_with_economy/data/emission_economy.xlsx'
    processor = DataProcessor(file_path)
    processor.match_cities()
    data = processor.calculate_od_sensitivity()
    
    # 可视化
    visualizer = Visualizer(data, output_dir='E:/PycharmProjects/NC_new/correlation_with_economy/output')
    visualizer.save_all_plots()
    
    print("Visualization completed!")


if __name__ == '__main__':
    main()

