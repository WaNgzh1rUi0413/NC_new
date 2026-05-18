library(tidyverse)
library(showtext)
library(stringr)
library(readxl)

out_dir <- if (dir.exists("figures")) {
  "figures"
} else if (dir.exists(file.path("..", "figures"))) {
  file.path("..", "figures")
} else {
  dir.create("figures", recursive = TRUE, showWarnings = FALSE)
  "figures"
}

script_file <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1])
script_dir <- if (!is.na(script_file) && nzchar(script_file)) {
  dirname(normalizePath(script_file, winslash = "/", mustWork = FALSE))
} else {
  getwd()
}

data_path <- normalizePath(
  file.path(script_dir, "..", "data", "数据_0307.xlsx"),
  winslash = "/",
  mustWork = FALSE
)

font_path <- "C:/Windows/Fonts/calibri.ttf"
if (file.exists(font_path)) {
  font_add("Calibri", font_path)
  showtext_auto()
  base_family <- "Calibri"
} else {
  base_family <- "Arial"
}

if (exists("global_emissions", inherits = TRUE)) {
  data <- global_emissions
} else {
  data <- read_excel(data_path, sheet = "Sheet3") %>%
    transmute(
      City = City,
      Continent = Continent,
      emissions = as.numeric(`Normalized carbon emissions_10OD`)
    )
}

data <- data %>%
  mutate(
    City = as.character(City),
    Continent = str_trim(as.character(Continent)),
    emissions = as.numeric(emissions)
  ) %>%
  filter(!is.na(City), !is.na(Continent), !is.na(emissions))

continent_summary <- data %>%
  group_by(Continent) %>%
  summarise(median_emissions = median(emissions), .groups = "drop") %>%
  arrange(median_emissions)

continent_levels <- continent_summary$Continent
data$Continent <- factor(data$Continent, levels = continent_levels)

nature_palette <- c(
  "#4E79A7", "#59A14F", "#F28E2B", "#E15759",
  "#76B7B2", "#B07AA1", "#EDC948", "#9C755F"
)
if (length(continent_levels) > length(nature_palette)) {
  nature_palette <- grDevices::colorRampPalette(nature_palette)(length(continent_levels))
}
continent_colors <- nature_palette[seq_along(continent_levels)]
names(continent_colors) <- continent_levels

set.seed(2026)
data <- data %>%
  group_by(Continent) %>%
  mutate(.plot_order = runif(n())) %>%
  ungroup() %>%
  arrange(Continent, .plot_order) %>%
  mutate(id = row_number()) %>%
  select(-.plot_order)

max_emissions <- max(data$emissions)
inner_radius <- 0.38
label_data <- data
number_of_bar <- nrow(label_data)
angle <- 90 - 360 * (label_data$id - 0.5) / number_of_bar
label_data$hjust <- ifelse(angle < -90, 1, 0)
label_data$angle <- ifelse(angle < -90, angle + 180, angle)

p <- ggplot(data, aes(x = as.factor(id), y = emissions, fill = Continent)) +
  geom_col(alpha = 0.88, width = 0.86, color = "white", linewidth = 0.1) +
  ylim(-inner_radius, max_emissions * 1.34) +
  coord_polar(start = 0) +
  theme_minimal(base_family = base_family) +
  theme(
    axis.text = element_blank(),
    axis.title = element_blank(),
    panel.grid = element_blank(),
    panel.background = element_rect(fill = "transparent", color = NA),
    plot.background = element_rect(fill = "transparent", color = NA),
    plot.margin = unit(rep(-0.45, 4), "cm"),
    legend.position = "right",
    legend.text = element_text(family = base_family, size = 12, color = "black"),
    legend.title = element_text(family = base_family, size = 13, face = "bold", color = "black"),
    legend.background = element_rect(fill = "transparent", color = NA),
    legend.key = element_rect(fill = "transparent", color = NA)
  ) +
  geom_text(
    data = label_data,
    aes(
      x = id,
      y = emissions + max_emissions * 0.05,
      label = City,
      hjust = hjust
    ),
    family = base_family,
    color = "black",
    fontface = "bold",
    alpha = 0.72,
    size = 3.2,
    angle = label_data$angle,
    inherit.aes = FALSE
  ) +
  scale_fill_manual(values = continent_colors, drop = FALSE) +
  labs(fill = "Continent")

ggsave(
  filename = file.path(out_dir, "global_emissions_polar.svg"),
  plot = p,
  device = "svg",
  width = 10,
  height = 10,
  dpi = 300,
  bg = "transparent"
)
