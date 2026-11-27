"""Figure 5a 代表城市选择辅助函数。

这是 ``Figure5a_01_heatmap_engine.py`` 的依赖文件，不直接生成子图。
当前最终版 7 个城市已在 ``Figure5a_01_city_heatmaps.py`` 中显式固定。
"""

from __future__ import annotations

import re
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
    original_path = emission_output_dir.parent / "original" / "analysis_original.xlsx"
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
                raise FileNotFoundError(f"Missing modified carbon analysis: {path}")
            modified = pd.read_excel(path)
            if "City" not in modified.columns:
                raise ValueError(f"{path} must contain a City column")
            common_cols = [col for col in od_cols if col in modified.columns]
            if not common_cols:
                raise ValueError(f"{path} must contain at least one of {od_cols}")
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


def choose_cities_by_continent_top_effects(
    emission_output_dir: Path,
    experiment_groups: list[str],
    scenarios: Iterable[str],
    city_meta_path: Path,
    sheet_name: str = "Sheet3",
) -> list[int]:
    ranking = compute_reconstruction_effects(emission_output_dir, experiment_groups, scenarios)
    meta = pd.read_excel(city_meta_path, sheet_name=sheet_name)
    required = {"NO", "City", "Continent"}
    missing = required - set(meta.columns)
    if missing:
        raise ValueError(f"Missing columns in {city_meta_path}: {sorted(missing)}")

    meta = meta[["NO", "City", "Continent"]].copy()
    meta["city_id"] = pd.to_numeric(meta["NO"], errors="coerce")
    meta = meta.dropna(subset=["city_id", "Continent"])
    meta["city_id"] = meta["city_id"].astype(int)
    meta["Continent"] = meta["Continent"].astype(str).str.strip()
    meta = meta[meta["Continent"] != ""]

    ranked = ranking.merge(meta[["city_id", "City", "Continent"]], on="city_id", how="inner")
    if ranked.empty:
        raise RuntimeError("No ranked reconstruction-effect cities matched the continent metadata")

    selected = (
        ranked.sort_values(["Continent", "mean_reduction_pct", "city_id"], ascending=[True, False, True])
        .groupby("Continent", as_index=False)
        .head(1)
        .sort_values("Continent")
    )
    print("\nSelected cities by continent:")
    for row in selected.itertuples(index=False):
        print(
            f"  {row.Continent}: City {int(row.city_id)} ({row.City}), "
            f"{float(row.mean_reduction_pct):+.2f}% mean reduction "
            f"({int(row.n_samples)} samples)"
        )
    return [int(city_id) for city_id in selected["city_id"].tolist()]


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
    selected = int(top.iloc[0]["city_id"])
    print(f"Using City {selected}.")
    return selected
