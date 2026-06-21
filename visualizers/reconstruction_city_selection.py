from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd


def parse_city_id(value: object) -> int | None:
    match = re.match(r"^\s*(\d+)", str(value))
    return int(match.group(1)) if match else None


def normalized_columns(df: pd.DataFrame) -> list[str]:
    cols = [col for col in df.columns if re.match(r"^Normalized_\d+OD$", str(col))]
    return sorted(cols, key=lambda c: int(re.search(r"\d+", str(c)).group(0)))


def compute_reconstruction_effects(
    emission_output_dir: Path,
    experiment_groups: Iterable[str],
    scenarios: Iterable[str],
) -> pd.DataFrame:
    original_path = emission_output_dir / "analysis_original.xlsx"
    if not original_path.exists():
        raise FileNotFoundError(f"Missing baseline carbon analysis: {original_path}")

    original = pd.read_excel(original_path)
    if "City" not in original.columns:
        raise ValueError(f"{original_path} must contain a City column")
    od_cols = normalized_columns(original)
    if not od_cols:
        raise ValueError(f"{original_path} must contain Normalized_*OD columns")

    original = original.copy()
    original["city_id"] = original["City"].map(parse_city_id)
    original = original.dropna(subset=["city_id"])
    original["city_id"] = original["city_id"].astype(int)
    original_by_city = original.set_index("city_id")

    reductions: dict[int, list[float]] = {int(city_id): [] for city_id in original_by_city.index}
    for scenario in scenarios:
        if scenario == "original":
            continue
        for group in experiment_groups:
            path = emission_output_dir / group / f"analysis_{scenario}.xlsx"
            if not path.exists():
                continue
            modified = pd.read_excel(path)
            if "City" not in modified.columns:
                continue
            common_cols = [col for col in od_cols if col in modified.columns]
            if not common_cols:
                continue
            modified = modified.copy()
            modified["city_id"] = modified["City"].map(parse_city_id)
            modified = modified.dropna(subset=["city_id"])
            for _, row in modified.iterrows():
                city_id = int(row["city_id"])
                if city_id not in original_by_city.index:
                    continue
                base = original_by_city.loc[city_id, common_cols].astype(float).to_numpy()
                new = row.loc[common_cols].astype(float).to_numpy()
                valid = np.isfinite(base) & np.isfinite(new) & (base > 0)
                if valid.any():
                    reductions.setdefault(city_id, []).append(float(np.mean((base[valid] - new[valid]) / base[valid] * 100.0)))

    rows = [
        {"city_id": city_id, "mean_reduction_pct": float(np.mean(values)), "n_samples": len(values)}
        for city_id, values in reductions.items()
        if values
    ]
    if not rows:
        raise RuntimeError("No reconstruction effect rows could be computed from carbon analysis files")
    return pd.DataFrame(rows).sort_values(["mean_reduction_pct", "city_id"], ascending=[False, True]).reset_index(drop=True)


def choose_city_from_top_effects(
    requested_city_id: int | None,
    emission_output_dir: Path,
    experiment_groups: list[str],
    scenarios: Iterable[str],
) -> int:
    if requested_city_id is not None:
        return requested_city_id

    ranking = compute_reconstruction_effects(emission_output_dir, experiment_groups, scenarios)
    top = ranking.head(5).copy()
    print("\nTop 5 cities by overall reconstruction effect:")
    for idx, row in enumerate(top.itertuples(index=False), start=1):
        print(
            f"  {idx}. City {int(row.city_id)}: "
            f"{float(row.mean_reduction_pct):+.2f}% mean reduction "
            f"({int(row.n_samples)} samples)"
        )

    prompt = "Choose city to plot [1-5 or city id, Enter = #1]: "
    if not sys.stdin.isatty():
        selected = int(top.iloc[0]["city_id"])
        print(f"Non-interactive stdin; using City {selected}.")
        return selected

    try:
        raw = input(prompt).strip()
    except EOFError:
        selected = int(top.iloc[0]["city_id"])
        print(f"No interactive input available; using City {selected}.")
        return selected
    if raw == "":
        return int(top.iloc[0]["city_id"])
    try:
        value = int(raw)
    except ValueError:
        print(f"Invalid choice {raw!r}; using City {int(top.iloc[0]['city_id'])}.")
        return int(top.iloc[0]["city_id"])
    if 1 <= value <= len(top):
        return int(top.iloc[value - 1]["city_id"])
    return value
