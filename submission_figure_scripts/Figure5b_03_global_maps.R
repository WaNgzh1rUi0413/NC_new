invisible(Sys.setlocale("LC_CTYPE", ".UTF-8"))
figure_script_arg <- grep("^--file=", commandArgs(FALSE), value=TRUE)[1]
figure_library <- file.path(dirname(normalizePath(sub("^--file=", "", figure_script_arg), winslash="/", mustWork=TRUE)), "r_library")
.libPaths(c(figure_library, .libPaths()))
# Figure 5a（中部上排：1×、5×、10× OD 三张全球策略地图）。
# 对应成图：Low demand、Strategy crossover、High demand 三个地图面板；
# 使用四类策略配色，并在 5× OD 面板标注 GGMCF 重合城市前 10 名。
# 主要输出：figure5b_global_strategy_maps_104_sensitive_cities.svg/pdf/tiff/png。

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
project_root <- normalizePath(file.path(script_dir, ".."), winslash = "/", mustWork = TRUE)
ratio_label <- trimws(Sys.getenv("RECONSTRUCTION_REVISION_LABEL", "revise_10pct"))
output_dir <- file.path(project_root, "figures", "submission_check", "Figure5b")
city_meta_file <- file.path(project_root, "data", "\u6570\u636e_0307.xlsx")
strategy_source_file <- file.path(output_dir, "figure5b_sensitive_strategy_map_source_data.csv")
top10_source_file <- file.path(
  output_dir,
  "figure5b_strategy_transition_104_sensitive_ggmcf_top10_source_data.csv"
)

required_files <- c(city_meta_file, strategy_source_file, top10_source_file)
missing_files <- required_files[!file.exists(required_files)]
if (length(missing_files) > 0) {
  stop("Missing input files: ", paste(missing_files, collapse = ", "))
}

city_meta <- read_excel(city_meta_file, sheet = "Sheet3") %>%
  filter(tolower(trimws(as.character(kind))) == "sensitive") %>%
  rename(city_id = NO, city_name = City, country = Country) %>%
  transmute(
    City = as.character(city_id),
    city_name = as.character(city_name),
    country = as.character(country),
    city_query = ifelse(city_name == "Mumbai", "Bombay", city_name),
    country_query = case_when(
      city_name == "Taipei" ~ "Taiwan",
      country %in% c("UK", "United Kingdom") ~ "UK",
      country == "United States" ~ "USA",
      country == "South Korea" ~ "Korea South",
      country == "UAE" ~ "United Arab Emirates",
      TRUE ~ country
    )
  )

data(world.cities, package = "maps")
world_city_coordinates <- world.cities %>%
  transmute(
    city_key = normalize_key(name),
    country_query = as.character(country.etc),
    population = as.numeric(pop),
    latitude = as.numeric(lat),
    longitude = as.numeric(long)
  )

manual_coordinates <- tibble::tribble(
  ~City, ~latitude, ~longitude,
  "39", 22.3193, 114.1694,
  "40", 22.1987, 113.5439
)

matched_coordinates <- city_meta %>%
  filter(!City %in% manual_coordinates$City) %>%
  mutate(city_key = normalize_key(city_query)) %>%
  left_join(
    world_city_coordinates,
    by = c("city_key", "country_query")
  ) %>%
  group_by(City) %>%
  arrange(desc(population), .by_group = TRUE) %>%
  slice_head(n = 1) %>%
  ungroup() %>%
  mutate(coordinate_source = "maps::world.cities") %>%
  select(City, city_name, country, latitude, longitude, coordinate_source)

manual_coordinates <- manual_coordinates %>%
  left_join(city_meta %>% select(City, city_name, country), by = "City") %>%
  mutate(coordinate_source = "city-centre coordinate") %>%
  select(City, city_name, country, latitude, longitude, coordinate_source)

city_coordinates <- bind_rows(matched_coordinates, manual_coordinates)

missing_coordinate_rows <- city_coordinates %>%
  filter(!is.finite(latitude) | !is.finite(longitude))
if (nrow(missing_coordinate_rows) > 0) {
  stop(
    "Missing coordinates for: ",
    paste(
      paste0(
        missing_coordinate_rows$city_name,
        " (",
        missing_coordinate_rows$country,
        ")"
      ),
      collapse = ", "
    )
  )
}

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
selected_od <- c(1L, 5L, 10L)
stage_labels <- c(
  "1\u00d7 OD  |  Low demand",
  "5\u00d7 OD  |  Strategy crossover",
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
  left_join(city_coordinates, by = c("City", "city_name")) %>%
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
    size = 3.15,
    stroke = 0.62,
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

output_stem <- file.path(output_dir, "figure5b_global_strategy_maps_104_sensitive_cities")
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
  file.path(output_dir, "figure5b_global_strategy_maps_source_data.csv"),
  row.names = FALSE
)

svglite::svglite(paste0(output_stem, ".svg"), width = width_in, height = height_in)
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

ragg::agg_tiff(
  paste0(output_stem, ".tiff"),
  width = width_in,
  height = height_in,
  units = "in",
  res = 600,
  background = "white"
)
print(figure_5b_maps)
dev.off()

ragg::agg_png(
  paste0(output_stem, ".png"),
  width = width_in,
  height = height_in,
  units = "in",
  res = 600,
  background = "white"
)
print(figure_5b_maps)
dev.off()

cat("Generated global strategy maps for ", n_distinct(map_points$City), " cities.\n", sep = "")
cat("Output stem: ", output_stem, "\n", sep = "")
