# 加载必要库
library(tidyverse)
library(showtext)  # 解决字体显示问题（建议）
library(stringr)

out_dir <- if (dir.exists("figures")) {
  "figures"
} else if (dir.exists(file.path("..", "figures"))) {
  file.path("..", "figures")
} else {
  dir.create("figures", recursive = TRUE, showWarnings = FALSE)
  "figures"
}

# 使用系统字体 Calibri
font_add("Calibri", "C:/Windows/Fonts/calibri.ttf")  # Windows 字体路径
showtext_auto()  # 启用自动字体渲染

# 假设你的数据在 data.csv 中
data <- global_emissions
data$Continent <- str_trim(as.character(data$Continent))
# 为每个城市分配唯一 ID（顺序号）
data$id <- seq(1, nrow(data))

# 计算标签信息
label_data <- data
number_of_bar <- nrow(label_data)
angle <- 90 - 360 * (label_data$id - 0.5) / number_of_bar
label_data$hjust <- ifelse(angle < -90, 1, 0)
label_data$angle <- ifelse(angle < -90, angle + 180, angle)

# 绘制极坐标条形图
p <- ggplot(data, aes(x = as.factor(id), y = emissions, fill = Continent)) +
  geom_bar(stat = "identity", alpha = 0.7) +
  ylim(-0.25, max(data$emissions) * 1.3) +
  coord_polar(start = 0) +
  theme_minimal(base_family = "Calibri") +  # 设置基础字体为 Calibri
  theme(
    axis.text = element_blank(),
    axis.title = element_blank(),
    panel.grid = element_blank(),
    plot.margin = unit(rep(-1, 4), "cm"),
    legend.text = element_text(family = "Calibri"),
    legend.title = element_text(family = "Calibri", face = "bold")
  ) +
  geom_text(
    data = label_data,
    aes(
      x = id,
      y = emissions + max(data$emissions) * 0.05,
      label = City,
      hjust = hjust
    ),
    family = "Calibri",
    color = "black",
    fontface = "bold",
    alpha = 0.7,
    size = 3.5,
    angle = label_data$angle,
    inherit.aes = FALSE
  ) +
  scale_fill_manual(
    values = c(
      "Asia" = "#A7CEE2",
      "Europe" = "#24B99A",
      "North America" = "#CCBE93"
    )
  ) +
  labs(fill = "Continent")

# 保存图像
ggsave(
  filename = file.path(out_dir, "global_emissions_polar.svg"),
  plot = p,
  device = "svg",
  width = 10,
  height = 10,
  dpi = 300
)
