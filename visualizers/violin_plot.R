library(ggplot2)
library(ggdist)   # 提供 geom_half_violin
library(ggprism)
library(gghalves)

out_dir <- if (dir.exists("figures")) {
  "figures"
} else if (dir.exists(file.path("..", "figures"))) {
  file.path("..", "figures")
} else {
  dir.create("figures", recursive = TRUE, showWarnings = FALSE)
  "figures"
}

# 假设你的数据是 plotdata_conti，字段有 Continent, Carbonemissions
mytheme <- theme_prism(base_size = 18) + 
  theme(
    panel.grid = element_blank(),
    panel.background = element_blank(),
    axis.line = element_line(size = 1),
    axis.ticks = element_line(size = 1)
  )


p <- ggplot(plotdata_conti, aes(x = Continent, y = Carbonemissions)) +
  
  # 半小提琴图（右侧）
  geom_half_violin(
    aes(fill = Continent, color = Continent),
    side = "r",                  # 小提琴显示在右侧
    position = position_nudge(x = .25, y = 0), 
    alpha = 1,
    trim = FALSE,
    linewidth = 1.5 
  ) +
  
  # 箱线图（中间，半透明）
  geom_boxplot(
    aes(fill = Continent),
    width = 0.12,
    outlier.shape = NA,
    alpha = 0.5,
    position = position_nudge(x = .1, y = 0),
    linewidth = 1.5 
  ) +
  
  # 点图（展示单个观测值）
  geom_dotplot(
    binaxis = "y",
    binwidth = 0.0005,          # 根据数据调整点密度
    stackdir = "down",          # 点堆叠在下方
    dotsize = 0.01,
    fill = '#A7A6A6',
    color = "transparent"
  ) +
  
  # 自定义颜色
  scale_fill_manual(values = c("#A7CEE2", "#24B99A", "#CCBE93"), guide = "none") +
  scale_color_manual(values = c("#A7CEE2", "#24B99A", "#CCBE93"), guide = "none") +
  
  # y 轴范围
  scale_y_continuous(
    limits = c(0, 0.32),
    breaks = seq(0, 0.3, 0.05),
    minor_breaks = seq(0, 0.3, 0.025)
  )+

  
  # 标签
  labs(x = NULL, y = "Normalized Carbon Emissions") +
  
  # 主题
  mytheme +
  theme(
    axis.line.y = element_blank(),
    axis.ticks.y = element_blank(),
    axis.text.x  = element_text(size = 30),
    axis.text.y  = element_text(size = 40),
    axis.title.y = element_text(size = 42),
    axis.title.x = element_text(size = 42),
  )+
  coord_flip()

ggsave(
  filename = file.path(out_dir, "carbon_emission_violin.svg"),
  plot = p,                                 
  device = "svg",              
  width = 20,
  height = 10,
  dpi = 300                                 
)

