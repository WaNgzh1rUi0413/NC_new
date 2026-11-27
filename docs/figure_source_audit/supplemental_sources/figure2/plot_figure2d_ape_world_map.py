from __future__ import annotations

import warnings

from plot_figure2_c2_world_map import (
    APE_COLORS_8,
    APE_EDGES_8,
    APE_LABELS_8,
    APE_SIZES_8,
    OUTPUT_DIR,
    assign_bins,
    load_prediction_data,
    plot_map,
)


def main() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        df, _ = load_prediction_data()

    df["APE_percent"] = (df["Residual"].abs() / df["Actual"].abs()) * 100.0
    binned = assign_bins(
        df,
        metric_column="APE_percent",
        bin_edges=APE_EDGES_8,
        bin_labels=APE_LABELS_8,
        bin_column="APE_bin_8",
    )
    svg_path = OUTPUT_DIR / "figure2_c2_10OD_ape_world_map_8bins.svg"
    csv_path = OUTPUT_DIR / "figure2_c2_10OD_ape_world_map_8bins_data.csv"
    plot_map(
        binned,
        bin_edges=APE_EDGES_8,
        bin_labels=APE_LABELS_8,
        bin_colors=APE_COLORS_8,
        bin_sizes=APE_SIZES_8,
        metric_column="APE_percent",
        bin_column="APE_bin_8",
        legend_title="Absolute percentage error (APE)",
        inset_xlabel="APE (%)",
        inset_xticks=[0, 16, 32],
        svg_path=svg_path,
        csv_path=csv_path,
        label_range=(16.0, 32.0),
    )
    print(f"Saved: {svg_path}")
    print(f"Saved: {csv_path}")
    print("8 APE bins")
    print(binned["APE_bin_8"].value_counts().reindex(APE_LABELS_8, fill_value=0).to_string())


if __name__ == "__main__":
    main()
