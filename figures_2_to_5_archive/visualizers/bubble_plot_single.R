library(tidyverse)
library(readxl)
library(grid)

# Override these for quick runs via source()
cluster_source_override <- "features"
# cluster_source_override <- "all_scenarios"
single_specs_override <- NULL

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
project_root <- if (basename(script_dir) == "visualizers") {
  dirname(script_dir)
} else {
  script_dir
}

data_path <- normalizePath(
  file.path(project_root, "data", "数据_0307.xlsx"),
  winslash = "/",
  mustWork = FALSE
)

out_dir <- file.path(project_root, "figures")
dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)

get_cluster_source <- function() {
  arg_value <- sub("^--cluster-source=", "", grep("^--cluster-source=", commandArgs(FALSE), value = TRUE)[1])
  if (!is.na(arg_value) && nzchar(arg_value)) {
    value <- arg_value
  } else if (!is.null(cluster_source_override)) {
    value <- cluster_source_override
  } else if (exists("cluster_source", envir = .GlobalEnv)) {
    value <- get("cluster_source", envir = .GlobalEnv)
  } else {
    value <- Sys.getenv("NC_CLUSTER_SOURCE", "all_scenarios")
  }

  value <- tolower(gsub("[ -]", "_", value))
  if (value %in% c("features", "feature")) {
    return("features")
  }
  if (value %in% c("all_scenarios", "all_scenario", "all_scenrioas", "scenario", "scenarios")) {
    return("all_scenarios")
  }
  stop("Unknown cluster source: ", value, ". Use 'features' or 'all_scenarios'.")
}

cluster_source <- get_cluster_source()
feature_cluster_path <- file.path(
  project_root,
  "cluster",
  "cluster_result",
  "clustered_data_hierarchical_2_clusters_FEATURES.xlsx"
)

base_cluster_colors <- c(
  resilient = "#ADE7A8",
  sensitive = "#FBD9BD"
)
cluster_colors <- if (cluster_source == "features") {
  c(
    resilient = unname(base_cluster_colors["sensitive"]),
    sensitive = unname(base_cluster_colors["resilient"])
  )
} else {
  base_cluster_colors
}

city_data_raw <- read_excel(data_path, sheet = "Sheet3")

if (cluster_source == "features") {
  feature_clusters <- read_excel(feature_cluster_path) %>%
    transmute(
      City = City,
      Cluster = dplyr::case_when(
        as.integer(Cluster) == 0L ~ "resilient",
        as.integer(Cluster) == 1L ~ "sensitive",
        TRUE ~ NA_character_
      )
    )

  city_data_raw <- city_data_raw %>%
    select(-any_of("kind")) %>%
    left_join(feature_clusters, by = "City")
} else {
  city_data_raw <- city_data_raw %>%
    mutate(Cluster = kind)
}

emission_specs <- tibble::tibble(
  od_label = paste0(1:10, "OD"),
  emission_col = c(
    "Normalized carbon emissions_OD",
    paste0("Normalized carbon emissions_", 2:10, "OD")
  )
)

missing_emission_cols <- setdiff(emission_specs$emission_col, names(city_data_raw))
if (length(missing_emission_cols) > 0) {
  stop("Missing emission columns: ", paste(missing_emission_cols, collapse = ", "))
}

build_plot_data <- function(emission_col) {
  city_data_raw %>%
    transmute(
      City = City,
      Cluster = factor(Cluster, levels = c("resilient", "sensitive")),
      Density = as.numeric(Density),
      `Average degree` = as.numeric(`Average degree`),
      `Average capacity` = as.numeric(`Average capacity`),
      `Average speed limit` = as.numeric(`Average speed limit`),
      `Normalized carbon emission` = as.numeric(.data[[emission_col]])
    ) %>%
    filter(!is.na(Cluster), !is.na(`Normalized carbon emission`))
}

cluster_difference_rows <- list()

source_output_name <- function(filename) {
  if (cluster_source == "features") {
    sub("\\.svg$", "_features.svg", filename)
  } else {
    filename
  }
}

append_output_suffix <- function(filename, suffix) {
  sub("\\.svg$", paste0("_", suffix, ".svg"), filename)
}

make_single_plot <- function(data, x_var, x_label, filename, od_label) {
  plot_df <- data %>%
    filter(!is.na(.data[[x_var]]))

  cluster_centers <- plot_df %>%
    group_by(Cluster) %>%
    summarise(
      x_center = mean(.data[[x_var]], na.rm = TRUE),
      y_center = mean(`Normalized carbon emission`, na.rm = TRUE),
      n = n(),
      .groups = "drop"
    )

  cluster_stats <- plot_df %>%
    group_by(Cluster) %>%
    summarise(
      mean_x = mean(.data[[x_var]], na.rm = TRUE),
      sd_x = sd(.data[[x_var]], na.rm = TRUE),
      mean_emission = mean(`Normalized carbon emission`, na.rm = TRUE),
      sd_emission = sd(`Normalized carbon emission`, na.rm = TRUE),
      n = n(),
      .groups = "drop"
    )

  resilient_center_x <- cluster_stats$mean_x[cluster_stats$Cluster == "resilient"]
  sensitive_center_x <- cluster_stats$mean_x[cluster_stats$Cluster == "sensitive"]
  resilient_center_emission <- cluster_stats$mean_emission[cluster_stats$Cluster == "resilient"]
  sensitive_center_emission <- cluster_stats$mean_emission[cluster_stats$Cluster == "sensitive"]
  difference_x <- sensitive_center_x - resilient_center_x
  difference_emission <- sensitive_center_emission - resilient_center_emission

  test_values <- if (cluster_source == "features") {
    plot_df$`Normalized carbon emission`
  } else {
    plot_df[[x_var]]
  }
  test_variable <- if (cluster_source == "features") {
    "Normalized emissions"
  } else {
    x_label
  }
  test_method <- if (cluster_source == "features") {
    "cluster_y_difference"
  } else {
    "cluster_x_difference"
  }
  difference_tested <- if (cluster_source == "features") {
    difference_emission
  } else {
    difference_x
  }

  p_value <- if (nrow(cluster_stats) == 2 && all(cluster_stats$n > 1)) {
    t.test(test_values ~ plot_df$Cluster)$p.value
  } else {
    NA_real_
  }
  significance_label <- ifelse(is.finite(p_value) && p_value < 0.05, "**", "ns")

  cluster_difference_rows[[length(cluster_difference_rows) + 1]] <<- tibble(
    od_label = od_label,
    variable = x_label,
    cluster_source = cluster_source,
    significance_test = test_method,
    tested_variable = test_variable,
    resilient_center_x = resilient_center_x,
    sensitive_center_x = sensitive_center_x,
    resilient_center_emission = resilient_center_emission,
    sensitive_center_emission = sensitive_center_emission,
    difference_sensitive_minus_resilient_x = difference_x,
    difference_sensitive_minus_resilient_emission = difference_emission,
    difference_sensitive_minus_resilient = difference_tested,
    p_value = p_value,
    significant = significance_label
  )

  x_range <- range(plot_df[[x_var]], na.rm = TRUE)
  y_range <- range(plot_df$`Normalized carbon emission`, na.rm = TRUE)
  y_span <- diff(y_range)
  x_span <- diff(x_range)
  bracket_offset <- 0.1
  bracket_tip <- 0.05
  bracket_label_offset <- 0.15
  bracket_df <- if (cluster_source == "features") {
    tibble(
      x = max(plot_df[[x_var]], na.rm = TRUE) + x_span * bracket_offset,
      x_tip = max(plot_df[[x_var]], na.rm = TRUE) + x_span * bracket_tip,
      y_start = min(cluster_centers$y_center, na.rm = TRUE),
      y_end = max(cluster_centers$y_center, na.rm = TRUE),
      label_x = max(plot_df[[x_var]], na.rm = TRUE) + x_span * bracket_label_offset,
      label_y = mean(cluster_centers$y_center, na.rm = TRUE),
      label = significance_label
    )
  } else {
    tibble(
      x_start = min(cluster_centers$x_center, na.rm = TRUE),
      x_end = max(cluster_centers$x_center, na.rm = TRUE),
      y = max(plot_df$`Normalized carbon emission`, na.rm = TRUE) + y_span * bracket_offset,
      y_tip = max(plot_df$`Normalized carbon emission`, na.rm = TRUE) + y_span * bracket_tip,
      label_x = mean(cluster_centers$x_center, na.rm = TRUE),
      label_y = max(plot_df$`Normalized carbon emission`, na.rm = TRUE) + y_span * bracket_label_offset,
      label = significance_label
    )
  }

  p <- plot_df %>%
    ggplot(aes(
      x = .data[[x_var]],
      y = `Normalized carbon emission`,
      color = Cluster
    )) +
    geom_point(size = 4.6, alpha = 0.86) +
    {
      if (cluster_source == "features") {
        geom_hline(
          data = cluster_centers,
          aes(yintercept = y_center),
          color = "black",
          linetype = "22",
          linewidth = 0.65,
          alpha = 0.9
        )
      } else {
        geom_vline(
          data = cluster_centers,
          aes(xintercept = x_center),
          color = "black",
          linetype = "22",
          linewidth = 0.65,
          alpha = 0.9
        )
      }
    } +
    geom_point(
      data = cluster_centers,
      aes(x = x_center, y = y_center, fill = Cluster),
      inherit.aes = FALSE,
      shape = 21,
      color = "black",
      size = 5.4,
      stroke = 0.95
    ) +
    {
      if (cluster_source == "features") {
        list(
          geom_segment(
            data = bracket_df,
            aes(x = x, xend = x, y = y_start, yend = y_end),
            inherit.aes = FALSE,
            color = "black",
            linewidth = 0.65
          ),
          geom_segment(
            data = bracket_df,
            aes(x = x, xend = x_tip, y = y_start, yend = y_start),
            inherit.aes = FALSE,
            color = "black",
            linewidth = 0.65
          ),
          geom_segment(
            data = bracket_df,
            aes(x = x, xend = x_tip, y = y_end, yend = y_end),
            inherit.aes = FALSE,
            color = "black",
            linewidth = 0.65
          ),
          geom_text(
            data = bracket_df,
            aes(x = label_x, y = label_y, label = label),
            inherit.aes = FALSE,
            family = "Arial",
            fontface = "bold",
            size = 6.2,
            color = "black"
          )
        )
      } else {
        list(
          geom_segment(
            data = bracket_df,
            aes(x = x_start, xend = x_end, y = y, yend = y),
            inherit.aes = FALSE,
            color = "black",
            linewidth = 0.65
          ),
          geom_segment(
            data = bracket_df,
            aes(x = x_start, xend = x_start, y = y, yend = y_tip),
            inherit.aes = FALSE,
            color = "black",
            linewidth = 0.65
          ),
          geom_segment(
            data = bracket_df,
            aes(x = x_end, xend = x_end, y = y, yend = y_tip),
            inherit.aes = FALSE,
            color = "black",
            linewidth = 0.65
          ),
          geom_text(
            data = bracket_df,
            aes(x = label_x, y = label_y, label = label),
            inherit.aes = FALSE,
            family = "Arial",
            fontface = "bold",
            size = 6.2,
            color = "black"
          )
        )
      }
    } +
    scale_color_manual(values = cluster_colors, guide = "none") +
    scale_fill_manual(values = cluster_colors, guide = "none") +
    scale_x_continuous(
      breaks = scales::pretty_breaks(n = 4)
    ) +
    scale_y_continuous(
      breaks = scales::pretty_breaks(n = 5),
      labels = function(x) sprintf("%.2f", x)
    ) +
    coord_cartesian(xlim = x_range, ylim = y_range, clip = "off") +
    labs(x = x_label, y = "Normalized emissions") +
    theme_classic(base_size = 18) +
    theme(
      text = element_text(family = "Arial", color = "black"),
      panel.background = element_rect(fill = "transparent", color = NA),
      plot.background = element_rect(fill = "transparent", color = NA),
      axis.line = element_line(color = "black", linewidth = 0.975),
      axis.ticks = element_line(color = "black", linewidth = 0.825),
      axis.title.x = element_text(size = 23.4),
      axis.title.y = element_text(size = 21.06),
      axis.text.x = element_text(color = "black", size = 21),
      axis.text.y = element_text(color = "black", size = 18.9),
      plot.margin = margin(14, 10, 8, 8)
    )

  ggsave(
    file.path(out_dir, source_output_name(filename)),
    plot = p,
    width = 4.1,
    height = 3.6,
    dpi = 600,
    device = "svg",
    bg = "transparent"
  )
}

single_specs <- if (!is.null(single_specs_override)) {
  single_specs_override
} else {
  tibble::tribble(
    ~x_var, ~x_label, ~filename,
    "Density", "Density", "bubble_single_density_nc.svg",
    "Average degree", "Average degree", "bubble_single_average_degree_nc.svg",
    "Average capacity", "Road capacity", "bubble_single_average_capacity_nc.svg",
    "Average speed limit", "Speed limit", "bubble_single_average_speed_limit_nc.svg"
  )
}

for (emission_spec in seq_len(nrow(emission_specs))) {
  plot_data <- build_plot_data(emission_specs$emission_col[emission_spec])

  purrr::pwalk(single_specs, function(x_var, x_label, filename) {
    make_single_plot(
      plot_data,
      x_var,
      x_label,
      append_output_suffix(filename, emission_specs$od_label[emission_spec]),
      emission_specs$od_label[emission_spec]
    )
  })
}

cluster_difference_summary <- bind_rows(cluster_difference_rows)
write_csv(
  cluster_difference_summary,
  file.path(
    out_dir,
    if (cluster_source == "features") {
      "bubble_single_cluster_difference_summary_1_10OD_features.csv"
    } else {
      "bubble_single_cluster_difference_summary_1_10OD.csv"
    }
  )
)
