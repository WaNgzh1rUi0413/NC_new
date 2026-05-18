library(ggplot2)
library(ggprism)
library(gghalves)
library(readxl)
library(dplyr)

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

plotdata_conti <- read_excel(data_path, sheet = "Sheet3") %>%
  transmute(
    Continent = Continent,
    Carbonemissions = as.numeric(`Normalized carbon emissions_10OD`)
  ) %>%
  filter(!is.na(Continent), !is.na(Carbonemissions))

continent_summary <- plotdata_conti %>%
  group_by(Continent) %>%
  summarise(median_emissions = median(Carbonemissions), .groups = "drop") %>%
  arrange(median_emissions)

continent_levels <- continent_summary$Continent
plotdata_conti$Continent <- factor(plotdata_conti$Continent, levels = continent_levels)

nature_palette <- c(
  "#4E79A7", "#59A14F", "#F28E2B", "#E15759",
  "#76B7B2", "#B07AA1", "#EDC948", "#9C755F"
)
continent_colors <- nature_palette[seq_along(continent_levels)]
names(continent_colors) <- continent_levels

y_min <- floor((min(plotdata_conti$Carbonemissions) - 0.01) * 100) / 100
y_max <- ceiling((max(plotdata_conti$Carbonemissions) + 0.01) * 100) / 100

base_theme <- theme_prism(base_size = 18) +
  theme(
    text = element_text(family = "Arial", color = "black"),
    panel.grid = element_blank(),
    panel.background = element_rect(fill = "transparent", color = NA),
    plot.background = element_rect(fill = "transparent", color = NA),
    legend.background = element_rect(fill = "transparent", color = NA),
    axis.line = element_line(linewidth = 0.75, color = "black"),
    axis.ticks = element_line(linewidth = 0.65, color = "black")
  )

p <- ggplot(plotdata_conti, aes(x = Continent, y = Carbonemissions)) +
  geom_half_violin(
    aes(fill = Continent, color = Continent),
    side = "r",
    position = position_nudge(x = 0.18, y = 0),
    alpha = 0.72,
    trim = FALSE,
    linewidth = 0.65
  ) +
  geom_half_point(
    aes(color = Continent),
    side = "l",
    range_scale = 0.55,
    transformation = position_jitter(width = 0.055, height = 0, seed = 2026),
    size = 2.7,
    alpha = 0.78,
    shape = 16
  ) +
  geom_boxplot(
    width = 0.11,
    outlier.shape = NA,
    fill = "white",
    color = "black",
    alpha = 0.9,
    position = position_nudge(x = 0.03, y = 0),
    linewidth = 0.65,
    fatten = 1.2
  ) +
  stat_summary(
    fun = median,
    geom = "point",
    shape = 23,
    size = 2.5,
    stroke = 0.55,
    fill = "black",
    color = "black",
    position = position_nudge(x = 0.03, y = 0)
  ) +
  scale_fill_manual(values = continent_colors, guide = "none") +
  scale_color_manual(values = continent_colors, guide = "none") +
  scale_y_continuous(
    breaks = seq(y_min, y_max, 0.05),
    labels = function(x) sprintf("%.2f", x),
    expand = expansion(mult = c(0.02, 0.04))
  ) +
  labs(x = NULL, y = "Normalized carbon emission") +
  base_theme +
  theme(
    axis.line.y = element_blank(),
    axis.ticks.y = element_blank(),
    axis.text.x = element_text(size = 22, color = "black"),
    axis.text.y = element_text(size = 24, color = "black", face = "bold"),
    axis.title.x = element_text(size = 26, color = "black", margin = margin(t = 10)),
    axis.title.y = element_blank(),
    plot.margin = margin(10, 14, 8, 10)
  ) +
  coord_flip(ylim = c(y_min, y_max), clip = "off")

ggsave(
  filename = file.path(out_dir, "carbon_emission_violin.svg"),
  plot = p,
  device = "svg",
  width = 12,
  height = 7.2,
  dpi = 300,
  bg = "transparent"
)
