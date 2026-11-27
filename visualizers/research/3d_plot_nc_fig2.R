# 图4a 3d气泡图

library(plot3D)
library(readxl)
library(scales)
library(dplyr)

# Ensure that Windows paths containing non-ASCII characters remain readable.
invisible(Sys.setlocale("LC_CTYPE", ".UTF-8"))

# Override these for quick runs via source()
cluster_source_override <- "all_scenarios"
plot_specs_override <- NULL

# Main bubble transparency:
# 0 = fully transparent, 1 = fully opaque.
# 0.82 means approximately 18% transparency.
MAIN_BUBBLE_ALPHA <- 0.82

# Shared with plot_figure2_c2_world_map.py. Bubble area is linear in
# normalized emissions, with the same physical diameter in both SVG outputs.
EMISSION_SIZE_LIMITS <- c(0.14, 0.31)
BUBBLE_AREA_LIMITS_PT2 <- c(25.0, 182.25)
EMISSION_SIZE_LEGEND_VALUES <- c(0.15, 0.23, 0.31)
R_PCH21_DIAMETER_PT <- 5.4

emission_to_bubble_area <- function(values) {
  scaled <- (as.numeric(values) - EMISSION_SIZE_LIMITS[1]) /
    diff(EMISSION_SIZE_LIMITS)
  scaled <- pmax(0, pmin(1, scaled))
  BUBBLE_AREA_LIMITS_PT2[1] +
    scaled * diff(BUBBLE_AREA_LIMITS_PT2)
}

emission_to_cex <- function(values) {
  sqrt(emission_to_bubble_area(values)) / R_PCH21_DIAMETER_PT
}

# Fixed representative cities labelled in both figures.
# Each continent contains one high-emission and one low-emission city.
CITY_LABEL_COUNT <- 12L

# ============================================================
# Axis spacing tuning
# ============================================================

# In a detailed persp/plot3D axis, tick-label distance is mainly
# affected by tick length rather than par("mgp").
# The original value was 0.04. A value of 0.072 moves the numerical
# tick labels moderately farther away from the 3-D axis lines.
DETAIL_TICK_LENGTH <- 0.01

# The x- and y-axis titles are drawn manually after scatter3D so
# that their positions can be controlled independently.
# This value is the outward offset as a fraction of the 2-D plotting span.
XY_TITLE_OFFSET <- 0.15

# Font size of the manually drawn x- and y-axis titles.
XY_TITLE_CEX <- 1.28

# This continues to control the separately drawn z-axis title.
Z_LABEL_LINE <- 0.2

# ============================================================
# Left z-axis numerical-label spacing
# ============================================================

# Larger values move 0.15, 0.20, 0.25 and 0.30 farther left.
# This affects only the z-axis numerical labels.
Z_TICK_LABEL_OFFSET <- 0.03

# Gap retained between the original z-axis line and the white clearing area.
# This protects the axis line from being covered.
Z_TICK_AXIS_GAP <- 0.012

# Length of the small tick mark redrawn beside each numerical label.
Z_TICK_MARK_LENGTH <- 0.010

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
project_root <- if (basename(script_dir) == "research" && basename(dirname(script_dir)) == "visualizers") {
  dirname(dirname(script_dir))
} else {
  script_dir
}

data_candidates <- list.files(
  file.path(project_root, "data"),
  pattern = "0307\\.xlsx$",
  full.names = TRUE
)
if (length(data_candidates) != 1) {
  stop("Expected exactly one Excel input ending in 0307.xlsx")
}
data_path <- normalizePath(data_candidates[1], winslash = "/", mustWork = TRUE)

out_dir <- file.path(project_root, "figures")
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

# ============================================================
# Bubble color palette
# Light yellow -> golden orange -> deep orange.
# A larger Normalized carbon emissions value produces a darker color.
# Type is still retained for the SVM split plane, but it no longer
# controls bubble color.
# ============================================================
emission_palette <- colorRampPalette(
  c(
    "#FFF4C7",
    "#F9DE8B",
    "#FFC247",
    "#FF9826",
    "#EE6818"
  )
)

map_emission_colors <- function(values, limits = NULL, n = 256) {
  values <- as.numeric(values)

  if (is.null(limits)) {
    limits <- range(values, na.rm = TRUE)
  } else {
    limits <- as.numeric(limits)
  }

  colors <- emission_palette(n)

  if (
    length(limits) != 2 ||
    any(!is.finite(limits)) ||
    abs(limits[2] - limits[1]) < 1e-12
  ) {
    return(rep(colors[round(0.65 * n)], length(values)))
  }

  scaled_values <- (values - limits[1]) / (limits[2] - limits[1])
  scaled_values <- pmax(0, pmin(1, scaled_values))

  color_index <- round(scaled_values * (n - 1)) + 1
  result <- colors[color_index]
  result[!is.finite(values)] <- NA_character_

  result
}


# ============================================================
# Category colors based on the Excel "kind" column
# resilient -> darker orange
# sensitive -> lighter orange
# ============================================================
CLASS_COLORS <- c(
  low = "#F39A2B",   # Demand-Resilient
  high = "#F7D9A6"   # Demand-Sensitive
)

CLASS_LEGEND_LABELS <- c(
  low = "Demand-Resilient",
  high = "Demand-Sensitive"
)


# ============================================================
# Draw labels for the same high-emission cities in both figures.
# A simple greedy placement algorithm is used to reduce overlap.
# ============================================================
draw_city_labels <- function(
  plot_data,
  x_var,
  y_var,
  pmat,
  label_cities,
  label_cex = 0.72
) {
  if (is.null(label_cities) || length(label_cities) == 0) {
    return(invisible(NULL))
  }

  label_data <- plot_data %>%
    filter(City %in% label_cities) %>%
    mutate(label_order = match(City, label_cities)) %>%
    arrange(label_order)

  if (nrow(label_data) == 0) {
    return(invisible(NULL))
  }

  label_xy <- trans3D(
    x = as.numeric(label_data[[x_var]]),
    y = as.numeric(label_data[[y_var]]),
    z = as.numeric(label_data$Normalized_carbon_emissions),
    pmat = pmat
  )

  usr <- par("usr")
  x_span <- usr[2] - usr[1]
  y_span <- usr[4] - usr[3]

  # Candidate label positions around each bubble.
  base_offsets <- rbind(
    c( 0.040,  0.034),
    c(-0.040,  0.034),
    c( 0.040, -0.034),
    c(-0.040, -0.034),
    c( 0.000,  0.052),
    c( 0.000, -0.052),
    c( 0.060,  0.000),
    c(-0.060,  0.000)
  )

  occupied_boxes <- list()

  boxes_overlap <- function(box_a, box_b, padding_x, padding_y) {
    !(
      box_a[2] + padding_x < box_b[1] ||
      box_a[1] - padding_x > box_b[2] ||
      box_a[4] + padding_y < box_b[3] ||
      box_a[3] - padding_y > box_b[4]
    )
  }

  for (i in seq_len(nrow(label_data))) {
    city_name <- as.character(label_data$City[i])
    point_x <- label_xy$x[i]
    point_y <- label_xy$y[i]

    label_width <- strwidth(
      city_name,
      cex = label_cex,
      family = "Arial",
      font = 1,
      units = "user"
    )
    label_height <- strheight(
      city_name,
      cex = label_cex,
      family = "Arial",
      font = 1,
      units = "user"
    ) * 1.25

    # Prefer placing labels toward the outer side of the plot.
    if (point_x <= mean(usr[1:2])) {
      candidate_offsets <- base_offsets[
        c(1, 3, 5, 6, 7, 2, 4, 8),
        ,
        drop = FALSE
      ]
    } else {
      candidate_offsets <- base_offsets[
        c(2, 4, 5, 6, 8, 1, 3, 7),
        ,
        drop = FALSE
      ]
    }

    selected_position <- NULL
    selected_box <- NULL

    for (candidate_index in seq_len(nrow(candidate_offsets))) {
      label_x <- point_x + candidate_offsets[candidate_index, 1] * x_span
      label_y <- point_y + candidate_offsets[candidate_index, 2] * y_span

      candidate_box <- c(
        label_x - label_width / 2,
        label_x + label_width / 2,
        label_y - label_height / 2,
        label_y + label_height / 2
      )

      overlaps_existing <- FALSE

      if (length(occupied_boxes) > 0) {
        overlaps_existing <- any(
          vapply(
            occupied_boxes,
            function(existing_box) {
              boxes_overlap(
                candidate_box,
                existing_box,
                padding_x = 0.007 * x_span,
                padding_y = 0.009 * y_span
              )
            },
            logical(1)
          )
        )
      }

      if (!overlaps_existing) {
        selected_position <- c(label_x, label_y)
        selected_box <- candidate_box
        break
      }
    }

    # Fallback placement when every regular candidate overlaps.
    if (is.null(selected_position)) {
      direction <- if (i %% 2 == 0) -1 else 1
      label_x <- point_x + direction * (0.045 + 0.010 * i) * x_span
      label_y <- point_y + (0.020 + 0.012 * i) * y_span

      selected_position <- c(label_x, label_y)
      selected_box <- c(
        label_x - label_width / 2,
        label_x + label_width / 2,
        label_y - label_height / 2,
        label_y + label_height / 2
      )
    }

    # Thin connector from the bubble to the label.
    segments(
      point_x,
      point_y,
      selected_position[1],
      selected_position[2],
      col = scales::alpha("#555555", 0.55),
      lwd = 0.65
    )

    text(
      selected_position[1],
      selected_position[2],
      labels = city_name,
      cex = label_cex,
      family = "Arial",
      font = 1,
      col = "black"
    )

    occupied_boxes[[length(occupied_boxes) + 1]] <- selected_box
  }

  invisible(NULL)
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

# Use the original Excel "kind" column directly
# sensitive  -> high
# resilient  -> low
city_data_raw <- city_data_raw %>%
  mutate(Type = normalize_city_type(kind))

# Only generate the two figures for 10OD.
emission_specs <- tibble::tibble(
  od_label = "10OD",
  emission_col = "Normalized carbon emissions_10OD"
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
      point_color = unname(CLASS_COLORS[as.character(Type)]),
      point_size = emission_to_cex(Normalized_carbon_emissions)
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

  decision_values <- drop(features %*% original_w + original_b)
  predicted_labels <- ifelse(decision_values >= 0, 1L, -1L)

  list(
    x = plane_pts[, 1],
    y = plane_pts[, 2],
    z = plane_pts[, 3],
    accuracy = mean(predicted_labels == as.vector(labels))
  )
}


# ============================================================
# Draw x/y titles manually along the projected 3-D axes.
#
# Base persp controls detailed 3-D axis labels internally, so par("mgp")
# does not provide reliable title-spacing control. We therefore suppress
# the built-in xlab/ylab and redraw them using the returned projection
# matrix. The outer visible edge is selected automatically.
# ============================================================
draw_custom_xy_axis_titles <- function(
  pmat,
  x_range,
  y_range,
  z_range,
  x_lab,
  y_lab,
  title_offset = XY_TITLE_OFFSET,
  title_cex = XY_TITLE_CEX
) {
  x_mid <- mean(x_range)
  y_mid <- mean(y_range)
  z_mid <- mean(z_range)
  z_base <- min(z_range)

  plot_center <- trans3D(
    x = x_mid,
    y = y_mid,
    z = z_mid,
    pmat = pmat
  )

  # ----------------------------------------------------------
  # Choose the more outward-facing x-axis edge:
  # y = ymin or y = ymax, both at z = zmin.
  # ----------------------------------------------------------
  x_edge_candidates <- list(
    trans3D(
      x = x_range,
      y = rep(min(y_range), 2),
      z = rep(z_base, 2),
      pmat = pmat
    ),
    trans3D(
      x = x_range,
      y = rep(max(y_range), 2),
      z = rep(z_base, 2),
      pmat = pmat
    )
  )

  x_edge_distances <- vapply(
    x_edge_candidates,
    function(edge) {
      edge_mid_x <- mean(edge$x)
      edge_mid_y <- mean(edge$y)

      sqrt(
        (edge_mid_x - plot_center$x)^2 +
        (edge_mid_y - plot_center$y)^2
      )
    },
    numeric(1)
  )

  x_edge <- x_edge_candidates[[which.max(x_edge_distances)]]

  # ----------------------------------------------------------
  # Choose the more outward-facing y-axis edge:
  # x = xmin or x = xmax, both at z = zmin.
  # ----------------------------------------------------------
  y_edge_candidates <- list(
    trans3D(
      x = rep(min(x_range), 2),
      y = y_range,
      z = rep(z_base, 2),
      pmat = pmat
    ),
    trans3D(
      x = rep(max(x_range), 2),
      y = y_range,
      z = rep(z_base, 2),
      pmat = pmat
    )
  )

  y_edge_distances <- vapply(
    y_edge_candidates,
    function(edge) {
      edge_mid_x <- mean(edge$x)
      edge_mid_y <- mean(edge$y)

      sqrt(
        (edge_mid_x - plot_center$x)^2 +
        (edge_mid_y - plot_center$y)^2
      )
    },
    numeric(1)
  )

  y_edge <- y_edge_candidates[[which.max(y_edge_distances)]]

  # Current 2-D plotting span, used to make the offset device-independent.
  usr <- par("usr")
  plot_span <- min(
    usr[2] - usr[1],
    usr[4] - usr[3]
  )

  draw_one_title <- function(edge, label) {
    edge_mid_x <- mean(edge$x)
    edge_mid_y <- mean(edge$y)

    # Direction from the cube centre toward the selected outer axis edge.
    outward_x <- edge_mid_x - plot_center$x
    outward_y <- edge_mid_y - plot_center$y
    outward_length <- sqrt(outward_x^2 + outward_y^2)

    if (!is.finite(outward_length) || outward_length < 1e-12) {
      outward_x <- 0
      outward_y <- -1
      outward_length <- 1
    }

    outward_x <- outward_x / outward_length
    outward_y <- outward_y / outward_length

    title_x <- edge_mid_x + outward_x * title_offset * plot_span
    title_y <- edge_mid_y + outward_y * title_offset * plot_span

    title_angle <- atan2(
      edge$y[2] - edge$y[1],
      edge$x[2] - edge$x[1]
    ) * 180 / pi

    # Keep text upright rather than upside down.
    if (title_angle > 90) {
      title_angle <- title_angle - 180
    }
    if (title_angle < -90) {
      title_angle <- title_angle + 180
    }

    text(
      x = title_x,
      y = title_y,
      labels = label,
      srt = title_angle,
      cex = title_cex,
      family = "Arial",
      font = 1,
      col = "black",
      xpd = NA
    )
  }

  draw_one_title(x_edge, x_lab)
  draw_one_title(y_edge, y_lab)

  invisible(NULL)
}




# ============================================================
# Move only the left z-axis numerical labels farther from the axis.
#
# plot3D does not expose a reliable argument for controlling the
# distance of detailed z-axis numbers. This function therefore:
#   1. Finds the leftmost projected vertical cube edge;
#   2. Clears the original numbers only in the region left of that edge;
#   3. Redraws the same numbers farther left;
#   4. Leaves the original axis line and the rest of the figure unchanged.
# ============================================================
move_left_z_tick_labels <- function(
  pmat,
  x_range,
  y_range,
  z_range,
  label_offset = Z_TICK_LABEL_OFFSET,
  axis_gap = Z_TICK_AXIS_GAP,
  tick_mark_length = Z_TICK_MARK_LENGTH
) {
  x_min <- min(x_range)
  x_max <- max(x_range)
  y_min <- min(y_range)
  y_max <- max(y_range)

  vertical_edges <- list(
    c(x_min, y_min),
    c(x_min, y_max),
    c(x_max, y_min),
    c(x_max, y_max)
  )

  projected_edges <- lapply(
    vertical_edges,
    function(edge_xy) {
      trans3D(
        x = rep(edge_xy[1], 2),
        y = rep(edge_xy[2], 2),
        z = z_range,
        pmat = pmat
      )
    }
  )

  # Select the leftmost vertical edge in the rendered 2-D view.
  edge_mid_x <- vapply(
    projected_edges,
    function(edge) mean(edge$x),
    numeric(1)
  )
  selected_index <- which.min(edge_mid_x)
  selected_xy <- vertical_edges[[selected_index]]

  tick_values <- pretty(z_range, n = 4)
  tick_values <- tick_values[
    tick_values >= min(z_range) - 1e-10 &
    tick_values <= max(z_range) + 1e-10
  ]

  if (length(tick_values) == 0) {
    return(invisible(NULL))
  }

  tick_points <- trans3D(
    x = rep(selected_xy[1], length(tick_values)),
    y = rep(selected_xy[2], length(tick_values)),
    z = tick_values,
    pmat = pmat
  )

  label_strings <- formatC(
    tick_values,
    format = "f",
    digits = 2
  )

  usr <- par("usr")
  x_span <- usr[2] - usr[1]

  # Use the same appearance as the original axis numbers.
  axis_cex <- par("cex.axis")
  axis_font <- par("font.axis")
  axis_family <- par("family")

  # Clear the original labels from the full left margin up to a safe
  # distance before the axis. The axis line itself is never covered.
  for (i in seq_along(tick_values)) {
    label_height <- strheight(
      label_strings[i],
      cex = axis_cex,
      family = axis_family,
      font = axis_font,
      units = "user"
    )

    rect(
      xleft = usr[1],
      ybottom = tick_points$y[i] - 0.80 * label_height,
      xright = tick_points$x[i] - axis_gap * x_span,
      ytop = tick_points$y[i] + 0.80 * label_height,
      col = "white",
      border = NA,
      xpd = NA
    )

    # Restore a short tick mark without touching the vertical axis line.
    segments(
      x0 = tick_points$x[i] - tick_mark_length * x_span,
      y0 = tick_points$y[i],
      x1 = tick_points$x[i],
      y1 = tick_points$y[i],
      col = "black",
      lwd = 1.0,
      xpd = NA
    )
  }

  # Redraw the values farther left.
  text(
    x = tick_points$x - label_offset * x_span,
    y = tick_points$y,
    labels = label_strings,
    adj = c(1, 0.5),
    cex = axis_cex,
    family = axis_family,
    font = axis_font,
    col = "black",
    xpd = NA
  )

  invisible(NULL)
}


plot_3d_nc <- function(
  data,
  x_var,
  y_var,
  x_lab,
  y_lab,
  output_name,
  label_cities,
  theta = 150,
  phi = 20
) {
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

  figure_path <- file.path(out_dir, source_output_name(output_name))
  figure_format <- tolower(Sys.getenv("NC_FIGURE_FORMAT", "svg"))
  if (figure_format == "png") {
    figure_path <- sub("\\.svg$", ".png", figure_path)
    png(
      figure_path,
      width = 7.4,
      height = 5.8,
      units = "in",
      res = 300,
      bg = "white",
      family = "Arial"
    )
  } else if (figure_format == "svg") {
    svg(figure_path, width = 7.4, height = 5.8, bg = "white", family = "Arial")
  } else {
    stop("NC_FIGURE_FORMAT must be svg or png")
  }
  par(
    mar = c(5.0, 4.6, 1.8, 5.4),
    mgp = c(4.0, 20, 0.5),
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
  pmat <- scatter3D(
    x = x,
    y = y,
    z = z,
    colvar = NULL,
    col = "black",
    bg = point_colors,
    pch = 21,
    cex = point_sizes,
    lwd = 1,
    alpha = MAIN_BUBBLE_ALPHA,
    bty = "u",
    xlab = "",
    ylab = "",
    zlab = "",
    ticktype = "detailed",
    ticklen = DETAIL_TICK_LENGTH,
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

  draw_custom_xy_axis_titles(
    pmat = pmat,
    x_range = x_range,
    y_range = y_range,
    z_range = z_range,
    x_lab = x_lab,
    y_lab = y_lab
  )

  move_left_z_tick_labels(
    pmat = pmat,
    x_range = x_range,
    y_range = y_range,
    z_range = z_range
  )

  draw_city_labels(
    plot_data = plot_data,
    x_var = x_var,
    y_var = y_var,
    pmat = pmat,
    label_cities = label_cities,
    label_cex = 0.72
  )

  mtext(
    "Normalized emissions",
    side = 2,
    line = Z_LABEL_LINE,
    las = 0,
    cex = 1.28,
    family = "Arial"
  )

  legend(
    "topright",
    inset = c(-0.08, 0.02),
    legend = c(
      CLASS_LEGEND_LABELS["low"],
      CLASS_LEGEND_LABELS["high"]
    ),
    pch = 21,
    pt.bg = c(
      CLASS_COLORS["low"],
      CLASS_COLORS["high"]
    ),
    pt.cex = sqrt(50) / R_PCH21_DIAMETER_PT,
    col = "black",
    pt.lwd = 1.0,
    bty = "n",
    cex = 1.00,
    text.col = "black",
    xpd = NA
  )

  legend(
    "topright",
    inset = c(-0.08, 0.20),
    title = "Normalized emissions",
    legend = formatC(
      EMISSION_SIZE_LEGEND_VALUES,
      format = "f",
      digits = 2
    ),
    pch = 21,
    pt.bg = "white",
    pt.cex = emission_to_cex(EMISSION_SIZE_LEGEND_VALUES),
    col = "black",
    pt.lwd = 1.0,
    bty = "n",
    cex = 0.92,
    text.col = "black",
    xpd = NA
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

# ============================================================
# Generate only the two 10OD figures.
# Select one shared set of high-emission cities so that both
# figures display exactly the same city names and count.
# ============================================================
nc_data <- build_nc_data(
  emission_specs$emission_col[1]
)

# ============================================================
# Fixed city labels:
# one high-emission and one low-emission representative city
# for each continent.
# ============================================================
selected_label_cities <- c(
  "Cape Town",
  "Cairo",
  "Tehran",
  "Harbin",
  "Oxford",
  "Barcelona",
  "Boston",
  "Los Angeles",
  "Wellington",
  "Sydney",
  "Brasília",
  "Santiago"
)

shared_label_cities <- nc_data %>%
  filter(
    City %in% selected_label_cities,
    is.finite(Density),
    is.finite(`Average degree`),
    is.finite(`Average capacity`),
    is.finite(`Average speed limit`),
    is.finite(Normalized_carbon_emissions)
  ) %>%
  distinct(City, .keep_all = TRUE) %>%
  mutate(
    label_order = match(City, selected_label_cities)
  ) %>%
  arrange(label_order) %>%
  pull(City) %>%
  as.character()

message(
  "Cities labelled in both 10OD figures: ",
  paste(shared_label_cities, collapse = ", ")
)

for (spec in plot_specs) {
  plot_3d_nc(
    nc_data,
    x_var = spec$x_var,
    y_var = spec$y_var,
    x_lab = spec$x_lab,
    y_lab = spec$y_lab,
    output_name = append_output_suffix(
      spec$output_name,
      emission_specs$od_label[1]
    ),
    label_cities = shared_label_cities,
    theta = spec$theta,
    phi = spec$phi
  )
}
# Rscript -e "source('visualizers/bubble_plot_single.R', encoding='UTF-8')"
# Rscript -e "cluster_source <- 'features'; source('visualizers/bubble_plot_single.R', encoding='UTF-8')"
