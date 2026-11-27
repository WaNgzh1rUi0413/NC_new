# Figure 5b: match GGMCF absolute-emissions ranks to the 104 study cities.

library(dplyr)
library(readxl)

output_dir <- "source_data"
map_file <- file.path(output_dir, "Figure5-2_strategy_map_source_data.csv")
meta_file <- file.path("..", "data", "city_metadata_0307.xlsx")
ggmcf_file <- file.path(output_dir, "GGMCF_top500cities.txt")

required_files <- c(map_file, meta_file, ggmcf_file)
missing_files <- required_files[!file.exists(required_files)]
if (length(missing_files)) {
  stop("Missing input files: ", paste(missing_files, collapse = ", "))
}

normalize_key <- function(x) {
  x <- iconv(as.character(x), from = "", to = "ASCII//TRANSLIT")
  trimws(gsub("[^a-z0-9]+", " ", tolower(x)))
}

normalize_country <- function(x) {
  key <- normalize_key(x)
  dplyr::recode(
    key,
    "united states" = "usa",
    "united kingdom" = "uk",
    "czech republic" = "czechia",
    "united arab emirates" = "uae",
    .default = key
  )
}

repel_y <- function(y, min_gap = 5, lower = 1, upper = 104) {
  index <- order(y)
  adjusted <- y[index]
  adjusted[[1]] <- max(adjusted[[1]], lower)
  if (length(adjusted) > 1) {
    for (i in 2:length(adjusted)) {
      adjusted[[i]] <- max(adjusted[[i]], adjusted[[i - 1]] + min_gap)
    }
    if (max(adjusted) > upper) {
      adjusted <- adjusted - (max(adjusted) - upper)
    }
    for (i in (length(adjusted) - 1):1) {
      adjusted[[i]] <- min(adjusted[[i]], adjusted[[i + 1]] - min_gap)
    }
  }
  result <- y
  result[index] <- adjusted
  result
}

strategy_map <- read.csv(map_file, colClasses = c(City = "character"))
stopifnot(nrow(strategy_map) == 1040, !anyDuplicated(strategy_map[c("City", "OD")]))

city_meta <- read_excel(meta_file, sheet = "Sheet3") %>%
  transmute(
    city_id = as.character(NO),
    city_name = as.character(.data$City),
    country = as.character(Country),
    kind = as.character(kind),
    city_key = normalize_key(city_name),
    country_key = normalize_country(country)
  ) %>%
  rename(City = city_id)
ggmcf <- read.delim(
  ggmcf_file,
  sep = "\t",
  check.names = FALSE,
  stringsAsFactors = FALSE
) %>%
  transmute(
    ggmcf_city = as.character(`Urban Cluster`),
    ggmcf_country = as.character(Country),
    ggmcf_rank = as.integer(`Global ranking`),
    footprint_mt = as.character(`Footprint (Mt CO2)`),
    footprint_per_capita = as.character(`Footprint/cap (t CO2)`),
    city_key = normalize_key(ggmcf_city),
    country_key = normalize_country(ggmcf_country)
  )

top10_common <- city_meta %>%
  filter(
    kind == "sensitive",
    City %in% unique(strategy_map$City)
  ) %>%
  inner_join(ggmcf, by = c("city_key", "country_key")) %>%
  arrange(ggmcf_rank) %>%
  slice_head(n = 10) %>%
  inner_join(
    strategy_map %>%
      distinct(City, y_plot),
    by = "City"
  ) %>%
  mutate(
    label_y = repel_y(y_plot),
    label = paste0(city_name, "  (GGMCF #", ggmcf_rank, ")")
  )

stopifnot(
  nrow(top10_common) == 10,
  n_distinct(top10_common$City) == 10,
  all(diff(top10_common$ggmcf_rank) > 0)
)

write.csv(
  top10_common %>%
    select(
      City,
      city_name,
      country,
      ggmcf_city,
      ggmcf_country,
      ggmcf_rank,
      footprint_mt,
      footprint_per_capita,
      y_plot,
      label_y
    ),
  file.path(output_dir, "Figure5-2_top10_city_labels_source_data.csv"),
  row.names = FALSE
)

print(select(top10_common, city_name, ggmcf_rank))
