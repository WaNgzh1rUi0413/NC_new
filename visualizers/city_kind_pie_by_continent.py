from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Arial"]
plt.rcParams["axes.unicode_minus"] = False

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = next((PROJECT_ROOT / "data").glob("*0307.xlsx"))
OUTPUT_PATH = PROJECT_ROOT / "figures" / "city_kind_pie_by_continent.png"

CONTINENTS = ["Asia", "Europe", "North America"]
CONTINENT_CN = {"Asia": "亚洲", "Europe": "欧洲", "North America": "北美"}
COLORS = {"resilient": "#2A9D8F", "sensitive": "#D1495B"}
LABELS = {"resilient": "Demand-resilient", "sensitive": "Demand-sensitive"}


def main() -> None:
    df = pd.read_excel(DATA_FILE, sheet_name="Sheet3")
    sub = df[df["Continent"].isin(CONTINENTS)].copy()

    fig, axes = plt.subplots(1, 4, figsize=(16, 4.2))

    counts = sub["kind"].value_counts().reindex(["resilient", "sensitive"])
    sizes = counts.values
    total = sizes.sum()
    labels = [
        f"{LABELS[kind]}\n{count} ({count / total * 100:.1f}%)"
        for kind, count in zip(counts.index, sizes)
    ]
    axes[0].pie(
        sizes,
        labels=labels,
        colors=[COLORS[kind] for kind in counts.index],
        startangle=90,
        wedgeprops={"edgecolor": "white", "linewidth": 1.2},
        textprops={"fontsize": 10},
    )
    axes[0].set_title(f"欧亚北美合计\n(n={total})", fontsize=12, fontweight="bold")

    for axis, continent in zip(axes[1:], CONTINENTS):
        group = sub[sub["Continent"] == continent]
        kind_counts = (
            group["kind"].value_counts().reindex(["resilient", "sensitive"]).fillna(0).astype(int)
        )
        kind_counts = kind_counts[kind_counts > 0]
        group_total = int(kind_counts.sum())
        pie_labels = [
            f"{LABELS[kind]}\n{count} ({count / group_total * 100:.1f}%)"
            for kind, count in kind_counts.items()
        ]
        axis.pie(
            kind_counts.values,
            labels=pie_labels,
            colors=[COLORS[kind] for kind in kind_counts.index],
            startangle=90,
            wedgeprops={"edgecolor": "white", "linewidth": 1.2},
            textprops={"fontsize": 10},
        )
        axis.set_title(
            f"{CONTINENT_CN[continent]}\n(n={group_total})",
            fontsize=12,
            fontweight="bold",
        )

    fig.suptitle(
        "欧亚北美城市类型分布（Resilient vs Sensitive）",
        fontsize=14,
        fontweight="bold",
        y=1.02,
    )
    plt.tight_layout()

    OUTPUT_PATH.parent.mkdir(exist_ok=True)
    fig.savefig(OUTPUT_PATH, dpi=200, bbox_inches="tight", facecolor="white")
    print(f"saved: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
