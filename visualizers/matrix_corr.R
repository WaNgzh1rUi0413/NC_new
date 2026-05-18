library(cowplot) # 画图使用
library(ggplot2) # 画图使用
library(RColorBrewer) # 画图使用
library(dplyr) # 数据处理使用
library(tidyr) # 数据处理使用

# 示例数据，这里用随机数据代替
#set.seed(123)
genes <- c('Average degree','Clustering coefficient','Transitivity','Pearson degree correlation','Average node strength','Diameter','Characteristic path length','Density','Efficiency','Mean of capacity','Variance of capacity'
           ,'Mean of speed limit','Variance of speed limit')
tumor_types <- c('Average degree','Clustering coefficient','Transitivity','Pearson degree correlation','Average node strength','Diameter','Characteristic path length','Density','Efficiency','Mean of capacity','Variance of capacity'
                 ,'Mean of speed limit','Variance of speed limit')
desired_order<- c('Variance of speed limit','Mean of speed limit','Variance of capacity','Mean of capacity','Efficiency','Density','Characteristic path length','Diameter','Average node strength','Pearson degree correlation','Transitivity','Clustering coefficient','Average degree')
# 创建数据框
merged_data <- coor_df

# 创建 fdr_group 分组变量
merged_data$fdr_group <- cut(merged_data$P_Value, 
                             breaks = c(0, 0.0001, 0.001, 0.01, 0.05, 0.1, 1), 
                             labels = c("<0.0001", "<0.001", "<0.01", "<0.05", "<0.1", ">0.1"))
merged_data$fdr_group <- factor(merged_data$fdr_group, 
                                levels = c("<0.0001", "<0.001", "<0.01", "<0.05", "<0.1", ">0.1"))

# 创建 fdr_group_2 分组变量
merged_data$fdr_group_2 <- cut(merged_data$P_Value, 
                               breaks = c(0, 0.0001, 0.001, 0.01, 0.05, 1), 
                               labels = c("<0.0001", "<0.001", "<0.01", "<0.05", ">0.05"))
merged_data$fdr_group_2 <- factor(merged_data$fdr_group_2, 
                                  levels = c("<0.0001", "<0.001", "<0.01", "<0.05", ">0.05"))

p <- ggplot2::ggplot() +
  geom_hline(yintercept = tumor_types, color = "#E8E8E8") +
  geom_point(data = subset(merged_data, Correlation < 0), shape = 19, stroke = 0,
             aes(x = Feature_1, y = Feature_2, size = abs(Correlation), color = fdr_group)) +
  geom_point(data = subset(merged_data, Correlation > 0), shape = 21, stroke = 0.1,
             aes(x = Feature_1, y = Feature_2, size = abs(Correlation), fill = fdr_group_2)) +
  scale_size_continuous(  limits = c(0, 1),
                          breaks = seq(0.2, 1, by = 0.2),range = c(5, 13)) +
  scale_fill_manual(values = c(rev(brewer.pal(9, 'Reds'))[5:8], "#E8E8E8")) +
  scale_color_manual(values = c(rev(brewer.pal(9, 'YlGnBu'))[1:5], "#E8E8E8")) +
  cowplot::theme_cowplot() +
  theme(panel.grid.major = element_blank(),
        axis.text.x = element_text(angle = 45, hjust = 1),
        panel.border = element_rect(color = "black", fill = NA, linewidth = 1),
        plot.title = element_text(hjust = 0.5)) +
  labs(color = "Negative\ncorrelation\np-value", 
      size = "|Pearson correlation|",
      fill = "Positive\ncorrelation\np-value",
       x = "", y = "",
       title = "Correlation between topological indicators") +
  guides(fill = guide_legend(override.aes = list(size = 4), order = 3),
         color = guide_legend(override.aes = list(size = 4), order = 2),
         size = guide_legend(
           override.aes = list(
             shape = 21,                    # 带边框的圆
             size = c(5, 7, 9, 11, 13),     # 图例中气泡大小
             fill = "white",                # 白色填充
             colour = "black",              # 黑色边框
             stroke = 0.5                   # 边框宽度
           ),
           order = 1
         )) + 
  scale_x_discrete(limits = desired_order)+
  scale_y_discrete(limits = desired_order)+
  theme(
    # 如果还想进一步微调，可以在这里写，比如：
    axis.text.x = element_text(size = 15, angle = 45, hjust = 1),
    axis.text.y = element_text(size = 15),
    plot.title    = element_text(size = 20, hjust = 0.5),
  )
  
ggsave(
  filename = "matrix_cor.svg",  # 输出文件名
  plot = p,                     # 图对象
  device = "svg",               # 指定矢量格式
  width = 12, height = 9,       # 图像宽高（英寸）
  units = "in"                  # 可改为 "cm" 或 "mm"
)