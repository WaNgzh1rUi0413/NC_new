from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
NETWORK_DIR = PROJECT_ROOT / "network"
REVISED_NETWORK_DIR = PROJECT_ROOT / "revised_network"
RESULTS_DIR = Path(__file__).resolve().parent / "results"
ORIGINAL_RESULTS_DIR = RESULTS_DIR / "original"
STATIC_SCENARIOS = ("modified_capacity", "modified_speed_limit")
DYNAMIC_SCENARIOS = ("modified_degree", "modified_density")


def read_nodes(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, header=None)


def nodes_equal(left_path: Path, right_path: Path) -> bool:
    left_nodes = read_nodes(left_path)
    right_nodes = read_nodes(right_path)
    same_shape = left_nodes.shape == right_nodes.shape
    same_ids = same_shape and left_nodes.iloc[:, 0].equals(right_nodes.iloc[:, 0])
    same_coordinates = same_shape and np.allclose(
        left_nodes.iloc[:, 1:].to_numpy(dtype=float),
        right_nodes.iloc[:, 1:].to_numpy(dtype=float),
        rtol=0.0,
        atol=1e-8,
    )
    return same_ids and same_coordinates


def main() -> None:
    copied = 0
    verified = 0
    equivalent_copied = 0
    equivalent_verified = 0
    cross_group_copied = 0
    cross_group_verified = 0

    group_dirs = sorted(REVISED_NETWORK_DIR.glob("neighbor_seed_*"))
    for group_dir in group_dirs:
        if not group_dir.is_dir():
            continue
        result_dir = RESULTS_DIR / group_dir.name
        result_dir.mkdir(parents=True, exist_ok=True)

        for scenario in STATIC_SCENARIOS:
            for revised_node in sorted(group_dir.glob(f"*-{scenario}_node.csv")):
                city_id = revised_node.name.split("-", 1)[0]
                original_node = NETWORK_DIR / f"{city_id}-original_node.csv"
                source_result = ORIGINAL_RESULTS_DIR / f"{city_id}_kcenter_k10_binary_search.csv"
                dest_result = result_dir / f"{city_id}-{scenario}_kcenter_k10_binary_search_revised.csv"

                if not original_node.exists():
                    raise FileNotFoundError(f"Missing original node file: {original_node}")
                if not source_result.exists():
                    raise FileNotFoundError(f"Missing original K-center result: {source_result}")
                if not nodes_equal(revised_node, original_node):
                    raise ValueError(f"Static scenario unexpectedly changed node coordinates: {revised_node}")

                verified += 1
                if not dest_result.exists():
                    shutil.copy2(source_result, dest_result)
                    copied += 1

        for density_node in sorted(group_dir.glob("*-modified_density_node.csv")):
            city_id = density_node.name.split("-", 1)[0]
            degree_node = group_dir / f"{city_id}-modified_degree_node.csv"
            degree_result = result_dir / f"{city_id}-modified_degree_kcenter_k10_binary_search_revised.csv"
            density_result = result_dir / f"{city_id}-modified_density_kcenter_k10_binary_search_revised.csv"
            if not degree_node.exists() or not degree_result.exists():
                continue
            if not nodes_equal(density_node, degree_node):
                continue

            equivalent_verified += 1
            if not density_result.exists():
                shutil.copy2(degree_result, density_result)
                equivalent_copied += 1

    for scenario in DYNAMIC_SCENARIOS:
        canonical: dict[str, tuple[Path, Path]] = {}
        for group_dir in group_dirs:
            result_dir = RESULTS_DIR / group_dir.name
            for node_path in sorted(group_dir.glob(f"*-{scenario}_node.csv")):
                city_id = node_path.name.split("-", 1)[0]
                result_path = result_dir / f"{city_id}-{scenario}_kcenter_k10_binary_search_revised.csv"
                if result_path.exists() and city_id not in canonical:
                    canonical[city_id] = (node_path, result_path)

        for group_dir in group_dirs:
            result_dir = RESULTS_DIR / group_dir.name
            for node_path in sorted(group_dir.glob(f"*-{scenario}_node.csv")):
                city_id = node_path.name.split("-", 1)[0]
                if city_id not in canonical:
                    continue
                source_node, source_result = canonical[city_id]
                if not nodes_equal(node_path, source_node):
                    continue

                cross_group_verified += 1
                dest_result = result_dir / f"{city_id}-{scenario}_kcenter_k10_binary_search_revised.csv"
                if not dest_result.exists():
                    shutil.copy2(source_result, dest_result)
                    cross_group_copied += 1

    print(f"Verified static revised networks: {verified}; copied K-center results: {copied}")
    print(f"Equivalent density/degree networks with degree results: {equivalent_verified}; copied results: {equivalent_copied}")
    print(f"Equivalent dynamic networks across seed groups: {cross_group_verified}; copied results: {cross_group_copied}")


if __name__ == "__main__":
    main()
