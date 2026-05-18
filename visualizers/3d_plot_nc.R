library(plot3D)
library(readxl)
library(scales)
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

class_colors <- c(
  low = "#ADE7A8",
  high = "#FBD9BD"
)

normalize_city_type <- function(x) {
  x_lower <- tolower(as.character(x))
  dplyr::case_when(
    grepl("^high|sensitive|vulnerable", x_lower) ~ "high",
    grepl("^low|resilient|robust", x_lower) ~ "low",
    TRUE ~ NA_character_
  )
}

nc_data <- read_excel(data_path, sheet = "Sheet3") %>%
  transmute(
    City = City,
    Type = normalize_city_type(kind),
    `Average degree` = as.numeric(`Average degree`),
    Density = as.numeric(Density),
    Normalized_carbon_emissions = as.numeric(`Normalized carbon emissions_10OD`),
    `Average capacity` = as.numeric(`Average capacity`),
    `Average speed limit` = as.numeric(`Average speed limit`)
  ) %>%
  filter(
    !is.na(Type),
    !is.na(Normalized_carbon_emissions)
  ) %>%
  mutate(
    Type = factor(Type, levels = c("low", "high")),
    point_color = class_colors[as.character(Type)],
    point_size = scales::rescale(Normalized_carbon_emissions, to = c(1.35, 4.7))
  )

plot_3d_nc <- function(data, x_var, y_var, x_lab, y_lab, output_name, theta = 150, phi = 20) {
  plot_data <- data %>%
    filter(!is.na(.data[[x_var]]), !is.na(.data[[y_var]]))

  x <- plot_data[[x_var]]
  y <- plot_data[[y_var]]
  z <- plot_data$Normalized_carbon_emissions
  point_colors <- plot_data$point_color
  point_sizes <- plot_data$point_size

  xmin <- min(x)
  ymin <- min(y)
  zmin <- min(z)

  panel_projection <- function(pmat) {
    xy <- trans3D(
      x = x,
      y = y,
      z = rep(zmin, length(z)),
      pmat = pmat
    )
    points(xy, pch = 16, col = alpha(point_colors, 0.38), cex = 0.65)

    xz <- trans3D(
      x = x,
      y = rep(ymin, length(y)),
      z = z,
      pmat = pmat
    )
    points(xz, pch = 16, col = alpha(point_colors, 0.34), cex = 0.55)

    yz <- trans3D(
      x = rep(xmin, length(x)),
      y = y,
      z = z,
      pmat = pmat
    )
    points(yz, pch = 16, col = alpha(point_colors, 0.34), cex = 0.55)
  }

  svg(file.path(out_dir, output_name), width = 6.2, height = 5.6, bg = "transparent")
  par(
    mar = c(4.2, 4.0, 1.6, 1.4),
    mgp = c(3.1, 1.0, 0),
    cex.lab = 1.35,
    cex.axis = 1.08,
    font.lab = 1,
    family = "Arial"
  )

  scatter3D(
    x = x,
    y = y,
    z = z,
    colvar = as.integer(plot_data$Type),
    col = "black",
    bg = point_colors,
    pch = 21,
    cex = point_sizes,
    alpha = 0.92,
    bty = "b2",
    xlab = x_lab,
    ylab = y_lab,
    zlab = "Normalized carbon emissions",
    ticktype = "detailed",
    ticklen = 0.035,
    panel.first = panel_projection,
    d = 4,
    theta = theta,
    phi = phi,
    lighting = TRUE,
    shade = 0.45,
    colkey = FALSE
  )

  legend(
    "topright",
    inset = c(0.01, 0.01),
    legend = c("Low", "High"),
    pch = 21,
    pt.bg = class_colors[c("low", "high")],
    pt.cex = 1.4,
    col = "black",
    bty = "n",
    cex = 0.8,
    text.col = "black"
  )
  dev.off()
}

plot_3d_nc(
  nc_data,
  x_var = "Density",
  y_var = "Average degree",
  x_lab = "Density",
  y_lab = "Average degree",
  output_name = "3d_density_average_degree_nc.svg",
  theta = 125,
  phi = 24
)

plot_3d_nc(
  nc_data,
  x_var = "Average capacity",
  y_var = "Average speed limit",
  x_lab = "Average capacity",
  y_lab = "Average speed limit",
  output_name = "3d_capacity_speed_limit_nc.svg",
  theta = 118,
  phi = 24
)
