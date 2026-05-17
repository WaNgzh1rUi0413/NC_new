"""
数据处理模块 - 读取和清洗碳排放与GDP数据

该模块负责：
1. 读取Excel文件中的emission和GDP数据
2. 清洗和预处理数据
3. 数据规范化
4. 城市名模糊匹配
"""

import pandas as pd
import numpy as np
import re
from typing import Tuple, Optional, Dict, List


class DataProcessor:
    """数据处理类"""
    
    def __init__(self, file_path: str):
        """
        初始化数据处理器
        
        Args:
            file_path: Excel文件路径
        """
        self.file_path = file_path
        self.emission_df = None
        self.gdp_df = None
        self.matched_df = None
        
    def load_data(self) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """
        加载Excel文件中的数据
        
        Returns:
            (emission_df, gdp_df): 碳排放数据和GDP数据
        """
        xl = pd.ExcelFile(self.file_path)
        
        # 读取碳排放数据
        self.emission_df = pd.read_excel(xl, sheet_name='Emissions')
        
        # 读取GDP数据（跳过第一行作为header）
        self.gdp_df = pd.read_excel(xl, sheet_name='Cities by GDP', header=0)
        self.gdp_df.columns = self.gdp_df.iloc[0]
        self.gdp_df = self.gdp_df[1:].reset_index(drop=True)
        
        return self.emission_df, self.gdp_df
    
    @staticmethod
    def clean_city_name(city_name: str) -> str:
        """
        清理城市名称，去除引用标记等
        
        Args:
            city_name: 原始城市名称
            
        Returns:
            清理后的城市名称
        """
        if pd.isna(city_name):
            return ""
        
        # 去除 [数字] 格式的引用标记
        cleaned = re.sub(r'\[\d+\]', '', str(city_name))
        # 去除空格
        cleaned = cleaned.strip()
        return cleaned
    
    @staticmethod
    def normalize_city_name(city_name: str) -> str:
        """
        标准化城市名称用于匹配
        
        Args:
            city_name: 原始城市名称
            
        Returns:
            标准化后的城市名称
        """
        if pd.isna(city_name) or not city_name:
            return ""
        
        city = str(city_name).lower().strip()
        
        # 去除常见后缀
        suffixes = [
            ' metropolitan area', ' metropolitan region', ' metro area',
            ' area', ' city', ' (metropolitan area)', ' msa'
        ]
        for suffix in suffixes:
            if city.endswith(suffix):
                city = city[:-len(suffix)]
        
        # 替换特殊字符
        city = city.replace("'", "'").replace("'", "'")
        city = city.replace("", "")
        
        # 去除多余空格
        city = ' '.join(city.split())
        
        return city
    
    @staticmethod
    def extract_numeric_value(value_str: str) -> Optional[float]:
        """
        从字符串中提取数值
        
        Args:
            value_str: 包含数值的字符串
            
        Returns:
            数值或None
        """
        if pd.isna(value_str):
            return None
        
        value_str = str(value_str)
        
        # 去除括号中的内容（如年份、引用等）
        value_str = re.sub(r'\([^)]*\)', '', value_str)
        # 去除逗号
        value_str = value_str.replace(',', '')
        
        # 尝试提取数值
        match = re.search(r'[\d.]+', value_str)
        if match:
            try:
                return float(match.group())
            except ValueError:
                return None
        return None
    
    def preprocess_gdp_data(self) -> pd.DataFrame:
        """
        预处理GDP数据
        
        Returns:
            预处理后的GDP数据
        """
        if self.gdp_df is None:
            self.load_data()
        
        # 清理城市名称
        self.gdp_df['City_Clean'] = self.gdp_df['City proper/metropolitan area'].apply(
            self.clean_city_name
        )
        
        # 添加标准化城市名（用于模糊匹配）
        self.gdp_df['City_Normalized'] = self.gdp_df['City proper/metropolitan area'].apply(
            self.normalize_city_name
        )
        
        # 提取GDP数值（十亿美元）
        self.gdp_df['GDP_Billion_USD'] = self.gdp_df['GDP (billion US$)'].apply(
            self.extract_numeric_value
        )
        
        # 提取人口数值
        self.gdp_df['Population'] = self.gdp_df['Population'].apply(
            self.extract_numeric_value
        )
        
        # 计算人均GDP（万美元）
        # GDP单位是十亿美元，人口单位是人
        # 人均GDP = GDP * 10^9 / Population / 10000 = GDP * 100000 / Population
        self.gdp_df['GDP_Per_Capita_USD'] = np.where(
            self.gdp_df['Population'].notna() & (self.gdp_df['Population'] > 0),
            self.gdp_df['GDP_Billion_USD'] * 100000 / self.gdp_df['Population'],
            np.nan
        )
        
        # 保存所有国家的数据（不过滤）
        self.gdp_df_all = self.gdp_df.copy()
        
        return self.gdp_df_all
    
    def preprocess_emission_data(self) -> pd.DataFrame:
        """
        预处理碳排放数据
        
        Returns:
            预处理后的碳排放数据
        """
        if self.emission_df is None:
            self.load_data()
        
        # 清理城市名称
        self.emission_df['City_Clean'] = self.emission_df['City'].apply(
            self.clean_city_name
        )
        
        # 添加标准化城市名（用于模糊匹配）
        self.emission_df['City_Normalized'] = self.emission_df['City'].apply(
            self.normalize_city_name
        )
        
        return self.emission_df
    
    def _build_gdp_lookup(self, gdp_df: pd.DataFrame) -> Dict:
        """
        构建GDP数据查找字典
        
        Args:
            gdp_df: GDP数据
            
        Returns:
            查找字典 {标准化城市名: 数据}
        """
        gdp_dict = {}
        
        for _, row in gdp_df.iterrows():
            city = row['City_Clean']
            city_norm = row['City_Normalized']
            
            if city:
                # 精确匹配key
                gdp_dict[city_norm] = {
                    'City_Original': row['City proper/metropolitan area'],
                    'Country': row['Country/region'],
                    'GDP_Billion_USD': row['GDP_Billion_USD'],
                    'Population': row['Population'],
                    'GDP_Per_Capita_USD': row['GDP_Per_Capita_USD']
                }
                
                # 额外添加每个单词作为key（处理如 "New York" -> "new york", "newyork"）
                words = city_norm.split()
                if len(words) > 1:
                    # 添加无空格版本
                    gdp_dict[city_norm.replace(' ', '')] = gdp_dict[city_norm]
                    # 添加每个单词单独作为key
                    for word in words:
                        if len(word) > 2:  # 忽略太短的词
                            gdp_dict[word] = gdp_dict[city_norm]
        
        return gdp_dict
    
    def match_cities(self) -> pd.DataFrame:
        """
        匹配碳排放数据和GDP数据中的城市（精确+模糊匹配）
        
        Returns:
            匹配后的数据框
        """
        # 预处理数据
        emission_df = self.preprocess_emission_data()
        gdp_df_all = self.preprocess_gdp_data()
        
        # 构建查找字典
        gdp_dict = self._build_gdp_lookup(gdp_df_all)
        
        # 匹配城市
        matched_data = []
        unmatched_cities = []
        
        for _, row in emission_df.iterrows():
            city = row['City_Clean']
            city_norm = row['City_Normalized']
            
            # 尝试精确匹配
            matched = False
            
            # 1. 精确匹配标准化名称
            if city_norm in gdp_dict:
                match_data = gdp_dict[city_norm].copy()
                match_data['City'] = row['City']
                match_data['City_Clean'] = city
                
                # 添加碳排放数据
                od_columns = [col for col in emission_df.columns if 'Normalized carbon emissions' in col]
                for col in od_columns:
                    match_data[col] = row[col]
                
                matched_data.append(match_data)
                matched = True
            
            # 2. 尝试部分匹配（城市名包含关系）
            if not matched:
                for gdp_city_norm, gdp_data in gdp_dict.items():
                    # 检查emission城市名是否包含gdp城市名，或反之
                    if (len(gdp_city_norm) > 3 and 
                        (gdp_city_norm in city_norm or city_norm in gdp_city_norm)):
                        match_data = gdp_data.copy()
                        match_data['City'] = row['City']
                        match_data['City_Clean'] = city
                        
                        od_columns = [col for col in emission_df.columns if 'Normalized carbon emissions' in col]
                        for col in od_columns:
                            match_data[col] = row[col]
                        
                        matched_data.append(match_data)
                        matched = True
                        break
            
            if not matched:
                unmatched_cities.append(city)
        
        self.matched_df = pd.DataFrame(matched_data)
        
        # 去除重复匹配（保留第一个）
        self.matched_df = self.matched_df.drop_duplicates(subset=['City'], keep='first')
        
        # 打印匹配统计
        print(f"匹配成功: {len(self.matched_df)} 个城市")
        print(f"未匹配: {len(unmatched_cities)} 个城市")
        if unmatched_cities[:15]:
            print(f"未匹配城市列表: {unmatched_cities[:15]}...")
        
        return self.matched_df
    
    def calculate_od_sensitivity(self) -> pd.DataFrame:
        """
        计算城市对OD强度的敏感性（碳排放增长率）
        
        Returns:
            包含敏感性数据的DataFrame
        """
        if self.matched_df is None:
            self.match_cities()
        
        # 计算从1OD到10OD的碳排放增长率
        # 敏感性 = (碳排放_10OD - 碳排放_1OD) / 碳排放_1OD
        self.matched_df['Emission_Growth_Rate'] = (
            self.matched_df['Normalized carbon emissions_10OD'] - 
            self.matched_df['Normalized carbon emissions_OD']
        ) / self.matched_df['Normalized carbon emissions_OD']
        
        # 计算每个OD级别的边际增长
        od_cols = [f'Normalized carbon emissions_{i}OD' for i in range(1, 11)]
        
        # 计算平均边际增长率
        marginal_growth = []
        for i in range(1, 10):
            col_current = f'Normalized carbon emissions_{i}OD'
            col_next = f'Normalized carbon emissions_{i+1}OD'
            if col_current in self.matched_df.columns and col_next in self.matched_df.columns:
                marginal = (self.matched_df[col_next] - self.matched_df[col_current]) / self.matched_df[col_current]
                marginal_growth.append(marginal)
        
        if marginal_growth:
            self.matched_df['Avg_Marginal_Growth'] = pd.concat(marginal_growth, axis=1).mean(axis=1)
        
        return self.matched_df


def main():
    """测试函数"""
    file_path = 'E:/PycharmProjects/NC_new/correlation_with_economy/data/emission_economy.xlsx'
    processor = DataProcessor(file_path)
    
    # 加载数据
    emission_df, gdp_df = processor.load_data()
    print(f"Emission data shape: {emission_df.shape}")
    print(f"GDP data shape: {gdp_df.shape}")
    
    # 预处理并匹配
    matched_df = processor.match_cities()
    print(f"\n匹配到的城市样本:")
    print(matched_df[['City', 'Country', 'GDP_Billion_USD', 'Population', 'GDP_Per_Capita_USD']].head(10))
    
    # 计算敏感性
    result_df = processor.calculate_od_sensitivity()
    print("\n含敏感性分析:")
    print(result_df[['City', 'Country', 'GDP_Per_Capita_USD', 'Emission_Growth_Rate', 'Avg_Marginal_Growth']].head(10))


if __name__ == '__main__':
    main()
