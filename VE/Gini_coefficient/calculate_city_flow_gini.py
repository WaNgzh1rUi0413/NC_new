"""
Calculate flow distribution Gini coefficient for each city.

Data convention in this project:
1. Network files are in project-root/network, such as "1-original_link.csv".
2. Flow files are in project-root/flow/flow_{n}OD, such as "flow_1OD", "flow_10OD".
3. For each flow CSV, the flow value is stored in the third column from the end.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd


def gini_coefficient(values: np.ndarray) -> float:
    """Compute Gini coefficient for a 1D non-negative array."""
    if values.size == 0:
        return float("nan")

    # Remove NaN and keep non-negative values only.
    values = values[np.isfinite(values)]
    values = values[values >= 0]

    if values.size == 0:
        return float("nan")

    total = values.sum()
    if total == 0:
        return 0.0

    sorted_vals = np.sort(values)
    n = sorted_vals.size
    index = np.arange(1, n + 1)
    gini = (2.0 * np.sum(index * sorted_vals) / (n * total)) - (n + 1.0) / n
    return float(gini)


def discover_city_ids(network_dir: Path) -> List[int]:
    """Find city ids from files like '<id>-original_link.csv'."""
    pattern = re.compile(r"^(\d+)-original_link\.csv$")
    city_ids: List[int] = []

    for file in network_dir.iterdir():
        if not file.is_file():
            continue
        match = pattern.match(file.name)
        if match:
            city_ids.append(int(match.group(1)))

    return sorted(city_ids)


def read_flow_values(flow_file: Path) -> np.ndarray:
    """
    Read flow values from a flow csv file.

    The first two lines are metadata, and the third column from the end is flow.
    """
    df = pd.read_csv(flow_file, header=None, skiprows=2)
    if df.empty or df.shape[1] < 3:
        return np.array([], dtype=float)

    flow_col = df.shape[1] - 3
    values = pd.to_numeric(df.iloc[:, flow_col], errors="coerce").dropna().to_numpy(dtype=float)
    return values


def count_link_rows(link_file: Path) -> Optional[int]:
    """Get row count for a network link csv (no header)."""
    if not link_file.exists():
        return None
    link_df = pd.read_csv(link_file, header=None)
    return int(link_df.shape[0])


def analyze_city(city_id: int, network_dir: Path, flow_dir: Path) -> Dict[str, object]:
    """Analyze one city and return metrics."""
    flow_file = flow_dir / f"{city_id}_flow.csv"
    link_file = network_dir / f"{city_id}-original_link.csv"

    result: Dict[str, object] = {
        "city_id": city_id,
        "flow_file_exists": flow_file.exists(),
        "network_link_file_exists": link_file.exists(),
        "gini": np.nan,
        "num_flow_rows": 0,
        "num_positive_flow_rows": 0,
        "zero_flow_ratio": np.nan,
        "network_link_rows": count_link_rows(link_file),
    }

    if not flow_file.exists():
        return result

    values = read_flow_values(flow_file)
    if values.size == 0:
        return result

    num_rows = int(values.size)
    num_positive = int(np.sum(values > 0))
    zero_ratio = float(np.sum(values == 0) / num_rows)

    result.update(
        {
            "gini": gini_coefficient(values),
            "num_flow_rows": num_rows,
            "num_positive_flow_rows": num_positive,
            "zero_flow_ratio": zero_ratio,
        }
    )
    return result


def normalize_od_suffix(od: str) -> str:
    """Normalize input OD label to '<n>OD' format, where n is 1..10."""
    text = str(od).strip().upper()
    if text.endswith("OD"):
        text = text[:-2]

    if not text.isdigit():
        raise ValueError("OD must be an integer in 1..10 or '<n>OD' format, e.g. 1 or 1OD")

    value = int(text)
    if value < 1 or value > 10:
        raise ValueError("OD must be between 1 and 10")

    return f"{value}OD"


def run_analysis(project_root: Path, od_suffix: str, city_ids: Optional[List[int]] = None) -> Path:
    """Run city-level Gini analysis and save CSV result."""
    network_dir = project_root / "network"
    flow_dir = project_root / "flow" / f"flow_{od_suffix}"

    if not network_dir.exists():
        raise FileNotFoundError(f"network directory not found: {network_dir}")
    if not flow_dir.exists():
        raise FileNotFoundError(f"flow directory not found: {flow_dir}")

    if city_ids is None or len(city_ids) == 0:
        city_ids = discover_city_ids(network_dir)

    rows = [analyze_city(cid, network_dir, flow_dir) for cid in city_ids]
    result_df = pd.DataFrame(rows).sort_values("city_id").reset_index(drop=True)

    output_dir = Path(__file__).resolve().parent / "results"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"city_flow_gini_flow_{od_suffix}.csv"
    result_df.to_csv(output_file, index=False, encoding="utf-8-sig")

    valid = result_df["gini"].notna().sum()
    print(f"Finished. Cities requested: {len(city_ids)}, valid gini: {int(valid)}")
    print(f"Saved: {output_file}")

    return output_file


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compute city-level flow distribution Gini coefficient by OD suffix folders."
    )
    parser.add_argument(
        "--od",
        type=str,
        required=True,
        help="OD intensity label, use 1..10 or 1OD..10OD. Folder format is flow_<n>OD.",
    )
    parser.add_argument(
        "--project-root",
        type=str,
        default=str(Path(__file__).resolve().parents[2]),
        help="Project root path containing network/ and flow/ folders.",
    )
    parser.add_argument(
        "--city-ids",
        type=int,
        nargs="*",
        default=None,
        help="Optional city ids to analyze. If omitted, analyze all discovered cities.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    od_suffix = normalize_od_suffix(args.od)
    run_analysis(
        project_root=Path(args.project_root),
        od_suffix=od_suffix,
        city_ids=args.city_ids,
    )


if __name__ == "__main__":
    main()
