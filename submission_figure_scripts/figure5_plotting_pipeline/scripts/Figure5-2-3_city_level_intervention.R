# 图 5-2-3：City-level intervention 城市矩阵及右侧 10 个城市标注。
# 本脚本仅生成右侧矩阵，不包含图 5-2-2 全球干预占比折线图。

suppressPackageStartupMessages(library(patchwork))

script_arg <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
script_dir <- if (file.exists(file.path(getwd(), "Figure5-2_common.R"))) {
  getwd()
} else if (length(script_arg)) {
  dirname(normalizePath(sub("^--file=", "", script_arg[1]), winslash = "/", mustWork = TRUE))
} else {
  normalizePath(getwd(), winslash = "/", mustWork = TRUE)
}
source(file.path(script_dir, "Figure5-2_common.R"), chdir = TRUE)

label_plot <- ggplot(top10_common, aes(y = y_plot)) +
  geom_point(
    aes(x = 0.01),
    shape = 21,
    size = 1.45,
    stroke = 0.35,
    colour = "#2E2E2E",
    fill = "white"
  ) +
  geom_segment(
    aes(x = 0.035, xend = 0.14, y = y_plot, yend = label_y),
    linewidth = 0.25,
    colour = "#666666"
  ) +
  geom_text(
    aes(x = 0.17, y = label_y, label = label),
    hjust = 0,
    family = "Arial",
    size = 1.95,
    colour = "#222222"
  ) +
  scale_x_continuous(breaks = NULL, limits = c(0, 1.02), expand = c(0, 0)) +
  scale_y_continuous(breaks = NULL, limits = c(0.5, 104.5), expand = c(0, 0)) +
  coord_cartesian(clip = "off") +
  theme_void(base_family = "Arial", base_size = 7.5) +
  theme(
    panel.background = element_rect(fill = "transparent", colour = NA),
    plot.background = element_rect(fill = "transparent", colour = NA),
    plot.margin = margin(1.5, 0, 7.3, 0.8)
  )

heatmap_plot <- ggplot(strategy_map, aes(x = OD, y = y_plot, fill = strategy)) +
  geom_tile(width = 0.96, height = 0.98) +
  scale_fill_manual(values = strategy_colors, drop = FALSE) +
  scale_x_continuous(
    breaks = 1:10,
    labels = paste0(1:10, "\u00d7"),
    limits = c(0.5, 10.5),
    expand = c(0, 0)
  ) +
  scale_y_continuous(breaks = NULL, limits = c(0.5, 104.5), expand = c(0, 0)) +
  labs(
    title = "City-level interventions transition",
    x = "OD-demand intensity",
    y = NULL,
    fill = NULL
  ) +
  guides(fill = "none") +
  coord_cartesian(clip = "off") +
  theme_classic(base_size = 7.5, base_family = "Arial") +
  theme(
    axis.line = element_line(linewidth = 0.35, colour = "black"),
    axis.ticks.x = element_line(linewidth = 0.32, colour = "black"),
    axis.ticks.y = element_blank(),
    axis.text.x = element_text(size = 9.5, colour = "black"),
    axis.title = element_text(size = 10.0, colour = "black"),
    plot.title = element_text(size = 9.0, face = "bold", hjust = 0),
    panel.background = element_rect(fill = "transparent", colour = NA),
    plot.background = element_rect(fill = "transparent", colour = NA),
    plot.margin = margin(1.5, 0, 1.5, 1.5)
  )

city_level_plot <- wrap_plots(heatmap_plot, label_plot, nrow = 1, widths = c(0.76, 0.24)) &
  theme(plot.background = element_rect(fill = "transparent", colour = NA))
save_component(city_level_plot, "Figure5-2-3_city_level_intervention", 230, 68)
cat("Wrote Figure 5-2-3 only to: ", output_dir, "\n", sep = "")
