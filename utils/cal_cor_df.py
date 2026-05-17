import pandas as pd
data = pd.read_excel('data/数据_1114.xlsx',sheet_name='Sheet1')
FEATURE_COLUMNS = [
        'Average degree',
        'Clustering coefficient',
        'Transitivity',
        'Pearson degree correlation',
        'Characteristic path length',
        'Density',
        'Average node strength',
        'Efficiency',
        'Average capacity',
        'Average speed limit',

    ]
ferures = data[FEATURE_COLUMNS]

import pandas as pd
from scipy.stats import pearsonr


def correlation_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """
    计算DataFrame中各列之间的皮尔逊相关系数与p值，并返回长格式DataFrame。

    参数：
        df: pd.DataFrame —— 输入数据，每列为一个特征。

    返回：
        result_df: pd.DataFrame —— 包含 Feature_1, Feature_2, Correlation, P_Value 四列。
    """
    results = []
    cols = df.columns
    n = len(cols)

    for i in range(n):
        for j in range(n):  # i开始，避免重复和自相关
            feature_1 = cols[i]
            feature_2 = cols[j]

            corr, p_value = pearsonr(df[feature_1], df[feature_2])
            results.append({
                "Feature_1": feature_1,
                "Feature_2": feature_2,
                "Correlation": corr,
                "P_Value": p_value
            })

    result_df = pd.DataFrame(results)
    return result_df

result = correlation_matrix(ferures)
result.to_excel('output/coor_df.xlsx',index=False)