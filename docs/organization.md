# 文件归属和迁移对照

| 原入口 | 当前位置 | 原因 |
|---|---|---|
| visualizers_new/ | [visualizers/research/](../visualizers/research/README.md) | 研究版地图、SHAP 和新版版式归入同一绘图树；**图片输出** figures/visualizers_new 未迁移。 |
| coor.py | [feature_correlation_heatmap.py](../visualizers/feature_correlation_heatmap.py) | 实际是变量相关性分析，不是坐标转换。仍从项目根目录运行。 |
| cluster/clutser_by_features.py | [cluster_by_features.py](../cluster/cluster_by_features.py) | 修正拼写；不改变聚类策略。 |
| utils/anoava_test.py | [compare_rmse_by_random_state.py](../utils/compare_rmse_by_random_state.py) | 这是按随机种子比较 RMSE 的统计脚本，不是单元测试。 |
| utils/resruct_effect.py | [summarize_reconstruction_effect.py](../utils/summarize_reconstruction_effect.py) | 历史工作簿的改造效果汇总，使用相对 utils 的数据路径。 |
| figure_2_6_source_audit.md、tmp/figure_source_audit/ | [docs/figure_source_audit/](figure_source_audit/README.md) | 审阅预览及外部来源脚本不应存放在可随时清除的 tmp 目录。 |

## 哪些不能当作垃圾

- [投稿子图集合](../submission_figure_scripts/README.md)是按最终图号执行的版本，originals 和清单提供历史校验；[Figure 2–5 复现包](../figures_2_to_5_archive/README.md)还包含数据、模型和组图素材。它们不是两份可互换的脚本备份。
- data、network、output nodes、output links、all_models、scalers 是下游输入；flow、revised_network、output 和各模块的 output/results 即使能重算，也可能是某次实验的唯一记录。logs 里还可能有阶段完成标记。
- sq 存有地图和对应的源数据，figures 内有论文素材。文件名包含旧图号、v0 或 new 并不能证明可删。R 的 .RData 和 Rplots.pdf 也不能仅凭名称断定没有内容。
- venv 和 submission_figure_scripts/r_library 是本机可运行环境；不清理其中的依赖。cache 不等同于 Python 字节码缓存。
- 本次只清理第一方目录里有对应源码的 Python 字节码。缺源码的字节码保留，避免误删仅存的历史实现。新增或删除研究输出前，应先核对生成命令、源数据和投稿引用。
