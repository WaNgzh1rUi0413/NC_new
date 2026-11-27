invisible(Sys.setlocale("LC_CTYPE", ".UTF-8"))
figure_script_arg <- grep("^--file=", commandArgs(FALSE), value=TRUE)[1]
figure_library <- file.path(dirname(normalizePath(sub("^--file=", "", figure_script_arg), winslash="/", mustWork=TRUE)), "r_library")
.libPaths(c(figure_library, .libPaths()))
# Figure 5a 数据准备脚本。
# 对应成图：不直接对应一个可见子图；它为 Figure5a_03 和 Figure5a_04
# 汇总 104 个 sensitive cities 在 1×--10× OD 下的策略、排放和减排数据。
# 主要输出目录：figures/reconstruction/neighbor_seed_summary_revise_10pct/。

user_library <- file.path(
  Sys.getenv("LOCALAPPDATA"),
  "R",
  "win-library",
  paste(R.version$major, sub("\\..*$", "", R.version$minor), sep = ".")
)
if (dir.exists(user_library)) {
  .libPaths(c(user_library, .libPaths()))
}

library(ggplot2)
library(dplyr)
library(tidyr)
library(readxl)
library(svglite)
library(ragg)
library(patchwork)

get_script_dir <- function() {
  file_arg <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
  if (length(file_arg) > 0) {
    return(dirname(normalizePath(sub("^--file=", "", file_arg[1]), winslash = "/", mustWork = TRUE)))
  }
  normalizePath(getwd(), winslash = "/", mustWork = TRUE)
}

script_dir <- get_script_dir()
project_root <- normalizePath(file.path(script_dir, ".."), winslash = "/", mustWork = TRUE)
ratio_label <- trimws(Sys.getenv("RECONSTRUCTION_REVISION_LABEL", "revise_10pct"))
input_dir <- file.path(project_root, "carbon_emission_cal", "output", ratio_label)
original_file <- file.path(project_root, "carbon_emission_cal", "output", "original", "analysis_original.xlsx")
city_meta_file <- file.path(project_root, "data", "\u6570\u636e_0307.xlsx")
output_dir <- file.path(project_root, "figures", "submission_check", "Figure5b")

experiment_groups <- sort(basename(list.dirs(input_dir, recursive = FALSE, full.names = TRUE)))
experiment_groups <- experiment_groups[grepl("^neighbor_seed_[0-9]+$", experiment_groups)]
modified_treats <- c(
  "modified_capacity",
  "modified_degree",
  "modified_density",
  "modified_speed_limit"
)

modified_file <- function(group, treat) {
  file.path(input_dir, group, paste0("analysis_", treat, ".xlsx"))
}

required_files <- c(
  original_file,
  city_meta_file,
  unlist(lapply(experiment_groups, function(group) {
    vapply(modified_treats, function(treat) modified_file(group, treat), character(1))
  }))
)
missing_files <- required_files[!file.exists(required_files)]
if (length(experiment_groups) == 0) {
  stop("No neighbor_seed_* experiment groups found in: ", input_dir)
}
if (length(missing_files) > 0) {
  stop("Missing input files: ", paste(missing_files, collapse = ", "))
}
dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)

read_analysis <- function(path, treat, experiment_group) {
  data <- read_excel(path)
  normalized_columns <- grep("^Normalized_[0-9]+OD$", names(data), value = TRUE)
  if (!"City" %in% names(data) || length(normalized_columns) != 10) {
    stop("Expected City and Normalized_1OD ... Normalized_10OD in: ", path)
  }

  data %>%
    transmute(
      City = sub("-.*$", "", as.character(City)),
      across(all_of(normalized_columns)),
      treat = treat,
      experiment_group = experiment_group
    ) %>%
    pivot_longer(
      cols = starts_with("Normalized_"),
      names_to = "OD_label",
      values_to = "value"
    ) %>%
    mutate(OD = as.integer(gsub("[^0-9]", "", OD_label))) %>%
    select(City, treat, experiment_group, OD, value)
}

city_meta <- read_excel(city_meta_file, sheet = "Sheet3")
if (!all(c("NO", "kind") %in% names(city_meta))) {
  stop("City metadata must contain NO and kind columns.")
}
sensitive_city_ids <- as.character(
  city_meta$NO[tolower(trimws(as.character(city_meta$kind))) == "sensitive"]
)

data_parts <- list(read_analysis(original_file, "original", "original"))
for (group in experiment_groups) {
  for (treat in modified_treats) {
    data_parts[[length(data_parts) + 1]] <- read_analysis(
      modified_file(group, treat),
      treat,
      group
    )
  }
}

all_city_data <- bind_rows(data_parts)
all_sensitive_data <- all_city_data %>%
  filter(as.character(City) %in% sensitive_city_ids)

city_summary <- all_sensitive_data %>%
  group_by(City, treat, OD) %>%
  summarise(
    normalized_emissions = mean(value, na.rm = TRUE),
    seed_count = n_distinct(experiment_group),
    .groups = "drop"
  )

expected_treats <- c("original", modified_treats)
stopifnot(
  n_distinct(city_summary$City) == 104,
  identical(sort(unique(city_summary$OD)), 1:10),
  setequal(unique(city_summary$treat), expected_treats),
  all(is.finite(city_summary$normalized_emissions))
)

global_summary <- city_summary %>%
  group_by(treat, OD) %>%
  summarise(
    n_cities = n_distinct(City),
    median = median(normalized_emissions),
    q05 = quantile(normalized_emissions, 0.05),
    q25 = quantile(normalized_emissions, 0.25),
    q75 = quantile(normalized_emissions, 0.75),
    q95 = quantile(normalized_emissions, 0.95),
    .groups = "drop"
  ) %>%
  mutate(treat = factor(treat, levels = expected_treats))

stopifnot(nrow(global_summary) == length(expected_treats) * 10)

original_city_values <- city_summary %>%
  filter(treat == "original") %>%
  select(City, OD, original_emissions = normalized_emissions)

city_reduction <- city_summary %>%
  filter(treat != "original") %>%
  left_join(original_city_values, by = c("City", "OD")) %>%
  mutate(
    reduction_pct = 100 * (original_emissions - normalized_emissions) / original_emissions
  )

stopifnot(
  nrow(city_reduction) == 104 * length(modified_treats) * 10,
  all(is.finite(city_reduction$reduction_pct))
)

global_reduction <- city_reduction %>%
  group_by(treat, OD) %>%
  summarise(
    n_cities = n_distinct(City),
    median = median(reduction_pct),
    q05 = quantile(reduction_pct, 0.05),
    q25 = quantile(reduction_pct, 0.25),
    q75 = quantile(reduction_pct, 0.75),
    q95 = quantile(reduction_pct, 0.95),
    .groups = "drop"
  ) %>%
  mutate(treat = factor(treat, levels = modified_treats))

stopifnot(nrow(global_reduction) == length(modified_treats) * 10)

city_source_path <- file.path(output_dir, "figure5b_global_city_level_source_data.csv")
summary_source_path <- file.path(output_dir, "figure5b_global_summary_source_data.csv")
reduction_city_source_path <- file.path(output_dir, "figure5b_global_city_reduction_source_data.csv")
reduction_summary_source_path <- file.path(output_dir, "figure5b_global_reduction_summary_source_data.csv")
write.csv(city_summary, city_source_path, row.names = FALSE)
write.csv(global_summary, summary_source_path, row.names = FALSE)
write.csv(city_reduction, reduction_city_source_path, row.names = FALSE)
write.csv(global_reduction, reduction_summary_source_path, row.names = FALSE)

method_colors <- c(
  original = "#5494CC",
  modified_capacity = "#0D898A",
  modified_degree = "#E18283",
  modified_density = "#F9CC52",
  modified_speed_limit = "#7B68EE"
)
method_labels <- c(
  original = "Original",
  modified_capacity = "Road capacity",
  modified_degree = "Average degree",
  modified_density = "Density",
  modified_speed_limit = "Speed limit"
)

plot_data <- global_summary %>%
  mutate(
    label = factor(
      method_labels[as.character(treat)],
      levels = unname(method_labels[expected_treats])
    )
  )

figure_5b <- ggplot(
  plot_data,
  aes(x = OD, y = median, colour = label, fill = label, group = label)
) +
  geom_ribbon(
    aes(ymin = q25, ymax = q75),
    alpha = 0.13,
    colour = NA,
    show.legend = FALSE
  ) +
  geom_line(linewidth = 0.72, lineend = "round") +
  geom_point(
    size = 1.65,
    shape = 21,
    stroke = 0.34,
    colour = "white",
    show.legend = FALSE
  ) +
  scale_colour_manual(
    values = stats::setNames(
      unname(method_colors[expected_treats]),
      unname(method_labels[expected_treats])
    ),
    breaks = unname(method_labels[expected_treats])
  ) +
  scale_fill_manual(
    values = stats::setNames(
      unname(method_colors[expected_treats]),
      unname(method_labels[expected_treats])
    ),
    breaks = unname(method_labels[expected_treats])
  ) +
  scale_x_continuous(
    breaks = 1:10,
    labels = paste0(1:10, "\u00d7"),
    expand = expansion(mult = c(0.01, 0.015))
  ) +
  scale_y_continuous(
    breaks = scales::breaks_pretty(n = 4),
    labels = scales::label_number(accuracy = 0.01),
    expand = expansion(mult = c(0.04, 0.08))
  ) +
  labs(
    x = "OD demand multiplier",
    y = "Normalized emissions",
    colour = NULL,
    caption = "Lines show city-level medians; shading denotes the interquartile range (n = 104 cities)."
  ) +
  guides(
    colour = guide_legend(
      nrow = 1,
      byrow = TRUE,
      override.aes = list(linewidth = 0.9, size = 2.2)
    ),
    fill = "none"
  ) +
  theme_classic(base_size = 7.2, base_family = "Arial") +
  theme(
    axis.line = element_line(linewidth = 0.38, colour = "black"),
    axis.ticks = element_line(linewidth = 0.34, colour = "black"),
    axis.ticks.length = grid::unit(1.5, "mm"),
    axis.title = element_text(size = 7.4, colour = "black"),
    axis.text = element_text(size = 6.7, colour = "black"),
    legend.position = "top",
    legend.justification = "center",
    legend.direction = "horizontal",
    legend.text = element_text(size = 6.6),
    legend.key.width = grid::unit(5.7, "mm"),
    legend.key.height = grid::unit(3.3, "mm"),
    legend.spacing.x = grid::unit(1.8, "mm"),
    legend.margin = margin(0, 0, 1.5, 0),
    plot.caption = element_text(
      size = 5.8,
      colour = "#4D4D4D",
      hjust = 0,
      margin = margin(2.5, 0, 0, 0)
    ),
    plot.margin = margin(2.5, 3.5, 2.5, 3.5)
  )

output_stem <- file.path(output_dir, "figure5b_global_response_104_cities")
width_mm <- 183
height_mm <- 50
width_in <- width_mm / 25.4
height_in <- height_mm / 25.4

svglite::svglite(paste0(output_stem, ".svg"), width = width_in, height = height_in)
print(figure_5b)
dev.off()

grDevices::cairo_pdf(
  paste0(output_stem, ".pdf"),
  width = width_in,
  height = height_in,
  family = "Arial"
)
print(figure_5b)
dev.off()

ragg::agg_tiff(
  paste0(output_stem, ".tiff"),
  width = width_in,
  height = height_in,
  units = "in",
  res = 600,
  background = "white"
)
print(figure_5b)
dev.off()

ragg::agg_png(
  paste0(output_stem, ".png"),
  width = width_in,
  height = height_in,
  units = "in",
  res = 600,
  background = "white"
)
print(figure_5b)
dev.off()

reduction_plot_data <- global_reduction %>%
  mutate(
    label = factor(
      method_labels[as.character(treat)],
      levels = unname(method_labels[modified_treats])
    )
  )

reduction_endpoints <- reduction_plot_data %>%
  filter(OD == 10)

figure_5b_reduction <- ggplot(
  reduction_plot_data,
  aes(x = OD, y = median, colour = label, fill = label, group = label)
) +
  geom_hline(
    yintercept = 0,
    linewidth = 0.34,
    linetype = "22",
    colour = "#767676"
  ) +
  geom_ribbon(
    aes(ymin = q25, ymax = q75),
    alpha = 0.13,
    colour = NA,
    show.legend = FALSE
  ) +
  geom_line(linewidth = 0.78, lineend = "round", show.legend = FALSE) +
  geom_point(
    size = 1.72,
    shape = 21,
    stroke = 0.34,
    colour = "white",
    show.legend = FALSE
  ) +
  geom_text(
    data = reduction_endpoints,
    aes(x = 10.16, label = label),
    hjust = 0,
    size = 2.35,
    family = "Arial",
    fontface = "bold",
    show.legend = FALSE
  ) +
  scale_colour_manual(
    values = stats::setNames(
      unname(method_colors[modified_treats]),
      unname(method_labels[modified_treats])
    )
  ) +
  scale_fill_manual(
    values = stats::setNames(
      unname(method_colors[modified_treats]),
      unname(method_labels[modified_treats])
    )
  ) +
  scale_x_continuous(
    breaks = 1:10,
    labels = paste0(1:10, "\u00d7"),
    limits = c(1, 11.05),
    expand = expansion(mult = c(0.01, 0))
  ) +
  scale_y_continuous(
    breaks = scales::breaks_pretty(n = 5),
    labels = scales::label_number(accuracy = 1, suffix = "%"),
    expand = expansion(mult = c(0.08, 0.12))
  ) +
  labs(
    x = "OD demand multiplier",
    y = "Emission reduction (%)",
    caption = paste0(
      "Lines show median paired reductions; shading denotes the interquartile range ",
      "(n = 104 cities). Positive values indicate lower emissions."
    )
  ) +
  coord_cartesian(clip = "off") +
  theme_classic(base_size = 7.2, base_family = "Arial") +
  theme(
    axis.line = element_line(linewidth = 0.38, colour = "black"),
    axis.ticks = element_line(linewidth = 0.34, colour = "black"),
    axis.ticks.length = grid::unit(1.5, "mm"),
    axis.title = element_text(size = 7.4, colour = "black"),
    axis.text = element_text(size = 6.7, colour = "black"),
    legend.position = "none",
    plot.caption = element_text(
      size = 5.8,
      colour = "#4D4D4D",
      hjust = 0,
      margin = margin(2.5, 0, 0, 0)
    ),
    plot.margin = margin(2.5, 24, 2.5, 3.5)
  )

reduction_output_stem <- file.path(output_dir, "figure5b_global_reduction_104_cities")

svglite::svglite(paste0(reduction_output_stem, ".svg"), width = width_in, height = height_in)
print(figure_5b_reduction)
dev.off()

grDevices::cairo_pdf(
  paste0(reduction_output_stem, ".pdf"),
  width = width_in,
  height = height_in,
  family = "Arial"
)
print(figure_5b_reduction)
dev.off()

ragg::agg_tiff(
  paste0(reduction_output_stem, ".tiff"),
  width = width_in,
  height = height_in,
  units = "in",
  res = 600,
  background = "white"
)
print(figure_5b_reduction)
dev.off()

ragg::agg_png(
  paste0(reduction_output_stem, ".png"),
  width = width_in,
  height = height_in,
  units = "in",
  res = 600,
  background = "white"
)
print(figure_5b_reduction)
dev.off()

original_seed_reference <- all_sensitive_data %>%
  filter(treat == "original") %>%
  select(City, OD, original_emissions = value)

seed_reduction <- all_sensitive_data %>%
  filter(treat != "original") %>%
  left_join(original_seed_reference, by = c("City", "OD")) %>%
  mutate(
    reduction_pct = 100 * (original_emissions - value) / original_emissions,
    method_rank = match(treat, modified_treats)
  )

stopifnot(
  n_distinct(seed_reduction$experiment_group) == 10,
  n_distinct(seed_reduction$City) == 104,
  nrow(seed_reduction) == 104 * length(modified_treats) * 10 * 10,
  all(is.finite(seed_reduction$reduction_pct))
)

seed_winners <- seed_reduction %>%
  group_by(City, OD, experiment_group) %>%
  arrange(desc(reduction_pct), method_rank, .by_group = TRUE) %>%
  slice_head(n = 1) %>%
  ungroup()

winner_counts <- seed_winners %>%
  count(City, OD, treat, name = "seed_wins") %>%
  complete(
    City,
    OD,
    treat = modified_treats,
    fill = list(seed_wins = 0)
  ) %>%
  mutate(method_rank = match(treat, modified_treats))

robust_winners <- winner_counts %>%
  group_by(City, OD) %>%
  arrange(desc(seed_wins), method_rank, .by_group = TRUE) %>%
  slice_head(n = 1) %>%
  ungroup() %>%
  mutate(
    win_rate = seed_wins / 10,
    robust_treat = ifelse(seed_wins >= 7, treat, "uncertain")
  )

mean_winners <- city_reduction %>%
  mutate(method_rank = match(treat, modified_treats)) %>%
  group_by(City, OD) %>%
  arrange(desc(reduction_pct), method_rank, .by_group = TRUE) %>%
  slice_head(n = 1) %>%
  ungroup()

city_order <- mean_winners %>%
  group_by(City) %>%
  summarise(
    transition_od = ifelse(
      any(treat != "modified_speed_limit"),
      min(OD[treat != "modified_speed_limit"]),
      11
    ),
    high_od_treat = treat[OD == 10][1],
    degree_wins = sum(treat == "modified_degree"),
    capacity_wins = sum(treat == "modified_capacity"),
    .groups = "drop"
  ) %>%
  mutate(
    high_od_rank = match(
      high_od_treat,
      c(
        "modified_degree",
        "modified_capacity",
        "modified_speed_limit",
        "modified_density"
      )
    )
  ) %>%
  arrange(
    transition_od,
    high_od_rank,
    desc(degree_wins),
    desc(capacity_wins),
    City
  ) %>%
  mutate(
    row_index = row_number(),
    y_plot = n() + 1 - row_index
  )

if (!"City" %in% names(city_meta)) {
  stop("City metadata must contain a City column.")
}
city_lookup <- stats::setNames(as.character(city_meta$City), as.character(city_meta$NO))

strategy_classes <- c(
  "modified_capacity",
  "modified_degree",
  "modified_density",
  "modified_speed_limit",
  "uncertain"
)
strategy_labels <- c(
  modified_capacity = "Road capacity",
  modified_degree = "Average degree",
  modified_density = "Density",
  modified_speed_limit = "Speed limit",
  uncertain = "Uncertain"
)
strategy_colors <- c(
  modified_capacity = method_colors[["modified_capacity"]],
  modified_degree = method_colors[["modified_degree"]],
  modified_density = method_colors[["modified_density"]],
  modified_speed_limit = method_colors[["modified_speed_limit"]],
  uncertain = "#D0D0D0"
)

strategy_map_data <- robust_winners %>%
  left_join(city_order %>% select(City, y_plot), by = "City") %>%
  mutate(
    strategy = factor(
      strategy_labels[robust_treat],
      levels = unname(strategy_labels[strategy_classes])
    )
  )

strategy_share <- strategy_map_data %>%
  count(OD, strategy, name = "n_cities") %>%
  complete(
    OD = 1:10,
    strategy = factor(
      unname(strategy_labels[strategy_classes]),
      levels = unname(strategy_labels[strategy_classes])
    ),
    fill = list(n_cities = 0)
  ) %>%
  group_by(OD) %>%
  mutate(
    percent = 100 * n_cities / sum(n_cities)
  ) %>%
  ungroup()

stopifnot(
  nrow(strategy_map_data) == 104 * 10,
  n_distinct(strategy_map_data$City) == 104,
  all(strategy_share %>% group_by(OD) %>% summarise(total = sum(n_cities)) %>% pull(total) == 104)
)

fill_values <- stats::setNames(
  unname(strategy_colors[strategy_classes]),
  unname(strategy_labels[strategy_classes])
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
  scale_colour_manual(values = fill_values, drop = FALSE) +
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

strategy_heatmap_plot <- ggplot(
  strategy_map_data,
  aes(x = OD, y = y_plot, fill = strategy)
) +
  geom_tile(width = 0.96, height = 0.98) +
  scale_fill_manual(values = fill_values, drop = FALSE) +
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

strategy_layout <- "
AA
BC
"

strategy_transition_plot <- (
  guide_area() +
    strategy_share_plot +
    strategy_heatmap_plot
) +
  plot_layout(
    design = strategy_layout,
    widths = c(0.31, 0.69),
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

strategy_output_stem <- file.path(output_dir, "figure5b_global_strategy_transition_104_sensitive_cities")
strategy_width_mm <- 330
strategy_height_mm <- 80
strategy_width_in <- strategy_width_mm / 25.4
strategy_height_in <- strategy_height_mm / 25.4

write.csv(
  strategy_map_data %>%
    left_join(
      city_order %>% select(City, transition_od, high_od_treat),
      by = "City"
    ) %>%
    mutate(city_name = unname(city_lookup[as.character(City)])),
  file.path(output_dir, "figure5b_sensitive_strategy_map_source_data.csv"),
  row.names = FALSE
)
write.csv(
  strategy_share,
  file.path(output_dir, "figure5b_sensitive_strategy_share_source_data.csv"),
  row.names = FALSE
)

svglite::svglite(
  paste0(strategy_output_stem, ".svg"),
  width = strategy_width_in,
  height = strategy_height_in
)
print(strategy_transition_plot)
dev.off()

grDevices::cairo_pdf(
  paste0(strategy_output_stem, ".pdf"),
  width = strategy_width_in,
  height = strategy_height_in,
  family = "Arial"
)
print(strategy_transition_plot)
dev.off()

ragg::agg_tiff(
  paste0(strategy_output_stem, ".tiff"),
  width = strategy_width_in,
  height = strategy_height_in,
  units = "in",
  res = 600,
  background = "white"
)
print(strategy_transition_plot)
dev.off()

ragg::agg_png(
  paste0(strategy_output_stem, ".png"),
  width = strategy_width_in,
  height = strategy_height_in,
  units = "in",
  res = 600,
  background = "white"
)
print(strategy_transition_plot)
dev.off()

cat("Generated Figure 5b for ", n_distinct(city_summary$City), " cities.\n", sep = "")
cat("Absolute-emissions output stem: ", output_stem, "\n", sep = "")
cat("Paired-reduction output stem: ", reduction_output_stem, "\n", sep = "")
cat("Strategy-transition output stem: ", strategy_output_stem, "\n", sep = "")
cat(
  "Uncertain city-OD cells: ",
  sum(strategy_map_data$strategy == "Uncertain"),
  " / ",
  nrow(strategy_map_data),
  "\n",
  sep = ""
)
