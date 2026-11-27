"""Run the existing plotting code with the parameters of a numbered NC SI figure."""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from layout import combine, combine_tight, compose_flow_page

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
VIS = ROOT / "visualizers"
OUT = ROOT / "figures" / "supplementary_check"
FIGURES = tuple(f"S{i:02}" for i in range(1, 14))
SEEDS = ",".join(f"neighbor_seed_{i:02}" for i in range(1, 11))


def city_surfaces(out):
    sys.path.insert(0, str(VIS))
    import visualize_emissionsv0 as engine

    cities = engine.load_cities_by_kind(engine.DATA_FILE_PATH, "sensitive")
    cities = cities.sort_values("Normalized carbon emissions_10OD", ascending=False)
    if len(cities) != 104 or not cities["NO"].is_unique:
        raise ValueError("S01 requires the 104 distinct demand-sensitive cities in the submission")
    images = []
    for _, row in cities.iterrows():
        city = int(row["NO"])
        for path in (engine.TRAFFIC_ASSIGNMENT_INPUT_DIR / f"{city}-originalnew_node.csv",
                     engine.TRAFFIC_ASSIGNMENT_INPUT_DIR / f"{city}-originalnew_link.csv",
                     engine.FLOW_DIR / f"updated_{city}-original_flow.csv"):
            if not path.is_file():
                raise FileNotFoundError(path)
        images.append(out / f"emission_3d_surface_city{city}_{engine.sanitize_filename(str(row['City']))}.png")
    engine.render_cities(cities, out)
    for start in range(0, len(images), 24):
        panels = images[start:start + 24]
        labels = [str(i + 1) for i in range(start, start + len(panels))]
        combine(panels, out / f"S01_page_{start // 24 + 1:02}.png", 6, 4, labels)


def run(figure):
    if figure == "S11":
        raise SystemExit("S11: original schematic source not verified; see README.md. No replacement drawn.")
    out = OUT / figure
    out.mkdir(exist_ok=True, parents=True)
    env = {**os.environ, "NC_SI_FIGURE": figure, "NC_SI_OUTPUT_DIR": str(out)}

    def invoke(*args):
        subprocess.run(args, cwd=out, env=env, check=True)

    def rscript(script, *args):
        runtime = shutil.which("Rscript")
        if not runtime:
            raise FileNotFoundError("Rscript not on PATH")
        invoke(runtime, "--vanilla", HERE.parent / "run_r.R", script, *args)

    def rasterize(files):
        env["R_LIBS"] = os.pathsep.join(filter(None, [str(HERE.parent / "r_library"), os.getenv("R_LIBS")]))
        rscript(HERE / "svg_preview.R", *files)
        return [p.with_suffix(".png") for p in files]

    if figure == "S01":
        city_surfaces(out)
    elif figure in ("S02", "S03"):
        rscript(VIS / "3d_plot_nc.R", "--cluster-source=features")
        stem = "capacity_speed_limit" if figure == "S02" else "density_average_degree"
        images = rasterize([out / f"3d_{stem}_nc_{i}OD_features.svg" for i in range(1, 11)])
        combine(images, out / f"{figure}.png", 4, 3, list("abcdefghij"))
    elif figure == "S04":
        images = []
        env.update(SHAP_MODEL_TYPE="xgboost", SHAP_MAX_MODELS="5")
        for od in ("OD", "5OD", "10OD"):
            env["SHAP_OD_KIND"] = od
            invoke(sys.executable, VIS / "model_response_surface.py")
            images.append(out / f"model_response_surfaces_xgboost_{od}.png")
        combine_tight(images, out / "S04.png", "vertical", list("abc"))
    elif figure in ("S05", "S06", "S07", "S08"):
        label = "revise_10pct" if figure in ("S05", "S07") else "revise_20pct"
        env.update(RECONSTRUCTION_REVISION_LABEL=label, RECONSTRUCTION_INPUT_DIR="",
                   RECONSTRUCTION_EXPERIMENT_GROUPS=SEEDS)
        if figure in ("S05", "S06"):
            rscript(VIS / "violin_reduction_1x10.R")
            rasterize([out / f"carbon_reduction_violin_1x10_neighbor_seed_summary_{label}.svg"])
        else:
            rscript(VIS / "restruction.R")
            rasterize([out / f"reconstruction_all_{page:02}.svg" for page in range(1, 6)])
    elif figure in ("S09", "S10"):
        label = "revise_10pct" if figure == "S09" else "revise_20pct"
        for script in ("reconstruction_emissions_montage_network_map.py", "reconstruction_flow_comparison_nature.py"):
            invoke(sys.executable, VIS / "research" / script, "--city-id", "120",
                   "--revision-label", label, "--experiment-groups", SEEDS,
                   "--shared-edges-only", "--output-dir", out)
        panels = out / "neighbor_seed_summary"
        for page, plate in enumerate(("journalplate", "journalplate2"), start=1):
            shutil.copyfile(panels / f"reconstruction_emissions_{plate}_city120_shared_edges.png",
                            out / f"{figure}_page_{page:02}.png")
        payload = compose_flow_page(panels / "reconstruction_flow_comparison_city120.png",
                                    panels / "reconstruction_flow_diff_city120_shared_edges.png", (2800, 2646))
        (out / f"{figure}_page_03.png").write_bytes(payload)
    else:
        invoke(sys.executable, VIS / "research/figureS_north_south_supplementary.py",
               "--figure", figure, "--project-root", ROOT, "--output-dir", out)
    print(f"{figure}: {out}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("figures", choices=FIGURES, nargs="+")
    for selected in parser.parse_args().figures:
        run(selected)
