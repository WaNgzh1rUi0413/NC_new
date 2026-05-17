from pyecharts.charts import Map
from pyecharts import options as opts

# 创建世界地图
world_map = Map(init_opts=opts.InitOpts(width="1200px", height="600px"))

# 数据准备：国家名称和对应的城市数量
data = [
    ("China", 40),  # 中国
    ("South Korea", 2),  # 韩国
    ("Japan", 2),  # 日本
    ("Singapore", 1),  # 新加坡
    ("Philippines", 1),  # 菲律宾
    ("Thailand", 1),  # 泰国
    ("Iran", 1),  # 伊朗
    ("India", 1),  # 印度
    ("United Arab Emirates", 1),  # 阿联酋
    ("United Kingdom", 2),  # 英国
    ("Poland", 1),  # 波兰
    ("Denmark", 1),  # 丹麦
    ("Germany", 1),  # 德国
    ("Russia", 1),  # 俄罗斯
    ("France", 1),  # 法国
    ("Netherlands", 1),  # 荷兰
    ("Portugal", 1),  # 葡萄牙
    ("Sweden", 1),  # 瑞典
    ("Switzerland", 2),  # 瑞士
    ("Spain", 1),  # 西班牙
    ("Greece", 1),  # 希腊
    ("Italy", 1),  # 意大利
    ("Canada", 2),  # 加拿大
    ("United States", 18),  # 美国
    ("Australia", 2),  # 澳大利亚
    ("New Zealand", 1)  # 新西兰
]

# 添加地图数据
world_map.add(
    series_name="",
    data_pair=data,
    maptype="world",
    is_map_symbol_show=False,
    label_opts=opts.LabelOpts(is_show=False, color="black", font_size=10),  # 显示国家名称
    itemstyle_opts=opts.ItemStyleOpts(border_color="black", border_width=1, area_color="#f5f5f5")  # 设置国家边框颜色
)

# 设置视觉映射（颜色深浅表示城市数量）
world_map.set_global_opts(
    title_opts=opts.TitleOpts(title="Distribution of 90 cities worldwide", pos_left="center"),
    visualmap_opts=opts.VisualMapOpts(
        min_=0,
        max_=40,  # 根据数据范围调整
        range_color=["#ffe4e1", "#ff7f50", "#ff4500"],  # 从浅到深的颜色
        orient="horizontal",
        pos_left="center",
        pos_bottom="10%"
    )
)

# 渲染地图为 HTML 文件
world_map.render("global_city_distribution_map.html")