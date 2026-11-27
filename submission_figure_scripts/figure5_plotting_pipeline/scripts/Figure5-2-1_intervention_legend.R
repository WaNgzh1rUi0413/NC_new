# 图 5-2-1：四类道路干预的共享图例。
# 本脚本仅生成图例，不包含图 5-2-2 折线图或图 5-2-3 城市矩阵。

script_arg <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
script_dir <- if (file.exists(file.path(getwd(), "Figure5-2_common.R"))) {
  getwd()
} else if (length(script_arg)) {
  dirname(normalizePath(sub("^--file=", "", script_arg[1]), winslash = "/", mustWork = TRUE))
} else {
  normalizePath(getwd(), winslash = "/", mustWork = TRUE)
}
source(file.path(script_dir, "Figure5-2_common.R"), chdir = TRUE)

legend_df <- data.frame(
  strategy = factor(strategy_levels, levels = strategy_levels),
  x = c(0.0, 2.25, 4.85, 6.45)
)

legend_plot <- ggplot(legend_df) +
  geom_rect(
    aes(xmin = x, xmax = x + 0.36, ymin = 0.34, ymax = 0.66, fill = strategy),
    linewidth = 0
  ) +
  geom_text(
    aes(x = x + 0.49, y = 0.5, label = strategy),
    hjust = 0,
    vjust = 0.5,
    family = "Arial",
    size = 2.8,
    colour = "#111111"
  ) +
  scale_fill_manual(values = strategy_colors, drop = FALSE) +
  coord_cartesian(xlim = c(-0.08, 8.45), ylim = c(0.2, 0.8), expand = FALSE, clip = "off") +
  guides(fill = "none") +
  theme_void(base_family = "Arial")

save_component(legend_plot, "Figure5-2-1_intervention_legend", 165, 11)
cat("Wrote Figure 5-2-1 legend to: ", output_dir, "\n", sep = "")
