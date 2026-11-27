library(cowplot)
library(ggplot2)
library(RColorBrewer)
library(dplyr)
library(tidyr)
library(readxl)
library(svglite)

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
project_root <- if (basename(script_dir) == "visualizers") dirname(script_dir) else script_dir
data_dir <- file.path(project_root, "data")
data_files <- list.files(data_dir, pattern = "0307\\.xlsx$", full.names = TRUE)
if (length(data_files) == 0) {
  stop("No *0307.xlsx metadata file found in: ", data_dir)
}
data_path <- data_files[[1]]

out_dir <- file.path(project_root, "figures")
dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)

raw_data <- readxl::read_excel(data_path)

indicator_map <- c(
  "Average degree" = "Average degree",
  "Clustering coefficient" = "Clustering coefficient",
  "Transitivity" = "Transitivity",
  "Pearson degree correlation" = "Pearson degree correlation",
  "Average node strength" = "Average node strength",
  "Characteristic path length" = "Characteristic path length",
  "Density" = "Density",
  "Efficiency" = "Efficiency",
  "Road capacity" = "Average capacity",
  "Speed limit" = "Average speed limit"
)

available_labels <- names(indicator_map)[indicator_map %in% names(raw_data)]
if (length(available_labels) < 2) {
  stop("Need at least two available indicator columns in: ", data_path)
}

missing_labels <- names(indicator_map)[!indicator_map %in% names(raw_data)]
if (length(missing_labels) > 0) {
  message("Skipping unavailable indicators: ", paste(missing_labels, collapse = ", "))
}

indicator_data <- raw_data %>%
  select(all_of(unname(indicator_map[available_labels]))) %>%
  rename_with(
    .fn = function(cols) names(indicator_map)[match(cols, indicator_map)],
    .cols = everything()
  ) %>%
  mutate(across(everything(), as.numeric))

compute_pair <- function(feature_1, feature_2, df) {
  x <- df[[feature_1]]
  y <- df[[feature_2]]
  valid <- is.finite(x) & is.finite(y)
  if (sum(valid) < 3 || sd(x[valid]) == 0 || sd(y[valid]) == 0) {
    return(data.frame(
      Feature_1 = feature_1,
      Feature_2 = feature_2,
      Correlation = NA_real_,
      P_Value = NA_real_
    ))
  }
  test_result <- suppressWarnings(cor.test(x[valid], y[valid], method = "pearson"))
  data.frame(
    Feature_1 = feature_1,
    Feature_2 = feature_2,
    Correlation = unname(test_result$estimate),
    P_Value = test_result$p.value
  )
}

coor_df <- bind_rows(lapply(available_labels, function(feature_1) {
  bind_rows(lapply(available_labels, function(feature_2) {
    compute_pair(feature_1, feature_2, indicator_data)
  }))
}))

coor_df$Adjusted_P_Value <- p.adjust(coor_df$P_Value, method = "BH")
coor_df$P_Value <- coor_df$Adjusted_P_Value

desired_order <- rev(available_labels)
merged_data <- coor_df %>%
  filter(!is.na(Correlation), !is.na(P_Value)) %>%
  mutate(
    Feature_1 = factor(Feature_1, levels = desired_order),
    Feature_2 = factor(Feature_2, levels = desired_order),
    fdr_group = cut(
      P_Value,
      breaks = c(0, 0.0001, 0.001, 0.01, 0.05, 0.1, 1),
      labels = c("<0.0001", "<0.001", "<0.01", "<0.05", "<0.1", ">0.1"),
      include.lowest = TRUE
    ),
    fdr_group_2 = cut(
      P_Value,
      breaks = c(0, 0.0001, 0.001, 0.01, 0.05, 1),
      labels = c("<0.0001", "<0.001", "<0.01", "<0.05", ">0.05"),
      include.lowest = TRUE
    )
  )

p <- ggplot2::ggplot() +
  geom_hline(yintercept = desired_order, color = "#E8E8E8") +
  geom_vline(xintercept = desired_order, color = "#F0F0F0", linewidth = 0.25) +
  geom_point(
    data = subset(merged_data, Correlation < 0),
    shape = 19,
    stroke = 0,
    aes(x = Feature_1, y = Feature_2, size = abs(Correlation), color = fdr_group)
  ) +
  geom_point(
    data = subset(merged_data, Correlation >= 0),
    shape = 21,
    stroke = 0.15,
    color = "black",
    aes(x = Feature_1, y = Feature_2, size = abs(Correlation), fill = fdr_group_2)
  ) +
  scale_size_continuous(limits = c(0, 1), breaks = seq(0.2, 1, by = 0.2), range = c(3.8, 11.5)) +
  scale_fill_manual(values = c(rev(brewer.pal(9, "Reds"))[5:8], "#E8E8E8"), drop = FALSE) +
  scale_color_manual(values = c(rev(brewer.pal(9, "YlGnBu"))[1:5], "#E8E8E8"), drop = FALSE) +
  scale_x_discrete(limits = desired_order) +
  scale_y_discrete(limits = desired_order) +
  cowplot::theme_cowplot() +
  theme(
    panel.grid.major = element_blank(),
    panel.border = element_rect(color = "black", fill = NA, linewidth = 1),
    axis.text.x = element_text(size = 13, angle = 45, hjust = 1, color = "black"),
    axis.text.y = element_text(size = 13, color = "black"),
    axis.ticks = element_blank(),
    plot.title = element_text(size = 19, hjust = 0.5, face = "bold"),
    legend.title = element_text(size = 11),
    legend.text = element_text(size = 10)
  ) +
  labs(
    color = "Negative\ncorrelation\nFDR",
    size = "|Pearson correlation|",
    fill = "Positive\ncorrelation\nFDR",
    x = "",
    y = "",
    title = "Correlation between topological indicators"
  ) +
  guides(
    fill = guide_legend(override.aes = list(size = 4), order = 3),
    color = guide_legend(override.aes = list(size = 4), order = 2),
    size = guide_legend(
      override.aes = list(
        shape = 21,
        size = c(4, 6, 8, 10, 12),
        fill = "white",
        colour = "black",
        stroke = 0.5
      ),
      order = 1
    )
  )

svg_path <- file.path(out_dir, "matrix_cor.svg")
png_path <- file.path(out_dir, "matrix_cor.png")
ggsave(filename = svg_path, plot = p, device = "svg", width = 11.5, height = 8.8, units = "in")
ggsave(filename = png_path, plot = p, width = 11.5, height = 8.8, units = "in", dpi = 300)
message("Saved: ", svg_path)
message("Saved: ", png_path)
