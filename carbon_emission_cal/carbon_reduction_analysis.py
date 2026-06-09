from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Dict, List

import pandas as pd


METHOD_FILES = {
    "modified_capacity": "analysis_modified_capacity.xlsx",
    "modified_degree": "analysis_modified_degree.xlsx",
    "modified_density": "analysis_modified_density.xlsx",
    "modified_speed_limit": "analysis_modified_speed_limit.xlsx",
}

OD_COLUMNS = [f"Normalized_{i}OD" for i in range(1, 11)]
OUTPUT_OD_COLUMNS = [f"{i}OD" for i in range(1, 11)]


def get_repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def city_id(value: object) -> str:
    match = re.match(r"^\s*(\d+)", str(value))
    if not match:
        raise ValueError(f"Cannot parse city id from City value: {value!r}")
    return match.group(1)


def city_sort_key(value: object) -> tuple[int, str]:
    text = str(value)
    return (int(text) if text.isdigit() else 10**9, text)


def load_analysis(path: Path) -> pd.DataFrame:
    df = pd.read_excel(path)
    missing = ["City", *OD_COLUMNS]
    missing = [col for col in missing if col not in df.columns]
    if missing:
        raise ValueError(f"{path} is missing columns: {missing}")

    data = df[["City", *OD_COLUMNS]].copy()
    data["city_id"] = data["City"].map(city_id)
    return data


def build_reduction_tables(input_dir: Path, original_dir: Path | None = None) -> Dict[str, pd.DataFrame]:
    original_path = (original_dir or input_dir) / "analysis_original.xlsx"
    if not original_path.exists():
        raise FileNotFoundError(f"Missing original file: {original_path}")

    original = load_analysis(original_path)
    original_by_city = {row["city_id"]: row for _, row in original.iterrows()}

    raw_rows: List[dict] = []
    reduction_rows: List[dict] = []

    for method, filename in METHOD_FILES.items():
        method_path = input_dir / filename
        if not method_path.exists():
            print(f"Skip {method}: missing {method_path}")
            continue

        modified = load_analysis(method_path)
        for _, row in modified.iterrows():
            cid = row["city_id"]
            if cid not in original_by_city:
                print(f"Skip {row['City']}: no original row for city {cid}")
                continue

            raw_row = {"编号": row["City"]}
            for source_col, output_col in zip(OD_COLUMNS, OUTPUT_OD_COLUMNS):
                raw_row[output_col] = row[source_col]
            raw_rows.append(raw_row)

            original_values = original_by_city[cid][OD_COLUMNS].astype(float)
            modified_values = row[OD_COLUMNS].astype(float)
            reduction = (original_values - modified_values) / original_values * 100

            reduction_row = {"城市": int(cid) if cid.isdigit() else cid, "改造方式": method}
            for output_col, value in zip(OUTPUT_OD_COLUMNS, reduction.tolist()):
                reduction_row[output_col] = value
            reduction_row["平均下降%"] = reduction.mean()
            reduction_rows.append(reduction_row)

    original_sorted = original.sort_values("city_id", key=lambda s: s.map(city_sort_key))
    for _, row in original_sorted.iterrows():
        raw_row = {"编号": row["City"]}
        for source_col, output_col in zip(OD_COLUMNS, OUTPUT_OD_COLUMNS):
            raw_row[output_col] = row[source_col]
        raw_rows.append(raw_row)

    raw_df = pd.DataFrame(raw_rows, columns=["编号", *OUTPUT_OD_COLUMNS])
    reduction_df = pd.DataFrame(
        reduction_rows,
        columns=["城市", "改造方式", *OUTPUT_OD_COLUMNS, "平均下降%"],
    )
    if not reduction_df.empty:
        reduction_df = reduction_df.sort_values(
            ["城市", "改造方式"],
            key=lambda s: s.map(city_sort_key) if s.name == "城市" else s,
        )

    summary_df = reduction_df.pivot(
        index="城市",
        columns="改造方式",
        values="平均下降%",
    ).reset_index()
    summary_columns = ["城市", *METHOD_FILES.keys()]
    for col in summary_columns:
        if col not in summary_df.columns:
            summary_df[col] = pd.NA
    summary_df = summary_df[summary_columns]
    summary_df = summary_df.sort_values("城市", key=lambda s: s.map(city_sort_key))

    return {
        "原始数据": raw_df,
        "各OD下降百分比": reduction_df,
        "平均下降汇总": summary_df,
    }


def write_workbook(tables: Dict[str, pd.DataFrame], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        for sheet_name, df in tables.items():
            df.to_excel(writer, sheet_name=sheet_name, index=False)


def main() -> None:
    repo_root = get_repo_root()
    default_input = repo_root / "carbon_emission_cal" / "output"
    default_output = repo_root / "output" / "carbon_reduction_analysis.xlsx"

    parser = argparse.ArgumentParser(
        description="Calculate carbon-emission reduction percentage against original results."
    )
    parser.add_argument("--input-dir", type=Path, default=default_input)
    parser.add_argument("--output", type=Path, default=default_output)
    parser.add_argument("--experiment-group", default="", help="Experiment group, e.g. neighbor_seed_01")
    args = parser.parse_args()

    input_dir = args.input_dir if args.input_dir.is_absolute() else repo_root / args.input_dir
    output_path = args.output if args.output.is_absolute() else repo_root / args.output
    original_dir = input_dir
    if args.experiment_group:
        input_dir = input_dir / args.experiment_group
        if args.output == default_output:
            output_path = output_path.with_name(f"{output_path.stem}_{args.experiment_group}{output_path.suffix}")

    tables = build_reduction_tables(input_dir, original_dir)
    write_workbook(tables, output_path)
    print(f"Saved: {output_path}")


if __name__ == "__main__":
    main()
