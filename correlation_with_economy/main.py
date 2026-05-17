"""
碳排放与城市GDP关系分析 - 主程序入口

该程序整合了以下功能：
1. 数据加载与预处理
2. 城市匹配（大小写不敏感 + 模糊匹配）
3. 相关性分析
4. 可视化

使用方法：
    python main.py
"""

import os
import sys
import argparse

# 添加当前目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from data_processor import DataProcessor
from correlation_analyzer import CorrelationAnalyzer
from visualizer import Visualizer


def parse_args():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        description='碳排放与城市GDP关系分析'
    )
    parser.add_argument(
        '--input', '-i',
        type=str,
        default='data/emission_economy.xlsx',
        help='输入数据文件路径'
    )
    parser.add_argument(
        '--output', '-o',
        type=str,
        default='output',
        help='输出目录'
    )
    parser.add_argument(
        '--no-plot',
        action='store_true',
        help='不生成图表'
    )
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='详细输出'
    )
    
    return parser.parse_args()


def main():
    """主函数"""
    # 解析参数
    args = parse_args()
    
    # 获取数据文件路径
    script_dir = os.path.dirname(os.path.abspath(__file__))
    input_path = os.path.join(script_dir, args.input)
    output_dir = os.path.join(script_dir, args.output)
    
    print("=" * 70)
    print("碳排放与城市GDP关系分析")
    print("=" * 70)
    print(f"\n输入文件: {input_path}")
    print(f"输出目录: {output_dir}")
    
    # 创建输出目录
    os.makedirs(output_dir, exist_ok=True)
    
    # ========== 1. 数据加载与预处理 ==========
    print("\n" + "=" * 50)
    print("步骤1: 数据加载与预处理")
    print("=" * 50)
    
    processor = DataProcessor(input_path)
    processor.load_data()
    
    # 匹配城市
    matched_df = processor.match_cities()
    
    # 计算敏感性指标
    result_df = processor.calculate_od_sensitivity()
    
    print(f"\n最终匹配城市数量: {len(result_df)}")
    
    # 保存处理后的数据
    output_csv = os.path.join(output_dir, 'matched_data.csv')
    result_df.to_csv(output_csv, index=False, encoding='utf-8-sig')
    if args.verbose:
        print(f"匹配数据已保存至: {output_csv}")
    
    # ========== 2. 相关性分析 ==========
    print("\n" + "=" * 50)
    print("步骤2: 相关性分析")
    print("=" * 50)
    
    analyzer = CorrelationAnalyzer(result_df)
    results = analyzer.analyze_all()
    
    # 打印分析结果
    analyzer.print_results()
    
    # 保存分析结果
    analysis_summary = {
        '分析指标': [],
        'Pearson相关系数': [],
        'Pearson_p值': [],
        'Spearman相关系数': [],
        'Spearman_p值': []
    }
    
    # 碳排放值与GDP
    if 'emission_value' in results:
        for od_level, r in results['emission_value'].items():
            analysis_summary['分析指标'].append(f'{od_level}OD碳排放 vs 人均GDP')
            analysis_summary['Pearson相关系数'].append(r['pearson_corr'])
            analysis_summary['Pearson_p值'].append(r['pearson_p'])
            analysis_summary['Spearman相关系数'].append(r['spearman_corr'])
            analysis_summary['Spearman_p值'].append(r['spearman_p'])
    
    # 敏感性与GDP
    if 'sensitivity' in results:
        for metric, r in results['sensitivity'].items():
            metric_name = '总增长率' if metric == 'total_growth_rate' else '边际增长率'
            analysis_summary['分析指标'].append(f'{metric_name} vs 人均GDP')
            analysis_summary['Pearson相关系数'].append(r['pearson_corr'])
            analysis_summary['Pearson_p值'].append(r['pearson_p'])
            analysis_summary['Spearman相关系数'].append(r['spearman_corr'])
            analysis_summary['Spearman_p值'].append(r['spearman_p'])
    
    import pandas as pd
    summary_df = pd.DataFrame(analysis_summary)
    summary_csv = os.path.join(output_dir, 'correlation_summary.csv')
    summary_df.to_csv(summary_csv, index=False, encoding='utf-8-sig')
    if args.verbose:
        print(f"\n相关性分析结果已保存至: {summary_csv}")
    
    # ========== 3. 可视化 ==========
    if not args.no_plot:
        print("\n" + "=" * 50)
        print("步骤3: 生成可视化图表")
        print("=" * 50)
        
        visualizer = Visualizer(result_df, output_dir)
        visualizer.save_all_plots()
        
        print(f"\n图表已保存至: {output_dir}")
    
    # ========== 4. 总结 ==========
    print("\n" + "=" * 70)
    print("分析完成!")
    print("=" * 70)
    print(f"\n主要发现:")
    print("-" * 50)
    
    # 获取关键结果
    if 'emission_value' in results:
        od1_corr = results['emission_value'].get('1', {})
        od10_corr = results['emission_value'].get('10', {})
        
        print(f"\n1. 碳排放值与人均GDP的关系:")
        print(f"   - 1OD碳排放: Pearson r = {od1_corr.get('pearson_corr', 0):.4f}, p = {od1_corr.get('pearson_p', 1):.4f}")
        print(f"   - 10OD碳排放: Pearson r = {od10_corr.get('pearson_corr', 0):.4f}, p = {od10_corr.get('pearson_p', 1):.4f}")
    
    if 'sensitivity' in results:
        growth_corr = results['sensitivity'].get('total_growth_rate', {})
        
        print(f"\n2. 碳排放敏感性（增长率）与人均GDP的关系:")
        print(f"   - 敏感性: Pearson r = {growth_corr.get('pearson_corr', 0):.4f}, p = {growth_corr.get('pearson_p', 1):.4f}")
    
    print("\n输出文件:")
    print(f"  - 匹配数据: {output_csv}")
    print(f"  - 相关性汇总: {summary_csv}")
    if not args.no_plot:
        print(f"  - 图表目录: {output_dir}")
    
    print("\n" + "=" * 70)


if __name__ == '__main__':
    main()

