"""Collect source snapshots and apply only path/entry-point adaptations."""

from pathlib import Path
import hashlib
import json
import shutil


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EXTRA = ROOT / "docs/figure_source_audit/supplemental_sources"
SOURCES = {
    "Figure2a.py": EXTRA / "figure2/plot_figure2a_boxplot_font15.py",
    "Figure2b.py": EXTRA / "figure2/plot_figure2b_radar_2x2.py",
    "Figure2c.py": EXTRA / "figure2/plot_figure2c_topology_emission_mapping_palette.py",
    "Figure3a.py": ROOT / "visualizers/research/shap_response_bubble_2d.py",
    "Figure3b.py": ROOT / "visualizers/research/shap_reference_style.py",
    "Figure3c.py": ROOT / "visualizers/research/global_shap_driver_maps.py",
    "Figure3d.py": ROOT / "visualizers/research/shap_demand_transition.py",
    "Figure4a.R": EXTRA / "figure4/3d_plot_nc.R",
    "Figure4b.py": EXTRA / "figure4/plot_figure2_c2_world_map.py",
    "Figure4c.R": ROOT / "visualizers/violin_plot_1x10.R",
    "Figure5a.py": EXTRA / "figure5/Figure5a_01_city_heatmaps.py",
    "Figure5b_01_prepare_data.R": EXTRA / "figure5/Figure5a_02_prepare_strategy_data.R",
    "Figure5b_02_share_and_city_matrix.R": EXTRA / "figure5/Figure5a_04_strategy_share_and_city_matrix.R",
    "Figure5b_03_global_maps.R": EXTRA / "figure5/Figure5a_03_global_strategy_maps.R",
    "Figure5c.R": EXTRA / "figure5/Figure5b_emission_reduction_violin.R",
    "Figure6a.py": ROOT / "visualizers/research/draw_continent_kind_sankey.py",
    "figure6_engine.py": ROOT / "visualizers/research/figure6_global_north_south.py",
    "Figure5a_heatmap_engine.py": EXTRA / "figure5/Figure5a_01_heatmap_engine.py",
    "Figure5a_city_selection.py": EXTRA / "figure5/Figure5a_01_city_selection.py",
    "style.py": ROOT / "visualizers/research/style.py",
    "shap_interaction_utils.py": ROOT / "visualizers/shap_interaction_utils.py",
    "global_city_maps.py": ROOT / "visualizers/global_city_maps.py",
    "topology_emission_manifold_fidelity.py": ROOT / "visualizers/topology_emission_manifold_fidelity.py",
}
PANEL_DIRS = {name: name.split(".")[0].split("_")[0] for name in SOURCES if name.startswith("Figure")}
PANEL_DIRS.update({name: "Figure5b" for name in SOURCES if name.startswith("Figure5b_")})


def py_output(panel):
    return f'PROJECT_ROOT / "figures" / "submission_check" / "{panel}"'


def adapt(name, text):
    panel = PANEL_DIRS.get(name)
    if name.endswith(".py"):
        if SOURCES[name].parent == ROOT / "visualizers/research":
            # Panel copies live one directory closer to the project root.
            text = text.replace("Path(__file__).resolve().parents[2]", "Path(__file__).resolve().parents[1]")
        for variable in ("VISUALIZER_DIR", "VISUALIZERS_DIR", "ORIGINAL_VISUALIZERS"):
            for folder in ("visualizers", "visualizers_new"):
                text = text.replace(f'{variable} = PROJECT_ROOT / "{folder}"', f'{variable} = Path(__file__).resolve().parent')
        text = text.replace("Figure5a_01_heatmap_engine", "Figure5a_heatmap_engine")
        text = text.replace("Figure5a_01_city_selection", "Figure5a_city_selection")
        if name == "Figure2a.py":
            text = text.replace('FIGURE_DIR = ROOT_DIR / "sq"', 'FIGURE_DIR = ROOT_DIR / "figures" / "submission_check" / "Figure2a"')
            text = text.replace('FIGURE_DIR.mkdir(exist_ok=True)', 'FIGURE_DIR.mkdir(parents=True, exist_ok=True)')
        if name == "Figure2b.py":
            text = text.replace('SQ_DIR = PROJECT_ROOT / "sq"', 'SQ_DIR = ' + py_output(panel))
        if name == "Figure2c.py":
            text = text.replace('OUTPUT_DIR = PROJECT_ROOT / "sq"', 'OUTPUT_DIR = ' + py_output(panel))
            text = text.replace('fig.savefig(svg, bbox_inches="tight", transparent=True)', 'fig.savefig(svg, bbox_inches="tight", transparent=True)\n    fig.savefig(svg.with_suffix(".png"), dpi=300, bbox_inches="tight", facecolor="white")')
            start = text.index("def save_single_fidelity(")
            end = text.index("def save_single_permutation(", start)
            row = text[start:end].replace("figsize=(6.2, 5.7)", "figsize=(849.868516 / 72, 370.820734 / 72)")
            row = row.replace("    gs = GridSpec", "    # Match the exported Figure 2a page and left axis, without stretching text or markers.\n    fig.subplots_adjust(left=63.408516 / 849.868516, right=1 - 7.2 / 849.868516, bottom=0.132, top=0.981)\n    gs = GridSpec")
            row = row.replace("width_ratios=[4.0, 0.95]", "width_ratios=[8, 1]")
            row = row.replace("    svg = OUTPUT_DIR", '    ax_scatter.set_aspect("auto")\n    svg = OUTPUT_DIR')
            row = row.replace('bbox_inches="tight", ', '').replace("dpi=300", "dpi=180")
            text = text[:start] + row + text[end:]
            text = text.replace(
                "    hist_x_ax.hist(actual, bins=bins,",
                "    # Equal on-page bar thickness on a rectangular panel requires different bin counts.\n"
                "    top_count = max(1, round((len(bins) - 1) * hist_x_ax.bbox.width / hist_y_ax.bbox.height))\n"
                "    top_bins = np.linspace(xy_min, xy_max, top_count + 1)\n"
                "    hist_x_ax.hist(actual, bins=top_bins,",
            )
        if name in ("Figure3a.py", "Figure3b.py"):
            import re
            text = re.sub(r'^DEFAULT_OUTPUT_DIR = .*$', 'DEFAULT_OUTPUT_DIR = ' + py_output(panel), text, flags=re.M)
        if name == "Figure3c.py":
            start = text.index("OUTPUT_DIR = (")
            end = text.index("DEMAND_REGIMES =", start)
            text = text[:start] + "OUTPUT_DIR = " + py_output(panel) + "\n" + text[end:]
            text = text.replace('    "5× OD": "5OD",\n', '')
            text = text.replace('plt.subplots(1, 3, figsize=(15.0, 3.2))', 'plt.subplots(1, 2, figsize=(10.0, 3.2))')
        if name == "Figure3d.py":
            text = text.replace('OUTPUT_DIR = PROJECT_ROOT / "figures" / "visualizers_new" / "shap"', 'OUTPUT_DIR = ' + py_output(panel))
            text = text.replace('CITY_SHAP_SOURCE = OUTPUT_DIR / "shap_beeswarm_1-10OD_source.csv"', 'CITY_SHAP_SOURCE = PROJECT_ROOT / "figures" / "submission_check" / "Figure3b" / "shap_beeswarm_1-10OD_source.csv"')
        if name == "Figure4b.py":
            text = text.replace('OUTPUT_DIR = PROJECT_ROOT / "sq"', 'OUTPUT_DIR = ' + py_output(panel))
            text = text.replace('    for spec in outputs:\n', '    outputs = [outputs[-1]]\n    for spec in outputs:\n')
        if name == "Figure5a.py":
            text = text.replace('DEFAULT_OUTPUT_DIR = ROOT_DIR.parent', 'DEFAULT_OUTPUT_DIR = ROOT_DIR / "figures" / "submission_check" / "Figure5a"')
        if name == "Figure6a.py":
            text = text.replace('OUTPUT_DIR = PROJECT_ROOT / "figures" / "visualizers_new"', 'OUTPUT_DIR = ' + py_output(panel))
        if name == "figure6_engine.py":
            text = text.replace('/ "visualizers_new"\n    / "shap"', '/ "submission_check"\n    / "Figure3b"')
        if name in ("Figure2a.py", "Figure2b.py", "Figure4b.py"):
            lines = []
            for line in text.splitlines():
                lines.append(line)
                if ("fig.savefig(" in line and "format=\"svg\"" in line) or (name == "Figure4b.py" and "fig.savefig(svg_path," in line):
                    variable = "output_svg" if name == "Figure2b.py" else "svg_path"
                    indent = line[:len(line) - len(line.lstrip())]
                    lines.append(indent + f'fig.savefig({variable}.with_suffix(".png"), dpi=180, bbox_inches="tight", facecolor="white")')
            text = "\n".join(lines) + "\n"
    else:
        prefix = '''invisible(Sys.setlocale("LC_CTYPE", ".UTF-8"))
figure_script_arg <- grep("^--file=", commandArgs(FALSE), value=TRUE)[1]
figure_library <- file.path(dirname(normalizePath(sub("^--file=", "", figure_script_arg), winslash="/", mustWork=TRUE)), "r_library")
.libPaths(c(figure_library, .libPaths()))
'''
        text = text.replace('basename(script_dir) == "visualizers"', 'basename(script_dir) %in% c("visualizers", "submission_figure_scripts")')
        text = text.replace('c("visualizers", "Figure5_plotting_code")', 'c("visualizers", "Figure5_plotting_code", "submission_figure_scripts")')
        text = text.replace('out_dir <- file.path(project_root, "figures")', f'out_dir <- file.path(project_root, "figures", "submission_check", "{panel}")')
        if name.startswith("Figure5b_"):
            start = text.index("output_dir <- file.path(")
            end = text.index("\n)", start) + 2
            text = text[:start] + 'output_dir <- file.path(project_root, "figures", "submission_check", "Figure5b")' + text[end:]
        if name == "Figure4a.R":
            text = text.replace('  value <- tolower(gsub("[ -]", "_", value))', '  value <- tolower(gsub("[ -]", "_", value))\n  if (value == "kind") return("kind")')
            text += '\nif (!requireNamespace("rsvg", quietly = TRUE)) stop("Missing R package: rsvg")\nfor (f in list.files(out_dir, pattern = "\\\\.svg$", full.names = TRUE)) rsvg::rsvg_png(f, sub("\\\\.svg$", ".png", f), width = 1600)\n'
        if name in ("Figure4c.R", "Figure5c.R"):
            text += '\nif (!requireNamespace("ragg", quietly = TRUE)) stop("Missing R package: ragg")\nggsave(file.path(out_dir, "' + panel + '.png"), plot=p, device=ragg::agg_png, width=18, height=6.8, dpi=180, bg="white")\n'
        text = prefix + text
    # Rebuilding a panel must retain the palette calibrated to the submission PDF.
    edits = json.loads((HERE / "publication_color_edits.json").read_text(encoding="utf-8"))
    text = text.replace("\r\n", "\n")
    for old, new in edits.get(name, []):
        if old not in text:
            raise ValueError(f"{name}: publication palette edit no longer matches {old!r}")
        text = text.replace(old, new)
    return text


def main():
    records = []
    for name, source in SOURCES.items():
        raw = source.read_bytes()
        archive = HERE / "originals" / name
        archive.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, archive)
        (HERE / name).write_text(adapt(name, raw.decode("utf-8-sig")), encoding="utf-8")
        records.append({"entry": name, "source": str(source), "source_sha256": hashlib.sha256(raw).hexdigest()})
    (HERE / "source_manifest.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Collected {len(records)} scripts in {HERE}")


if __name__ == "__main__":
    main()
