import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import sys
import os

input_file = "../data/emissions异常城市重构.xlsx"
df = pd.read_excel(input_file, index_col=0)

od_labels = list(range(1, 11))
cities = sorted(set(int(idx.split("-")[0]) for idx in df.index))
methods = ["modified_density",
           "modified_degree"]
# methods = ["modified_capacity", "modified_density",
#            "modified_degree", "modified_speed"]

method_styles = {
    # "modified_capacity": dict(color="#2563EB", linestyle="-", marker="o", short="modified_capacity"),
    "modified_density": dict(color="#F97316", linestyle="-", marker="s", short="modified_density"),
    "modified_degree": dict(color="#EAB308", linestyle="-", marker="^", short="modified_degree"),
    # "modified_speed": dict(color="#16A34A", linestyle="-", marker="D", short="modified_speed"),
    "original": dict(color="#06B6D4", linestyle="--", marker="x", short="original"),
}

output_dir = "../figures/restruct_carbon_plots"
os.makedirs(output_dir, exist_ok=True)

for city in cities:
    fig, ax = plt.subplots(figsize=(10, 6))

    all_keys = [f"{city}-{m}" for m in methods] + [f"{city}-original"]

    for key in all_keys:
        suffix = key.split(f"{city}-")[1]  # e.g. "modified_capacity_flow"
        style = method_styles.get(suffix, {})
        values = df.loc[key].values

        ax.plot(
            od_labels, values,
            color=style.get("color", "gray"),
            linestyle=style.get("linestyle", "-"),
            marker=style.get("marker", "o"),
            markersize=6,
            markerfacecolor="white",
            markeredgewidth=1.8,
            linewidth=2,
            label=f"{city}-{style.get('short', suffix)}"
        )

    # 坐标轴
    ax.set_xlabel("OD Multiplier", fontsize=12)
    ax.set_ylabel("Carbon Emission", fontsize=12)
    ax.set_title(f"NO.{city}", fontsize=14, fontweight="bold", pad=12)
    ax.set_xticks(od_labels)
    ax.xaxis.set_minor_locator(ticker.NullLocator())
    ax.yaxis.set_major_formatter(ticker.FormatStrFormatter("%.2f"))
    ax.grid(axis="y", color="#E5E7EB", linewidth=0.8)
    ax.set_axisbelow(True)

    # 图例放底部
    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.13),
        ncol=5,
        fontsize=10,
        frameon=True,
        framealpha=0.9,
        edgecolor="#D1D5DB"
    )

    fig.tight_layout()
    out_path = os.path.join(output_dir, f"NO{city}_carbon_curves_new.png")
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"✅ 已保存：{out_path}")

print(f"\n共生成 {len(cities)} 张图，保存在 ./{output_dir}/ 目录")
