from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path
from typing import Iterable, Set

import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[1]
CLUSTER_PATH = (
    BASE_DIR
    / "cluster"
    / "cluster_result"
    / "clustered_data_kmeans_2_clusters_ALL_SCENARIOS.xlsx"
)
SOURCE_ROOT = BASE_DIR / "auto_revise" / "output"
DEST_ROOT = BASE_DIR / "revised_network"


def load_cluster_city_ids(cluster_path: Path, cluster_value: int = 1) -> Set[int]:
    df = pd.read_excel(cluster_path)
    cluster_col = "Cluster" if "Cluster" in df.columns else "类别"
    if "NO" not in df.columns or cluster_col not in df.columns:
        raise ValueError(f"{cluster_path} must contain NO and {cluster_col} columns")

    selected = df[df[cluster_col] == cluster_value]["NO"].dropna().astype(int)
    return set(selected.tolist())


def city_id_from_result_file(path: Path) -> int | None:
    match = re.match(r"^(\d+)-.+_(?:node|link)\.csv$", path.name)
    return int(match.group(1)) if match else None


def iter_result_csvs(source_root: Path) -> Iterable[Path]:
    for scenario_dir in source_root.iterdir():
        if not scenario_dir.is_dir() or scenario_dir.name == "visualizations":
            continue
        yield from scenario_dir.glob("*.csv")


def copy_cluster_results(
    cluster_path: Path = CLUSTER_PATH,
    source_root: Path = SOURCE_ROOT,
    dest_root: Path = DEST_ROOT,
    cluster_value: int = 1,
    dry_run: bool = False,
) -> None:
    city_ids = load_cluster_city_ids(cluster_path, cluster_value)
    dest_root.mkdir(parents=True, exist_ok=True)

    copied = 0
    matched = 0

    for src_path in iter_result_csvs(source_root):
        city_id = city_id_from_result_file(src_path)
        if city_id not in city_ids:
            continue

        matched += 1
        dest_path = dest_root / src_path.name

        print(f"{'Would copy' if dry_run else 'Copy'}: {src_path} -> {dest_path}")
        if not dry_run:
            shutil.copy2(str(src_path), str(dest_path))
            copied += 1

    print(
        f"Cluster {cluster_value} cities: {len(city_ids)}; "
        f"matched files: {matched}; copied files: {copied}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Copy revised network CSV files for selected cluster cities."
    )
    parser.add_argument("--cluster-value", type=int, default=1)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    copy_cluster_results(
        cluster_value=args.cluster_value,
        dry_run=args.dry_run,
    )


if __name__ == "__main__":
    main()
