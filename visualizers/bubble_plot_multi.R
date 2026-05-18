library(tidyverse)
library(readxl)
library(grid)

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

cluster_colors <- c(
  resilient = "#ADE7A8",
  sensitive = "#FBD9BD"
)

plot_data <- read_excel(data_path, sheet = "Sheet3") %>%
  transmute(
    City = City,
    Cluster = factor(kind, levels = c("resilient", "sensitive")),
    Density = as.numeric(Density),
    `Average degree` = as.numeric(`Average degree`),
    `Average capacity` = as.numeric(`Average capacity`),
    `Average speed limit` = as.numeric(`Average speed limit`),
    `Normalized carbon emission` = as.numeric(`Normalized carbon emissions_10OD`)
  ) %>%
  filter(!is.na(Cluster), !is.na(`Normalized carbon emission`))

make_multi_plot <- function(data, x_var, y_var, x_label, y_label, filename) {
  p <- data %>%
    filter(!is.na(.data[[x_var]]), !is.na(.data[[y_var]])) %>%
    ggplot(aes(
      x = .data[[x_var]],
      y = .data[[y_var]],
      size = `Normalized carbon emission`,
      color = Cluster
    )) +
    geom_point(alpha = 0.74, show.legend = FALSE) +
    scale_size(range = c(2.2, 11)) +
    scale_color_manual(values = cluster_colors, guide = "none") +
    scale_x_continuous(breaks = scales::pretty_breaks(n = 4)) +
    scale_y_continuous(breaks = scales::pretty_breaks(n = 4)) +
    labs(x = x_label, y = y_label) +
    theme_classic(base_size = 18) +
    theme(
      text = element_text(family = "Arial", color = "black"),
      panel.background = element_rect(fill = "transparent", color = NA),
      plot.background = element_rect(fill = "transparent", color = NA),
      axis.line = element_line(color = "black", linewidth = 0.65),
      axis.ticks = element_line(color = "black", linewidth = 0.55),
      axis.title.x = element_text(size = 18),
      axis.title.y = element_text(size = 16.2),
      axis.text.x = element_text(color = "black", size = 14),
      axis.text.y = element_text(color = "black", size = 12.6),
      plot.margin = margin(8, 10, 8, 8)
    )

  ggsave(
    file.path(out_dir, filename),
    plot = p,
    width = 4.1,
    height = 3.6,
    dpi = 600,
    device = "svg",
    bg = "transparent"
  )
}

multi_specs <- tibble::tribble(
  ~x_var, ~y_var, ~x_label, ~y_label, ~filename,
  "Average degree", "Density", "Average degree", "Density", "bubble_multi_average_degree_density_nc.svg",
  "Average speed limit", "Average capacity", "Average speed limit", "Average capacity", "bubble_multi_average_speed_limit_capacity_nc.svg"
)

purrr::pwalk(multi_specs, function(x_var, y_var, x_label, y_label, filename) {
  make_multi_plot(plot_data, x_var, y_var, x_label, y_label, filename)
})
