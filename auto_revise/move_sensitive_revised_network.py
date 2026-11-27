from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path
from typing import Iterable, Set, Tuple

import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_PATH = BASE_DIR / "data" / "数据_0307.xlsx"
SOURCE_ROOT = BASE_DIR / "auto_revise" / "output"
DEST_ROOT = BASE_DIR / "revised_network"


def load_sensitive_city_ids(data_path: Path = DATA_PATH, sheet_name: str = "Sheet3") -> Set[int]:
    df = pd.read_excel(data_path, sheet_name=sheet_name)
    required_columns = {"NO", "kind"}
    missing_columns = required_columns - set(df.columns)
    if missing_columns:
        raise ValueError(f"{data_path} must contain columns: {sorted(required_columns)}")

    kind = df["kind"].astype("string").str.strip().str.lower()
    selected = df[kind == "sensitive"]["NO"].dropna().astype(int)
    return set(selected.tolist())


def city_id_from_result_file(path: Path) -> int | None:
    match = re.match(r"^(\d+)-.+_(?:node|link)\.csv$", path.name)
    return int(match.group(1)) if match else None


def parse_city_ids(raw: str) -> Set[int]:
    ids: Set[int] = set()
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start_str, end_str = part.split("-", 1)
            start = int(start_str.strip())
            end = int(end_str.strip())
            lo, hi = sorted((start, end))
            ids.update(range(lo, hi + 1))
        else:
            ids.add(int(part))
    return ids


def iter_result_csvs(source_root: Path) -> Iterable[Tuple[str, Path]]:
    for experiment_dir in source_root.glob("neighbor_seed_*"):
        if not experiment_dir.is_dir():
            continue
        for scenario_dir in experiment_dir.iterdir():
            if not scenario_dir.is_dir() or scenario_dir.name == "visualizations":
                continue
            for path in scenario_dir.glob("*.csv"):
                yield experiment_dir.name, path


def copy_sensitive_results(
    data_path: Path = DATA_PATH,
    source_root: Path = SOURCE_ROOT,
    dest_root: Path = DEST_ROOT,
    city_ids: Set[int] | None = None,
    all_cities: bool = False,
    dry_run: bool = False,
) -> None:
    if all_cities:
        selected_city_ids = None
        selection_label = "all cities"
    else:
        selected_city_ids = city_ids if city_ids is not None else load_sensitive_city_ids(data_path)
        selection_label = f"{len(selected_city_ids)} cities"
    dest_root.mkdir(parents=True, exist_ok=True)

    copied = 0
    matched = 0

    for experiment_group, src_path in iter_result_csvs(source_root):
        city_id = city_id_from_result_file(src_path)
        if selected_city_ids is not None and city_id not in selected_city_ids:
            continue

        matched += 1
        dest_path = dest_root / experiment_group / src_path.name

        print(f"{'Would copy' if dry_run else 'Copy'}: {src_path} -> {dest_path}")
        if not dry_run:
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(str(src_path), str(dest_path))
            copied += 1

    print(
        f"Selection: {selection_label}; "
        f"matched files: {matched}; copied files: {copied}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Copy revised network CSV files for sensitive cities listed in data/数据_0307.xlsx."
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--source-root", type=Path, default=SOURCE_ROOT)
    parser.add_argument("--dest-root", type=Path, default=DEST_ROOT)
    parser.add_argument("--data-path", type=Path, default=DATA_PATH)
    parser.add_argument("--city-ids", help="Comma-separated city IDs and ranges, for example: 1,3,5-10.")
    parser.add_argument("--all-cities", action="store_true", help="Copy all revised network files.")
    args = parser.parse_args()
    if args.city_ids and args.all_cities:
        parser.error("--city-ids and --all-cities cannot be used together")

    source_root = args.source_root if args.source_root.is_absolute() else BASE_DIR / args.source_root
    dest_root = args.dest_root if args.dest_root.is_absolute() else BASE_DIR / args.dest_root
    data_path = args.data_path if args.data_path.is_absolute() else BASE_DIR / args.data_path
    selected_city_ids = parse_city_ids(args.city_ids) if args.city_ids else None
    copy_sensitive_results(
        data_path=data_path,
        source_root=source_root,
        dest_root=dest_root,
        city_ids=selected_city_ids,
        all_cities=args.all_cities,
        dry_run=args.dry_run,
    )


if __name__ == "__main__":
    main()
