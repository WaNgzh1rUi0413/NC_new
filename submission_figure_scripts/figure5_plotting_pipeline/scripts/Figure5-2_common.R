# 图 5-2 公共数据与导出函数。
# 本文件不绘制子图；图 5-2-1、图 5-2-2、图 5-2-3 各自由独立脚本生成。

suppressPackageStartupMessages({
  library(dplyr)
  library(tidyr)
  library(ggplot2)
  library(svglite)
  library(ragg)
})

get_script_dir <- function() {
  # R 4.6.1 on this Windows host cannot normalize a non-ASCII --file path.
  # Running from the package directory keeps every package path relative and stable.
  if (file.exists(file.path(getwd(), "Figure5-2_common.R"))) {
    return(getwd())
  }
  file_arg <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
  if (length(file_arg) > 0) {
    return(dirname(normalizePath(sub("^--file=", "", file_arg[1]), winslash = "/", mustWork = TRUE)))
  }
  normalizePath(getwd(), winslash = "/", mustWork = TRUE)
}

package_dir <- get_script_dir()
package_cwd <- file.exists(file.path(getwd(), "Figure5-2_common.R"))
source_dir <- if (package_cwd) "source_data" else file.path(package_dir, "source_data")
output_dir <- if (package_cwd) "output" else file.path(package_dir, "output")
dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)

strategy_file <- file.path(source_dir, "Figure5-2_strategy_map_source_data.csv")
top10_file <- file.path(source_dir, "Figure5-2_top10_city_labels_source_data.csv")
missing_files <- c(strategy_file, top10_file)[!file.exists(c(strategy_file, top10_file))]
if (length(missing_files) > 0) {
  stop("Missing Figure 5-2 source data: ", paste(missing_files, collapse = ", "))
}

strategy_levels <- c("Road capacity", "Average degree", "Density", "Speed limit")
strategy_colors <- c(
  "Road capacity" = "#6985C2",
  "Average degree" = "#92B6DB",
  "Density" = "#D8A5D1",
  "Speed limit" = "#A091CE"
)
treat_to_strategy <- c(
  modified_capacity = "Road capacity",
  modified_degree = "Average degree",
  modified_density = "Density",
  modified_speed_limit = "Speed limit"
)

strategy_map <- read.csv(strategy_file, stringsAsFactors = FALSE) %>%
  mutate(
    City = as.character(City),
    strategy = factor(unname(treat_to_strategy[treat]), levels = strategy_levels)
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

top10_common <- read.csv(top10_file, stringsAsFactors = FALSE) %>%
  mutate(
    City = as.character(City),
    label = paste0(city_name, "  (GGMCF #", ggmcf_rank, ")")
  )

stopifnot(
  nrow(top10_common) == 10,
  n_distinct(top10_common$City) == 10,
  !any(is.na(strategy_map$strategy)),
  all(
    strategy_share %>%
      group_by(OD) %>%
      summarise(total = sum(n_cities), .groups = "drop") %>%
      pull(total) == 104
  )
)

save_component <- function(plot, stem, width_mm, height_mm) {
  for (extension in c("svg", "pdf", "png")) {
    path <- file.path(output_dir, paste0(stem, ".", extension))
    if (extension == "svg") {
      ggsave(path, plot = plot, width = width_mm, height = height_mm, units = "mm",
             device = svglite::svglite, bg = "transparent", limitsize = FALSE)
    } else if (extension == "pdf") {
      ggsave(path, plot = plot, width = width_mm, height = height_mm, units = "mm",
             device = grDevices::cairo_pdf, bg = "white", limitsize = FALSE)
    } else {
      # ragg on this Windows/R build cannot open a Unicode working path directly.
      # Render through an ASCII temporary path, then copy into the requested package.
      temporary_png <- tempfile(fileext = ".png")
      ggsave(temporary_png, plot = plot, width = width_mm, height = height_mm, units = "mm",
             dpi = 600, device = ragg::agg_png, bg = "white", limitsize = FALSE)
      if (!file.copy(temporary_png, path, overwrite = TRUE)) {
        stop("Could not copy PNG into package output: ", path)
      }
      unlink(temporary_png)
    }
  }
}
