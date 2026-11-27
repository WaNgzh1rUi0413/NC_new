from __future__ import annotations

from pathlib import Path

import matplotlib as mpl


# Colors sampled from the supplied reference figure.
WARM_DARK = "#C66634"
WARM_MAIN = "#F6B21D"
WARM_LIGHT = "#F3D262"
WARM_PALE = "#F4E497"

COOL_DARK = "#122A60"
COOL_MAIN = "#28629A"
COOL_BRIGHT = "#288BEC"
COOL_LIGHT = "#6FD7EC"
COOL_PALE = "#A6CBDC"

NEUTRAL_DARK = "#2F2F2F"
NEUTRAL_MID = "#9FA0A1"
NEUTRAL_LIGHT = "#F2F0F0"
GRID = "#D9D9D9"
WHITE = "#FFFFFF"

CATEGORY_COLORS = {
    "sensitive": WARM_DARK,
    "resilient": COOL_MAIN,
}

CATEGORY_LABELS = {
    "sensitive": "Demand-sensitive",
    "resilient": "Demand-resilient",
}

FEATURE_COLORS = {
    "Average capacity": "#8FB4DC",
    "Average speed limit": "#FFC839",
    "Density": "#F5867F",
    "Average degree": "#70CDBE",
}


def configure_matplotlib() -> None:
    mpl.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans", "sans-serif"],
            "font.size": 8,
            "axes.labelsize": 9,
            "axes.titlesize": 9,
            "axes.linewidth": 0.8,
            "axes.edgecolor": NEUTRAL_DARK,
            "axes.labelcolor": NEUTRAL_DARK,
            "xtick.color": NEUTRAL_DARK,
            "ytick.color": NEUTRAL_DARK,
            "xtick.labelsize": 7.5,
            "ytick.labelsize": 7.5,
            "legend.fontsize": 7.5,
            "legend.frameon": False,
            "svg.fonttype": "none",
            "pdf.fonttype": 42,
            "savefig.facecolor": "none",
            "figure.facecolor": "none",
        }
    )


def save_svg_and_preview(fig, output_stem: Path, dpi: int = 300) -> tuple[Path, Path]:
    output_stem.parent.mkdir(parents=True, exist_ok=True)
    svg_path = output_stem.with_suffix(".svg")
    editable_svg_path = output_stem.with_name(f"{output_stem.name}_editable").with_suffix(".svg")
    png_path = output_stem.with_suffix(".png")

    original_svg_fonttype = mpl.rcParams["svg.fonttype"]
    try:
        # PowerPoint can reflow SVG text. Path-based text preserves the exact layout.
        mpl.rcParams["svg.fonttype"] = "path"
        fig.savefig(svg_path, bbox_inches="tight", pad_inches=0.04, transparent=True)

        mpl.rcParams["svg.fonttype"] = "none"
        fig.savefig(editable_svg_path, bbox_inches="tight", pad_inches=0.04, transparent=True)
    finally:
        mpl.rcParams["svg.fonttype"] = original_svg_fonttype

    fig.savefig(png_path, dpi=dpi, bbox_inches="tight", pad_inches=0.04, facecolor=WHITE)
    return svg_path, png_path
