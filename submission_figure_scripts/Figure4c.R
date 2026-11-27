invisible(Sys.setlocale("LC_CTYPE", ".UTF-8"))
figure_script_arg <- grep("^--file=", commandArgs(FALSE), value=TRUE)[1]
figure_library <- file.path(dirname(normalizePath(sub("^--file=", "", figure_script_arg), winslash="/", mustWork=TRUE)), "r_library")
.libPaths(c(figure_library, .libPaths()))
library(ggplot2)
library(ggprism)
library(gghalves)
library(readxl)
library(dplyr)
library(tidyr)

find_script_dir <- function() {
  script_file <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1])
  if (!is.na(script_file) && nzchar(script_file)) {
    return(dirname(normalizePath(script_file, winslash = "/", mustWork = FALSE)))
  }

  source_files <- vapply(sys.frames(), function(frame) {
    if (!is.null(frame$ofile)) frame$ofile else NA_character_
  }, character(1))
  source_file <- tail(na.omit(source_files), 1)
  if (length(source_file) && nzchar(source_file)) {
    return(dirname(normalizePath(source_file, winslash = "/", mustWork = FALSE)))
  }

  normalizePath(getwd(), winslash = "/", mustWork = FALSE)
}

script_dir <- find_script_dir()
project_root <- if (basename(script_dir) %in% c("visualizers", "submission_figure_scripts")) {
  dirname(script_dir)
} else {
  script_dir
}

data_path <- normalizePath(
  file.path(project_root, "data", "数据_0307.xlsx"),
  winslash = "/",
  mustWork = FALSE
)

out_dir <- file.path(project_root, "figures", "submission_check", "Figure4c")
dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)

continent_levels <- c("North America", "Europe", "Asia")
od_columns <- c(
  "Normalized carbon emissions_OD",
  paste0("Normalized carbon emissions_", 2:10, "OD")
)
names(od_columns) <- paste0("OD", 1:10)

plotdata_conti <- read_excel(data_path, sheet = "Sheet3") %>%
  select(Continent, all_of(od_columns)) %>%
  pivot_longer(
    cols = all_of(names(od_columns)),
    names_to = "OD",
    values_to = "Carbonemissions"
  ) %>%
  mutate(
    Carbonemissions = as.numeric(Carbonemissions),
    OD_Multiplier = as.integer(sub("OD", "", OD)),
    OD_Label = factor(paste0(OD_Multiplier, "OD"), levels = paste0(1:10, "OD"))
  ) %>%
  filter(Continent %in% continent_levels, !is.na(Carbonemissions))

plotdata_conti$Continent <- factor(plotdata_conti$Continent, levels = continent_levels)

continent_colors <- c(
  Asia = "#A296C9",
  Europe = "#96B6D7",
  `North America` = "#687AA9"
)
continent_offsets <- c(
  `North America` = -0.36,
  Europe = 0,
  Asia = 0.36
)

plotdata_conti <- plotdata_conti %>%
  mutate(
    x_pos = OD_Multiplier + continent_offsets[as.character(Continent)]
  )

trend_centers <- plotdata_conti %>%
  group_by(Continent, OD_Multiplier) %>%
  summarise(
    center_emissions = median(Carbonemissions, na.rm = TRUE),
    .groups = "drop"
  ) %>%
  mutate(
    x_pos = OD_Multiplier + continent_offsets[as.character(Continent)]
  )

y_min <- floor(min(plotdata_conti$Carbonemissions) / 0.05) * 0.05
y_max <- floor(max(plotdata_conti$Carbonemissions) / 0.05) * 0.05 + 0.05
y_span <- y_max - y_min

pairwise_specs <- tibble::tribble(
  ~group1, ~group2, ~level,
  "North America", "Europe", 1,
  "Europe", "Asia", 2,
  "North America", "Asia", 3
)

pairwise_tests <- tidyr::crossing(
  OD_Multiplier = 1:10,
  pairwise_specs
) %>%
  rowwise() %>%
  mutate(
    OD_Label = factor(paste0(OD_Multiplier, "OD"), levels = levels(plotdata_conti$OD_Label)),
    p_value = t.test(
      Carbonemissions ~ Continent,
      data = plotdata_conti %>%
        filter(OD_Label == .env$OD_Label, Continent %in% c(group1, group2))
    )$p.value,
    label = if_else(p_value < 0.05, "**", "ns"),
    x_start = OD_Multiplier + continent_offsets[group1],
    x_end = OD_Multiplier + continent_offsets[group2],
    y = y_max + y_span * (0.025 + 0.065 * level),
    y_tip = y - y_span * 0.024,
    label_y = y + y_span * if_else(label == "ns", 0.046, 0.026),
    label_x = (x_start + x_end) / 2,
    label_size = if_else(label == "**", 7.0, 4.0)
  ) %>%
  ungroup()

y_plot_max <- max(pairwise_tests$label_y) + y_span * 0.02

base_theme <- theme_prism(base_size = 27) +
  theme(
    text = element_text(family = "Arial", color = "black", face = "plain"),
    panel.grid = element_blank(),
    panel.background = element_rect(fill = "transparent", color = NA),
    plot.background = element_rect(fill = "transparent", color = NA),
    legend.background = element_rect(fill = "transparent", color = NA),
    axis.line = element_line(linewidth = 1.125, color = "black"),
    axis.ticks = element_line(linewidth = 0.975, color = "black"),
    axis.ticks.length = unit(3, "pt")
  )

p <- ggplot(plotdata_conti, aes(x = x_pos, y = Carbonemissions)) +
  geom_half_violin(
    aes(fill = Continent, color = Continent, group = interaction(OD_Label, Continent)),
    side = "r",
    position = position_nudge(x = 0.02, y = 0),
    alpha = 0.45,
    trim = FALSE,
    width = 0.64,
    linewidth = 0.45,
    show.legend = FALSE
  ) +
  geom_point(
    aes(color = Continent),
    position = position_jitter(width = 0.02, height = 0, seed = 2026),
    size = 2.9,
    alpha = 0.82,
    shape = 16,
    show.legend = TRUE
  ) +
  geom_boxplot(
    aes(color = Continent, group = interaction(OD_Label, Continent)),
    width = 0.055,
    outlier.shape = NA,
    fill = "white",
    alpha = 0.82,
    linewidth = 0.38,
    fatten = 1.2,
    show.legend = FALSE
  ) +
  geom_line(
    data = trend_centers,
    aes(x = x_pos, y = center_emissions, color = Continent, group = Continent),
    inherit.aes = FALSE,
    linetype = "22",
    linewidth = 1.125,
    show.legend = FALSE
  ) +
  geom_segment(
    data = pairwise_tests,
    aes(x = x_start, xend = x_end, y = y, yend = y),
    inherit.aes = FALSE,
    color = "black",
    linewidth = 0.5
  ) +
  geom_segment(
    data = pairwise_tests,
    aes(x = x_start, xend = x_start, y = y, yend = y_tip),
    inherit.aes = FALSE,
    color = "black",
    linewidth = 0.5
  ) +
  geom_segment(
    data = pairwise_tests,
    aes(x = x_end, xend = x_end, y = y, yend = y_tip),
    inherit.aes = FALSE,
    color = "black",
    linewidth = 0.5
  ) +
  geom_text(
    data = pairwise_tests,
    aes(x = label_x, y = label_y, label = label, size = label_size),
    inherit.aes = FALSE,
    family = "Arial",
    fontface = "plain",
    color = "black"
  ) +
  scale_size_identity() +
  scale_fill_manual(values = continent_colors, guide = "none") +
  scale_color_manual(values = continent_colors, name = NULL) +
  guides(
    color = guide_legend(
      override.aes = list(
        shape = 16,
        size = 5.5,
        alpha = 1,
        fill = NA,
        linetype = 0,
        linewidth = 0
      )
    )
  ) +
  scale_x_continuous(
    breaks = 1:10,
    labels = paste0(1:10, "OD"),
    expand = expansion(mult = c(0.01, 0.01))
  ) +
  scale_y_continuous(
    breaks = seq(y_min, y_max, 0.05),
    labels = function(x) sprintf("%.2f", x),
    expand = expansion(mult = c(0, 0.04))
  ) +
  labs(x = NULL, y = "Normalized emissions") +
  base_theme +
  theme(
    legend.position = "top",
    legend.box.margin = margin(t = 36, r = 0, b = -28, l = 0),
    legend.title = element_blank(),
    legend.text = element_text(size = 21, color = "black", face = "plain"),
    axis.text.x = element_text(size = 15.6, color = "black", face = "plain"),
    axis.text.y = element_text(size = 18, color = "black", face = "plain"),
    axis.title.x = element_blank(),
    axis.title.y = element_text(size = 19.2, color = "black", face = "plain", margin = margin(r = 10)),
    plot.margin = margin(18, 16, 18, 14)
  ) +
  coord_cartesian(ylim = c(y_min, y_plot_max), clip = "on")

ggsave(
  filename = file.path(out_dir, "carbon_emission_violin_1x10.svg"),
  plot = p,
  device = "svg",
  width = 18,
  height = 5.8,
  dpi = 300,
  bg = "transparent"
)

if (!requireNamespace("ragg", quietly = TRUE)) stop("Missing R package: ragg")
ggsave(file.path(out_dir, "Figure4c.png"), plot=p, device=ragg::agg_png, width=18, height=6.8, dpi=180, bg="white")
