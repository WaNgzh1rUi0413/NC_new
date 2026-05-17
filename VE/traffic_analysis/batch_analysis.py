"""
批量顶点纠缠分析脚本

用于批量处理大量城市的网络数据分析
"""

import sys
import os
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
import logging

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('batch_analysis.log'),
        logging.StreamHandler()
    ]
)

# 添加项目路径
current_dir = Path(__file__).parent
parent_dir = current_dir.parent
sys.path.append(str(parent_dir))

from vertexentanglement_city_analysis import CityNetworkVertexEntanglementAnalyzer


class BatchCityAnalyzer:
    """批量城市分析器"""

    def __init__(self, max_workers: int = 4, max_nodes: int = 800):
        """
        初始化批量分析器

        Args:
            max_workers: 最大并行工作线程数
            max_nodes: 最大节点数限制
        """
        self.max_workers = max_workers
        self.max_nodes = max_nodes
        self.analyzer = CityNetworkVertexEntanglementAnalyzer()

        # 创建批量分析结果目录
        self.batch_output_dir = Path("batch_analysis_results")
        self.batch_output_dir.mkdir(exist_ok=True)

    def analyze_city_batch(self, city_ids: list) -> dict:
        """
        分析一批城市

        Args:
            city_ids: 城市ID列表

        Returns:
            分析结果字典
        """
        batch_results = {}

        for city_id in city_ids:
            try:
                logging.info(f"开始分析城市 {city_id}")
                start_time = time.time()

                result = self.analyzer.analyze_single_city(city_id, self.max_nodes)

                if result:
                    batch_results[city_id] = result
                    # 生成可视化
                    self.analyzer.visualize_network_with_importance(city_id)

                end_time = time.time()
                logging.info(f"城市 {city_id} 分析完成，耗时: {end_time - start_time:.2f}秒")

            except Exception as e:
                logging.error(f"分析城市 {city_id} 时出错: {e}")

        return batch_results

    def run_parallel_analysis(self, city_ids: list = None, batch_size: int = 10):
        """
        并行分析所有城市

        Args:
            city_ids: 要分析的城市ID列表，默认分析所有
            batch_size: 每批处理的城市场
        """
        if city_ids is None:
            city_ids = self.analyzer.city_ids

        logging.info(f"开始批量分析 {len(city_ids)} 个城市")
        logging.info(f"批大小: {batch_size}, 最大并行数: {self.max_workers}")

        # 将城市ID分批
        batches = [city_ids[i:i + batch_size] for i in range(0, len(city_ids), batch_size)]

        all_results = {}
        start_time = time.time()

        # 串行处理批次（避免内存问题）
        for i, batch in enumerate(batches):
            logging.info(f"处理第 {i+1}/{len(batches)} 批，包含 {len(batch)} 个城市")
            batch_results = self.analyze_city_batch(batch)
            all_results.update(batch_results)

            # 保存中间结果
            self.save_intermediate_results(all_results, i+1)

        end_time = time.time()
        total_time = end_time - start_time

        logging.info(f"批量分析完成!")
        logging.info(f"总共分析了 {len(all_results)} 个城市")
        logging.info(f"总耗时: {total_time:.2f} 秒")
        logging.info(f"平均每个城市耗时: {total_time/len(all_results):.2f} 秒")

        # 生成最终报告
        self.generate_batch_report(all_results)

        return all_results

    def save_intermediate_results(self, results: dict, batch_num: int):
        """
        保存中间结果

        Args:
            results: 当前结果
            batch_num: 批次编号
        """
        import pickle

        intermediate_file = self.batch_output_dir / f"intermediate_results_batch_{batch_num}.pkl"
        with open(intermediate_file, 'wb') as f:
            pickle.dump(results, f)

        logging.info(f"中间结果已保存: {intermediate_file}")

    def generate_batch_report(self, results: dict):
        """
        生成批量分析报告

        Args:
            results: 所有分析结果
        """
        import pandas as pd

        # 准备汇总数据
        summary_data = []

        for city_id, result in results.items():
            stats = result['statistics']
            row = {
                'city_id': city_id,
                'city_label': result['label'],
                'num_nodes': result['graph'].number_of_nodes(),
                'num_edges': result['graph'].number_of_edges(),
                'mean_importance': stats['mean_importance'],
                'std_importance': stats['std_importance'],
                'max_importance': stats['max_importance'],
                'min_importance': stats['min_importance'],
                'top_1_node': result['sorted_nodes'][0][0] if result['sorted_nodes'] else None,
                'top_1_importance': result['sorted_nodes'][0][1] if result['sorted_nodes'] else None
            }
            summary_data.append(row)

        # 创建DataFrame并保存
        df = pd.DataFrame(summary_data)
        csv_file = self.batch_output_dir / "batch_analysis_summary.csv"
        df.to_csv(csv_file, index=False)

        # 生成HTML报告
        html_file = self.batch_output_dir / "batch_analysis_report.html"
        self.generate_html_report(df, html_file)

        logging.info(f"批量分析报告已生成: {csv_file}")
        logging.info(f"HTML报告已生成: {html_file}")

        # 生成统计摘要
        self.generate_summary_stats(df)

    def generate_html_report(self, df: pd.DataFrame, output_file: Path):
        """
        生成HTML报告

        Args:
            df: 汇总数据DataFrame
            output_file: 输出文件路径
        """
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>批量城市网络顶点纠缠分析报告</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 40px; }}
                h1, h2 {{ color: #2c3e50; }}
                table {{ border-collapse: collapse; width: 100%; margin: 20px 0; }}
                th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
                th {{ background-color: #f2f2f2; }}
                tr:nth-child(even) {{ background-color: #f9f9f9; }}
                .summary {{ background-color: #e8f4f8; padding: 15px; border-radius: 5px; }}
                .stats {{ display: flex; justify-content: space-around; margin: 20px 0; }}
                .stat-box {{ background-color: #f8f9fa; padding: 15px; border-radius: 5px; text-align: center; }}
            </style>
        </head>
        <body>
            <h1>批量城市网络顶点纠缠分析报告</h1>
            <div class="summary">
                <h2>分析概览</h2>
                <p>总共分析了 {len(df)} 个城市的交通网络</p>
                <p>分析完成时间: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            </div>

            <div class="stats">
                <div class="stat-box">
                    <h3>平均节点数</h3>
                    <p>{df['num_nodes'].mean():.1f}</p>
                </div>
                <div class="stat-box">
                    <h3>平均重要性</h3>
                    <p>{df['mean_importance'].mean():.4f}</p>
                </div>
                <div class="stat-box">
                    <h3>最大重要性</h3>
                    <p>{df['max_importance'].max():.4f}</p>
                </div>
            </div>

            <h2>详细结果</h2>
            <table>
                <tr>
                    <th>城市ID</th>
                    <th>城市名称</th>
                    <th>节点数</th>
                    <th>边数</th>
                    <th>平均重要性</th>
                    <th>最大重要性</th>
                    <th>最重要的节点</th>
                </tr>
        """

        for _, row in df.iterrows():
            html_content += f"""
                <tr>
                    <td>{int(row['city_id'])}</td>
                    <td>{row['city_label']}</td>
                    <td>{int(row['num_nodes'])}</td>
                    <td>{int(row['num_edges'])}</td>
                    <td>{row['mean_importance']:.4f}</td>
                    <td>{row['max_importance']:.4f}</td>
                    <td>{int(row['top_1_node']) if pd.notna(row['top_1_node']) else 'N/A'}</td>
                </tr>
            """

        html_content += """
            </table>
        </body>
        </html>
        """

        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(html_content)

    def generate_summary_stats(self, df: pd.DataFrame):
        """
        生成统计摘要

        Args:
            df: 汇总数据DataFrame
        """
        stats_file = self.batch_output_dir / "analysis_statistics.txt"

        with open(stats_file, 'w', encoding='utf-8') as f:
            f.write("批量城市网络顶点纠缠分析统计摘要\n")
            f.write("=" * 50 + "\n\n")

            f.write(f"总城市数: {len(df)}\n")
            f.write(f"平均节点数: {df['num_nodes'].mean():.1f} ± {df['num_nodes'].std():.1f}\n")
            f.write(f"平均边数: {df['num_edges'].mean():.1f} ± {df['num_edges'].std():.1f}\n")
            f.write(f"平均重要性: {df['mean_importance'].mean():.4f} ± {df['mean_importance'].std():.4f}\n")
            f.write(f"重要性最大值: {df['max_importance'].max():.4f}\n")
            f.write(f"重要性最小值: {df['min_importance'].min():.4f}\n\n")

            f.write("Top 10 城市（按平均重要性排序）:\n")
            top_10 = df.nlargest(10, 'mean_importance')[['city_label', 'mean_importance']]
            for _, row in top_10.iterrows():
                f.write(f"  {row['city_label']}: {row['mean_importance']:.4f}\n")

        logging.info(f"统计摘要已生成: {stats_file}")


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description='批量城市网络顶点纠缠分析')
    parser.add_argument('--batch-size', type=int, default=10,
                       help='每批处理的城市场 (默认: 10)')
    parser.add_argument('--max-workers', type=int, default=4,
                       help='最大并行工作线程数 (默认: 4)')
    parser.add_argument('--max-nodes', type=int, default=800,
                       help='最大节点数限制 (默认: 800)')
    parser.add_argument('--cities', nargs='*', type=int,
                       help='指定要分析的城市ID列表 (默认: 全部)')

    args = parser.parse_args()

    # 创建批量分析器
    analyzer = BatchCityAnalyzer(
        max_workers=args.max_workers,
        max_nodes=args.max_nodes
    )

    # 运行分析
    analyzer.run_parallel_analysis(
        city_ids=args.cities,
        batch_size=args.batch_size
    )


if __name__ == "__main__":
    main()
