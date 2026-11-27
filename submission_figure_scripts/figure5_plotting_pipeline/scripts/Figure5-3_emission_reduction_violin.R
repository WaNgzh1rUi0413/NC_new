# 图 5-3（最下方：1×--10× OD 的标准化减排小提琴图）。
# 对应成图：四类道路改造策略的半小提琴、散点、趋势线与显著性比较。
# 主要输出：output/Figure5-3_emission_reduction_violin.svg。

user_library <- file.path(
  Sys.getenv("LOCALAPPDATA"),
  "R",
  "win-library",
  paste(R.version$major, sub("\\..*$", "", R.version$minor), sep = ".")
)
dir.create(user_library, recursive = TRUE, showWarnings = FALSE)
.libPaths(c(user_library, .libPaths()))

library(ggplot2)
library(ggprism)
library(gghalves)
library(readxl)
library(dplyr)
library(tidyr)

find_script_dir <- function() {
  if (file.exists(file.path(getwd(), "Figure5-3_emission_reduction_violin.R"))) {
    return(getwd())
  }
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
package_dir <- if (file.exists(file.path(getwd(), "Figure5-3_emission_reduction_violin.R"))) "." else script_dir
project_root_env <- trimws(Sys.getenv("FIGURE5_PROJECT_ROOT", ""))
project_root <- if (project_root_env != "") {
  normalizePath(project_root_env, winslash = "/", mustWork = TRUE)
} else {
  normalizePath(
    file.path(script_dir, ".."),
    winslash = "/",
    mustWork = TRUE
  )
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

out_dir <- file.path(package_dir, "output")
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
  modified_capacity = "#6985C2",
  modified_degree = "#92B6DB",
  modified_density = "#D8A5D1",
  modified_speed_limit = "#A091CE"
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
    label_size = 4.2
  ) %>%
  ungroup() %>%
  filter(!is.na(label))

y_plot_max <- if (nrow(pairwise_tests) > 0) {
  max(pairwise_tests$label_y, na.rm = TRUE) + y_span * 0.02
} else {
  y_max + y_span * 0.04
}

base_theme <- theme_prism(base_size = 12) +
  theme(
    text = element_text(family = "Arial", color = "black", face = "plain"),
    panel.grid = element_blank(),
    panel.background = element_rect(fill = "transparent", color = NA),
    plot.background = element_rect(fill = "transparent", color = NA),
    legend.background = element_rect(fill = "transparent", color = NA),
    axis.line = element_line(linewidth = 0.55, color = "black"),
    axis.ticks = element_line(linewidth = 0.45, color = "black"),
    axis.ticks.length = unit(3, "pt")
  )

p <- ggplot(plotdata, aes(x = x_pos, y = reduction)) +
  geom_half_violin(
    aes(fill = treat, color = treat, group = interaction(OD_Label, treat)),
    side = "r",
    position = position_nudge(x = 0.02, y = 0),
    alpha = 0.45,
    # 仅绘制观测到的正减排范围，避免核密度尾部越过 0% 基线。
    trim = TRUE,
    width = 0.36,
    linewidth = 0.45,
    show.legend = FALSE
  ) +
  geom_point(
    aes(color = treat),
    position = position_jitter(width = 0.018, height = 0, seed = 2026),
    size = 1.2,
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
    median.linewidth = 0.46,
    show.legend = FALSE
  ) +
  geom_line(
    data = trend_centers,
    aes(x = x_pos, y = center, color = treat, group = treat),
    inherit.aes = FALSE,
    linetype = "22",
    linewidth = 0.65,
    show.legend = FALSE
  ) +
  geom_segment(
    data = pairwise_tests,
    aes(x = x_start, xend = x_end, y = y, yend = y),
    inherit.aes = FALSE, color = "black", linewidth = 0.3
  ) +
  geom_segment(
    data = pairwise_tests,
    aes(x = x_start, xend = x_start, y = y, yend = y_tip),
    inherit.aes = FALSE, color = "black", linewidth = 0.3
  ) +
  geom_segment(
    data = pairwise_tests,
    aes(x = x_end, xend = x_end, y = y, yend = y_tip),
    inherit.aes = FALSE, color = "black", linewidth = 0.3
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
      override.aes = list(shape = 16, size = 3.5, alpha = 1, fill = NA, linetype = 0, linewidth = 0)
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
    expand = expansion(mult = c(0, 0.01))
  ) +
  labs(x = "Demand intensity", y = "Normalized emissions reduction") +
  base_theme +
  theme(
    legend.position = "top",
    legend.justification = "center",
    legend.key.width = grid::unit(12, "pt"),
    legend.spacing.x = grid::unit(3, "pt"),
    legend.box.spacing = grid::unit(0, "pt"),
    legend.margin = margin(0, 0, 0, 0),
    legend.box.margin = margin(t = 2, r = 4, b = 1, l = 4),
    legend.box.just = "center",
    legend.title = element_blank(),
    legend.text = element_text(size = 12.0, color = "black", face = "plain", margin = margin(l = 1, r = 5)),
    axis.text.x = element_text(size = 10.5, color = "black", face = "plain"),
    axis.text.y = element_text(size = 10.5, color = "black", face = "plain"),
    axis.title.x = element_text(size = 11.5, color = "black", face = "plain", margin = margin(t = 5)),
    axis.title.y = element_text(size = 11.5, color = "black", face = "plain", margin = margin(r = 7)),
    plot.margin = margin(3, 10, 8, 10)
  ) +
  # 显著性标注已经包含在 y_plot_max 内，可安全裁切面板外几何对象。
  coord_cartesian(ylim = c(y_min, y_plot_max), clip = "on")

out_file <- file.path(out_dir, "Figure5-3_emission_reduction_violin.svg")
figure_width_cm <- 33
figure_height_cm <- 8
ggsave(
  out_file,
  plot = p,
  device = svglite::svglite,
  width = figure_width_cm,
  height = figure_height_cm,
  units = "cm",
  bg = "transparent"
)
# ragg 在部分 Windows 环境中无法写入含中文字符的目录；预览仅用于本地质检。
preview_file <- file.path(Sys.getenv("TEMP"), "Figure5-3_emission_reduction_violin_preview.png")
ggsave(
  preview_file,
  plot = p,
  device = ragg::agg_png,
  width = figure_width_cm,
  height = figure_height_cm,
  units = "cm",
  res = 180,
  bg = "white"
)
qa_pdf <- file.path(Sys.getenv("TEMP"), "Figure5-3_emission_reduction_violin_QA.pdf")
grDevices::cairo_pdf(
  qa_pdf,
  width = figure_width_cm / 2.54,
  height = figure_height_cm / 2.54,
  family = "Arial"
)
print(p)
grDevices::dev.off()
cat("Saved:", out_file, "\n")
