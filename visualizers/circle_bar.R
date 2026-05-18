# -------------------------------------------------------
# 1. 加载R包
library(ggplot2)
library(tidyverse)
library(RColorBrewer)

out_dir <- if (dir.exists("figures")) {
  "figures"
} else if (dir.exists(file.path("..", "figures"))) {
  file.path("..", "figures")
} else {
  dir.create("figures", recursive = TRUE, showWarnings = FALSE)
  "figures"
}

# 第一列是 Feature，后续是 1OD~10OD
df_raw <- feature_importance
# 转为长格式
df <- df_raw %>%
  pivot_longer(cols = -Feature, names_to = "group", values_to = "value") %>%
  rename(label = Feature)

df$group <- factor(df$group, levels = paste0(1:10, "OD"))

# -------------------------------------------------------
# 3. 计算每个OD内占比并筛选前五个特征
df <- df %>%
  group_by(group) %>%
  mutate(percentage = value / sum(value) * 100) %>%
  arrange(group, desc(percentage)) %>%
  slice_head(n = 5) %>%
  ungroup()

# -------------------------------------------------------
# 4. 在组间插入空行以制造间距
gap_size <- 1
df_list <- df %>% group_split(group)
df_gap <- map_dfr(df_list, ~ bind_rows(.x, data.frame(group = NA, label = NA, percentage = NA)))

df_gap$ID <- 1:nrow(df_gap)
number_of_bar <- nrow(df_gap)
angle <- 90 - 360 * (df_gap$ID - 0.5) / number_of_bar
df_gap$hjust <- ifelse(angle < -90, 1, 0)
df_gap$angle <- ifelse(angle < -90, angle + 180, angle)

# 分组标题
df3 <- df_gap %>%
  filter(!is.na(group)) %>%
  group_by(group) %>%
  summarise(start = min(ID), end = max(ID)) %>%
  rowwise() %>%
  mutate(title = mean(c(start, end)))

# -------------------------------------------------------
# 5. 绘图
colors <- brewer.pal(10, "Paired")
max_y <- max(df$percentage) * 1.1

p <- ggplot() +
  geom_hline(yintercept = seq(0, max_y, length.out = 6),
             lty = "solid", color = "grey80", linewidth = 0.5) +
  geom_hline(yintercept = 0, color = "black", linewidth = 0.6) +
  
  geom_col(data = df_gap,
           aes(x = ID, y = percentage, fill = group),
           color = "grey20", linewidth = 0.4, width = 0.8) +
  
  scale_fill_manual(values = colors, na.value = NA) +
  
  geom_text(data = df_gap %>% filter(!is.na(label)),
            aes(x = ID, y = max_y * 1.05,
                label = label, hjust = hjust, color = group),
            family = "Calibri", fontface = "bold", size = 4.5,
            angle = df_gap$angle[df_gap$ID %in% which(!is.na(df_gap$label))],
            inherit.aes = FALSE) +
  
  annotate("text", x = -1, 
           y = seq(0, max_y, length.out = 6),
           label = paste0(round(seq(0, max_y, length.out = 6), 1), "%"),
           color = "black", size = 3, hjust = 1,
           family = "Calibri") +
  
  coord_polar(direction = 1) +
  
  geom_text(data = df3,
            aes(x = title, y = max_y * 1.25,
                label = group, color = group),
            family = "Calibri", fontface = "bold", size = 4,
            angle = seq(330, -30, length.out = 10), hjust = 0.5) +
  
  scale_color_manual(values = colors, na.value = NA) +
  theme_void(base_family = "Calibri") +
  theme(legend.position = "none")

# -------------------------------------------------------
# 5. 保存为SVG
ggsave(file.path(out_dir, "circle_bar.svg"), plot = p, width = 8, height = 8, dpi = 300, device = "svg")
