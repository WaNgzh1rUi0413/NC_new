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
input_dir <- file.path(project_root, "carbon_emission_cal", "output")
offset_group <- Sys.getenv("RECONSTRUCTION_OFFSET_GROUP", "offset_05_00pct")
modified_input_dir <- file.path(input_dir, offset_group)
output_dir <- file.path(project_root, "figures", "reconstruction", offset_group)
rdata_path <- file.path(script_dir, "dp_scripts", offset_group, "reconstruction_input.RData")

if (!dir.exists(output_dir)) {
  dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)
}
if (!dir.exists(dirname(rdata_path))) {
  dir.create(dirname(rdata_path), recursive = TRUE, showWarnings = FALSE)
}

input_files <- c(
  original = file.path(input_dir, "analysis_original.xlsx"),
  modified_capacity = file.path(modified_input_dir, "analysis_modified_capacity.xlsx"),
  modified_degree = file.path(modified_input_dir, "analysis_modified_degree.xlsx"),
  modified_density = file.path(modified_input_dir, "analysis_modified_density.xlsx"),
  modified_speed_limit = file.path(modified_input_dir, "analysis_modified_speed_limit.xlsx")
)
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
  y_breaks <- pretty(c(y_min, y_max), n = 5)
  y_breaks <- y_breaks[y_breaks >= y_min & y_breaks <= y_max]
  if (!any(abs(y_breaks - y_min) < 1e-8)) {
    y_breaks <- sort(c(y_min, y_breaks))
  }
  if (!any(abs(y_breaks - y_max) < 1e-8)) {
    y_breaks <- sort(c(y_breaks, y_max))
  }
  scale_y_continuous(
    limits = c(y_min, y_max),
    breaks = y_breaks,
    labels = function(x) sprintf("%.2f", x),
    expand = c(0, 0)
  )
}

# --- 3. 读取数据并写入 RData ---
read_analysis <- function(path, treat) {
  df <- read_excel(path)
  normalized_cols <- grep("^Normalized_[0-9]+OD$", names(df), value = TRUE)
  if (!"City" %in% names(df) || length(normalized_cols) == 0) {
    stop("Invalid input format in: ", basename(path))
  }
  df$City <- sub("-.*$", "", as.character(df$City))

  df <- df[, c("City", normalized_cols)]
  df$treat <- treat
  df
}

input_data <- mapply(read_analysis, input_files, names(input_files), SIMPLIFY = FALSE)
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
  select(City, treat, OD, value)

all_cities <- sort(unique(data_long$City))
all_treats <- names(input_files)
all_ods <- 1:10

data_long <- expand.grid(
  City = all_cities,
  treat = all_treats,
  OD = all_ods,
  KEEP.OUT.ATTRS = FALSE,
  stringsAsFactors = FALSE
) %>%
  left_join(data_long, by = c("City", "treat", "OD")) %>%
  mutate(treat = factor(treat, levels = all_treats)) %>%
  arrange(City, treat, OD)

save(input_data, data_long, input_files, file = rdata_path)

# --- 4. 城市级循环与可视化 ---
unique_cities <- unique(data_long$City)
plot_list <- vector("list", length(unique_cities))
names(plot_list) <- unique_cities
for (current_city in unique_cities) {
  city_data <- data_long %>%
    filter(City == current_city)
  city_label <- get_city_label(current_city)
  city_y_scale <- make_city_y_scale(city_data$value)

  p <- ggplot(city_data, aes(x = OD, y = value, color = treat, fill = treat)) +
    geom_line(linewidth = 1.92) +
    geom_point(size = 7, pch = 21, color = "black", stroke = 1.1) +
    scale_color_manual(values = my_colors) +
    scale_fill_manual(values = my_colors) +
    city_y_scale +
    scale_x_continuous(breaks = seq(1, 10, 1), expand = c(0.05, 0)) +
    labs(title = city_label, x = "OD Level", y = "Normalized Carbon Emissions", color = NULL, fill = NULL) +
    theme_classic(base_size = 24) +
    theme(
      axis.line = element_line(linewidth = 1.8),
      axis.ticks = element_line(linewidth = 1.7, color = "black"),
      axis.text = element_text(color = "black", size = 20.5),
      axis.title = element_text(size = 23),
      plot.title = element_text(size = 25, face = "bold", hjust = 0.5),
      legend.position = "inside",
      legend.position.inside = c(0.2, 0.8),
      legend.background = element_blank(),
      legend.text = element_text(size = 19)
    )

  file_name_svg <- paste0("reconstruction_City", current_city, ".svg")
  output_path <- file.path(output_dir, file_name_svg)
  ggsave(output_path, plot = p, device = "svg", width = 10, height = 8)

  p_combined <- ggplot(city_data, aes(x = OD, y = value, color = treat, fill = treat)) +
    geom_line(linewidth = 0.75) +
    geom_point(size = 2.35, pch = 21, color = "black", stroke = 0.45) +
    scale_color_manual(values = my_colors) +
    scale_fill_manual(values = my_colors) +
    city_y_scale +
    scale_x_continuous(breaks = seq(1, 10, 1), expand = c(0.05, 0)) +
    labs(title = city_label, x = "OD Level", y = "Normalized Carbon Emissions", color = NULL, fill = NULL) +
    guides(
      color = guide_legend(nrow = 1, byrow = TRUE, override.aes = list(linewidth = 1.6, size = 5.2)),
      fill = guide_legend(nrow = 1, byrow = TRUE)
    ) +
    theme_classic(base_size = 14.4) +
    theme(
      axis.line = element_line(linewidth = 0.75),
      axis.ticks = element_line(linewidth = 0.6, color = "black"),
      axis.text = element_text(color = "black", size = 12),
      axis.title = element_text(size = 14.4),
      plot.title = element_text(size = 16, face = "bold", hjust = 0.5, margin = margin(0, 0, 4, 0)),
      legend.text = element_text(size = 24),
      legend.title = element_text(size = 24),
      legend.position = "top",
      legend.direction = "horizontal",
      legend.background = element_blank(),
      legend.box.margin = margin(0, 0, 0, 0),
      legend.margin = margin(0, 0, 0, 0),
      plot.margin = margin(5, 8, 5, 8)
    )
  plot_list[[current_city]] <- p_combined

  cat("Successfully processed and saved to:", output_path, "\n")
}

if (length(plot_list) > 0) {
  n_cols <- 4
  per_page <- 16
  plot_names <- names(plot_list)
  total_pages <- ceiling(length(plot_list) / per_page)

  for (page_idx in seq_len(total_pages)) {
    start_idx <- (page_idx - 1) * per_page + 1
    end_idx <- min(page_idx * per_page, length(plot_list))
    page_plots <- plot_list[start_idx:end_idx]
    n_rows <- ceiling(length(page_plots) / n_cols)
    combined_path <- file.path(output_dir, sprintf("reconstruction_all_%02d.svg", page_idx))

    shared_legend <- extract_legend(page_plots[[1]])
    page_plots <- lapply(page_plots, function(plot) plot + theme(legend.position = "none"))
    plot_grid <- do.call(gridExtra::arrangeGrob, c(page_plots, ncol = n_cols))

    svglite::svglite(combined_path, width = 3.75 * n_cols, height = 3.05 * n_rows + 1.05)
    if (is.null(shared_legend)) {
      grid::grid.draw(plot_grid)
    } else {
      grid::grid.draw(gridExtra::arrangeGrob(
        shared_legend,
        plot_grid,
        ncol = 1,
        heights = grid::unit.c(grid::unit(1.0, "in"), grid::unit(1, "null"))
      ))
    }
    dev.off()

    cat("Combined plot saved to:", combined_path, "\n")
  }
}
