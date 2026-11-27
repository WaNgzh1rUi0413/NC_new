library(ggplot2)
library(tidyr)
library(dplyr)
library(readxl)   
library(svglite)  
library(gridExtra)

get_script_dir <- function() {
  frames <- sys.frames()
  for (frame_idx in rev(seq_along(frames))) {
    source_path <- frames[[frame_idx]]$ofile
    if (!is.null(source_path)) {
      return(dirname(normalizePath(source_path, winslash = "/", mustWork = TRUE)))
    }
  }

  file_arg <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
  if (length(file_arg) > 0) {
    return(dirname(normalizePath(sub("^--file=", "", file_arg[1]), winslash = "/", mustWork = TRUE)))
  }

  normalizePath(getwd(), winslash = "/", mustWork = TRUE)
}

extract_legend <- function(plot) {
  plot_grob <- ggplotGrob(plot)
  legend_idx <- which(vapply(plot_grob$grobs, function(grob) grob$name, character(1)) == "guide-box")
  if (length(legend_idx) == 0) {
    return(NULL)
  }
  plot_grob$grobs[[legend_idx[1]]]
}

# --- 1. 设置路径与文件读取 ---
script_dir <- get_script_dir()
project_root <- normalizePath(file.path(script_dir, ".."), winslash = "/", mustWork = TRUE)
revision_label_env <- trimws(Sys.getenv("RECONSTRUCTION_REVISION_LABEL", ""))
ratio_env <- trimws(Sys.getenv("RECONSTRUCTION_RATIO", ""))
ratio_label <- ""
if (revision_label_env != "") {
  ratio_label <- revision_label_env
} else if (ratio_env != "") {
  ratio_num <- suppressWarnings(as.numeric(ratio_env))
  if (is.na(ratio_num)) {
    ratio_label <- ratio_env
  } else {
    if (ratio_num <= 1) ratio_num <- ratio_num * 100
    ratio_text <- gsub("\\.", "_", format(ratio_num, trim = TRUE, scientific = FALSE))
    ratio_label <- paste0("revise_", ratio_text, "pct")
  }
}
if (ratio_label == "") ratio_label <- "revise_10pct"

input_dir_env <- trimws(Sys.getenv("RECONSTRUCTION_INPUT_DIR", ""))
if (input_dir_env != "") {
  input_dir <- input_dir_env
} else {
  input_dir <- file.path(project_root, "carbon_emission_cal", "output", ratio_label)
}
original_dir <- file.path(project_root, "carbon_emission_cal", "output", "original")
experiment_group <- trimws(Sys.getenv("RECONSTRUCTION_EXPERIMENT_GROUP", ""))
experiment_groups_env <- trimws(Sys.getenv("RECONSTRUCTION_EXPERIMENT_GROUPS", ""))
if (experiment_groups_env != "") {
  experiment_groups <- trimws(strsplit(experiment_groups_env, ",", fixed = TRUE)[[1]])
} else if (experiment_group != "") {
  experiment_groups <- experiment_group
} else {
  experiment_groups <- basename(list.dirs(input_dir, recursive = FALSE, full.names = TRUE))
  experiment_groups <- sort(experiment_groups[grepl("^neighbor_seed_[0-9]+$", experiment_groups)])
}
if (length(experiment_groups) == 0) {
  stop("No neighbor-seed experiment groups found in: ", input_dir)
}

experiment_label <- if (length(experiment_groups) == 1) experiment_groups[[1]] else "neighbor_seed_summary"
if (ratio_label != "") experiment_label <- paste(experiment_label, ratio_label, sep = "_")
output_dir <- Sys.getenv("NC_SI_OUTPUT_DIR", file.path(project_root, "figures", "reconstruction", experiment_label))

if (!dir.exists(output_dir)) {
  dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)
}

modified_treats <- c(
  "modified_capacity",
  "modified_degree",
  "modified_density",
  "modified_speed_limit"
)
modified_analysis_path <- function(group, treat) {
  file.path(input_dir, group, paste0("analysis_", treat, ".xlsx"))
}

original_file <- file.path(original_dir, "analysis_original.xlsx")
modified_files <- unlist(lapply(experiment_groups, function(experiment_group) {
  stats::setNames(
    vapply(modified_treats, function(treat) modified_analysis_path(experiment_group, treat), character(1)),
    paste(experiment_group, modified_treats, sep = "::")
  )
}))
input_files <- c(original = original_file, modified_files)
city_meta_path <- file.path(project_root, "data", "\u6570\u636e_0307.xlsx")

missing_files <- input_files[!file.exists(input_files)]
if (length(missing_files) > 0) {
  stop("Missing input files: ", paste(basename(missing_files), collapse = ", "))
}
if (!file.exists(city_meta_path)) {
  stop("Missing city metadata file: ", city_meta_path)
}

# --- 2. 颜色配置 ---
my_colors <- c(
  original = "#5494cc",
  modified_capacity = "#0d898a",
  modified_degree = "#e18283",
  modified_density = "#f9cc52",
  modified_speed_limit = "#7b68ee"
)
legend_labels <- c(
  original = "original",
  modified_capacity = "modified-road capacity",
  modified_degree = "modified-average degree",
  modified_density = "modified-density",
  modified_speed_limit = "modified-speed limit"
)

city_meta <- read_excel(city_meta_path, sheet = "Sheet3")
if (!all(c("NO", "City") %in% names(city_meta))) {
  stop("City metadata must contain NO and City columns: ", city_meta_path)
}
city_lookup <- stats::setNames(as.character(city_meta$City), as.character(city_meta$NO))
get_city_label <- function(city_id) {
  city_label <- city_lookup[[as.character(city_id)]]
  if (is.null(city_label) || is.na(city_label) || city_label == "") {
    return(paste0("City ", city_id))
  }
  city_label
}

make_city_y_scale <- function(values) {
  y_min <- min(values, na.rm = TRUE)
  y_max <- max(values, na.rm = TRUE)
  if (!is.finite(y_min) || !is.finite(y_max)) {
    y_min <- 0.1
    y_max <- 0.31
  }
  if (abs(y_max - y_min) < 1e-8) {
    y_max <- y_min + 0.01
  }
  y_pad <- max((y_max - y_min) * 0.03, 1e-4)
  y_limits <- c(y_min - y_pad, y_max + y_pad)
  y_breaks <- pretty(y_limits, n = 5)
  y_breaks <- y_breaks[y_breaks >= y_limits[1] & y_breaks <= y_limits[2]]
  y_breaks <- y_breaks[!duplicated(sprintf("%.2f", y_breaks))]
  scale_y_continuous(
    limits = y_limits,
    breaks = y_breaks,
    labels = function(x) sprintf("%.2f", x),
    expand = c(0, 0)
  )
}

# --- 3. 读取数据并写入 RData ---
read_analysis <- function(path, treat, experiment_group) {
  df <- read_excel(path)
  normalized_cols <- grep("^Normalized_[0-9]+OD$", names(df), value = TRUE)
  if (!"City" %in% names(df) || length(normalized_cols) == 0) {
    stop("Invalid input format in: ", basename(path))
  }
  df$City <- sub("-.*$", "", as.character(df$City))

  df <- df[, c("City", normalized_cols)]
  df$treat <- treat
  df$experiment_group <- experiment_group
  df
}

input_data <- list(read_analysis(original_file, "original", "original"))
for (experiment_group in experiment_groups) {
  for (treat in modified_treats) {
    input_data[[length(input_data) + 1]] <- read_analysis(
      modified_analysis_path(experiment_group, treat),
      treat,
      experiment_group
    )
  }
}
common_cities <- Reduce(intersect, lapply(input_data, function(df) df$City))
if (length(common_cities) == 0) {
  stop("No overlapping City identifiers across input files. Check City values.")
}
input_data <- lapply(input_data, function(df) df[df$City %in% common_cities, , drop = FALSE])

data_long <- bind_rows(input_data) %>%
  pivot_longer(
    cols = starts_with("Normalized_"),
    names_to = "OD_label",
    values_to = "value"
  ) %>%
  mutate(
    OD_num = gsub("[^0-9]", "", OD_label),
    OD = as.numeric(OD_num)
  ) %>%
  select(City, treat, experiment_group, OD, value)

sensitive_city_ids <- as.character(city_meta$NO[tolower(trimws(as.character(city_meta$kind))) == "sensitive"])
data_long <- data_long %>% filter(as.character(City) %in% sensitive_city_ids)
if (n_distinct(data_long$City) != 104) {
  warning("Expected 104 sensitive cities, found ", n_distinct(data_long$City))
}

all_cities <- sort(unique(data_long$City))
all_treats <- c("original", modified_treats)
all_ods <- 1:10

data_summary <- data_long %>%
  group_by(City, treat, OD) %>%
  summarise(
    n = sum(!is.na(value)),
    sd = stats::sd(value, na.rm = TRUE),
    mean_value = mean(value, na.rm = TRUE),
    .groups = "drop"
  ) %>%
  mutate(
    value = ifelse(is.nan(mean_value), NA_real_, mean_value),
    ci_half_width = ifelse(n > 1, stats::qt(0.975, df = pmax(n - 1, 1)) * sd / sqrt(n), NA_real_),
    ci_lower = value - ci_half_width,
    ci_upper = value + ci_half_width
  ) %>%
  select(-mean_value)

data_summary <- expand.grid(
  City = all_cities,
  treat = all_treats,
  OD = all_ods,
  KEEP.OUT.ATTRS = FALSE,
  stringsAsFactors = FALSE
) %>%
  left_join(data_summary, by = c("City", "treat", "OD")) %>%
  mutate(treat = factor(treat, levels = all_treats)) %>%
  arrange(City, treat, OD)

confidence_interval_path <- file.path(output_dir, "reconstruction_confidence_intervals.csv")
write.csv(data_summary, confidence_interval_path, row.names = FALSE)


# --- 4. 城市级循环与可视化 ---
unique_cities <- unique(data_summary$City)
plot_list <- vector("list", length(unique_cities))
names(plot_list) <- unique_cities
for (current_city in unique_cities) {
  city_data <- data_summary %>%
    filter(City == current_city)
  ribbon_data <- city_data %>%
    filter(treat != "original", !is.na(ci_lower), !is.na(ci_upper))
  city_label <- get_city_label(current_city)
  city_y_scale <- make_city_y_scale(c(city_data$value, ribbon_data$ci_lower, ribbon_data$ci_upper))

  p <- ggplot(city_data, aes(x = OD, y = value, color = treat, fill = treat)) +
    geom_ribbon(
      data = ribbon_data,
      aes(ymin = ci_lower, ymax = ci_upper),
      alpha = 0.18,
      color = NA
    ) +
    geom_errorbar(
      data = ribbon_data,
      aes(ymin = ci_lower, ymax = ci_upper),
      width = 0.10,
      linewidth = 0.70,
      alpha = 0.82,
      show.legend = FALSE
    ) +
    geom_line(linewidth = 1.92) +
    geom_point(size = 7, pch = 21, color = "black", stroke = 1.1) +
    scale_color_manual(values = my_colors, labels = legend_labels) +
    scale_fill_manual(values = my_colors, labels = legend_labels) +
    city_y_scale +
    scale_x_continuous(breaks = seq(1, 10, 1), expand = c(0.05, 0)) +
    labs(title = city_label, x = "Intensity", y = "Normalized emissions", color = NULL, fill = NULL) +
    theme_classic(base_size = 36, base_family = "Arial") +
    theme(
      text = element_text(family = "Arial"),
      axis.line = element_line(linewidth = 1.8),
      axis.ticks = element_line(linewidth = 1.7, color = "black"),
      axis.text = element_text(color = "black", size = 30.75),
      axis.title = element_text(size = 34.5),
      plot.title = element_text(size = 37.5, face = "bold", hjust = 0.5),
      legend.position = "inside",
      legend.position.inside = c(0.31, 0.84),
      plot.background = element_rect(fill = "transparent", color = NA),
      panel.background = element_rect(fill = "transparent", color = NA),
      legend.background = element_rect(fill = "transparent", color = NA),
      legend.key = element_rect(fill = "transparent", color = NA),
      legend.text = element_text(size = 19),
      legend.key.size = grid::unit(0.38, "lines"),
      legend.spacing.y = grid::unit(0.02, "lines"),
      legend.margin = margin(0, 0, 0, 0)
    )

  file_name_svg <- paste0("reconstruction_City", current_city, ".svg")
  output_path <- file.path(output_dir, file_name_svg)
  ggsave(output_path, plot = p, device = "svg", width = 10, height = 8, bg = "transparent")

  p_combined <- ggplot(city_data, aes(x = OD, y = value, color = treat, fill = treat)) +
    geom_ribbon(
      data = ribbon_data,
      aes(ymin = ci_lower, ymax = ci_upper),
      alpha = 0.18,
      color = NA
    ) +
    geom_errorbar(
      data = ribbon_data,
      aes(ymin = ci_lower, ymax = ci_upper),
      width = 0.08,
      linewidth = 0.34,
      alpha = 0.78,
      show.legend = FALSE
    ) +
    geom_line(linewidth = 0.75) +
    geom_point(size = 2.35, pch = 21, color = "black", stroke = 0.45) +
    scale_color_manual(values = my_colors, labels = legend_labels) +
    scale_fill_manual(values = my_colors, labels = legend_labels) +
    city_y_scale +
    scale_x_continuous(breaks = seq(1, 10, 1), expand = c(0.05, 0)) +
    labs(title = city_label, x = "Intensity", y = "Normalized emissions", color = NULL, fill = NULL) +
    guides(
      color = guide_legend(nrow = 2, byrow = TRUE, override.aes = list(linewidth = 1.4, size = 4.6)),
      fill = "none"
    ) +
    theme_classic(base_size = 21.6, base_family = "Arial") +
    theme(
      text = element_text(family = "Arial"),
      axis.line = element_line(linewidth = 0.75),
      axis.ticks = element_line(linewidth = 0.6, color = "black"),
      axis.text = element_text(color = "black", size = 18),
      axis.title = element_text(size = 21.6),
      plot.title = element_text(size = 24, face = "bold", hjust = 0.5, margin = margin(0, 0, 4, 0)),
      legend.text = element_text(size = 16),
      legend.title = element_text(size = 16),
      legend.position = "top",
      legend.direction = "horizontal",
      plot.background = element_rect(fill = "transparent", color = NA),
      panel.background = element_rect(fill = "transparent", color = NA),
      legend.background = element_rect(fill = "transparent", color = NA),
      legend.key = element_rect(fill = "transparent", color = NA),
      legend.box.margin = margin(0, 0, 0, 0),
      legend.margin = margin(0, 0, 0, 0),
      legend.spacing.x = grid::unit(0.10, "in"),
      legend.key.width = grid::unit(0.34, "in"),
      plot.margin = margin(5, 8, 5, 8)
    )
  plot_list[[current_city]] <- p_combined

  cat("Successfully processed and saved to:", output_path, "\n")
}

if (length(plot_list) > 0) {
  n_cols <- 4
  per_page <- 24
  plot_names <- names(plot_list)
  total_pages <- ceiling(length(plot_list) / per_page)

  for (page_idx in seq_len(total_pages)) {
    start_idx <- (page_idx - 1) * per_page + 1
    end_idx <- min(page_idx * per_page, length(plot_list))
    page_plots <- plot_list[start_idx:end_idx]
    n_rows <- per_page / n_cols
    combined_path <- file.path(output_dir, sprintf("reconstruction_all_%02d.svg", page_idx))

    shared_legend <- extract_legend(page_plots[[1]])
    page_plots <- Map(function(plot, panel_idx) {
      if ((panel_idx - 1) %% n_cols == 0) plot else plot + theme(axis.title.y = element_blank())
    }, page_plots, seq_along(page_plots))
    page_plots <- lapply(page_plots, function(plot) plot + theme(legend.position = "none"))
    if (length(page_plots) < per_page) {
      page_plots <- c(page_plots, rep(list(grid::nullGrob()), per_page - length(page_plots)))
    }
    plot_grid <- do.call(gridExtra::arrangeGrob, c(page_plots, ncol = n_cols))

    svglite::svglite(combined_path, width = 3.25 * n_cols, height = 3.05 * n_rows + 1.35, bg = "white")
    if (is.null(shared_legend)) {
      grid::grid.draw(plot_grid)
    } else {
      grid::grid.draw(gridExtra::arrangeGrob(
        shared_legend,
        plot_grid,
        ncol = 1,
        heights = grid::unit.c(grid::unit(1.25, "in"), grid::unit(1, "null"))
      ))
    }
    dev.off()

    cat("Combined plot saved to:", combined_path, "\n")
  }
}
