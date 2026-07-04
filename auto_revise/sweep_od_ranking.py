"""Compare two V/C-ranking strategies for the modified_capacity proportional boost:

  A. Always rank edges by their V/C ratio at the 10OD baseline (current default).
  B. For each target OD level i, re-rank edges by their V/C ratio AT OD i, build a
     dedicated revised network, then measure carbon reduction only at that same
     OD level.

For each test city the script:
  - Strategy A: revise once (10OD ranking) → TA across OD 1..10 → carbon → 10 reductions
  - Strategy B: revise 10 times (one per ranking OD) → TA × 10 → carbon → keep only
                the ranking-matching OD's reduction each time

The summary prints, for every target OD, the average per-city reduction under A vs B.

WARNING: overwrites these for the test cities (other seeds untouched):
  auto_revise/output/neighbor_seed_01/modified_capacity/*
  revised_network/neighbor_seed_01/{city}-modified_capacity_*
  flow/neighbor_seed_01/flow*_modified_capacity/{city}-modified_capacity_flow.csv
  carbon_emission_cal/output/neighbor_seed_01/analysis_modified_capacity.xlsx
After this sweep, rerun your full pipeline normally to restore canonical results.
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
SEED = "neighbor_seed_01"
NEIGHBOR_SEED_INT = 101
TA_WORKERS = 4
OD_LEVELS = list(range(1, 11))
NORM_COLS = [f"Normalized_{od}OD" for od in OD_LEVELS]

REVISED_DIR = ROOT / "revised_network" / SEED
FLOW_DIR = ROOT / "flow" / SEED
CARBON_DIR = ROOT / "carbon_emission_cal" / "output" / SEED
REVISE_OUT_DIR = ROOT / "auto_revise" / "output" / SEED / "modified_capacity"

REVISED_DIR.mkdir(parents=True, exist_ok=True)
FLOW_DIR.mkdir(parents=True, exist_ok=True)
CARBON_DIR.mkdir(parents=True, exist_ok=True)

# --- baseline -----------------------------------------------------------
orig_df = pd.read_excel(ROOT / "carbon_emission_cal" / "output" / "analysis_original.xlsx")
orig_df["city_id"] = orig_df["City"].astype(str).str.split("-").str[0].astype(int)
orig_lookup = orig_df.set_index("city_id")[NORM_COLS]
missing = [c for c in TEST_CITIES if c not in orig_lookup.index]
if missing:
    raise SystemExit(f"Missing original carbon for cities: {missing}")


def revise_with_ranking(rank_od: int) -> None:
    """Monkey-patch rn.FLOW_DIR so V/C ranking uses the chosen OD's flow."""
    rn.FLOW_DIR = str(ROOT / "flow" / f"flow{rank_od}")
    for city in TEST_CITIES:
        rn.revise_city(
            city_id=city,
            scenario="modified_capacity",
            revision_strategy="proportional",
            experiment_group=SEED,
            neighbor_seed=NEIGHBOR_SEED_INT,
        )
        for kind in ("node", "link"):
            shutil.copy2(
                REVISE_OUT_DIR / f"{city}-modified_capacity_{kind}.csv",
                REVISED_DIR / f"{city}-modified_capacity_{kind}.csv",
            )


def run_ta_and_carbon() -> pd.DataFrame:
    """Run TA + carbon pipeline on the test cities; return per-(city, OD) reduction."""
    # purge old flow files for these cities
    for city in TEST_CITIES:
        for od in OD_LEVELS:
            f = FLOW_DIR / f"flow{od}_modified_capacity" / f"{city}-modified_capacity_flow.csv"
            if f.exists():
                f.unlink()
    # run TA per city
    for city in TEST_CITIES:
        subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
             f".\\traffic_assignment\\ncrun_parallel.ps1 -Mode revised "
             f"-MaxWorkers {TA_WORKERS} -ExperimentGroups {SEED} "
             f"-Scenarios modified_capacity -CityFilter {city}"],
            cwd=str(ROOT), check=True,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    # carbon
    subprocess.run(
        ["python", "-u", str(ROOT / "carbon_emission_cal" / "pipeline.py"),
         "--flow-root", str(FLOW_DIR), "--output-root", str(CARBON_DIR)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    # reduction = (orig - mod) / orig, per (city, OD)
    mod_df = pd.read_excel(CARBON_DIR / "analysis_modified_capacity.xlsx")
    mod_df["city_id"] = mod_df["City"].astype(str).str.split("-").str[0].astype(int)
    mod_sub = mod_df[mod_df["city_id"].isin(TEST_CITIES)].set_index("city_id")[NORM_COLS]
    orig_sub = orig_lookup.loc[mod_sub.index]
    reduction = (orig_sub.values - mod_sub.values) / orig_sub.values
    df = pd.DataFrame(reduction, index=mod_sub.index, columns=[f"OD{od}" for od in OD_LEVELS])
    return df.reset_index()


# --- Strategy A: always 10OD ranking ------------------------------------
print("========== Strategy A: 10OD V/C ranking ==========")
revise_with_ranking(10)
df_a = run_ta_and_carbon()
df_a["strategy"] = "rank_10OD"
df_a.to_csv(ROOT / "auto_revise" / "output" / "od_ranking_sweep_A.csv", index=False)

# --- Strategy B: per-OD ranking -----------------------------------------
print("\n========== Strategy B: per-OD V/C ranking ==========")
per_od_rows = []
for rank_od in OD_LEVELS:
    print(f"  ranking by OD={rank_od} ...")
    revise_with_ranking(rank_od)
    df = run_ta_and_carbon()
    sub = df[["city_id", f"OD{rank_od}"]].rename(columns={f"OD{rank_od}": "reduction"})
    sub["target_OD"] = rank_od
    per_od_rows.append(sub)

df_b = pd.concat(per_od_rows, ignore_index=True)
df_b.to_csv(ROOT / "auto_revise" / "output" / "od_ranking_sweep_B.csv", index=False)

# --- comparison ---------------------------------------------------------
print("\n========== Comparison: 10OD-ranking vs own-OD-ranking ==========")
print(f"{'target_OD':>10}  {'A: 10OD rank':>14}  {'B: own rank':>14}  {'B − A (pp)':>12}")
summary_rows = []
for od in OD_LEVELS:
    mean_a = float(df_a[f"OD{od}"].mean()) * 100
    mean_b = float(df_b[df_b["target_OD"] == od]["reduction"].mean()) * 100
    delta = mean_b - mean_a
    print(f"{od:>10}  {mean_a:>+13.2f}%  {mean_b:>+13.2f}%  {delta:>+11.2f}pp")
    summary_rows.append({"target_OD": od, "A_mean_pct": mean_a, "B_mean_pct": mean_b, "B_minus_A_pp": delta})

pd.DataFrame(summary_rows).to_csv(
    ROOT / "auto_revise" / "output" / "od_ranking_sweep_summary.csv", index=False,
)
print(f"\nSaved: auto_revise/output/od_ranking_sweep_A.csv (Strategy A, per city × OD)")
print(f"Saved: auto_revise/output/od_ranking_sweep_B.csv (Strategy B, per city × target OD)")
print(f"Saved: auto_revise/output/od_ranking_sweep_summary.csv (mean A vs B per OD)")
