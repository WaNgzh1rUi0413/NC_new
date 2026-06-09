from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import pandas as pd


METHOD_FILES = {
    "modified_capacity": "analysis_modified_capacity.xlsx",
    "modified_degree": "analysis_modified_degree.xlsx",
    "modified_density": "analysis_modified_density.xlsx",
    "modified_speed_limit": "analysis_modified_speed_limit.xlsx",
}

OD_COLUMNS = [f"Normalized_{i}OD" for i in range(1, 11)]
FLOW_COLUMNS = [
    "from",
    "to",
    "length",
    "capacity",
    "free_flow_time",
    "speed_limit",
    "attr6",
    "attr7",
    "flow",
    "time",
    "speed",
]


@dataclass(frozen=True)
class AnalysisCase:
    experiment_group: str
    analysis_dir: Path
    scenario: str
    analysis_path: Path


def get_repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def parse_city_id(value: object) -> str:
    match = re.match(r"^\s*(\d+)", str(value))
    if not match:
        raise ValueError(f"Cannot parse city id from City value: {value!r}")
    return match.group(1)


def city_sort_key(value: object) -> tuple[int, str]:
    text = str(value)
    return (int(text) if text.isdigit() else 10**9, text)


def read_csv_fallback(path: Path, **kwargs) -> pd.DataFrame:
    for encoding in ("utf-8-sig", "utf-8", "gbk"):
        try:
            return pd.read_csv(path, encoding=encoding, **kwargs)
        except UnicodeDecodeError:
            continue
    return pd.read_csv(path, **kwargs)


def read_analysis(path: Path) -> pd.DataFrame:
    df = pd.read_excel(path)
    missing = [col for col in ["City", *OD_COLUMNS] if col not in df.columns]
    if missing:
        raise ValueError(f"{path} is missing columns: {missing}")
    out = df[["City", *OD_COLUMNS]].copy()
    out["city_id"] = out["City"].map(parse_city_id)
    return out


def discover_cases(analysis_root: Path, experiment_group: str | None) -> list[AnalysisCase]:
    analysis_dirs: list[tuple[str, Path]] = []
    if experiment_group:
        analysis_dirs.append((experiment_group, analysis_root / experiment_group))
    else:
        analysis_dirs.append(("base", analysis_root))
        analysis_dirs.extend(
            (path.name, path)
            for path in sorted(analysis_root.glob("neighbor_seed_*"))
            if path.is_dir()
        )

    cases: list[AnalysisCase] = []
    for group_name, analysis_dir in analysis_dirs:
        for scenario, filename in METHOD_FILES.items():
            analysis_path = analysis_dir / filename
            if analysis_path.exists():
                cases.append(AnalysisCase(group_name, analysis_dir, scenario, analysis_path))
    return cases


def find_increased_cases(
    analysis_root: Path,
    cases: Iterable[AnalysisCase],
    threshold_pct: float,
    include_all: bool,
    include_any_od: bool,
) -> pd.DataFrame:
    original_path = analysis_root / "analysis_original.xlsx"
    if not original_path.exists():
        raise FileNotFoundError(f"Missing original analysis: {original_path}")

    original = read_analysis(original_path)
    original_by_city = {str(row["city_id"]): row for _, row in original.iterrows()}
    rows: list[dict[str, object]] = []

    for case in cases:
        modified = read_analysis(case.analysis_path)
        for _, row in modified.iterrows():
            city_id = str(row["city_id"])
            if city_id not in original_by_city:
                continue
            original_values = original_by_city[city_id][OD_COLUMNS].astype(float)
            modified_values = row[OD_COLUMNS].astype(float)
            delta_pct = (modified_values - original_values) / original_values.replace(0, pd.NA) * 100
            mean_delta_pct = float(delta_pct.mean())
            max_delta_pct = float(delta_pct.max())
            increased_ods = [
                int(col.removeprefix("Normalized_").removesuffix("OD"))
                for col, value in delta_pct.items()
                if pd.notna(value) and float(value) > threshold_pct
            ]
            is_increased = mean_delta_pct > threshold_pct
            if include_any_od:
                is_increased = is_increased or bool(increased_ods)
            if include_all or is_increased:
                rows.append(
                    {
                        "city_id": city_id,
                        "scenario": case.scenario,
                        "experiment_group": case.experiment_group,
                        "mean_normalized_delta_pct": mean_delta_pct,
                        "max_normalized_delta_pct": max_delta_pct,
                        "increased_od_count": len(increased_ods),
                        "increased_ods": " ".join(map(str, increased_ods)),
                    }
                )

    return pd.DataFrame(rows)


def flow_path(flow_root: Path, experiment_group: str, od: int, scenario: str, city_id: str) -> Path:
    if scenario == "original":
        return flow_root / f"flow{od}" / f"{city_id}-original_flow.csv"
    if experiment_group == "base":
        return flow_root / f"flow{od}_{scenario}" / f"{city_id}-{scenario}_flow.csv"
    return flow_root / experiment_group / f"flow{od}_{scenario}" / f"{city_id}-{scenario}_flow.csv"


def read_flow(path: Path) -> pd.DataFrame:
    raw = read_csv_fallback(path, header=None)
    if raw.shape[1] < len(FLOW_COLUMNS):
        raise ValueError(f"{path} has {raw.shape[1]} columns, expected at least {len(FLOW_COLUMNS)}")

    raw = raw.iloc[:, : len(FLOW_COLUMNS)].copy()
    raw.columns = FLOW_COLUMNS
    for col in FLOW_COLUMNS:
        raw[col] = pd.to_numeric(raw[col], errors="coerce")
    raw = raw.dropna(subset=["from", "to", "capacity", "flow"])
    raw["from"] = raw["from"].astype(int)
    raw["to"] = raw["to"].astype(int)
    raw["edge_key"] = raw["from"].astype(str) + "->" + raw["to"].astype(str)
    raw["vc"] = raw["flow"] / raw["capacity"].where(raw["capacity"] != 0)
    raw["vc"] = raw["vc"].fillna(0)
    return raw


def quantile(series: pd.Series, q: float) -> float:
    return float(series.quantile(q)) if not series.empty else 0.0


def weighted_vc(df: pd.DataFrame) -> float:
    total_flow = float(df["flow"].sum())
    if total_flow <= 0:
        return 0.0
    return float((df["vc"] * df["flow"]).sum() / total_flow)


def flow_metrics(prefix: str, df: pd.DataFrame) -> dict[str, float]:
    return {
        f"{prefix}_edge_count": int(len(df)),
        f"{prefix}_total_flow": float(df["flow"].sum()),
        f"{prefix}_vc_mean": float(df["vc"].mean()) if not df.empty else 0.0,
        f"{prefix}_vc_flow_weighted_mean": weighted_vc(df),
        f"{prefix}_vc_p95": quantile(df["vc"], 0.95),
        f"{prefix}_vc_max": float(df["vc"].max()) if not df.empty else 0.0,
        f"{prefix}_vc_gt1_share": float((df["vc"] > 1).mean()) if not df.empty else 0.0,
    }


def diagnose_one_flow(
    flow_root: Path,
    city_id: str,
    scenario: str,
    experiment_group: str,
    od: int,
    top_congested_percent: float,
) -> dict[str, object]:
    original_path = flow_path(flow_root, "base", od, "original", city_id)
    modified_path = flow_path(flow_root, experiment_group, od, scenario, city_id)

    row: dict[str, object] = {
        "city_id": city_id,
        "scenario": scenario,
        "experiment_group": experiment_group,
        "od": od,
        "original_flow_path": str(original_path),
        "modified_flow_path": str(modified_path),
        "original_flow_exists": original_path.exists(),
        "modified_flow_exists": modified_path.exists(),
    }
    if not original_path.exists() or not modified_path.exists():
        row["diagnosis"] = "missing_flow_file"
        return row

    original = read_flow(original_path)
    modified = read_flow(modified_path)
    original_keys = set(original["edge_key"])
    modified_keys = set(modified["edge_key"])
    common_keys = original_keys & modified_keys
    added_keys = modified_keys - original_keys

    original_common = original[original["edge_key"].isin(common_keys)][["edge_key", "flow", "vc"]]
    modified_common = modified[modified["edge_key"].isin(common_keys)][["edge_key", "flow", "vc"]]
    common = original_common.merge(
        modified_common,
        on="edge_key",
        how="inner",
        suffixes=("_original", "_modified"),
    )
    common["flow_delta"] = common["flow_modified"] - common["flow_original"]
    common["vc_delta"] = common["vc_modified"] - common["vc_original"]

    added = modified[modified["edge_key"].isin(added_keys)].copy()
    added_total_flow = float(added["flow"].sum()) if not added.empty else 0.0
    modified_total_flow = float(modified["flow"].sum())

    max_original_node = max(int(original["from"].max()), int(original["to"].max())) if not original.empty else 0
    added_touch_old_nodes = sorted(
        {
            int(node)
            for node in pd.concat([added["from"], added["to"]], ignore_index=True).dropna()
            if int(node) <= max_original_node
        }
    )
    local_original_keys = set(
        original[
            original["from"].isin(added_touch_old_nodes) | original["to"].isin(added_touch_old_nodes)
        ]["edge_key"]
    )
    local = common[common["edge_key"].isin(local_original_keys)].copy()

    top_n = max(1, int(round(len(original) * top_congested_percent))) if len(original) else 0
    top_keys = set(original.sort_values("vc", ascending=False).head(top_n)["edge_key"])
    top_common = common[common["edge_key"].isin(top_keys)].copy()

    row.update(flow_metrics("original", original))
    row.update(flow_metrics("modified", modified))
    row.update(
        {
            "common_edge_count": int(len(common)),
            "added_edge_count": int(len(added)),
            "added_positive_flow_count": int((added["flow"] > 0).sum()) if not added.empty else 0,
            "added_total_flow": added_total_flow,
            "added_flow_share": added_total_flow / modified_total_flow if modified_total_flow else 0.0,
            "added_vc_mean": float(added["vc"].mean()) if not added.empty else 0.0,
            "added_vc_max": float(added["vc"].max()) if not added.empty else 0.0,
            "common_flow_delta_sum": float(common["flow_delta"].sum()) if not common.empty else 0.0,
            "common_vc_delta_mean": float(common["vc_delta"].mean()) if not common.empty else 0.0,
            "common_decreased_flow_share": float((common["flow_delta"] < 0).mean()) if not common.empty else 0.0,
            "top_congested_edge_count": int(top_n),
            "top_congested_common_count": int(len(top_common)),
            "top_congested_flow_delta_sum": float(top_common["flow_delta"].sum()) if not top_common.empty else 0.0,
            "top_congested_vc_delta_mean": float(top_common["vc_delta"].mean()) if not top_common.empty else 0.0,
            "top_congested_decreased_flow_share": float((top_common["flow_delta"] < 0).mean())
            if not top_common.empty
            else 0.0,
            "local_touch_old_node_count": len(added_touch_old_nodes),
            "local_original_edge_count": int(len(local)),
            "local_flow_delta_sum": float(local["flow_delta"].sum()) if not local.empty else 0.0,
            "local_vc_delta_mean": float(local["vc_delta"].mean()) if not local.empty else 0.0,
            "local_decreased_flow_share": float((local["flow_delta"] < 0).mean()) if not local.empty else 0.0,
        }
    )

    row["vc_mean_down"] = row["modified_vc_mean"] < row["original_vc_mean"]
    row["vc_p95_down"] = row["modified_vc_p95"] < row["original_vc_p95"]
    row["new_edges_used"] = row["added_positive_flow_count"] > 0
    row["common_edges_relieved"] = row["common_flow_delta_sum"] < 0
    row["top_congested_relieved"] = row["top_congested_flow_delta_sum"] < 0
    row["local_edges_relieved"] = row["local_flow_delta_sum"] < 0

    vc_down = row["vc_mean_down"] or row["vc_p95_down"]
    relieved = row["top_congested_relieved"] or row["local_edges_relieved"]
    if scenario in {"modified_degree", "modified_density"}:
        row["flow_file_normal"] = bool(row["new_edges_used"] and vc_down and relieved)
    else:
        row["flow_file_normal"] = bool(vc_down)

    if row["added_edge_count"] == 0 and scenario in {"modified_degree", "modified_density"}:
        row["diagnosis"] = "no_added_edges_in_modified_flow"
    elif not row["new_edges_used"] and row["added_edge_count"] > 0:
        row["diagnosis"] = "added_edges_unused"
    elif row["vc_mean_down"] and (row["top_congested_relieved"] or row["local_edges_relieved"]):
        row["diagnosis"] = "flow_looks_diverted"
    elif row["new_edges_used"]:
        row["diagnosis"] = "added_edges_used_but_relief_weak"
    else:
        row["diagnosis"] = "no_clear_diversion"

    if row["flow_file_normal"]:
        row["normality_note"] = "ok"
    elif not row["modified_flow_exists"]:
        row["normality_note"] = "modified_flow_missing"
    elif scenario in {"modified_degree", "modified_density"} and not row["new_edges_used"]:
        row["normality_note"] = "new_edges_have_no_positive_flow"
    elif not vc_down:
        row["normality_note"] = "vc_did_not_decrease"
    elif scenario in {"modified_degree", "modified_density"} and not relieved:
        row["normality_note"] = "new_edges_used_but_no_local_or_top_congested_relief"
    else:
        row["normality_note"] = "check_detail"
    return row


def add_od_carbon_columns(detail: pd.DataFrame, analysis_root: Path) -> pd.DataFrame:
    if detail.empty:
        return detail

    original = read_analysis(analysis_root / "analysis_original.xlsx")
    original_by_city = {str(row["city_id"]): row for _, row in original.iterrows()}
    cache: dict[tuple[str, str], pd.DataFrame] = {}

    original_values: list[float | None] = []
    modified_values: list[float | None] = []
    delta_pct_values: list[float | None] = []
    for _, row in detail.iterrows():
        key = (str(row["experiment_group"]), str(row["scenario"]))
        if key not in cache:
            group = key[0]
            analysis_dir = analysis_root if group == "base" else analysis_root / group
            cache[key] = read_analysis(analysis_dir / METHOD_FILES[key[1]])
        modified_by_city = {str(r["city_id"]): r for _, r in cache[key].iterrows()}
        city_id = str(row["city_id"])
        od_col = f"Normalized_{int(row['od'])}OD"
        if city_id not in original_by_city or city_id not in modified_by_city:
            original_values.append(None)
            modified_values.append(None)
            delta_pct_values.append(None)
            continue
        original_value = float(original_by_city[city_id][od_col])
        modified_value = float(modified_by_city[city_id][od_col])
        original_values.append(original_value)
        modified_values.append(modified_value)
        delta_pct_values.append((modified_value - original_value) / original_value * 100 if original_value else None)

    detail = detail.copy()
    detail["original_normalized_carbon"] = original_values
    detail["modified_normalized_carbon"] = modified_values
    detail["normalized_carbon_delta_pct"] = delta_pct_values
    return detail


def summarize_detail(detail: pd.DataFrame) -> pd.DataFrame:
    if detail.empty:
        return detail

    bool_columns = [
        "vc_mean_down",
        "vc_p95_down",
        "new_edges_used",
        "common_edges_relieved",
        "top_congested_relieved",
        "local_edges_relieved",
    ]
    for col in bool_columns:
        if col not in detail.columns:
            detail[col] = False

    summary = (
        detail.groupby(["city_id", "scenario", "experiment_group"], dropna=False)
        .agg(
            od_count=("od", "count"),
            od_carbon_delta_pct_mean=("normalized_carbon_delta_pct", "mean"),
            od_carbon_delta_pct_max=("normalized_carbon_delta_pct", "max"),
            vc_mean_down_od_count=("vc_mean_down", "sum"),
            vc_p95_down_od_count=("vc_p95_down", "sum"),
            new_edges_used_od_count=("new_edges_used", "sum"),
            top_congested_relieved_od_count=("top_congested_relieved", "sum"),
            local_edges_relieved_od_count=("local_edges_relieved", "sum"),
            flow_file_normal_od_count=("flow_file_normal", "sum"),
            added_flow_share_mean=("added_flow_share", "mean"),
            added_total_flow_mean=("added_total_flow", "mean"),
            common_flow_delta_sum_mean=("common_flow_delta_sum", "mean"),
            top_congested_flow_delta_sum_mean=("top_congested_flow_delta_sum", "mean"),
            local_flow_delta_sum_mean=("local_flow_delta_sum", "mean"),
        )
        .reset_index()
    )
    summary["vc_mean_down_all_ods"] = summary["vc_mean_down_od_count"] == summary["od_count"]
    summary["new_edges_used_all_ods"] = summary["new_edges_used_od_count"] == summary["od_count"]
    summary["top_congested_relieved_all_ods"] = (
        summary["top_congested_relieved_od_count"] == summary["od_count"]
    )
    summary["local_edges_relieved_all_ods"] = summary["local_edges_relieved_od_count"] == summary["od_count"]
    summary["flow_file_normal_all_ods"] = summary["flow_file_normal_od_count"] == summary["od_count"]
    return summary.sort_values(
        ["city_id", "scenario", "experiment_group"],
        key=lambda s: s.map(city_sort_key) if s.name == "city_id" else s,
    )


def main() -> None:
    repo_root = get_repo_root()
    parser = argparse.ArgumentParser(
        description=(
            "Diagnose flow files for city/scenario cases where normalized carbon emissions increase."
        )
    )
    parser.add_argument("--analysis-root", type=Path, default=repo_root / "carbon_emission_cal" / "output")
    parser.add_argument("--flow-root", type=Path, default=repo_root / "flow")
    parser.add_argument("--output-dir", type=Path, default=repo_root / "auto_revise" / "output")
    parser.add_argument("--experiment-group", default=None, help="Optional group, e.g. neighbor_seed_01")
    parser.add_argument("--scenario", choices=sorted(METHOD_FILES), default=None)
    parser.add_argument("--city-id", default=None, help="Optional city id to diagnose")
    parser.add_argument(
        "--threshold-pct",
        type=float,
        default=0.0,
        help="Treat an OD/city as increased when modified normalized carbon exceeds original by this percent.",
    )
    parser.add_argument(
        "--top-congested-percent",
        type=float,
        default=0.10,
        help="Original-flow edge share used for top-congested relief checks.",
    )
    parser.add_argument("--include-all", action="store_true", help="Diagnose all discovered cases, not only increases.")
    parser.add_argument(
        "--include-any-od",
        action="store_true",
        help="Also diagnose city/scenario cases where any OD increases even if the 10-OD mean does not.",
    )
    parser.add_argument(
        "--only-increased-ods",
        action="store_true",
        help="For selected cases, write detail rows only for ODs whose normalized carbon increased.",
    )
    args = parser.parse_args()

    analysis_root = args.analysis_root if args.analysis_root.is_absolute() else repo_root / args.analysis_root
    flow_root = args.flow_root if args.flow_root.is_absolute() else repo_root / args.flow_root
    output_dir = args.output_dir if args.output_dir.is_absolute() else repo_root / args.output_dir

    cases = discover_cases(analysis_root, args.experiment_group)
    if args.scenario:
        cases = [case for case in cases if case.scenario == args.scenario]
    increased = find_increased_cases(
        analysis_root,
        cases,
        args.threshold_pct,
        args.include_all,
        args.include_any_od,
    )
    if args.city_id and not increased.empty:
        increased = increased[increased["city_id"].astype(str) == str(args.city_id)]

    if increased.empty:
        print("No matching increased-emission cases found.")
        return

    detail_rows: list[dict[str, object]] = []
    for _, case_row in increased.iterrows():
        city_id = str(case_row["city_id"])
        increased_ods = str(case_row["increased_ods"]).split()
        ods = list(range(1, 11))
        if args.only_increased_ods and increased_ods and increased_ods != "nan":
            ods = [int(value) for value in increased_ods]
        if args.include_all and not args.only_increased_ods:
            ods = list(range(1, 11))
        for od in ods:
            detail_rows.append(
                diagnose_one_flow(
                    flow_root=flow_root,
                    city_id=city_id,
                    scenario=str(case_row["scenario"]),
                    experiment_group=str(case_row["experiment_group"]),
                    od=od,
                    top_congested_percent=args.top_congested_percent,
                )
            )

    detail = pd.DataFrame(detail_rows)
    detail = add_od_carbon_columns(detail, analysis_root)
    summary = summarize_detail(detail)

    output_dir.mkdir(parents=True, exist_ok=True)
    suffix = args.experiment_group or "all_groups"
    if args.scenario:
        suffix += f"_{args.scenario}"
    if args.city_id:
        suffix += f"_city_{args.city_id}"
    detail_path = output_dir / f"flow_diagnostics_detail_{suffix}.csv"
    summary_path = output_dir / f"flow_diagnostics_summary_{suffix}.csv"
    cases_path = output_dir / f"flow_diagnostics_increased_cases_{suffix}.csv"

    increased.to_csv(cases_path, index=False, encoding="utf-8-sig")
    detail.to_csv(detail_path, index=False, encoding="utf-8-sig")
    summary.to_csv(summary_path, index=False, encoding="utf-8-sig")

    print(f"Increased cases: {len(increased)} -> {cases_path}")
    print(f"Detail rows: {len(detail)} -> {detail_path}")
    print(f"Summary rows: {len(summary)} -> {summary_path}")


if __name__ == "__main__":
    main()
