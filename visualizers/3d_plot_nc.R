library(plot3D)
library(readxl)
library(scales)
library(dplyr)

# Override these for quick runs via source()
cluster_source_override <- "features"
plot_specs_override <- NULL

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

out_dir <- Sys.getenv("NC_SI_OUTPUT_DIR", file.path(project_root, "figures"))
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

base_class_colors <- c(
  low = "#ADE7A8",
  high = "#FBD9BD"
)
class_colors <- if (cluster_source == "features") {
  c(
    low = unname(base_class_colors["high"]),
    high = unname(base_class_colors["low"])
  )
} else {
  base_class_colors
}
class_legend_labels <- if (cluster_source == "features") {
  c("Demand-sensitive", "Demand-resilient")
} else {
  c("Low", "High")
}

normalize_city_type <- function(x) {
  x_lower <- tolower(as.character(x))
  dplyr::case_when(
    grepl("^high|sensitive|vulnerable", x_lower) ~ "high",
    grepl("^low|resilient|robust", x_lower) ~ "low",
    TRUE ~ NA_character_
  )
}

city_data_raw <- read_excel(data_path, sheet = "Sheet3")

if (cluster_source == "features") {
  feature_clusters <- read_excel(feature_cluster_path) %>%
    transmute(
      City = City,
      Type = dplyr::case_when(
        as.integer(Cluster) == 0L ~ "low",
        as.integer(Cluster) == 1L ~ "high",
        TRUE ~ NA_character_
      )
    )

  city_data_raw <- city_data_raw %>%
    select(-any_of("kind")) %>%
    left_join(feature_clusters, by = "City")
} else {
  city_data_raw <- city_data_raw %>%
    mutate(Type = normalize_city_type(kind))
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

build_nc_data <- function(emission_col) {
  city_data_raw %>%
    transmute(
      City = City,
      Type = Type,
      `Average degree` = as.numeric(`Average degree`),
      Density = as.numeric(Density),
      Normalized_carbon_emissions = as.numeric(.data[[emission_col]]),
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
}

source_output_name <- function(output_name) {
  if (cluster_source == "features") {
    sub("\\.svg$", "_features.svg", output_name)
  } else {
    output_name
  }
}

append_output_suffix <- function(output_name, suffix) {
  sub("\\.svg$", paste0("_", suffix, ".svg"), output_name)
}

plane_box_intersection <- function(w, b, limits) {
  edge_pairs <- rbind(
    c(1, 2), c(1, 3), c(1, 5), c(2, 4), c(2, 6), c(3, 4),
    c(3, 7), c(4, 8), c(5, 6), c(5, 7), c(6, 8), c(7, 8)
  )
  corners <- expand.grid(
    x = limits$x,
    y = limits$y,
    z = limits$z
  )
  points <- list()

  for (i in seq_len(nrow(edge_pairs))) {
    p1 <- as.numeric(corners[edge_pairs[i, 1], ])
    p2 <- as.numeric(corners[edge_pairs[i, 2], ])
    v1 <- sum(w * p1) + b
    v2 <- sum(w * p2) + b

    if (abs(v1) < 1e-9) {
      points[[length(points) + 1]] <- p1
    }
    if (v1 * v2 < 0) {
      t <- v1 / (v1 - v2)
      points[[length(points) + 1]] <- p1 + t * (p2 - p1)
    }
    if (abs(v2) < 1e-9) {
      points[[length(points) + 1]] <- p2
    }
  }

  if (length(points) < 3) {
    return(NULL)
  }

  pts <- unique(round(do.call(rbind, points), 10))
  if (nrow(pts) < 3) {
    return(NULL)
  }

  center <- colMeans(pts)
  basis_a <- pts[which.max(rowSums((pts - matrix(center, nrow(pts), 3, byrow = TRUE))^2)), ] - center
  if (sqrt(sum(basis_a^2)) < 1e-12) {
    return(NULL)
  }
  basis_a <- basis_a / sqrt(sum(basis_a^2))
  basis_b <- c(
    w[2] * basis_a[3] - w[3] * basis_a[2],
    w[3] * basis_a[1] - w[1] * basis_a[3],
    w[1] * basis_a[2] - w[2] * basis_a[1]
  )
  basis_b <- basis_b / sqrt(sum(basis_b^2))
  centered <- pts - matrix(center, nrow(pts), 3, byrow = TRUE)
  angles <- atan2(centered %*% basis_b, centered %*% basis_a)
  pts[order(angles), , drop = FALSE]
}

build_svm_split_plane <- function(plot_data, x_var, y_var, z_var, limits, cost = 8) {
  svm_data <- plot_data %>%
    transmute(
      x = as.numeric(.data[[x_var]]),
      y = as.numeric(.data[[y_var]]),
      z = as.numeric(.data[[z_var]]),
      label = if_else(Type == "high", 1, -1)
    ) %>%
    filter(if_all(c(x, y, z), is.finite))

  if (n_distinct(svm_data$label) < 2 || nrow(svm_data) < 4) {
    return(NULL)
  }

  features <- as.matrix(svm_data[, c("x", "y", "z")])
  feature_center <- colMeans(features)
  feature_scale <- apply(features, 2, sd)
  if (any(!is.finite(feature_scale)) || any(feature_scale < 1e-12)) {
    return(NULL)
  }
  scaled_features <- scale(features, center = feature_center, scale = feature_scale)
  labels <- svm_data$label

  svm_objective <- function(params) {
    w <- params[1:3]
    b <- params[4]
    margins <- labels * as.vector(scaled_features %*% w + b)
    0.5 * sum(w^2) + cost * sum(pmax(0, 1 - margins)^2)
  }

  svm_fit <- optim(
    par = c(0, 0, 0, 0),
    fn = svm_objective,
    method = "BFGS",
    control = list(maxit = 2000, reltol = 1e-10)
  )

  scaled_w <- svm_fit$par[1:3]
  if (sqrt(sum(scaled_w^2)) < 1e-10) {
    return(NULL)
  }

  original_w <- scaled_w / feature_scale
  original_b <- svm_fit$par[4] - sum(scaled_w * feature_center / feature_scale)
  plane_pts <- plane_box_intersection(original_w, original_b, limits)
  if (is.null(plane_pts)) {
    return(NULL)
  }

  list(
    x = plane_pts[, 1],
    y = plane_pts[, 2],
    z = plane_pts[, 3],
    accuracy = mean(if_else(features %*% original_w + original_b >= 0, 1, -1) == labels)
  )
}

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
  x_range <- range(x)
  y_range <- range(y)
  z_range <- range(z)
  split_plane <- build_svm_split_plane(
    plot_data,
    x_var = x_var,
    y_var = y_var,
    z_var = "Normalized_carbon_emissions",
    limits = list(x = x_range, y = y_range, z = z_range)
  )

  draw_cube_edges <- function(pmat) {
    corners <- expand.grid(
      x = x_range,
      y = y_range,
      z = z_range
    )
    edge_pairs <- rbind(
      c(1, 2), c(1, 3), c(1, 5), c(2, 4), c(2, 6), c(3, 4),
      c(3, 7), c(4, 8), c(5, 6), c(5, 7), c(6, 8), c(7, 8)
    )
    front_edges <- rbind(
      c(1, 2),
      c(1, 3),
      c(1, 5)
    )

    draw_edges <- function(edges, lty) {
      for (i in seq_len(nrow(edges))) {
        p1 <- corners[edges[i, 1], ]
        p2 <- corners[edges[i, 2], ]
        edge_2d <- trans3D(
          x = c(p1$x, p2$x),
          y = c(p1$y, p2$y),
          z = c(p1$z, p2$z),
          pmat = pmat
        )
        segments(
          edge_2d$x[1], edge_2d$y[1],
          edge_2d$x[2], edge_2d$y[2],
          col = "black",
          lwd = 1.6,
          lty = lty
        )
      }
    }

    is_front_edge <- apply(edge_pairs, 1, function(edge) {
      any(apply(front_edges, 1, function(front_edge) identical(edge, front_edge)))
    })
    draw_edges(edge_pairs[!is_front_edge, , drop = FALSE], "solid")
    draw_edges(front_edges, "22")
  }

  panel_projection <- function(pmat) {
    if (!is.null(split_plane)) {
      plane_xy <- trans3D(
        x = split_plane$x,
        y = split_plane$y,
        z = split_plane$z,
        pmat = pmat
      )
      polygon(
        plane_xy,
        col = alpha("#8EA6B8", 0.22),
        border = alpha("#4E6678", 0.55),
        lwd = 1.1
      )
    }


    xy <- trans3D(
      x = x,
      y = y,
      z = rep(zmin, length(z)),
      pmat = pmat
    )
    points(xy, pch = 16, col = alpha(point_colors, 0.62), cex = 0.85)

    xz <- trans3D(
      x = x,
      y = rep(ymin, length(y)),
      z = z,
      pmat = pmat
    )
    points(xz, pch = 16, col = alpha(point_colors, 0.58), cex = 0.78)

    yz <- trans3D(
      x = rep(xmin, length(x)),
      y = y,
      z = z,
      pmat = pmat
    )
    points(yz, pch = 16, col = alpha(point_colors, 0.58), cex = 0.78)
  }

  svg(file.path(out_dir, source_output_name(output_name)), width = 7.4, height = 5.8, bg = "white", family = "Arial")
  par(
    mar = c(5.0, 4.6, 1.8, 7.0),
    mgp = c(4.25, 1.05, 0),
    cex.lab = 1.28,
    cex.axis = 1.1,
    font.lab = 1,
    font.axis = 2,
    lend = "square",
    family = "Arial",
    xpd = NA
  )

  old_lwd <- par("lwd")
  par(lwd = 1.6)
  scatter3D(
    x = x,
    y = y,
    z = z,
    colvar = as.integer(plot_data$Type),
    col = "black",
    bg = point_colors,
    pch = 21,
    cex = point_sizes,
    lwd = 1,
    alpha = 0.92,
    bty = "u",
    xlab = x_lab,
    ylab = y_lab,
    zlab = "",
    ticktype = "detailed",
    ticklen = 0.04,
    col.panel = "transparent",
    col.grid = "grey",
    lwd.panel = 1.6,
    lwd.grid = 1,
    panel.first = panel_projection,
    d = 4,
    theta = theta,
    phi = phi,
    lighting = TRUE,
    shade = 0.45,
    colkey = FALSE
  )
  par(lwd = old_lwd)

  mtext(
    "Normalized emissions",
    side = 2,
    line = 3.65,
    las = 0,
    cex = 1.28,
    family = "Arial"
  )

  legend(
    "topright",
    inset = c(-0.16, 0.02),
    legend = class_legend_labels,
    pch = 21,
    pt.bg = class_colors[c("low", "high")],
    pt.cex = 1.4,
    col = "black",
    bty = "n",
    cex = 1.0,
    text.col = "black"
  )

  size_values <- unique(as.numeric(quantile(z, probs = c(0.25, 0.5, 0.75), na.rm = TRUE)))
  size_cex <- scales::rescale(size_values, from = range(z), to = c(1.35, 4.7))
  legend(
    "bottomright",
    inset = c(-0.16, 0.02),
    title = "Normalized emissions",
    legend = formatC(size_values, format = "f", digits = 3),
    pch = 21,
    pt.bg = alpha("#9AA8B0", 0.48),
    pt.cex = size_cex,
    col = alpha("black", 0.82),
    bty = "n",
    cex = 0.88,
    text.col = "black",
    y.intersp = 1.35
  )
  dev.off()
}

plot_specs <- if (!is.null(plot_specs_override)) {
  plot_specs_override
} else {
  list(
    list(
      x_var = "Density",
      y_var = "Average degree",
      x_lab = "Density",
      y_lab = "Average degree",
      output_name = "3d_density_average_degree_nc.svg",
      theta = 125,
      phi = 24
    ),
    list(
      x_var = "Average capacity",
      y_var = "Average speed limit",
      x_lab = "Road capacity",
      y_lab = "Speed limit",
      output_name = "3d_capacity_speed_limit_nc.svg",
      theta = 118,
      phi = 24
    )
  )
}

si_x <- switch(Sys.getenv("NC_SI_FIGURE"), S02 = "Average capacity", S03 = "Density", NULL)
if (!is.null(si_x)) plot_specs <- Filter(function(spec) spec$x_var == si_x, plot_specs)

for (emission_spec in seq_len(nrow(emission_specs))) {
  nc_data <- build_nc_data(emission_specs$emission_col[emission_spec])

  for (spec in plot_specs) {
    plot_3d_nc(
      nc_data,
      x_var = spec$x_var,
      y_var = spec$y_var,
      x_lab = spec$x_lab,
      y_lab = spec$y_lab,
      output_name = append_output_suffix(spec$output_name, emission_specs$od_label[emission_spec]),
      theta = spec$theta,
      phi = spec$phi
    )
  }
}
# Rscript -e "source('visualizers/bubble_plot_single.R', encoding='UTF-8')"
# Rscript -e "cluster_source <- 'features'; source('visualizers/bubble_plot_single.R', encoding='UTF-8')"
