import pandas as pd
import matplotlib
from pyecharts.charts import Pie
from pyecharts import options as opts

# 设置Matplotlib字体
matplotlib.rcParams['font.family'] = 'Calibri'
matplotlib.rcParams['font.serif'] = 'Calibri'

# 常量定义
INDICATORS = [
    'Density',
    'Average capacity',
    'Average speed limit',
    'Average degree',
    'Clustering coefficient',
    'Efficiency',
    'Average node strength',
    'Pearson degree correlation',
    'Transitivity',
    'Characteristic path length',


]
VALUES = [
    31.8449,
    21.9985,
    19.7534,
    18.3091,
    3.6224,
    1.3301,
    1.2831,
    0.8915,
    0.686,
    0.2812,

]
COLORS = ['#C81E74', '#B31C73', '#A62381', '#9B249C', '#8296E1', '#5089D6','#5089D6','#5089D6','#5089D6','#5089D6']

# 数据整理
df = pd.DataFrame({
    'indicator': INDICATORS,
    'value': VALUES
}).sort_values(by='value', ascending=False)

labels = df['indicator'].tolist()
nums = df['value'].tolist()

# 创建南丁格尔玫瑰图
pie = (
    Pie(init_opts=opts.InitOpts(width='1350px', height='750px'))
    .set_colors(COLORS)
    .add(
        series_name="",
        data_pair=[(label, num) for label, num in zip(labels, nums)],
        radius=["20%", "50%"],
        center=["50%", "75%"],
        rosetype="area"
    )
    .set_series_opts(
        label_opts=opts.LabelOpts(
            is_show=False,
            position="inside",
            font_size=12,
            formatter="{b}:{c}%",
            font_weight="bold",
            color='black'
        )
    )
)

# 输出为HTML
pie.render('figures/南丁格尔玫瑰图.html')