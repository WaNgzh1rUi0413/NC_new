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

# 假设你的数据为 bubble_plot
data <- bubble_plot

# 转换为数值型 & 绘图
data %>%
  mutate(
    `Average speed limit`   = as.numeric(`Average speed limit`),
    `Average capacity`       = as.numeric(`Average capacity`),
    `Normalized carbon emissions`  = as.numeric(`Normalized carbon emissions`)
  ) %>%
  arrange(desc(`Normalized carbon emissions`)) %>%
  mutate(country = factor(City, City)) %>%
  ggplot(aes(
    x     = `Average speed limit`,
    y     = `Average capacity`,
    size  = `Normalized carbon emissions`,
    color = Cluster
  )) +
  geom_point(alpha = 1, show.legend = FALSE) +   # 不显示图例
  scale_size(
    range = c(1.4, 19),
    name  = "Normalized carbon emissions"
  ) +
  scale_color_manual(values = c(
    "resilient"         = "#ADE7A8",
    "sensitive"  = "#FBD9BD"
  )) +
  # 自动调整刻度数量，避免每个刻度都显示
  scale_x_continuous(
    breaks = scales::pretty_breaks(n = 3)
  ) +
  scale_y_continuous(
    breaks = scales::pretty_breaks(n = 3)
  ) +
  labs(
    x = "Average speed limit",
    y = "Average capacity"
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

# 保存高清图像
ggsave(file.path(out_dir, "bubble_plot_ac_as_nc.svg"), width = 10, height = 9, dpi = 600, device = "svg")
