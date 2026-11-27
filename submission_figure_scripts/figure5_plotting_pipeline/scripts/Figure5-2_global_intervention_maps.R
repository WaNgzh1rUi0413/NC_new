# 图 5-2（中部上排：1×、5×、10× OD 三张全球干预地图）。
# 对应子图：Low demand、Intervention crossover、High demand 三个地图面板。
# 本脚本只绘制三联地图；图 5-2-2 和图 5-2-3 由两个独立脚本生成。
# 主要输出：output/Figure5-2_global_intervention_maps.svg/pdf/tiff/png。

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
library(maps)

get_script_dir <- function() {
  if (file.exists(file.path(getwd(), "Figure5-2_global_intervention_maps.R"))) {
    return(getwd())
  }
  file_arg <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
  if (length(file_arg) > 0) {
    return(dirname(normalizePath(sub("^--file=", "", file_arg[1]), winslash = "/", mustWork = TRUE)))
  }
  normalizePath(getwd(), winslash = "/", mustWork = TRUE)
}

normalize_key <- function(x) {
  gsub("[^a-z0-9]", "", tolower(iconv(x, to = "ASCII//TRANSLIT")))
}

script_dir <- get_script_dir()
package_cwd <- file.exists(file.path(getwd(), "Figure5-2_global_intervention_maps.R"))
source_dir <- if (package_cwd) "source_data" else file.path(script_dir, "source_data")
output_dir <- if (package_cwd) "output" else file.path(script_dir, "output")
dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)
city_coordinate_file <- file.path(source_dir, "Figure5-2_city_coordinates_104.csv")
strategy_source_file <- file.path(source_dir, "Figure5-2_strategy_map_source_data.csv")
top10_source_file <- file.path(source_dir, "Figure5-2_top10_city_labels_source_data.csv")

required_files <- c(city_coordinate_file, strategy_source_file, top10_source_file)
missing_files <- required_files[!file.exists(required_files)]
if (length(missing_files) > 0) {
  stop("Missing input files: ", paste(missing_files, collapse = ", "))
}

city_coordinates <- read.csv(city_coordinate_file, stringsAsFactors = FALSE) %>%
  transmute(
    City = as.character(City),
    country,
    latitude,
    longitude,
    coordinate_source
  )

stopifnot(
  nrow(city_coordinates) == 104,
  n_distinct(city_coordinates$City) == 104,
  all(is.finite(city_coordinates$latitude)),
  all(is.finite(city_coordinates$longitude)),
  all(abs(city_coordinates$latitude) <= 90),
  all(abs(city_coordinates$longitude) <= 180)
)

strategy_levels <- c(
  "Road capacity",
  "Average degree",
  "Density",
  "Speed limit"
)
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
selected_od <- c(1L, 5L, 10L)
stage_labels <- c(
  "1\u00d7 OD  |  Low demand",
  "5\u00d7 OD  |  Intervention crossover",
  "10\u00d7 OD  |  High demand"
)

strategy_map_source <- read.csv(strategy_source_file, stringsAsFactors = FALSE) %>%
  mutate(City = as.character(City), OD = as.integer(OD))

top10_cities <- read.csv(top10_source_file, stringsAsFactors = FALSE) %>%
  transmute(
    City = as.character(City),
    ggmcf_rank = as.integer(ggmcf_rank)
  )

map_points <- strategy_map_source %>%
  filter(OD %in% selected_od) %>%
  left_join(city_coordinates, by = "City") %>%
  left_join(top10_cities, by = "City") %>%
  mutate(
    strategy = factor(
      unname(treat_to_strategy[treat]),
      levels = strategy_levels
    ),
    is_top10 = !is.na(ggmcf_rank),
    OD_stage = factor(OD, levels = selected_od, labels = stage_labels)
  )

label_offsets <- tibble::tribble(
  ~city_name, ~label_longitude, ~label_latitude,
  "New York", -58, 49,
  "Miami", -67, 18,
  "London", -18, 63,
  "Paris", -17, 42,
  "Moscow", 25, 69,
  "Tehran", 64, 46,
  "Dubai", 65, 18,
  "Guangzhou", 105, 9,
  "Beijing", 103, 51,
  "Seoul", 141, 45
)

highlight_points <- map_points %>%
  filter(is_top10)

highlight_labels <- highlight_points %>%
  filter(OD == 5L) %>%
  left_join(label_offsets, by = "city_name")

stopifnot(
  nrow(map_points) == 104 * length(selected_od),
  n_distinct(map_points$City) == 104,
  all(map_points %>% count(OD) %>% pull(n) == 104),
  all(is.finite(map_points$latitude)),
  all(is.finite(map_points$longitude)),
  nrow(highlight_points) == 30,
  nrow(highlight_labels) == 10,
  all(is.finite(highlight_labels$label_latitude)),
  all(is.finite(highlight_labels$label_longitude)),
  !any(as.character(map_points$strategy) == "Uncertain")
)

share_strip <- map_points %>%
  count(OD, strategy, name = "n_cities") %>%
  complete(
    OD = selected_od,
    strategy = factor(strategy_levels, levels = strategy_levels),
    fill = list(n_cities = 0)
  ) %>%
  group_by(OD) %>%
  arrange(strategy, .by_group = TRUE) %>%
  mutate(
    percent = 100 * n_cities / sum(n_cities),
    cumulative_percent = cumsum(percent),
    xmin = -168 + 336 * lag(cumulative_percent, default = 0) / 100,
    xmax = -168 + 336 * cumulative_percent / 100,
    xmid = (xmin + xmax) / 2,
    percent_label = ifelse(percent >= 10, paste0(round(percent), "%"), ""),
    text_colour = ifelse(
      strategy %in% c("Road capacity", "Speed limit"),
      "white",
      "black"
    )
  ) %>%
  ungroup()

world_map <- map_data("world") %>%
  filter(lat > -60)

figure_5b_maps <- ggplot() +
  geom_polygon(
    data = world_map,
    aes(x = long, y = lat, group = group),
    fill = "#F1F1F1",
    colour = "#C9C9C9",
    linewidth = 0.16
  ) +
  geom_point(
    data = map_points,
    aes(x = longitude, y = latitude, fill = strategy),
    shape = 21,
    size = 2.05,
    stroke = 0.32,
    colour = "white",
    alpha = 0.97
  ) +
  geom_point(
    data = highlight_points,
    aes(x = longitude, y = latitude, fill = strategy),
    shape = 21,
    size = 2.05,
    stroke = 0.32,
    colour = "#202020",
    alpha = 1
  ) +
  geom_segment(
    data = highlight_labels,
    aes(
      x = longitude,
      y = latitude,
      xend = label_longitude,
      yend = label_latitude
    ),
    linewidth = 0.30,
    colour = "#555555",
    lineend = "round"
  ) +
  geom_label(
    data = highlight_labels,
    aes(
      x = label_longitude,
      y = label_latitude,
      label = city_name
    ),
    family = "Arial",
    size = 2.40,
    colour = "#202020",
    fill = "#FFFFFFE6",
    linewidth = 0.20,
    label.padding = grid::unit(0.16, "lines"),
    label.r = grid::unit(0.08, "lines"),
    show.legend = FALSE
  ) +
  geom_rect(
    data = share_strip,
    aes(xmin = xmin, xmax = xmax, ymin = -64.7, ymax = -52.7, fill = strategy),
    colour = "white",
    linewidth = 0.20
  ) +
  geom_text(
    data = share_strip,
    aes(x = xmid, y = -58.7, label = percent_label, colour = text_colour),
    family = "Arial",
    fontface = "bold",
    size = 2.9,
    show.legend = FALSE
  ) +
  facet_grid(
    cols = vars(OD),
    drop = FALSE,
    labeller = labeller(
      OD = stats::setNames(stage_labels, selected_od)
    )
  ) +
  scale_fill_manual(values = strategy_colors, drop = FALSE) +
  scale_colour_identity() +
  coord_quickmap(
    xlim = c(-170, 180),
    ylim = c(-65, 80),
    expand = FALSE,
    clip = "on"
  ) +
  labs(fill = NULL) +
  theme_void(base_family = "Arial", base_size = 8) +
  theme(
    strip.text = element_text(
      size = 9.5,
      face = "bold",
      colour = "black",
      margin = margin(0, 0, 2.2, 0)
    ),
    panel.spacing.x = grid::unit(3.3, "mm"),
    panel.border = element_rect(
      colour = "#AFAFAF",
      fill = NA,
      linewidth = 0.35
    ),
    legend.position = "top",
    legend.direction = "horizontal",
    legend.text = element_text(size = 9.0),
    legend.key.width = grid::unit(7.0, "mm"),
    legend.key.height = grid::unit(4.0, "mm"),
    legend.spacing.x = grid::unit(3.2, "mm"),
    legend.margin = margin(0, 0, 1.5, 0),
    plot.margin = margin(1.5, 2.0, 1.5, 2.0)
  ) +
  guides(
    fill = guide_legend(
      nrow = 1,
      byrow = TRUE,
      override.aes = list(shape = 22, size = 4.8, colour = NA)
    )
  )

output_stem <- file.path(output_dir, "Figure5-2_global_intervention_maps")
width_mm <- 330
height_mm <- 80
width_in <- width_mm / 25.4
height_in <- height_mm / 25.4

write.csv(
  map_points %>%
    select(
      City,
      city_name,
      country,
      latitude,
      longitude,
      coordinate_source,
      OD,
      strategy,
      seed_wins,
      win_rate,
      is_top10,
      ggmcf_rank
    ),
  file.path(source_dir, "Figure5-2_global_intervention_maps_source_data.csv"),
  row.names = FALSE
)

svglite::svglite(
  paste0(output_stem, ".svg"),
  width = width_in,
  height = height_in,
  bg = "transparent"
)
print(figure_5b_maps)
dev.off()

grDevices::cairo_pdf(
  paste0(output_stem, ".pdf"),
  width = width_in,
  height = height_in,
  family = "Arial"
)
print(figure_5b_maps)
dev.off()

temporary_tiff <- tempfile(fileext = ".tiff")
ragg::agg_tiff(
  temporary_tiff,
  width = width_in,
  height = height_in,
  units = "in",
  res = 600,
  background = "white"
)
print(figure_5b_maps)
dev.off()
if (!file.copy(temporary_tiff, paste0(output_stem, ".tiff"), overwrite = TRUE)) {
  stop("Could not copy TIFF into package output.")
}
unlink(temporary_tiff)

temporary_png <- tempfile(fileext = ".png")
ragg::agg_png(
  temporary_png,
  width = width_in,
  height = height_in,
  units = "in",
  res = 600,
  background = "white"
)
print(figure_5b_maps)
dev.off()
if (!file.copy(temporary_png, paste0(output_stem, ".png"), overwrite = TRUE)) {
  stop("Could not copy PNG into package output.")
}
unlink(temporary_png)

cat("Generated global intervention maps for ", n_distinct(map_points$City), " cities.\n", sep = "")
cat("Output stem: ", output_stem, "\n", sep = "")
