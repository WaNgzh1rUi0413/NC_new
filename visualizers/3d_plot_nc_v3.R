# ======================================
# 3D Scatter Plot with Cluster Coloring, Border, and Projections
# ======================================

# 加载包
library("plot3D")
library("readxl")
library("scales")

out_dir <- if (dir.exists("figures")) {
  "figures"
} else if (dir.exists(file.path("..", "figures"))) {
  file.path("..", "figures")
} else {
  dir.create("figures", recursive = TRUE, showWarnings = FALSE)
  "figures"
}

# 柔和配色（Nature风）
cluster_colors <- c("#ADE7A8", "#FBD9BD")

# ===============================
# 定义三面投影函数（无边框）
# ===============================
panelfirst <- function(pmat) {
  zmin <- min(nc_data$`Normalized_carbon_emissions`)
  xmin <- min(nc_data$`Average speed limit`)
  ymin <- min(nc_data$ `Average capacity`)
  
  # --- XOY 平面投影 ---
  XY <- trans3D(x = nc_data$`Average speed limit`,
                y = nc_data$`Average capacity`,
                z = rep(zmin, nrow(nc_data)),
                pmat = pmat)
  points(XY, pch = 21,
         bg = alpha(cluster_colors[nc_data$Cluster + 1], 0.7),
         col = NA,   # 无边框
         cex = 0.8)
  
  # --- XOZ 平面投影 ---
  XZ <- trans3D(x = nc_data$`Average speed limit`,
                y = rep(ymin, nrow(nc_data)),
                z = nc_data$`Normalized_carbon_emissions`,
                pmat = pmat)
  points(XZ, pch = 21,
         bg = alpha(cluster_colors[nc_data$Cluster + 1], 0.7),
         col = NA,
         cex = 0.8)
  
  # --- YOZ 平面投影 ---
  YZ <- trans3D(x = rep(xmin, nrow(nc_data)),
                y = nc_data$`Average capacity`,
                z = nc_data$`Normalized_carbon_emissions`,
                pmat = pmat)
  points(YZ, pch = 21,
         bg = alpha(cluster_colors[nc_data$Cluster + 1], 0.7),
         col = NA,
         cex = 0.8)
  
}

# ===============================
# 绘图主过程
# ===============================
svg(file.path(out_dir, "3D_scatter_network_indicators_oper.svg"), width = 8, height = 7)
par(mfrow = c(1, 1),
    mar = c(6, 6, 6, 4),       # 增加上、右、下、左的边距
    mgp = c(10, 1.5, 0),       # 调整标题与数字的间距
    cex.lab = 1.4,              # 轴标题字体大小
    cex.axis = 1.1,             # 坐标数字大小
    font.lab = 2)               # 加粗标签

# --- 主三维散点图 ---
with(nc_data,
     scatter3D(
       x = `Average speed limit`,
       y = `Average capacity`,
       z = `Normalized_carbon_emissions`,
       colvar = as.integer(Cluster),
       col = "black",                          # ✅ 边框黑色
       bg = cluster_colors[Cluster + 1],       # ✅ 填充颜色
       pch = 21,                               # ✅ 可区分边框与填充
       cex = rescale(`Normalized_carbon_emissions`, to = c(1.5, 5)),
       alpha = 0.9,
       bty = "b2",
       xlab = "",
       ylab = "",
       zlab = "",
       #main = "3D Scatter of Network Metrics",
       ticktype = "detailed",
       ticklen = 0.05,
       panel.first = panelfirst,               # 三面投影
       d = 5,
       theta = 150, phi = 20,
       lighting = TRUE,
       shade = 0.5,
       colkey = FALSE                          # ❌ 不显示右侧色标
     )
)

# ===============================
# 自定义底部图例（带圆点）
# ===============================
legend(
  "bottom",
  inset = -0.22,
  xpd = TRUE,
  horiz = TRUE,
  legend = c("Cluster 1 (Structurally Balanced Cities)", "Cluster 2 (High-Sensitivity Vulnerable Cities)", "Cluster 3 (Low-Carbon Resilient Cities)"),
  pch = 21,
  pt.bg = cluster_colors,
  pt.cex = 2.2,
  pt.lwd = 1.2,
  col = "black",           # ✅ 边框黑色
  bty = "g",
  cex = 1.2,
  text.col = "black",
  x.intersp = 1.1,
  y.intersp = 1.2,
)

dev.off()
