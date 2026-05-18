import os
import pandas as pd
import matplotlib
import matplotlib.pyplot as plt
import numpy as np
from pyecharts.charts import Pie
from pyecharts import options as opts

# 设置Matplotlib字体
matplotlib.rcParams['font.family'] = 'Calibri'
matplotlib.rcParams['font.serif'] = 'Calibri'

# 常量定义
KIND = '10OD'
SHAP_VALUES_CSV = os.path.join('output', f'shap_values_{KIND}.csv')
COLORS = ['#C81E74', '#B31C73', '#A62381', '#9B249C', '#8296E1', '#5089D6', '#5089D6', '#5089D6', '#5089D6', '#5089D6']

if not os.path.exists(SHAP_VALUES_CSV):
    raise FileNotFoundError(f"Missing SHAP values file: {SHAP_VALUES_CSV}")

shap_df = pd.read_csv(SHAP_VALUES_CSV)
shap_df = shap_df[['feature', 'mean_abs_shap']].rename(
    columns={'feature': 'indicator', 'mean_abs_shap': 'value'}
)
total = shap_df['value'].sum()
if total > 0:
    shap_df['value'] = shap_df['value'] / total * 100
df = shap_df.sort_values(by='value', ascending=False)

labels = df['indicator'].tolist()
nums = df['value'].tolist()

# 创建南丁格尔玫瑰图
colors = (COLORS * ((len(labels) - 1) // len(COLORS) + 1))[:len(labels)]
pie = (
    Pie(init_opts=opts.InitOpts(width='1350px', height='750px'))
    .set_colors(colors)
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
os.makedirs('figures', exist_ok=True)
html_path = os.path.join('figures', '南丁格尔玫瑰图.html')
pie.render(html_path)

# 输出为SVG（matplotlib极坐标玫瑰图）
svg_path = os.path.join('figures', '南丁格尔玫瑰图.svg')
angles = np.linspace(0, 2 * np.pi, len(nums), endpoint=False)
width = 2 * np.pi / max(len(nums), 1)

fig, ax = plt.subplots(figsize=(13.5, 7.5), subplot_kw={'projection': 'polar'})
fig.patch.set_alpha(0)
ax.set_facecolor('none')
ax.spines['polar'].set_visible(False)
ax.grid(False)
ax.set_theta_zero_location('N')
ax.set_theta_direction(-1)
inner_radius = max(nums) * 0.25
ax.bar(angles, nums, width=width, bottom=inner_radius, color=colors, alpha=0.9)
label_offset = max(nums) * 0.08
for angle, value in zip(angles, nums):
    ax.text(
        angle,
        inner_radius + value + label_offset,
        f"{value:.1f}%",
        ha='center',
        va='center',
        fontsize=30,
        fontfamily='Calibri'
    )
ax.set_xticks([])
ax.set_yticks([])
ax.set_ylim(0, inner_radius + max(nums) * 1.15)
fig.savefig(svg_path, format='svg', bbox_inches='tight', transparent=True)
plt.close(fig)