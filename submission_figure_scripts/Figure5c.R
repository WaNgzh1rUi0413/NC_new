invisible(Sys.setlocale("LC_CTYPE", ".UTF-8"))
figure_script_arg <- grep("^--file=", commandArgs(FALSE), value=TRUE)[1]
figure_library <- file.path(dirname(normalizePath(sub("^--file=", "", figure_script_arg), winslash="/", mustWork=TRUE)), "r_library")
.libPaths(c(figure_library, .libPaths()))
# Figure 5b（最下方：1×--10× OD 的标准化减排小提琴图）。
# 对应成图：四类道路改造策略的半小提琴、散点、趋势线与显著性比较。
# 主要输出：figures/carbon_reduction_violin_1x10_neighbor_seed_summary_revise_10pct.svg。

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
project_root <- if (basename(script_dir) %in% c("visualizers", "Figure5_plotting_code", "submission_figure_scripts")) {
  dirname(script_dir)
} else {
  script_dir
}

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

out_dir <- file.path(project_root, "figures", "submission_check", "Figure5c")
dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)

# --- experiment groups (neighbor_seed_*) ---
experiment_groups_env <- trimws(Sys.getenv("RECONSTRUCTION_EXPERIMENT_GROUPS", ""))
experiment_group_env <- trimws(Sys.getenv("RECONSTRUCTION_EXPERIMENT_GROUP", ""))
if (experiment_groups_env != "") {
  experiment_groups <- trimws(strsplit(experiment_groups_env, ",", fixed = TRUE)[[1]])
} else if (experiment_group_env != "") {
  experiment_groups <- experiment_group_env
} else {
  experiment_groups <- basename(list.dirs(input_dir, recursive = FALSE, full.names = TRUE))
  experiment_groups <- sort(experiment_groups[grepl("^neighbor_seed_[0-9]+$", experiment_groups)])
}
if (length(experiment_groups) == 0) stop("No neighbor_seed_* groups found in: ", input_dir)

treats <- c("modified_capacity", "modified_degree", "modified_density", "modified_speed_limit")
treat_labels <- c(
  modified_capacity = "Road capacity",
  modified_degree = "Average degree",
  modified_density = "Density",
  modified_speed_limit = "Speed limit"
)
treat_colors <- c(
  modified_capacity = "#0d898a",
  modified_degree = "#e18283",
  modified_density = "#f9cc52",
  modified_speed_limit = "#7b68ee"
)
treat_offsets <- c(
  modified_capacity = -0.30,
  modified_degree = -0.10,
  modified_density = 0.10,
  modified_speed_limit = 0.30
)

normalized_cols <- paste0("Normalized_", 1:10, "OD")

read_normalized <- function(path, treat, group) {
  df <- read_excel(path)
  if (!"City" %in% names(df)) stop("Missing City column: ", path)
  df$City <- sub("-.*$", "", as.character(df$City))
  df <- df[, c("City", normalized_cols), drop = FALSE]
  df$treat <- treat
  df$experiment_group <- group
  df
}

# --- original baseline ---
original_path <- file.path(original_dir, "analysis_original.xlsx")
if (!file.exists(original_path)) stop("Missing: ", original_path)
original_df <- read_normalized(original_path, "original", "original") %>%
  pivot_longer(all_of(normalized_cols), names_to = "OD_col", values_to = "orig_value") %>%
  mutate(OD = as.integer(sub("Normalized_([0-9]+)OD", "\\1", OD_col))) %>%
  select(City, OD, orig_value)

# --- modified (mean over experiment groups per City x treat x OD) ---
modified_analysis_path <- function(group, treat) {
  file.path(input_dir, group, paste0("analysis_", treat, ".xlsx"))
}

modified_list <- list()
for (group in experiment_groups) {
  for (treat in treats) {
    path <- modified_analysis_path(group, treat)
    if (!file.exists(path)) {
      stop("Missing: ", path)
    }
    modified_list[[length(modified_list) + 1]] <- read_normalized(path, treat, group)
  }
}
if (length(modified_list) == 0) stop("No modified analysis files found")

modified_long <- bind_rows(modified_list) %>%
  pivot_longer(all_of(normalized_cols), names_to = "OD_col", values_to = "mod_value") %>%
  mutate(OD = as.integer(sub("Normalized_([0-9]+)OD", "\\1", OD_col))) %>%
  group_by(City, treat, OD) %>%
  summarise(mod_value = mean(mod_value, na.rm = TRUE), .groups = "drop")

# --- reduction ratio: (orig - mod) / orig, keep only > 0 ---
plotdata <- modified_long %>%
  inner_join(original_df, by = c("City", "OD")) %>%
  mutate(reduction = (orig_value - mod_value) / orig_value) %>%
  filter(is.finite(reduction), reduction > 0) %>%
  mutate(
    treat = factor(treat, levels = treats),
    OD_Label = factor(paste0(OD, "OD"), levels = paste0(1:10, "OD")),
    x_pos = OD + treat_offsets[as.character(treat)]
  )

if (nrow(plotdata) == 0) stop("No positive-reduction samples to plot")

trend_centers <- plotdata %>%
  group_by(treat, OD) %>%
  summarise(center = median(reduction, na.rm = TRUE), .groups = "drop") %>%
  mutate(x_pos = OD + treat_offsets[as.character(treat)])

y_min <- 0
y_max <- stats::quantile(plotdata$reduction, 0.99, na.rm = TRUE)
y_max <- ceiling(y_max / 0.05) * 0.05
y_span <- y_max - y_min

# --- pairwise significance across the 4 treatments per OD ---
pairwise_specs <- tibble::tribble(
  ~group1,              ~group2,              ~level,
  "modified_capacity",  "modified_degree",    1,
  "modified_degree",    "modified_density",   2,
  "modified_density",   "modified_speed_limit", 3,
  "modified_capacity",  "modified_density",   4,
  "modified_degree",    "modified_speed_limit", 5,
  "modified_capacity",  "modified_speed_limit", 6
)

run_pairwise_t <- function(od_val, g1, g2) {
  d1 <- plotdata$reduction[plotdata$OD == od_val & plotdata$treat == g1]
  d2 <- plotdata$reduction[plotdata$OD == od_val & plotdata$treat == g2]
  if (length(d1) < 2 || length(d2) < 2) return(NA_real_)
  res <- tryCatch(t.test(d1, d2), error = function(e) NULL)
  if (is.null(res)) NA_real_ else res$p.value
}

pairwise_tests <- tidyr::crossing(OD = 1:10, pairwise_specs) %>%
  rowwise() %>%
  mutate(
    p_value = run_pairwise_t(OD, group1, group2),
    label = if_else(!is.na(p_value) & p_value < 0.05, "**", NA_character_),
    x_start = OD + treat_offsets[group1],
    x_end = OD + treat_offsets[group2],
    y = y_max + y_span * (0.025 + 0.055 * level),
    y_tip = y - y_span * 0.020,
    label_y = y + y_span * 0.022,
    label_x = (x_start + x_end) / 2,
    label_size = 7.0
  ) %>%
  ungroup() %>%
  filter(!is.na(label))

y_plot_max <- if (nrow(pairwise_tests) > 0) {
  max(pairwise_tests$label_y, na.rm = TRUE) + y_span * 0.02
} else {
  y_max + y_span * 0.04
}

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

p <- ggplot(plotdata, aes(x = x_pos, y = reduction)) +
  geom_half_violin(
    aes(fill = treat, color = treat, group = interaction(OD_Label, treat)),
    side = "r",
    position = position_nudge(x = 0.02, y = 0),
    alpha = 0.45,
    trim = FALSE,
    width = 0.36,
    linewidth = 0.45,
    show.legend = FALSE
  ) +
  geom_point(
    aes(color = treat),
    position = position_jitter(width = 0.018, height = 0, seed = 2026),
    size = 2.0,
    alpha = 0.78,
    shape = 16,
    show.legend = TRUE
  ) +
  geom_boxplot(
    aes(color = treat, group = interaction(OD_Label, treat)),
    width = 0.05,
    outlier.shape = NA,
    fill = "white",
    alpha = 0.82,
    linewidth = 0.38,
    fatten = 1.2,
    show.legend = FALSE
  ) +
  geom_line(
    data = trend_centers,
    aes(x = x_pos, y = center, color = treat, group = treat),
    inherit.aes = FALSE,
    linetype = "22",
    linewidth = 1.0,
    show.legend = FALSE
  ) +
  geom_segment(
    data = pairwise_tests,
    aes(x = x_start, xend = x_end, y = y, yend = y),
    inherit.aes = FALSE, color = "black", linewidth = 0.5
  ) +
  geom_segment(
    data = pairwise_tests,
    aes(x = x_start, xend = x_start, y = y, yend = y_tip),
    inherit.aes = FALSE, color = "black", linewidth = 0.5
  ) +
  geom_segment(
    data = pairwise_tests,
    aes(x = x_end, xend = x_end, y = y, yend = y_tip),
    inherit.aes = FALSE, color = "black", linewidth = 0.5
  ) +
  geom_text(
    data = pairwise_tests,
    aes(x = label_x, y = label_y, label = label, size = label_size),
    inherit.aes = FALSE, family = "Arial", fontface = "plain", color = "black"
  ) +
  scale_size_identity() +
  scale_fill_manual(values = treat_colors, labels = treat_labels, guide = "none") +
  scale_color_manual(values = treat_colors, labels = treat_labels, name = NULL) +
  guides(
    color = guide_legend(
      override.aes = list(shape = 16, size = 5.5, alpha = 1, fill = NA, linetype = 0, linewidth = 0)
    )
  ) +
  scale_x_continuous(
    breaks = 1:10,
    labels = paste0(1:10, "OD"),
    expand = expansion(mult = c(0.01, 0.01))
  ) +
  scale_y_continuous(
    breaks = seq(y_min, y_max, 0.05),
    labels = function(x) sprintf("%.0f%%", x * 100),
    expand = expansion(mult = c(0, 0.04))
  ) +
  labs(x = NULL, y = "Normalized emission reduction") +
  base_theme +
  theme(
    legend.position = "top",
    legend.box.margin = margin(t = 4, r = 8, b = 8, l = 8),
    legend.box.just = "center",
    legend.title = element_blank(),
    legend.text = element_text(size = 21, color = "black", face = "plain"),
    axis.text.x = element_text(size = 15.6, color = "black", face = "plain"),
    axis.text.y = element_text(size = 18, color = "black", face = "plain"),
    axis.title.x = element_blank(),
    axis.title.y = element_text(size = 19.2, color = "black", face = "plain", margin = margin(r = 10)),
    plot.margin = margin(20, 24, 18, 20)
  ) +
  coord_cartesian(ylim = c(y_min, y_plot_max), clip = "off")

experiment_label <- if (length(experiment_groups) == 1) experiment_groups[[1]] else "neighbor_seed_summary"
if (ratio_label != "") experiment_label <- paste(experiment_label, ratio_label, sep = "_")
out_file <- file.path(out_dir, paste0("carbon_reduction_violin_1x10_", experiment_label, ".svg"))
ggsave(out_file, plot = p, device = "svg", width = 18, height = 6.8, dpi = 300, bg = "white")
cat("Saved:", out_file, "\n")

if (!requireNamespace("ragg", quietly = TRUE)) stop("Missing R package: ragg")
ggsave(file.path(out_dir, "Figure5c.png"), plot=p, device=ragg::agg_png, width=18, height=6.8, dpi=180, bg="white")
