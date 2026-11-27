# Figure 5b: rebuild the city-by-demand classifications from the ten seed workbooks.

library(dplyr)
library(tidyr)
library(readxl)

project_root <- '..'
ratio_label <- 'revise_10pct'

input_dir <- file.path(project_root, "carbon_emission_cal", "output", ratio_label)
original_file <- file.path(project_root, "carbon_emission_cal", "output", "original", "analysis_original.xlsx")
city_meta_file <- file.path(project_root, "data", "city_metadata_0307.xlsx")

output_dir <- "source_data"

experiment_groups <- sort(basename(list.dirs(input_dir, recursive = FALSE, full.names = TRUE)))
experiment_groups <- experiment_groups[grepl("^neighbor_seed_[0-9]+$", experiment_groups)]
modified_treats <- c(
  "modified_capacity",
  "modified_degree",
  "modified_density",
  "modified_speed_limit"
)

modified_file <- function(group, treat) {
  file.path(input_dir, group, paste0("analysis_", treat, ".xlsx"))
}

required_files <- c(
  original_file,
  city_meta_file,
  unlist(lapply(experiment_groups, function(group) {
    vapply(modified_treats, function(treat) modified_file(group, treat), character(1))
  }))
)
missing_files <- required_files[!file.exists(required_files)]
if (length(experiment_groups) == 0) {
  stop("No neighbor_seed_* experiment groups found in: ", input_dir)
}
if (length(missing_files) > 0) {
  stop("Missing input files: ", paste(missing_files, collapse = ", "))
}
dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)

read_analysis <- function(path, treat, experiment_group) {
  data <- read_excel(path)
  normalized_columns <- grep("^Normalized_[0-9]+OD$", names(data), value = TRUE)
  if (!"City" %in% names(data) || length(normalized_columns) != 10) {
    stop("Expected City and Normalized_1OD ... Normalized_10OD in: ", path)
  }

  data %>%
    transmute(
      City = sub("-.*$", "", as.character(City)),
      across(all_of(normalized_columns)),
      treat = treat,
      experiment_group = experiment_group
    ) %>%
    pivot_longer(
      cols = starts_with("Normalized_"),
      names_to = "OD_label",
      values_to = "value"
    ) %>%
    mutate(OD = as.integer(gsub("[^0-9]", "", OD_label))) %>%
    select(City, treat, experiment_group, OD, value)
}

city_meta <- read_excel(city_meta_file, sheet = "Sheet3")
if (!all(c("NO", "kind") %in% names(city_meta))) {
  stop("City metadata must contain NO and kind columns.")
}
sensitive_city_ids <- as.character(
  city_meta$NO[tolower(trimws(as.character(city_meta$kind))) == "sensitive"]
)

data_parts <- list(read_analysis(original_file, "original", "original"))
for (group in experiment_groups) {
  for (treat in modified_treats) {
    data_parts[[length(data_parts) + 1]] <- read_analysis(
      modified_file(group, treat),
      treat,
      group
    )
  }
}

all_city_data <- bind_rows(data_parts)
all_sensitive_data <- all_city_data %>%
  filter(as.character(City) %in% sensitive_city_ids)

city_summary <- all_sensitive_data %>%
  group_by(City, treat, OD) %>%
  summarise(
    normalized_emissions = mean(value, na.rm = TRUE),
    seed_count = n_distinct(experiment_group),
    .groups = "drop"
  )

expected_treats <- c("original", modified_treats)
stopifnot(
  n_distinct(city_summary$City) == 104,
  identical(sort(unique(city_summary$OD)), 1:10),
  setequal(unique(city_summary$treat), expected_treats),
  all(is.finite(city_summary$normalized_emissions))
)



original_city_values <- city_summary %>%
  filter(treat == "original") %>%
  select(City, OD, original_emissions = normalized_emissions)

city_reduction <- city_summary %>%
  filter(treat != "original") %>%
  left_join(original_city_values, by = c("City", "OD")) %>%
  mutate(
    reduction_pct = 100 * (original_emissions - normalized_emissions) / original_emissions
  )

stopifnot(
  nrow(city_reduction) == 104 * length(modified_treats) * 10,
  all(is.finite(city_reduction$reduction_pct))
)

original_seed_reference <- all_sensitive_data %>%
  filter(treat == "original") %>%
  select(City, OD, original_emissions = value)

seed_reduction <- all_sensitive_data %>%
  filter(treat != "original") %>%
  left_join(original_seed_reference, by = c("City", "OD")) %>%
  mutate(
    reduction_pct = 100 * (original_emissions - value) / original_emissions,
    method_rank = match(treat, modified_treats)
  )

stopifnot(
  n_distinct(seed_reduction$experiment_group) == 10,
  n_distinct(seed_reduction$City) == 104,
  nrow(seed_reduction) == 104 * length(modified_treats) * 10 * 10,
  all(is.finite(seed_reduction$reduction_pct))
)

seed_winners <- seed_reduction %>%
  group_by(City, OD, experiment_group) %>%
  arrange(desc(reduction_pct), method_rank, .by_group = TRUE) %>%
  slice_head(n = 1) %>%
  ungroup()

winner_counts <- seed_winners %>%
  count(City, OD, treat, name = "seed_wins") %>%
  complete(
    City,
    OD,
    treat = modified_treats,
    fill = list(seed_wins = 0)
  ) %>%
  mutate(method_rank = match(treat, modified_treats))

robust_winners <- winner_counts %>%
  group_by(City, OD) %>%
  arrange(desc(seed_wins), method_rank, .by_group = TRUE) %>%
  slice_head(n = 1) %>%
  ungroup() %>%
  mutate(
    win_rate = seed_wins / 10,
    robust_treat = ifelse(seed_wins >= 7, treat, "uncertain")
  )

mean_winners <- city_reduction %>%
  mutate(method_rank = match(treat, modified_treats)) %>%
  group_by(City, OD) %>%
  arrange(desc(reduction_pct), method_rank, .by_group = TRUE) %>%
  slice_head(n = 1) %>%
  ungroup()

city_order <- mean_winners %>%
  group_by(City) %>%
  summarise(
    transition_od = ifelse(
      any(treat != "modified_speed_limit"),
      min(OD[treat != "modified_speed_limit"]),
      11
    ),
    high_od_treat = treat[OD == 10][1],
    degree_wins = sum(treat == "modified_degree"),
    capacity_wins = sum(treat == "modified_capacity"),
    .groups = "drop"
  ) %>%
  mutate(
    high_od_rank = match(
      high_od_treat,
      c(
        "modified_degree",
        "modified_capacity",
        "modified_speed_limit",
        "modified_density"
      )
    )
  ) %>%
  arrange(
    transition_od,
    high_od_rank,
    desc(degree_wins),
    desc(capacity_wins),
    City
  ) %>%
  mutate(
    row_index = row_number(),
    y_plot = n() + 1 - row_index
  )

if (!"City" %in% names(city_meta)) {
  stop("City metadata must contain a City column.")
}
city_lookup <- stats::setNames(as.character(city_meta$City), as.character(city_meta$NO))

strategy_classes <- c(
  "modified_capacity",
  "modified_degree",
  "modified_density",
  "modified_speed_limit",
  "uncertain"
)
strategy_labels <- c(
  modified_capacity = "Road capacity",
  modified_degree = "Average degree",
  modified_density = "Density",
  modified_speed_limit = "Speed limit",
  uncertain = "Uncertain"
)


strategy_map_data <- robust_winners %>%
  left_join(city_order %>% select(City, y_plot), by = "City") %>%
  mutate(
    strategy = factor(
      strategy_labels[robust_treat],
      levels = unname(strategy_labels[strategy_classes])
    )
  )

write.csv(
  strategy_map_data %>%
    left_join(
      city_order %>% select(City, transition_od, high_od_treat),
      by = "City"
    ) %>%
    mutate(city_name = unname(city_lookup[as.character(City)])),
  file.path(output_dir, "Figure5-2_strategy_map_source_data.csv"),
  row.names = FALSE
)

cat("Rebuilt Figure 5b strategy data for 104 cities at 10 demand levels.\n")
