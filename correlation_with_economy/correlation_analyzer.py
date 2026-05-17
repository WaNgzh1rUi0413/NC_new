"""
分析模块 - 碳排放与人均GDP关系分析

该模块负责：
1. 相关性分析
2. 回归分析
3. 统计分析
"""

import pandas as pd
import numpy as np
from scipy import stats
from typing import Dict, Tuple, Optional
import warnings


class CorrelationAnalyzer:
    """相关性分析类"""
    
    def __init__(self, data: pd.DataFrame):
        """
        初始化分析器
        
        Args:
            data: 包含碳排放和GDP数据的DataFrame
        """
        self.data = data.copy()
        self.results = {}
    
    def analyze_emission_value_correlation(self) -> Dict:
        """
        分析碳排放值与人均GDP的相关性
        
        Returns:
            相关性分析结果字典
        """
        results = {}
        
        # 获取所有OD级别的碳排放列
        od_cols = [col for col in self.data.columns if 'Normalized carbon emissions' in col]
        
        for col in od_cols:
            # 去除缺失值
            valid_data = self.data[[col, 'GDP_Per_Capita_USD']].dropna()
            
            if len(valid_data) > 2:
                # Pearson相关系数
                pearson_corr, pearson_p = stats.pearsonr(
                    valid_data[col], 
                    valid_data['GDP_Per_Capita_USD']
                )
                
                # Spearman相关系数
                spearman_corr, spearman_p = stats.spearmanr(
                    valid_data[col], 
                    valid_data['GDP_Per_Capita_USD']
                )
                
                od_level = col.replace('Normalized carbon emissions_', '').replace('OD', '')  # 提取OD级别
                results[od_level] = {
                    'pearson_corr': pearson_corr,
                    'pearson_p': pearson_p,
                    'spearman_corr': spearman_corr,
                    'spearman_p': spearman_p,
                    'n_samples': len(valid_data)
                }
        
        self.results['emission_value'] = results
        return results
    
    def analyze_sensitivity_correlation(self) -> Dict:
        """
        分析碳排放增长率（敏感性）与人均GDP的相关性
        
        Returns:
            敏感性分析结果字典
        """
        # 去除缺失值
        valid_data = self.data[['Emission_Growth_Rate', 'Avg_Marginal_Growth', 'GDP_Per_Capita_USD']].dropna()
        
        results = {}
        
        if len(valid_data) > 2:
            # 总增长率与人均GDP
            pearson_corr, pearson_p = stats.pearsonr(
                valid_data['Emission_Growth_Rate'], 
                valid_data['GDP_Per_Capita_USD']
            )
            spearman_corr, spearman_p = stats.spearmanr(
                valid_data['Emission_Growth_Rate'], 
                valid_data['GDP_Per_Capita_USD']
            )
            
            results['total_growth_rate'] = {
                'pearson_corr': pearson_corr,
                'pearson_p': pearson_p,
                'spearman_corr': spearman_corr,
                'spearman_p': spearman_p,
                'n_samples': len(valid_data)
            }
            
            # 边际增长率与人均GDP
            pearson_corr2, pearson_p2 = stats.pearsonr(
                valid_data['Avg_Marginal_Growth'], 
                valid_data['GDP_Per_Capita_USD']
            )
            spearman_corr2, spearman_p2 = stats.spearmanr(
                valid_data['Avg_Marginal_Growth'], 
                valid_data['GDP_Per_Capita_USD']
            )
            
            results['marginal_growth'] = {
                'pearson_corr': pearson_corr2,
                'pearson_p': pearson_p2,
                'spearman_corr': spearman_corr2,
                'spearman_p': spearman_p2,
                'n_samples': len(valid_data)
            }
        
        self.results['sensitivity'] = results
        return results
    
    def linear_regression(self, x_col: str, y_col: str) -> Dict:
        """
        线性回归分析
        
        Args:
            x_col: 自变量列名
            y_col: 因变量列名
            
        Returns:
            回归分析结果
        """
        valid_data = self.data[[x_col, y_col]].dropna()
        
        if len(valid_data) > 2:
            slope, intercept, r_value, p_value, std_err = stats.linregress(
                valid_data[x_col], 
                valid_data[y_col]
            )
            
            return {
                'slope': slope,
                'intercept': intercept,
                'r_squared': r_value ** 2,
                'p_value': p_value,
                'std_err': std_err,
                'n_samples': len(valid_data)
            }
        return {}
    
    def analyze_all(self) -> Dict:
        """
        执行所有分析
        
        Returns:
            所有分析结果
        """
        # 碳排放值与GDP相关性
        self.analyze_emission_value_correlation()
        
        # 敏感性分析与GDP相关性
        self.analyze_sensitivity_correlation()
        
        # 线性回归分析
        self.results['regression'] = {}
        
        # 1OD碳排放与人均GDP的回归
        self.results['regression']['emission_1od'] = self.linear_regression(
            'Normalized carbon emissions_OD', 
            'GDP_Per_Capita_USD'
        )
        
        # 10OD碳排放与人均GDP的回归
        self.results['regression']['emission_10od'] = self.linear_regression(
            'Normalized carbon emissions_10OD', 
            'GDP_Per_Capita_USD'
        )
        
        # 敏感性（增长率）与人均GDP的回归
        self.results['regression']['sensitivity'] = self.linear_regression(
            'Emission_Growth_Rate', 
            'GDP_Per_Capita_USD'
        )
        
        return self.results
    
    def get_summary_stats(self) -> pd.DataFrame:
        """
        获取描述性统计
        
        Returns:
            描述性统计表
        """
        cols = [
            'GDP_Per_Capita_USD', 
            'GDP_Billion_USD',
            'Population',
            'Normalized carbon emissions_OD',
            'Normalized carbon emissions_10OD',
            'Emission_Growth_Rate',
            'Avg_Marginal_Growth'
        ]
        
        available_cols = [col for col in cols if col in self.data.columns]
        
        return self.data[available_cols].describe()
    
    def print_results(self):
        """打印分析结果"""
        print("=" * 60)
        print("碳排放与人均GDP关系分析结果")
        print("=" * 60)
        
        # 描述性统计
        print("\n【描述性统计】")
        print(self.get_summary_stats().to_string())
        
        # 碳排放值与GDP相关性
        if 'emission_value' in self.results:
            print("\n【碳排放值与人均GDP的相关性分析】")
            for od_level, result in self.results['emission_value'].items():
                print(f"\n  {od_level}OD碳排放:")
                print(f"    Pearson相关系数: {result['pearson_corr']:.4f} (p={result['pearson_p']:.4f})")
                print(f"    Spearman相关系数: {result['spearman_corr']:.4f} (p={result['spearman_p']:.4f})")
        
        # 敏感性与GDP相关性
        if 'sensitivity' in self.results:
            print("\n【碳排放敏感性（增长率）与人均GDP的相关性分析】")
            for metric, result in self.results['sensitivity'].items():
                print(f"\n  {metric}:")
                print(f"    Pearson相关系数: {result['pearson_corr']:.4f} (p={result['pearson_p']:.4f})")
                print(f"    Spearman相关系数: {result['spearman_corr']:.4f} (p={result['spearman_p']:.4f})")
        
        # 回归分析
        if 'regression' in self.results:
            print("\n【线性回归分析】")
            for reg_name, result in self.results['regression'].items():
                if result:
                    print(f"\n  {reg_name}:")
                    print(f"    斜率: {result['slope']:.4f}")
                    print(f"    截距: {result['intercept']:.4f}")
                    print(f"    R-squared: {result['r_squared']:.4f}")
                    print(f"    p值: {result['p_value']:.4f}")
                    print(f"    样本数: {result['n_samples']}")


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
    
    # 分析
    analyzer = CorrelationAnalyzer(data)
    analyzer.analyze_all()
    analyzer.print_results()


if __name__ == '__main__':
    main()

