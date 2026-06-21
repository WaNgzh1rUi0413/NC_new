"""Verify the `proportional` revision strategy:
each scenario should produce a ~10% network-level change in its targeted metric.

- modified_capacity      : Σ capacity should be 1.10 × original
- modified_speed_limit   : Σ speed_limit should be 1.10 × original
- modified_density       : density (= 2·E / N(N-1)) should be 0.90 × original
- modified_degree        : avg_degree (= 2·E / N) should be 1.10 × original (may
                            be capped by MAX_DEGREE = 4 on edge-dense cities)
"""

from __future__ import annotations

from pathlib import Path
from typing import Tuple

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
NETWORK = ROOT / "network"
REVISED = ROOT / "revised_network"
META_PATH = ROOT / "data" / "数据_0307.xlsx"
TARGET = 0.10
TOLERANCE = 0.02  # ±2 pp of target counts as "OK"

LINK_COLS = ["u", "v", "length", "cap", "fft", "spd", "a", "b"]


def load_sensitive_ids() -> list[int]:
    meta = pd.read_excel(META_PATH, sheet_name="Sheet3")
    return sorted(meta.loc[meta["kind"].astype(str).str.strip() == "sensitive", "NO"].astype(int).tolist())


def topology(node_path: Path, link_path: Path) -> Tuple[int, int, float, float]:
    n = pd.read_csv(node_path, header=None).shape[0]
    df = pd.read_csv(link_path, header=None, names=LINK_COLS)
    e = len(df)
    density = 2 * e / (n * (n - 1)) if n > 1 else 0.0
    avg_deg = 2 * e / n if n > 0 else 0.0
    return n, e, density, avg_deg


def main() -> None:
    cities = load_sensitive_ids()
    seeds = sorted(p.name for p in REVISED.glob("neighbor_seed_*") if p.is_dir())
    if not seeds:
        raise SystemExit("No neighbor_seed_* under revised_network/")

    rows = []
    for city in cities:
        orig_link = NETWORK / f"{city}-original_link.csv"
        orig_node = NETWORK / f"{city}-original_node.csv"
        if not orig_link.exists() or not orig_node.exists():
            continue
        n0, e0, d0, ad0 = topology(orig_node, orig_link)
        sum_cap0 = pd.read_csv(orig_link, header=None, names=LINK_COLS)["cap"].sum()
        sum_spd0 = pd.read_csv(orig_link, header=None, names=LINK_COLS)["spd"].sum()

        for seed in seeds:
            for scen, expected in (
                ("modified_capacity", +TARGET),
                ("modified_speed_limit", +TARGET),
                ("modified_density", -TARGET),
                ("modified_degree", +TARGET),
            ):
                rev_link = REVISED / seed / f"{city}-{scen}_link.csv"
                rev_node = REVISED / seed / f"{city}-{scen}_node.csv"
                if not rev_link.exists() or not rev_node.exists():
                    continue
                df = pd.read_csv(rev_link, header=None, names=LINK_COLS)
                n1 = pd.read_csv(rev_node, header=None).shape[0]
                e1 = len(df)
                if scen == "modified_capacity":
                    achieved = df["cap"].sum() / sum_cap0 - 1.0
                elif scen == "modified_speed_limit":
                    achieved = df["spd"].sum() / sum_spd0 - 1.0
                elif scen == "modified_density":
                    d1 = 2 * e1 / (n1 * (n1 - 1)) if n1 > 1 else 0.0
                    achieved = d1 / d0 - 1.0 if d0 > 0 else 0.0
                else:  # modified_degree
                    ad1 = 2 * e1 / n1 if n1 > 0 else 0.0
                    achieved = ad1 / ad0 - 1.0 if ad0 > 0 else 0.0
                rows.append({
                    "city": city, "seed": seed, "scenario": scen,
                    "target": expected, "achieved": achieved,
                    "abs_error": abs(achieved - expected),
                })

    df = pd.DataFrame(rows)
    if df.empty:
        raise SystemExit("No revised files found to verify.")

    print(f"\nVerified {len(df)} (city × seed × scenario) entries across {df['city'].nunique()} cities and {df['seed'].nunique()} seeds")
    print(f"Target magnitude: ±{TARGET*100:.0f}% (tolerance: ±{TOLERANCE*100:.0f} pp)\n")
    summary = df.groupby("scenario").agg(
        n=("achieved", "size"),
        mean_change=("achieved", lambda s: s.mean()),
        std_change=("achieved", lambda s: s.std()),
        median_change=("achieved", lambda s: s.median()),
        min_change=("achieved", lambda s: s.min()),
        max_change=("achieved", lambda s: s.max()),
        within_tol=("abs_error", lambda s: (s <= TOLERANCE).mean()),
    ).reset_index()
    for r in summary.itertuples(index=False):
        print(f"{r.scenario:24s} n={r.n:5d}  mean={r.mean_change*100:+6.2f}%  std={r.std_change*100:5.2f}  "
              f"median={r.median_change*100:+6.2f}%  range=[{r.min_change*100:+6.2f}%, {r.max_change*100:+6.2f}%]  "
              f"within ±{TOLERANCE*100:.0f}pp: {r.within_tol*100:5.1f}%")

    out = ROOT / "auto_revise" / "output" / "proportional_verification.csv"
    df.to_csv(out, index=False)
    print(f"\nDetailed per-(city,seed,scenario) rows: {out}")


if __name__ == "__main__":
    main()
