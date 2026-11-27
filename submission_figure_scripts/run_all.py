"""Run named panels, retain logs, and produce a local inspection gallery."""

import argparse
import datetime
import html
import json
import os
from pathlib import Path
from urllib.parse import quote
import shutil
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUTPUT = ROOT / "figures/submission_check"
F5 = HERE / "figure5_plotting_pipeline"
F5_STEPS = {
    "Figure5a": ["Figure5-1_city_heatmaps.py"],
    "Figure5b": ["Figure5-2_prepare_strategy_data.R", "Figure5-2_match_ggmcf.R",
                 "Figure5-2-1_intervention_legend.R", "Figure5-2-2_global_intervention_share.R",
                 "Figure5-2-3_city_level_intervention.R", "Figure5-2_global_intervention_maps.R"],
    "Figure5c": ["Figure5-3_emission_reduction_violin.R"],
}
JOBS = [
    ("Figure2a", "Figure2a.py", ["--metric", "MSE_Normalized"]),
    ("Figure2b", "Figure2b.py", []),
    ("Figure2c", "Figure2c.py", []),
    ("Figure3a", "Figure3a.py", ["--od", "10", "--max-models", "all"]),
    ("Figure3b", "Figure3b.py", ["--od", "10", "--max-models", "all"]),
    ("Figure3c", "Figure3c.py", []),
    ("Figure3d", "Figure3d.py", []),
    ("Figure4a", "Figure4a.R", []),
    ("Figure4b", "Figure4b.py", []),
    ("Figure4c", "Figure4c.R", []),
    *((panel, script, ["--revision-label", "revise_10pct", "--muted-heatmaps-only"] if panel == "Figure5a" else [])
      for panel, steps in F5_STEPS.items() for script in steps),
    ("Figure6a", "Figure6a.py", []),
    ("Figure6b", "Figure6b.py", []),
    ("Figure6c", "Figure6c.py", []),
    ("Figure6d", "Figure6d.py", []),
    ("Figure6e", "Figure6e.py", []),
]
PRIMARY = {
    "Figure2a": "model_mse_normalized_boxplot_by_scenario",
    "Figure2b": "figure2a_model_performance_radar_2x2",
    "Figure2c": "prediction_fidelity_topological_residuals_xgboost_10OD",
    "Figure3a": ["shap_response_bubble_operational_10OD", "shap_response_bubble_topological_10OD"],
    "Figure3b": "shap_global_importance_with_beeswarm_1-10OD",
    "Figure3c": "global_shap_drivers_1_5_10OD",
    "Figure3d": "shap_demand_transition_fancy",
    "Figure4a": ["3d_density_average_degree_nc_10OD", "3d_capacity_speed_limit_nc_10OD"],
    "Figure4b": "figure2_c2_10OD_ape_world_map_8bins",
    "Figure4c": "carbon_emission_violin_1x10",
    "Figure5c": "carbon_reduction_violin_1x10_neighbor_seed_summary_revise_10pct",
    "Figure6a": "continent_economic_group_kind_sankey",
    "Figure6b": "figure6d_shap_mechanism",
    "Figure6c": "figure6a_global_economic_groups",
    "Figure6d": "figure6b_emission_trajectories",
    "Figure6e": "figure6e_intervention_distributions",
}
NOTES = {
    "Figure2a": "马卡龙色箱体，深色中位线。",
    "Figure2c": "大洲散点及边缘分布采用柔和配色；与 4c 共用大洲色。",
    "Figure4c": "大洲用蓝紫色系，与 4a 协调；此处颜色表示大洲，不表示需求类别。",
    "Figure2d": "未执行：缺少兼容 APE 地图模块。",
    "Figure3c": "按投稿保留 1x 与 10x；源输出名称含 5OD，但图中不含 5x。",
    "Figure3b": "按投稿条形取色：最大值蓝、95 分位粉、均值橙；重画图例与所绘统计量一致。",
    "Figure4a": "按投稿图例：需求韧性为紫色，需求敏感为蓝色。",
    "Figure4b": "类别着色与 4a 一致，气泡大小表示排放；不是 APE 地图。",
    "Figure5a": "七城热图与共享色标；全球底图、引线与最终组合见新版复现包 assets 中的 PowerPoint 第 2 页。",
    "Figure5b": "使用包内 GGMCF 排名生成标注：图例、全球占比、城市矩阵及三联地图。",
    "Figure6e": "保留原脚本只读 seed 01 的口径，未改成多 seed 均值。",
}


def gallery(records):
    parts = ['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>投稿子图检查</title>',
             '<style>body{font-family:Arial,sans-serif;max-width:1400px;margin:32px auto;padding:0 24px;color:#222}section{border-top:1px solid #ccc;margin:30px 0;padding-top:12px}img,object{max-width:100%;height:auto;background:white}object{width:100%;height:680px}.error{color:#a31520}a{color:#145c9e}pre{white-space:pre-wrap}</style>',
             '<h1>Figure 2–6 子图检查</h1><p>正文颜色按投稿 PDF 图例、色标及实色区域校准；沿用原统计口径。缺失项不以旧图替代。</p>']
    panels = list(dict.fromkeys([j[0] for j in JOBS]))
    panels.insert(3, "Figure2d")
    for panel in panels:
        parts.append(f'<section><h2>{panel}</h2>')
        if panel in NOTES:
            parts.append(f'<p>{html.escape(NOTES[panel])}</p>')
        for record in [r for r in records if r["panel"] == panel]:
            css = ' class="error"' if record["exit_code"] else ''
            parts.append(f'<p{css}>{html.escape(record["script"])}: {"成功" if record["exit_code"] == 0 else "失败"} ({record["seconds"]:.1f}s) <a href="{record["log"]}">日志</a></p>')
        folder = OUTPUT / panel
        if panel in F5_STEPS:
            if panel == "Figure5a":
                deck = F5 / "assets/图5_scientific_illustrator_v1.pptx"
                href = quote(Path(os.path.relpath(deck, OUTPUT)).as_posix())
                parts.append(f'<p><a href="{href}">完整排版：PowerPoint 第 2 页</a></p>')
            done = {r["script"] for r in records if r["panel"] == panel and not r["exit_code"]}
            if set(F5_STEPS[panel]) <= done:
                pattern = {"Figure5a": "Figure5-1_heatmap_*.svg", "Figure5b": "Figure5-2*.svg",
                           "Figure5c": "Figure5-3*.svg"}[panel]
                dest = folder / "2026-11-25"
                dest.mkdir(parents=True, exist_ok=True)
                for src in sorted((F5 / "scripts/output").glob(pattern)):
                    if "_labeled_" in src.name:
                        continue
                    shutil.copy2(src, dest / src.name)
                    href = f"{panel}/{dest.name}/{src.name}"
                    parts.append(f'<p><a href="{href}">{src.stem}</a></p><object type="image/svg+xml" data="{href}"></object>')
            parts.append('</section>')
            continue
        stems = PRIMARY.get(panel, [])
        if isinstance(stems, str):
            stems = [stems]
        if panel == "Figure5a":
            stems = [p.stem for p in sorted(folder.glob("Figure5a_degree_muted_*.svg")) if "_clean_" not in p.stem]
        if panel == "Figure5b":
            stems = [p.stem for p in sorted(folder.glob("*.svg")) if not p.stem.startswith("Figure5b_")]
        for index, stem in enumerate(stems):
            source = folder / f"{stem}.svg"
            if not source.exists():
                continue
            alias = panel if len(stems) == 1 else f"{panel}_{index + 1:02d}"
            if source != folder / f"{alias}.svg":
                shutil.copy2(source, folder / f"{alias}.svg")
            png = folder / f"{stem}.png"
            if not png.exists() and panel in ("Figure4c", "Figure5c"):
                png = folder / f"{panel}.png"
            parts.append(f'<p>{html.escape(stem)} · <a href="{panel}/{alias}.svg">SVG</a></p>')
            if png.exists():
                if png != folder / f"{alias}.png":
                    shutil.copy2(png, folder / f"{alias}.png")
                parts.append(f'<a href="{panel}/{alias}.png"><img loading="lazy" src="{panel}/{alias}.png" alt="{alias}"></a>')
            else:
                parts.append(f'<object type="image/svg+xml" data="{panel}/{alias}.svg"></object>')
        parts.append('</section>')
    parts.append('</html>')
    (OUTPUT / "index.html").write_text("\n".join(parts), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--panels", nargs="+")
    parser.add_argument("--rscript", default=shutil.which("Rscript"))
    parser.add_argument("--gallery-only", action="store_true")
    args = parser.parse_args()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    logs = OUTPUT / "logs"
    logs.mkdir(exist_ok=True)
    status_path = OUTPUT / "run_status.json"
    records = json.loads(status_path.read_text(encoding="utf-8")) if status_path.exists() else []
    if args.gallery_only:
        gallery(records)
        return
    jobs = [job for job in JOBS if not args.panels or job[0] in args.panels]
    env = os.environ.copy()
    env.update({"PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1", "MPLBACKEND": "Agg", "RECONSTRUCTION_REVISION_LABEL": "revise_10pct"})
    env.pop("RECONSTRUCTION_INPUT_DIR", None)
    failed_panels = set()
    for panel, script, extra in jobs:
        if panel in failed_panels:
            continue
        cwd = F5 / "scripts" if panel in F5_STEPS else ROOT
        source = cwd / script if panel in F5_STEPS else HERE / script
        command = ([args.rscript, str(HERE / "run_r.R")] if script.endswith(".R") else [sys.executable]) + [str(source), *extra]
        job_env = env.copy()
        if panel in F5_STEPS:
            job_env.update(FIGURE5_PROJECT_ROOT=str(F5), R_LIBS=os.pathsep.join(filter(None, (str(HERE/"r_library"), env.get("R_LIBS")))))
            records = [r for r in records if r["panel"] != panel or r["script"] in F5_STEPS[panel]]
        log = logs / f"{Path(script).stem}.log"
        print(f"Running {script}", flush=True)
        started = time.monotonic()
        with log.open("w", encoding="utf-8") as stream:
            result = subprocess.run(command, cwd=cwd, env=job_env, stdout=stream, stderr=subprocess.STDOUT)
        record = {"panel": panel, "script": script, "command": command, "exit_code": result.returncode, "seconds": round(time.monotonic() - started, 2), "log": log.relative_to(OUTPUT).as_posix(), "finished_at": datetime.datetime.now().isoformat(timespec="seconds")}
        records = [r for r in records if r["script"] != script] + [record]
        if panel in F5_STEPS and result.returncode:
            # Later steps consume the ranking and tables from this run.
            failed_panels.add(panel)
        status_path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"{script}: exit {result.returncode}, {record['seconds']}s", flush=True)
    gallery(records)
    print(f"Gallery: {OUTPUT / 'index.html'}")
    failed = [r["script"] for r in records if r["exit_code"] and any(r["script"] == j[1] for j in jobs)]
    if failed:
        print("Failed stages (see logs): " + ", ".join(failed))
        sys.exit(1)


if __name__ == "__main__":
    main()
