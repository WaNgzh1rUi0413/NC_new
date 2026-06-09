from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Tuple

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages


METHOD_FILES = {
    "capacity": "analysis_modified_capacity.xlsx",
    "degree": "analysis_modified_degree.xlsx",
    "density": "analysis_modified_density.xlsx",
    "speed_limit": "analysis_modified_speed_limit.xlsx",
}

OD_RANGE = range(1, 11)
NORMALIZED_COLUMNS = [f"Normalized_{od}OD" for od in OD_RANGE]


def get_repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def city_id(city_name: object) -> str:
    match = re.match(r"^\s*(\d+)", str(city_name))
    if not match:
        raise ValueError(f"Cannot parse city id from City value: {city_name!r}")
    return match.group(1)


def load_analysis(path: Path) -> pd.DataFrame:
    df = pd.read_excel(path)
    missing = ["City", *NORMALIZED_COLUMNS]
    missing = [col for col in missing if col not in df.columns]
    if missing:
        raise ValueError(f"{path} is missing columns: {missing}")

    data = df[["City", *NORMALIZED_COLUMNS]].copy()
    data["city_id"] = data["City"].map(city_id)
    return data


def city_sort_key(city: str) -> Tuple[int, str]:
    return (int(city) if city.isdigit() else 10**9, city)


def safe_filename(name: str) -> str:
    return re.sub(r"[^0-9A-Za-z_.-]+", "_", name).strip("_")


METHOD_STYLES = {
    "capacity": {"color": "#1B7F79", "marker": "s", "linestyle": "-"},
    "degree": {"color": "#C95532", "marker": "^", "linestyle": "-"},
    "density": {"color": "#7A5BA6", "marker": "D", "linestyle": "-"},
    "speed_limit": {"color": "#D39C2F", "marker": "v", "linestyle": "-"},
}


def make_city_figure(
    ods: Iterable[int],
    city_label: str,
    original_values: Iterable[float],
    modified_values_by_method: Mapping[str, Iterable[float]],
):
    fig, ax = plt.subplots(figsize=(8.8, 5.2), dpi=180)
    ods = list(ods)
    original_values = list(original_values)

    for method, values in modified_values_by_method.items():
        style = METHOD_STYLES[method]
        ax.plot(
            ods,
            list(values),
            marker=style["marker"],
            linestyle=style["linestyle"],
            linewidth=1.9,
            markersize=4.5,
            color=style["color"],
            alpha=0.9,
            label=f"Modified {method}",
            zorder=2,
        )

    ax.plot(
        ods,
        original_values,
        marker="o",
        linestyle="--",
        linewidth=2.5,
        markersize=5,
        color="#222222",
        label="Original",
        zorder=5,
    )

    ax.set_title(f"City {city_label}: Original vs Modified Scenarios", fontsize=13, pad=12)
    ax.set_xlabel("OD demand multiplier")
    ax.set_ylabel("Normalized carbon emissions (kg/km vehicle)")
    ax.set_xticks(ods)
    ax.grid(True, color="#D9D9D9", linewidth=0.8, alpha=0.8)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=False, ncol=2)

    fig.tight_layout()
    return fig


def save_city_plot(output_path: Path, fig) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)


def build_plots(input_dir: Path, output_dir: Path, original_dir: Path | None = None) -> List[Path]:
    original_path = (original_dir or input_dir) / "analysis_original.xlsx"
    if not original_path.exists():
        raise FileNotFoundError(f"Missing original analysis file: {original_path}")

    original_df = load_analysis(original_path)
    original_by_city: Dict[str, pd.Series] = {
        row["city_id"]: row for _, row in original_df.iterrows()
    }

    modified_by_method: Dict[str, Dict[str, pd.Series]] = {}
    for method, filename in METHOD_FILES.items():
        method_path = input_dir / filename
        if not method_path.exists():
            print(f"Skip {method}: missing {method_path}")
            continue
        method_df = load_analysis(method_path)
        modified_by_method[method] = {
            row["city_id"]: row for _, row in method_df.iterrows()
        }

    modified_city_ids = sorted(
        {cid for rows in modified_by_method.values() for cid in rows.keys()},
        key=city_sort_key,
    )

    created: List[Path] = []
    combined_pdf = output_dir / "all_cities_all_methods_normalized_comparison.pdf"
    output_dir.mkdir(parents=True, exist_ok=True)

    with PdfPages(combined_pdf) as pdf:
        plotted = 0
        for cid in modified_city_ids:
            original_row = original_by_city.get(cid)
            if original_row is None:
                print(f"Skip city {cid}: no original row")
                continue

            method_values = {
                method: rows[cid][NORMALIZED_COLUMNS].astype(float).tolist()
                for method, rows in modified_by_method.items()
                if cid in rows
            }
            if not method_values:
                continue

            original_values = original_row[NORMALIZED_COLUMNS].astype(float).tolist()
            fig = make_city_figure(OD_RANGE, cid, original_values, method_values)

            png_path = output_dir / "by_city" / f"city_{safe_filename(cid)}_all_methods_normalized.png"
            save_city_plot(png_path, fig)
            created.append(png_path)

            pdf_fig = make_city_figure(OD_RANGE, cid, original_values, method_values)
            pdf.savefig(pdf_fig)
            plt.close(pdf_fig)
            plotted += 1

        print(f"plotted {plotted} cities")

    created.append(combined_pdf)
    return created


def main() -> None:
    repo_root = get_repo_root()
    default_input = repo_root / "carbon_emission_cal" / "output"
    default_output = default_input / "figures" / "normalized_comparison"

    parser = argparse.ArgumentParser(
        description="Plot original vs modified normalized carbon emissions for modified cities."
    )
    parser.add_argument("--input-dir", type=Path, default=default_input, help="Directory containing analysis_*.xlsx")
    parser.add_argument("--output-dir", type=Path, default=default_output, help="Directory for PNG/PDF figures")
    parser.add_argument("--experiment-group", default="", help="Experiment group, e.g. neighbor_seed_01")
    args = parser.parse_args()

    input_dir = args.input_dir if args.input_dir.is_absolute() else repo_root / args.input_dir
    output_dir = args.output_dir if args.output_dir.is_absolute() else repo_root / args.output_dir
    original_dir = input_dir
    if args.experiment_group:
        input_dir = input_dir / args.experiment_group
        output_dir = output_dir / args.experiment_group

    created = build_plots(input_dir, output_dir, original_dir)
    print(f"Created {len([p for p in created if p.suffix.lower() == '.png'])} PNG files")
    print(f"Combined PDF: {output_dir / 'all_cities_all_methods_normalized_comparison.pdf'}")


if __name__ == "__main__":
    main()
