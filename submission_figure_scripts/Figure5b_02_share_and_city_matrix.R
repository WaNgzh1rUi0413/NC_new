invisible(Sys.setlocale("LC_CTYPE", ".UTF-8"))
figure_script_arg <- grep("^--file=", commandArgs(FALSE), value=TRUE)[1]
figure_library <- file.path(dirname(normalizePath(sub("^--file=", "", figure_script_arg), winslash="/", mustWork=TRUE)), "r_library")
.libPaths(c(figure_library, .libPaths()))
# Figure 5a（中部下排：全球策略占比折线图 + 城市级策略矩阵）。
# 左侧对应 Global strategy share，右侧对应 City-level strategy；
# 同时单独导出图例、左图和右图，便于在 PowerPoint 中精确排版。
# 主要输出前缀：figure5b_strategy_01/02/03 及组合图。

suppressPackageStartupMessages({
  library(dplyr)
  library(ggplot2)
  library(patchwork)
  library(readxl)
  library(svglite)
  library(ragg)
})

script_arg <- grep("^--file=", commandArgs(), value = TRUE)
script_path <- if (length(script_arg)) {
  normalizePath(sub("^--file=", "", script_arg[[1]]), winslash = "/", mustWork = TRUE)
} else {
  normalizePath("visualizers/reconstruction_strategy_top10_ggmcf.R", winslash = "/", mustWork = TRUE)
}
project_root <- dirname(dirname(script_path))
output_dir <- file.path(project_root, "figures", "submission_check", "Figure5b")
map_file <- file.path(output_dir, "figure5b_sensitive_strategy_map_source_data.csv")
meta_file <- list.files(
  file.path(project_root, "data"),
  pattern = "0307\\.xlsx$",
  full.names = TRUE
)[1]
args <- commandArgs(trailingOnly = TRUE)
ggmcf_file <- if (length(args)) {
  normalizePath(args[[1]], winslash = "/", mustWork = TRUE)
} else {
  file.path(Sys.getenv("USERPROFILE"), "Desktop", "GGMCF_top500cities.txt")
}

required_files <- c(map_file, meta_file, ggmcf_file)
missing_files <- required_files[!file.exists(required_files)]
if (length(missing_files)) {
  stop("Missing input files: ", paste(missing_files, collapse = ", "))
}

normalize_key <- function(x) {
  x <- iconv(as.character(x), from = "", to = "ASCII//TRANSLIT")
  trimws(gsub("[^a-z0-9]+", " ", tolower(x)))
}

normalize_country <- function(x) {
  key <- normalize_key(x)
  dplyr::recode(
    key,
    "united states" = "usa",
    "united kingdom" = "uk",
    "czech republic" = "czechia",
    "united arab emirates" = "uae",
    .default = key
  )
}

repel_y <- function(y, min_gap = 5, lower = 1, upper = 104) {
  index <- order(y)
  adjusted <- y[index]
  adjusted[[1]] <- max(adjusted[[1]], lower)
  if (length(adjusted) > 1) {
    for (i in 2:length(adjusted)) {
      adjusted[[i]] <- max(adjusted[[i]], adjusted[[i - 1]] + min_gap)
    }
    if (max(adjusted) > upper) {
      adjusted <- adjusted - (max(adjusted) - upper)
    }
    for (i in (length(adjusted) - 1):1) {
      adjusted[[i]] <- min(adjusted[[i]], adjusted[[i + 1]] - min_gap)
    }
  }
  result <- y
  result[index] <- adjusted
  result
}

strategy_levels <- c(
  "Road capacity",
  "Average degree",
  "Density",
  "Speed limit"
)
strategy_colors <- c(
  "Road capacity" = "#0D898A",
  "Average degree" = "#E18283",
  "Density" = "#F9CC52",
  "Speed limit" = "#7B68EE"
)
treat_to_strategy <- c(
  modified_capacity = "Road capacity",
  modified_degree = "Average degree",
  modified_density = "Density",
  modified_speed_limit = "Speed limit"
)

strategy_map <- read.csv(map_file, stringsAsFactors = FALSE) %>%
  mutate(
    City = as.character(City),
    strategy = factor(
      unname(treat_to_strategy[treat]),
      levels = strategy_levels
    ),
    confidence_flag = ifelse(
      win_rate >= 0.7,
      "robust (>=7/10 seed wins)",
      "plurality assignment (5-6/10 seed wins)"
    ),
    classification_rule = paste0(
      "Assigned to the strategy with the most wins across 10 seeds",
      "; fixed method order resolves exact ties"
    )
  )
strategy_share <- strategy_map %>%
  count(OD, strategy, name = "n_cities") %>%
  tidyr::complete(
    OD = 1:10,
    strategy = factor(strategy_levels, levels = strategy_levels),
    fill = list(n_cities = 0)
  ) %>%
  group_by(OD) %>%
  mutate(percent = 100 * n_cities / sum(n_cities)) %>%
  ungroup()

stopifnot(
  !any(is.na(strategy_map$strategy)),
  !any(as.character(strategy_map$strategy) == "Uncertain"),
  all(
    strategy_share %>%
      group_by(OD) %>%
      summarise(total = sum(n_cities), .groups = "drop") %>%
      pull(total) == 104
  )
)
city_meta <- read_excel(meta_file, sheet = "Sheet3") %>%
  transmute(
    city_id = as.character(NO),
    city_name = as.character(.data$City),
    country = as.character(Country),
    kind = as.character(kind),
    city_key = normalize_key(city_name),
    country_key = normalize_country(country)
  ) %>%
  rename(City = city_id)
ggmcf <- read.delim(
  ggmcf_file,
  sep = "\t",
  check.names = FALSE,
  stringsAsFactors = FALSE
) %>%
  transmute(
    ggmcf_city = as.character(`Urban Cluster`),
    ggmcf_country = as.character(Country),
    ggmcf_rank = as.integer(`Global ranking`),
    footprint_mt = as.character(`Footprint (Mt CO2)`),
    footprint_per_capita = as.character(`Footprint/cap (t CO2)`),
    city_key = normalize_key(ggmcf_city),
    country_key = normalize_country(ggmcf_country)
  )

top10_common <- city_meta %>%
  filter(
    kind == "sensitive",
    City %in% unique(strategy_map$City)
  ) %>%
  inner_join(ggmcf, by = c("city_key", "country_key")) %>%
  arrange(ggmcf_rank) %>%
  slice_head(n = 10) %>%
  inner_join(
    strategy_map %>%
      distinct(City, y_plot),
    by = "City"
  ) %>%
  mutate(
    label_y = repel_y(y_plot),
    label = paste0(city_name, "  (GGMCF #", ggmcf_rank, ")")
  )

stopifnot(
  nrow(top10_common) == 10,
  n_distinct(top10_common$City) == 10,
  all(diff(top10_common$ggmcf_rank) > 0)
)

strategy_share_plot <- ggplot(
  strategy_share,
  aes(x = OD, y = percent, colour = strategy, group = strategy)
) +
  geom_vline(
    xintercept = 5,
    linewidth = 0.35,
    linetype = "22",
    colour = "#8A8A8A"
  ) +
  geom_line(
    data = strategy_share %>%
      filter(!strategy %in% c("Average degree", "Speed limit")),
    linewidth = 0.55,
    alpha = 0.82,
    lineend = "round"
  ) +
  geom_point(
    data = strategy_share %>%
      filter(!strategy %in% c("Average degree", "Speed limit")),
    size = 1.45,
    alpha = 0.88
  ) +
  geom_line(
    data = strategy_share %>%
      filter(strategy %in% c("Average degree", "Speed limit")),
    linewidth = 0.95,
    lineend = "round"
  ) +
  geom_point(
    data = strategy_share %>%
      filter(strategy %in% c("Average degree", "Speed limit")),
    size = 1.8
  ) +
  annotate(
    "text",
    x = 5.18,
    y = 94,
    label = "Strategy\ncrossover",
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
    title = "Global strategy share",
    x = "OD demand multiplier",
    y = "Share of cities (%)",
    colour = NULL
  ) +
  guides(colour = "none") +
  theme_classic(base_size = 7.5, base_family = "Arial") +
  theme(
    axis.line = element_line(linewidth = 0.35, colour = "black"),
    axis.ticks = element_line(linewidth = 0.32, colour = "black"),
    axis.text = element_text(size = 6.5, colour = "black"),
    axis.title = element_text(size = 7.1, colour = "black"),
    plot.title = element_text(size = 8.0, face = "bold", hjust = 0),
    plot.margin = margin(1.5, 4.5, 1.5, 3.5)
  )

strategy_label_plot <- ggplot(
  top10_common,
  aes(y = y_plot)
) +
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
  scale_x_continuous(
    breaks = NULL,
    limits = c(0, 1.02),
    expand = c(0, 0)
  ) +
  scale_y_continuous(
    breaks = NULL,
    limits = c(0.5, 104.5),
    expand = c(0, 0)
  ) +
  coord_cartesian(clip = "off") +
  theme_void(base_family = "Arial", base_size = 7.5) +
  theme(
    plot.margin = margin(1.5, 0, 7.3, 0.8)
  )

strategy_heatmap_plot <- ggplot(
  strategy_map,
  aes(x = OD, y = y_plot, fill = strategy)
) +
  geom_tile(width = 0.96, height = 0.98) +
  scale_fill_manual(values = strategy_colors, drop = FALSE) +
  scale_x_continuous(
    breaks = 1:10,
    labels = paste0(1:10, "\u00d7"),
    limits = c(0.5, 10.5),
    expand = c(0, 0)
  ) +
  scale_y_continuous(
    breaks = NULL,
    limits = c(0.5, 104.5),
    expand = c(0, 0)
  ) +
  labs(
    title = "City-level strategy",
    x = "OD demand multiplier",
    y = "Cities (n = 104)",
    fill = NULL
  ) +
  coord_cartesian(clip = "off") +
  theme_classic(base_size = 7.5, base_family = "Arial") +
  theme(
    axis.line = element_line(linewidth = 0.35, colour = "black"),
    axis.ticks.x = element_line(linewidth = 0.32, colour = "black"),
    axis.ticks.y = element_blank(),
    axis.text.x = element_text(size = 6.5, colour = "black"),
    axis.title = element_text(size = 7.1, colour = "black"),
    plot.title = element_text(size = 8.0, face = "bold", hjust = 0),
    legend.direction = "horizontal",
    plot.margin = margin(1.5, 0, 1.5, 4.5)
  )

legend_df <- data.frame(
  strategy = factor(strategy_levels, levels = strategy_levels),
  x = c(0.0, 2.25, 4.85, 6.45),
  stringsAsFactors = FALSE
)

strategy_legend_plot <- ggplot(legend_df) +
  geom_rect(
    aes(
      xmin = x,
      xmax = x + 0.36,
      ymin = 0.34,
      ymax = 0.66,
      fill = strategy
    ),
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
  coord_cartesian(
    xlim = c(-0.08, 8.45),
    ylim = c(0.2, 0.8),
    expand = FALSE,
    clip = "off"
  ) +
  guides(fill = "none") +
  theme_void(base_family = "Arial")

strategy_heatmap_component <- strategy_heatmap_plot +
  labs(
    title = "City-level strategy (n = 104)",
    y = NULL
  ) +
  guides(fill = "none") +
  theme(
    plot.margin = margin(1.5, 0, 1.5, 1.5)
  )

strategy_right_component <- wrap_plots(
  strategy_heatmap_component,
  strategy_label_plot,
  nrow = 1,
  widths = c(0.76, 0.24)
)

strategy_transition_plot <- (
  guide_area() +
    strategy_share_plot +
    strategy_label_plot +
    strategy_heatmap_plot
) +
  plot_layout(
    design = "
AAAA
BCCD
",
    widths = c(0.29, 0.284, 0.284, 0.142),
    heights = c(0.14, 1),
    guides = "collect"
  ) &
  theme(
    legend.position = "top",
    legend.direction = "horizontal",
    legend.text = element_text(size = 8.2, family = "Arial"),
    legend.key.width = grid::unit(6.5, "mm"),
    legend.key.height = grid::unit(3.5, "mm"),
    legend.spacing.x = grid::unit(2.8, "mm"),
    legend.margin = margin(0, 0, 1.2, 0)
  )

output_stem <- file.path(
  output_dir,
  "figure5b_strategy_transition_104_sensitive_ggmcf_top10"
)
width_mm <- 330
height_mm <- 80
width_in <- width_mm / 25.4
height_in <- height_mm / 25.4

write.csv(
  top10_common %>%
    select(
      City,
      city_name,
      country,
      ggmcf_city,
      ggmcf_country,
      ggmcf_rank,
      footprint_mt,
      footprint_per_capita,
      y_plot,
      label_y
    ),
  paste0(output_stem, "_source_data.csv"),
  row.names = FALSE
)
write.csv(
  strategy_map,
  paste0(output_stem, "_four_class_map_source_data.csv"),
  row.names = FALSE
)
write.csv(
  strategy_share,
  paste0(output_stem, "_four_class_share_source_data.csv"),
  row.names = FALSE
)

svglite::svglite(paste0(output_stem, ".svg"), width = width_in, height = height_in)
print(strategy_transition_plot)
dev.off()

grDevices::cairo_pdf(
  paste0(output_stem, ".pdf"),
  width = width_in,
  height = height_in,
  family = "Arial"
)
print(strategy_transition_plot)
dev.off()

ragg::agg_tiff(
  paste0(output_stem, ".tiff"),
  width = width_in,
  height = height_in,
  units = "in",
  res = 600,
  background = "white"
)
print(strategy_transition_plot)
dev.off()

ragg::agg_png(
  paste0(output_stem, ".png"),
  width = width_in,
  height = height_in,
  units = "in",
  res = 600,
  background = "white"
)
print(strategy_transition_plot)
dev.off()

component_specs <- list(
  "figure5b_strategy_01_legend" = list(
    plot = strategy_legend_plot,
    width_mm = 165,
    height_mm = 11
  ),
  "figure5b_strategy_02_left_global_share" = list(
    plot = strategy_share_plot,
    width_mm = 96,
    height_mm = 68
  ),
  "figure5b_strategy_03_right_city_level" = list(
    plot = strategy_right_component,
    width_mm = 230,
    height_mm = 68
  )
)

for (component_name in names(component_specs)) {
  component <- component_specs[[component_name]]
  component_stem <- file.path(output_dir, component_name)

  ggsave(
    paste0(component_stem, ".svg"),
    plot = component$plot,
    width = component$width_mm,
    height = component$height_mm,
    units = "mm",
    device = svglite::svglite,
    bg = "white",
    limitsize = FALSE
  )
  ggsave(
    paste0(component_stem, ".pdf"),
    plot = component$plot,
    width = component$width_mm,
    height = component$height_mm,
    units = "mm",
    device = grDevices::cairo_pdf,
    bg = "white",
    limitsize = FALSE
  )
  ggsave(
    paste0(component_stem, ".png"),
    plot = component$plot,
    width = component$width_mm,
    height = component$height_mm,
    units = "mm",
    dpi = 600,
    device = ragg::agg_png,
    bg = "white",
    limitsize = FALSE
  )
}

cat("Top 10 matched cities:\n")
print(top10_common %>% select(city_name, ggmcf_rank, y_plot, label_y))
cat("Output stem: ", output_stem, "\n", sep = "")
cat("Separate components written to: ", output_dir, "\n", sep = "")
