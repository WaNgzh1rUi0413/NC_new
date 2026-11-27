# Reference-style 2D bubble and SHAP figures

Run from the `NC_new` project root with the project virtual environment:

```powershell
venv\Scripts\python.exe visualizers\research\bubble_2d.py --od all
venv\Scripts\python.exe visualizers\research\shap_reference_style.py --od 10 --max-models all
venv\Scripts\python.exe visualizers\research\shap_demand_transition.py
venv\Scripts\python.exe visualizers\research\shap_response_bubble_2d.py --od 10 --max-models all
venv\Scripts\python.exe visualizers\research\global_shap_driver_maps.py
```

Outputs are written to `figures/visualizers_new`. The SHAP script computes the
beeswarm across all 1x-10x OD regimes (1,400 city-regime observations) using
the model and scaler associated with each regime. Its compact combined panel is:

`figures/visualizers_new/shap/shap_global_importance_with_beeswarm_1-10OD.svg`

The default SVG converts text to vector paths for stable PowerPoint rendering.
An `_editable.svg` version retains editable text, and a PNG preview plus
source-data CSV are generated alongside it.

The redesigned demand-transition panel combines trajectories for the four
leading SHAP drivers, city-level change distributions, and a lower composition
ribbon. The distribution panel contains 140 paired city observations derived
from the difference between 10x-OD and 1x-OD absolute-SHAP shares. Upper
half-violin envelopes show the distribution, lower points show cities, thick
intervals show the interquartile range, and open circles show medians.
The shared right-side bracket and significance stars summarize adjacent
feature-pair comparisons using two-sided paired Wilcoxon tests; both the
within-feature and adjacent-pair statistics are exported separately. The ribbon
normalizes operational and topological contributions within the same top-four
feature set and uses the same blue and red endpoints as the global driver
maps. All text is rendered in Arial. Outputs are stored under
`figures/visualizers_new/shap` with the `shap_demand_transition` prefix.

The bubble figures preserve the original variable mapping:

- operational: speed limit x road capacity;
- topological: density x average degree;
- bubble area: normalized carbon emissions in the selected OD regime;
- bubble color: demand-sensitive or demand-resilient city class.

The SHAP-response bubble script combines the same city bubbles with matched
two-dimensional model-response surfaces:

- operational panel: speed limit x road capacity;
- topological panel: density x average degree;
- surface color: ensemble-predicted normalized emissions while all remaining
  features are fixed at their cross-city medians;
- bubble color: ensemble-predicted normalized emissions for each city, without
  using the demand-sensitive/demand-resilient classification;
- bubble area: observed normalized emissions in the selected OD regime;
- both panels use one shared response-color normalization for direct comparison.

The 10x OD outputs are stored in:

`figures/visualizers_new/shap_response_bubble_2d`

Each panel is accompanied by an editable SVG, a PNG preview, a city-level CSV
containing the plotted bubbles, and a gridded CSV containing the response
surface.

The standalone global SHAP-driver map script generates matched 1x, 5x and 10x
OD panels while preserving the original operational-balanced-topological
color mapping. Its outputs and city-level source data are stored in:

`figures/visualizers_new/global_shap_driver_maps`

## Figure 6: Global North-South comparison

Run the complete six-panel analysis from the project root:

```powershell
venv\Scripts\python.exe visualizers\research\figure6_global_north_south.py
```

The script applies the manuscript's economic grouping rule (all European
cities plus the United States, Canada, Japan, South Korea, Australia and New
Zealand as Global North; all remaining cities as Global South) and exports:

- `figure6a`: global economic-group distribution, with bubble area mapped to
  mean normalized emissions across 1x-10x OD;
- `figure6b`: city trajectories and group median/interquartile summaries;
- `figure6c`: rank-biserial effect sizes with bootstrap 95% intervals and
  FDR-corrected significance labels;
- `figure6d`: city-level topological share of the four leading absolute SHAP
  contributions across demand regimes;
- `figure6e`: Global North-South intervention-benefit distributions for four
  10% network interventions at 1x, 5x and 10x OD;
- `figure6f`: global best-intervention map at 10x OD, with bubble area mapped
  to the maximum reduction.

Panels `a-d` use all 140 cities. Panels `e-f` use the 104 demand-sensitive
cities retained in the manuscript's intervention analysis. PPT-stable SVG,
editable-text SVG, PNG preview and source/statistical CSV files are written to:

`figures/visualizers_new/figure6_global_north_south`
