# 加载必要包
library(tidyverse)
library(hrbrthemes)
library(viridis)
library(gridExtra)
library(ggrepel)
library(plotly)
library(grid)

out_dir <- if (dir.exists("figures")) {
  "figures"
} else if (dir.exists(file.path("..", "figures"))) {
  file.path("..", "figures")
} else {
  dir.create("figures", recursive = TRUE, showWarnings = FALSE)
  "figures"
}

# 数据准备
data <- bubble_plot

# 将数值列转换为数值型，避免离散型错误
data <- data %>%
  mutate(
    `Average speed limit`      = as.numeric(`Average speed limit`),
    `Normalized carbon emissions` = as.numeric(`Normalized carbon emissions`)
  )

# 绘图
p <- data %>%
  mutate(country = factor(City, City)) %>%
  ggplot(aes(
    x     = `Average speed limit`,
    y     = `Normalized carbon emissions`,
    color = `Cluster`
  )) +
  geom_point(size = 10, alpha = 1, show.legend = FALSE) +  # 固定大小
  scale_color_manual(values = c(
    "resilient"        = "#ADE7A8",
    "sensitive" = "#FBD9BD"
  )) +
  # 自动调整坐标轴刻度数量，避免显示过密
  scale_x_continuous(breaks = scales::pretty_breaks(n = 3)) +
  scale_y_continuous(breaks = scales::pretty_breaks(n = 5)) +
  labs(
    x = "Average speed limit",
    y = "Normalized carbon emissions",
    color = "Cluster"
  ) +
  theme_minimal(base_size = 14) +
  theme(
    legend.position       = "bottom",
    panel.grid.major      = element_blank(),
    panel.grid.minor      = element_blank(),
    axis.line             = element_line(color = "black", size = 1.5),
    axis.ticks            = element_line(color = "black", size = 1.5),
    axis.ticks.length     = unit(0.2, "cm"),
    axis.title.x          = element_text(size = 50),
    axis.title.y          = element_text(size = 50),
    axis.text.x           = element_text(color = "black", size = 35),
    axis.text.y           = element_text(color = "black", size = 35),
    legend.title          = element_text(size = 50),
    legend.text           = element_text(size = 50)
  )

# 保存高分辨率图像
ggsave(file.path(out_dir, "bubble_plot_AS_NC.svg"), plot = p, width = 10, height = 9, dpi = 600, device = "svg")
