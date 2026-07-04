"""Sweep CAPACITY_MULTIPLIER (per-edge boost cap under proportional strategy)
to find the value that gives the largest carbon reduction.

For each multiplier:
  1. revise modified_capacity for a small test set of cities (seed_01)
  2. propagate to revised_network/neighbor_seed_01/
  3. run TA only on test cities, only modified_capacity
  4. run carbon pipeline for seed_01 (regenerates analysis_modified_capacity.xlsx)
  5. read 10OD normalized emission, compare to original baseline → reduction%

Test set is small (~10 cities) so the sweep finishes in tens of minutes.

WARNING: overwrites these for the test cities (other seeds untouched):
  - auto_revise/output/neighbor_seed_01/modified_capacity/*
  - revised_network/neighbor_seed_01/{city}-modified_capacity_*.csv
  - flow/neighbor_seed_01/flow*_modified_capacity/{city}-modified_capacity_flow.csv
  - carbon_emission_cal/output/neighbor_seed_01/analysis_modified_capacity.xlsx
After picking the best multiplier, set CAPACITY_MULTIPLIER in revise_network.py
and run the full pipeline normally.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "auto_revise"))
import revise_network as rn

# --- knobs --------------------------------------------------------------
_meta = pd.read_excel(ROOT / "data" / "数据_0307.xlsx", sheet_name="Sheet3")
TEST_CITIES = sorted(_meta.loc[_meta["kind"].astype(str).str.strip() == "sensitive", "NO"].astype(int).tolist())
MULTIPLIERS = [1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.8, 2.0]
SEED = "neighbor_seed_01"
NEIGHBOR_SEED_INT = 101  # matches NEIGHBOR_EXPERIMENTS[0][1]
TA_WORKERS = 4

OD_LEVELS = list(range(1, 11))
NORM_COLS = [f"Normalized_{od}OD" for od in OD_LEVELS]

# --- baseline (original) carbon ----------------------------------------
orig_df = pd.read_excel(ROOT / "carbon_emission_cal" / "output" / "analysis_original.xlsx")
orig_df["city_id"] = orig_df["City"].astype(str).str.split("-").str[0].astype(int)
orig_lookup = orig_df.set_index("city_id")[NORM_COLS]

missing = [c for c in TEST_CITIES if c not in orig_lookup.index]
if missing:
    raise SystemExit(f"Missing original carbon for cities: {missing}")

REVISED_DIR = ROOT / "revised_network" / SEED
FLOW_DIR = ROOT / "flow" / SEED
CARBON_DIR = ROOT / "carbon_emission_cal" / "output" / SEED
REVISE_OUT_DIR = ROOT / "auto_revise" / "output" / SEED / "modified_capacity"

REVISED_DIR.mkdir(parents=True, exist_ok=True)
FLOW_DIR.mkdir(parents=True, exist_ok=True)
CARBON_DIR.mkdir(parents=True, exist_ok=True)

results = []

for m in MULTIPLIERS:
    print(f"\n========== CAPACITY_MULTIPLIER = {m} ==========")
    rn.CAPACITY_MULTIPLIER = m

    # 1) revise modified_capacity for test cities
    for city in TEST_CITIES:
        rn.revise_city(
            city_id=city,
            scenario="modified_capacity",
            revision_strategy="proportional",
            experiment_group=SEED,
            neighbor_seed=NEIGHBOR_SEED_INT,
        )

    # 2) propagate to revised_network/
    for city in TEST_CITIES:
        for kind in ("node", "link"):
            src = REVISE_OUT_DIR / f"{city}-modified_capacity_{kind}.csv"
            dst = REVISED_DIR / f"{city}-modified_capacity_{kind}.csv"
            shutil.copy2(src, dst)

    # 3) delete old flow + run TA per city
    for city in TEST_CITIES:
        for od in range(1, 11):
            f = FLOW_DIR / f"flow{od}_modified_capacity" / f"{city}-modified_capacity_flow.csv"
            if f.exists():
                f.unlink()
    for city in TEST_CITIES:
        subprocess.run(
            [
                "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
                f".\\traffic_assignment\\ncrun_parallel.ps1 -Mode revised "
                f"-MaxWorkers {TA_WORKERS} -ExperimentGroups {SEED} "
                f"-Scenarios modified_capacity -CityFilter {city}",
            ],
            cwd=str(ROOT),
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    # 4) carbon pipeline (regenerates analysis_modified_capacity.xlsx for seed_01)
    subprocess.run(
        [
            "python", "-u", str(ROOT / "carbon_emission_cal" / "pipeline.py"),
            "--flow-root", str(FLOW_DIR),
            "--output-root", str(CARBON_DIR),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # 5) read modified carbon, compute reduction per city × OD, then average across OD
    mod_df = pd.read_excel(CARBON_DIR / "analysis_modified_capacity.xlsx")
    mod_df["city_id"] = mod_df["City"].astype(str).str.split("-").str[0].astype(int)
    mod_sub = mod_df[mod_df["city_id"].isin(TEST_CITIES)].set_index("city_id")[NORM_COLS]
    missing_cities = [c for c in TEST_CITIES if c not in mod_sub.index]
    orig_sub = orig_lookup.loc[mod_sub.index]
    # Per-city reduction averaged across OD 1..10:
    per_od_reduction = (orig_sub.values - mod_sub.values) / orig_sub.values
    per_city_avg_reduction = per_od_reduction.mean(axis=1)  # average over OD per city
    per_od_mean = per_od_reduction.mean(axis=0)  # average over cities per OD
    mean_red = float(per_city_avg_reduction.mean())
    median_red = float(pd.Series(per_city_avg_reduction).median())
    n_complete = len(mod_sub.index)
    n_positive = int((per_city_avg_reduction > 0).sum())
    n_negative = int((per_city_avg_reduction < 0).sum())
    results.append({
        "multiplier": m,
        "mean_reduction": mean_red,
        "median_reduction": median_red,
        "n_complete": n_complete,
        "n_positive": n_positive,
        "n_negative": n_negative,
        "n_missing": len(missing_cities),
        "missing_cities": missing_cities,
        "n_test_cities": len(TEST_CITIES),
        "per_city_reduction": dict(zip(mod_sub.index.tolist(), per_city_avg_reduction.tolist())),
        "per_od_mean_reduction": dict(zip(OD_LEVELS, per_od_mean.tolist())),
    })
    print(
        f"  mean reduction (OD 1-10 avg) = {mean_red*100:+.2f}%  "
        f"(median {median_red*100:+.2f}%, improved {n_positive}/{n_complete}, "
        f"worsened {n_negative}/{n_complete}"
        + (f", missing {len(missing_cities)}: {missing_cities}" if missing_cities else "")
        + ")"
    )
    od_str = "  ".join(f"OD{od}={per_od_mean[i]*100:+.1f}%" for i, od in enumerate(OD_LEVELS))
    print(f"  by OD: {od_str}")

# --- summary -----------------------------------------------------------
print("\n========== Summary ==========")
print(f"Test cities ({len(TEST_CITIES)}): {TEST_CITIES}\n")
print(f"{'multiplier':>10}  {'mean Δ%':>10}  {'median Δ%':>10}  {'#improved':>10}")
for r in results:
    print(
        f"{r['multiplier']:>10.2f}  "
        f"{r['mean_reduction']*100:>+9.2f}%  "
        f"{r['median_reduction']*100:>+9.2f}%  "
        f"{r['n_positive']:>5}/{r['n_test_cities']}"
    )

best = max(results, key=lambda r: r["mean_reduction"])
print(f"\nBest multiplier by mean reduction (OD 1-10 avg): {best['multiplier']} → {best['mean_reduction']*100:+.2f}%")

out_csv = ROOT / "auto_revise" / "output" / "capacity_multiplier_sweep.csv"
summary_df = pd.DataFrame([
    {k: v for k, v in r.items() if k not in ("per_city_reduction", "per_od_mean_reduction")} for r in results
])
summary_df.to_csv(out_csv, index=False)

detail_csv = ROOT / "auto_revise" / "output" / "capacity_multiplier_sweep_per_city.csv"
rows = []
for r in results:
    for c, v in r["per_city_reduction"].items():
        rows.append({"multiplier": r["multiplier"], "city_id": c, "reduction_avg_OD": v})
pd.DataFrame(rows).to_csv(detail_csv, index=False)

per_od_csv = ROOT / "auto_revise" / "output" / "capacity_multiplier_sweep_per_od.csv"
rows = []
for r in results:
    for od, v in r["per_od_mean_reduction"].items():
        rows.append({"multiplier": r["multiplier"], "OD": od, "mean_reduction": v})
pd.DataFrame(rows).to_csv(per_od_csv, index=False)

print(f"Saved summary:  {out_csv}")
print(f"Saved per-city: {detail_csv}")
