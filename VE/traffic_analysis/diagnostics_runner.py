"""
Diagnostics runner for VertexEntanglement results on sample cities.
Saves per-city diagnostic plots and CSV summaries to analysis_results/diagnostics/.
"""

import os
import pickle
import numpy as np
import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd
from pathlib import Path

from vertexentanglement_city_analysis import CityNetworkVertexEntanglementAnalyzer
import sys
from pathlib import Path as _Path
# Ensure VertexEntanglement package root is on sys.path so imports in src.VE (like `utils`) resolve.
_pkg_root = _Path(__file__).resolve().parents[1]  # VertexEntanglement/
if str(_pkg_root) not in sys.path:
    sys.path.insert(0, str(_pkg_root))
from src.VE import VertexEnt
import traceback

# Ensure analysis_results is under the traffic_network_analysis folder
BASE_OUT = Path("VertexEntanglement/traffic_network_analysis/analysis_results")
BASE_OUT.mkdir(parents=True, exist_ok=True)
OUT_DIR = BASE_OUT / "diagnostics"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# If there is a top-level analysis_results we should move its contents into BASE_OUT
import shutil
ROOT_AR = Path("analysis_results")
if ROOT_AR.exists() and ROOT_AR.is_dir():
    try:
        for item in ROOT_AR.iterdir():
            target = BASE_OUT / item.name
            if target.exists():
                # merge: move children if directory
                if item.is_dir():
                    for child in item.iterdir():
                        shutil.move(str(child), str(target))
                    item.rmdir()
                else:
                    shutil.move(str(item), str(target))
            else:
                shutil.move(str(item), str(target))
        # remove old root analysis_results if empty
        try:
            ROOT_AR.rmdir()
        except Exception:
            pass
        print(f"Moved root analysis_results into {BASE_OUT}")
    except Exception as e:
        print(f"Warning moving root analysis_results: {e}")

def run_city_diagnostics(analyzer, city_id):
    print(f"\nRunning diagnostics for city {city_id}...")
    res = analyzer.analyze_single_city(city_id, max_nodes=2000)
    if res is None:
        print(f"Skip diagnostics for city {city_id} (no result).")
        return

    G = res['graph']
    label = res['label']
    node_imp = res['node_importance']

    # Basic integrity
    n_nodes = G.number_of_nodes()
    n_edges = G.number_of_edges()
    n_components = nx.number_connected_components(G)
    n_isolates = len(list(nx.isolates(G)))
    has_selfloops = nx.number_of_selfloops(G)

    # Degree and betweenness
    degree_seq = np.array([d for n, d in G.degree()])
    # compute betweenness centrality (approx if graph large)
    if n_nodes <= 1000:
        bet = nx.betweenness_centrality(G)
    else:
        # approximate with k=random samples
        k = min(200, max(50, int(0.1 * n_nodes)))
        bet = nx.betweenness_centrality(G, k=k, seed=42)
    bet_vals = np.array([bet.get(n, 0.0) for n in G.nodes()])

    # Run VE with alternative strategy 'remove' on integer-mapped copy
    original_nodes = list(G.nodes())
    mapping = {orig_node: i for i, orig_node in enumerate(original_nodes)}
    G_int = nx.relabel_nodes(G, mapping, copy=True)
    try:
        ve_remove = VertexEnt(G_int, perturb_strategy='remove')
    except Exception as e:
        print(f"VE(remove) failed for city {city_id}: {e}")
        ve_remove = None

    # Prepare plots
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    ax_deg = axes[0,0]
    ax_ve = axes[0,1]
    ax_map = axes[1,0]
    ax_comp = axes[1,1]

    ax_deg.hist(degree_seq, bins=30, color='skyblue', edgecolor='k')
    ax_deg.set_title('Degree distribution')
    ax_deg.set_xlabel('Degree')

    ve_vals = np.array(list(node_imp.values()))
    ax_ve.hist(ve_vals, bins=50, color='lightcoral', edgecolor='k', alpha=0.8, label='VE(default)')
    if ve_remove is not None:
        ve_remove_vals = np.array([ve_remove[mapping[n]] for n in original_nodes])
        ax_ve.hist(ve_remove_vals, bins=50, color='orange', edgecolor='k', alpha=0.5, label='VE(remove)')
    ax_ve.set_title('Vertex Entanglement histogram')
    ax_ve.legend()

    # Betweenness histogram
    ax_bet = axes[0,0]  # reuse upper-left for betweenness to keep layout
    ax_bet.clear()
    ax_bet.hist(bet_vals, bins=50, color='lightgreen', edgecolor='k')
    ax_bet.set_title('Betweenness centrality histogram')
    ax_bet.set_xlabel('Betweenness')

    # also save betweenness CSV
    pd.DataFrame({'node': list(G.nodes()), 'betweenness': bet_vals}).to_csv(OUT_DIR / f"city_{city_id}_betweenness.csv", index=False)

    # Network map overlay top 10 nodes by VE
    pos = nx.get_node_attributes(G, 'pos')
    if not pos:
        pos = nx.spring_layout(G, seed=42)
    top_nodes = [n for n, _ in sorted(node_imp.items(), key=lambda x: x[1], reverse=True)[:10]]
    node_colors = ['red' if n in top_nodes else 'lightblue' for n in G.nodes()]
    node_sizes = [200 if n in top_nodes else 30 for n in G.nodes()]
    nx.draw(G, pos, ax=ax_map, node_color=node_colors, node_size=node_sizes, edge_color='gray', with_labels=False)
    ax_map.set_title('Network with top nodes highlighted')

    # component sizes
    sizes = [len(c) for c in nx.connected_components(G)]
    ax_comp.bar(range(len(sizes)), sorted(sizes, reverse=True), color='gray')
    ax_comp.set_title('Component sizes (descending)')

    plt.suptitle(f'Diagnostics: {label} (ID {city_id})')
    out_png = OUT_DIR / f"city_{city_id}_diagnostics.png"
    plt.tight_layout(rect=[0,0,1,0.96])
    plt.savefig(out_png, dpi=200)
    plt.close()

    # Save CSV summary
    summary = {
        'city_id': city_id,
        'label': label,
        'num_nodes': n_nodes,
        'num_edges': n_edges,
        'num_components': n_components,
        'num_isolates': n_isolates,
        'num_selfloops': has_selfloops,
        've_mean': float(np.nanmean(ve_vals)) if ve_vals.size else np.nan,
        've_std': float(np.nanstd(ve_vals)) if ve_vals.size else np.nan
    }
    df = pd.DataFrame([summary])
    df.to_csv(OUT_DIR / f"city_{city_id}_summary.csv", index=False)
    print(f"Diagnostics saved for city {city_id}: {out_png}")


def run_lcc_diagnostics(analyzer, city_id):
    """Run VE only on the largest connected component (LCC) and save percentile-scaled visualization."""
    print(f"\nRunning LCC diagnostics for city {city_id}...")
    res = analyzer.analyze_single_city(city_id, max_nodes=2000)
    if res is None:
        print(f"Skip LCC diagnostics for city {city_id} (no result).")
        return

    G = res['graph']
    label = res['label']

    # get largest connected component
    comps = list(nx.connected_components(G))
    if not comps:
        print(f"City {city_id} has no components.")
        return
    lcc = max(comps, key=len)
    if len(lcc) == 0:
        print(f"City {city_id} LCC empty.")
        return
    subG = G.subgraph(lcc).copy()
    print(f"City {city_id} LCC size: {subG.number_of_nodes()} nodes, {subG.number_of_edges()} edges")

    # mapping and VE
    original_nodes = list(subG.nodes())
    mapping = {orig_node: i for i, orig_node in enumerate(original_nodes)}
    subG_int = nx.relabel_nodes(subG, mapping, copy=True)
    try:
        ve_vals = VertexEnt(subG_int)
    except Exception as e:
        print(f"VE failed on LCC for city {label}: {e}")
        return

    # map back to original labels and build array
    inv = {v: k for k, v in mapping.items()}
    ve_array = np.array([ve_vals[i] for i in range(len(inv))])
    # percentile-based scaling for visualization
    p99 = np.nanpercentile(np.abs(ve_array), 99) if ve_array.size else 1.0
    scale = p99 if p99 > 0 else (np.nanmax(np.abs(ve_array)) or 1.0)

    # prepare visualization
    pos = nx.get_node_attributes(subG, 'pos')
    if not pos:
        pos = nx.spring_layout(subG, seed=42)
    # color and size by scaled absolute VE
    abs_vals = np.abs(ve_array)
    norm_vals = np.clip(abs_vals / scale, 0, 1)
    node_colors = [plt.cm.Reds(0.5 + 0.5 * v) for v in norm_vals]
    node_sizes = [50 + 300 * v for v in norm_vals]

    fig, (ax_map, ax_hist) = plt.subplots(1, 2, figsize=(14, 6))
    nx.draw(subG, pos, ax=ax_map, node_color=node_colors, node_size=node_sizes, edge_color='gray', with_labels=False)
    ax_map.set_title(f'LCC Network - {label} (Top view)')
    ax_hist.hist(ve_array, bins=50, color='lightcoral', edgecolor='k')
    ax_hist.set_title('VE values (LCC)')
    ax_hist.set_xlabel('VE')

    out_png = OUT_DIR / f"city_{city_id}_lcc_diagnostics.png"
    plt.tight_layout()
    plt.savefig(out_png, dpi=200)
    plt.close()

    # save LCC summary
    summary = {
        'city_id': city_id,
        'label': label,
        'lcc_nodes': subG.number_of_nodes(),
        'lcc_edges': subG.number_of_edges(),
        've_mean_lcc': float(np.nanmean(ve_array)),
        've_std_lcc': float(np.nanstd(ve_array))
    }
    pd.DataFrame([summary]).to_csv(OUT_DIR / f"city_{city_id}_lcc_summary.csv", index=False)
    print(f"LCC diagnostics saved for city {city_id}: {out_png}")


def run_param_tests(analyzer, city_id):
    """Try different perturb_strategy and beta ranges on the LCC and record which configs succeed."""
    print(f"\nRunning parameter robustness tests for city {city_id}...")
    res = analyzer.analyze_single_city(city_id, max_nodes=2000)
    if res is None:
        print(f"Skip param tests for city {city_id} (no result).")
        return
    G = res['graph']
    label = res['label']

    # get LCC
    comps = list(nx.connected_components(G))
    if not comps:
        print(f"City {city_id} has no components.")
        return
    lcc = max(comps, key=len)
    subG = G.subgraph(lcc).copy()
    n = subG.number_of_nodes()
    print(f"City {city_id} LCC size: {n}")

    strategies = ['default', 'remove']
    belta_options = [
        None,
        list(np.linspace(0.001, 1.0, 50)),
        list(np.linspace(0.01, 10.0, 50))
    ]

    results = []
    for strat in strategies:
        for bi, belta in enumerate(belta_options):
            tag = f"{strat}_b{bi}"
            print(f"Testing {tag} ...")
            try:
                mapping = {orig: i for i, orig in enumerate(sorted(subG.nodes()))}
                subG_int = nx.relabel_nodes(subG, mapping, copy=True)
                VE = VertexEnt(subG_int, belta=belta, perturb_strategy=strat)
                ve_vals = np.array(VE)
                # success: save histogram and summary
                fig, ax = plt.subplots(1, 2, figsize=(12, 5))
                ax[0].hist(ve_vals, bins=50, color='lightcoral', edgecolor='k')
                ax[0].set_title(f'VE hist {tag}')
                ax[1].plot(np.sort(ve_vals))
                ax[1].set_title('Sorted VE')
                out_png = OUT_DIR / f"city_{city_id}_param_{tag}.png"
                plt.tight_layout()
                plt.savefig(out_png, dpi=200)
                plt.close()

                results.append({
                    'city_id': city_id,
                    'label': label,
                    'strategy': strat,
                    'belta_option': bi,
                    'success': True,
                    've_mean': float(np.nanmean(ve_vals)),
                    've_std': float(np.nanstd(ve_vals)),
                    'out_png': str(out_png)
                })
                print(f"Success {tag}, saved {out_png}")
            except Exception as e:
                tb = traceback.format_exc()
                print(f"Failed {tag}: {e}")
                # save failure log
                with open(OUT_DIR / f"city_{city_id}_param_{tag}_error.log", 'w', encoding='utf-8') as f:
                    f.write(tb)
                results.append({
                    'city_id': city_id,
                    'label': label,
                    'strategy': strat,
                    'belta_option': bi,
                    'success': False,
                    'error': str(e),
                    'log': str(OUT_DIR / f"city_{city_id}_param_{tag}_error.log")
                })

    pd.DataFrame(results).to_csv(OUT_DIR / f"city_{city_id}_param_test_results.csv", index=False)
    print(f"Parameter tests completed for city {city_id}, results saved.")

def main():
    analyzer = CityNetworkVertexEntanglementAnalyzer()
    sample_ids = [8, 13, 6, 28, 37]
    for cid in sample_ids:
        run_city_diagnostics(analyzer, cid)
        # also run LCC diagnostics for the same city
        run_lcc_diagnostics(analyzer, cid)
    # Run parameter robustness tests for cities 6 and 28
    for cid in [6, 28]:
        run_param_tests(analyzer, cid)

if __name__ == "__main__":
    main()


