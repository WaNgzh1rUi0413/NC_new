# 图 5-2-2：Global intervention share 折线图。
# 本脚本仅生成左侧折线图，不包含图 5-2-3 城市级干预矩阵。

script_arg <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
script_dir <- if (file.exists(file.path(getwd(), "Figure5-2_common.R"))) {
  getwd()
} else if (length(script_arg)) {
  dirname(normalizePath(sub("^--file=", "", script_arg[1]), winslash = "/", mustWork = TRUE))
} else {
  normalizePath(getwd(), winslash = "/", mustWork = TRUE)
}
source(file.path(script_dir, "Figure5-2_common.R"), chdir = TRUE)

share_plot <- ggplot(
  strategy_share,
  aes(x = OD, y = percent, colour = strategy, group = strategy)
) +
  geom_vline(xintercept = 5, linewidth = 0.35, linetype = "22", colour = "#8A8A8A") +
  geom_line(
    data = strategy_share %>% filter(!strategy %in% c("Average degree", "Speed limit")),
    linewidth = 0.55,
    alpha = 0.82,
    lineend = "round"
  ) +
  geom_point(
    data = strategy_share %>% filter(!strategy %in% c("Average degree", "Speed limit")),
    size = 1.45,
    alpha = 0.88
  ) +
  geom_line(
    data = strategy_share %>% filter(strategy %in% c("Average degree", "Speed limit")),
    linewidth = 0.95,
    lineend = "round"
  ) +
  geom_point(
    data = strategy_share %>% filter(strategy %in% c("Average degree", "Speed limit")),
    size = 1.8
  ) +
  annotate(
    "text",
    x = 5.18,
    y = 94,
    label = "Intervention\ncrossover",
    hjust = 0,
    vjust = 1,
    family = "Arial",
    size = 2.25,
    lineheight = 0.9,
    colour = "#5F5F5F"
  ) +
  scale_colour_manual(values = strategy_colors, drop = FALSE) +
  scale_x_continuous(
    breaks = 1:10,
    labels = paste0(1:10, "\u00d7"),
    limits = c(0.8, 10.2),
    expand = c(0, 0)
  ) +
  scale_y_continuous(
    breaks = c(0, 25, 50, 75, 100),
    limits = c(0, 100),
    expand = c(0, 0)
  ) +
  labs(
    title = "Global interventions transition",
    x = "OD-demand intensity",
    y = "Share of cities (%)",
    colour = NULL
  ) +
  guides(colour = "none") +
  theme_classic(base_size = 7.5, base_family = "Arial") +
  theme(
    axis.line = element_line(linewidth = 0.35, colour = "black"),
    axis.ticks = element_line(linewidth = 0.32, colour = "black"),
    axis.text = element_text(size = 9.5, colour = "black"),
    axis.title = element_text(size = 10.0, colour = "black"),
    plot.title = element_text(size = 9.0, face = "bold", hjust = 0),
    panel.background = element_rect(fill = "transparent", colour = NA),
    plot.background = element_rect(fill = "transparent", colour = NA),
    plot.margin = margin(1.5, 4.5, 1.5, 3.5)
  )

save_component(share_plot, "Figure5-2-2_global_intervention_share", 96, 68)
cat("Wrote Figure 5-2-2 only to: ", output_dir, "\n", sep = "")
