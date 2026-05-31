from __future__ import annotations

import argparse
import re
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIGURE_DIR = PROJECT_ROOT / "figures"

PANEL_SPECS = [
    ("average_capacity", "Road capacity", ["2000", "4000", "6000", "8000"]),
    ("average_speed_limit", "Speed limit", ["14", "16", "18", "20", "22"]),
    ("average_degree", "Average degree", ["3.0", "3.5", "4.0"]),
    ("density", "Density", ["0.01", "0.02", "0.03"]),
]
DEFAULT_OD_LABELS = ["1OD", "5OD", "10OD"]
INTENSITY_LABELS = {"1OD": "10D", "5OD": "50D", "10OD": "100D"}

CANVAS_W = 2400
CANVAS_H = 510
SVG_W = 295.2
SVG_H = 259.2
PLOT_X = 76.78
PLOT_Y = 13.95
PLOT_W = 208.46
PLOT_H = 183.60


def _fit_y_mapping(body: str) -> tuple[float, float] | None:
    """Fit svg_y = slope * data_y + intercept from y-axis tick labels. Returns (slope, intercept) or None."""
    hits: list[tuple[float, float]] = []
    for m in re.finditer(r"<text\b[^>]+\by='([\d.]+)'[^>]*>\s*(0\.\d+)\s*</text>", body):
        try:
            dy = float(m.group(2))
            if 0.10 <= dy <= 0.45:
                hits.append((dy, float(m.group(1))))  # (data_y, svg_y)
        except ValueError:
            pass
    seen: dict[float, float] = {dy: sy for dy, sy in hits}
    pts = sorted(seen.items())
    if len(pts) < 2:
        return None
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    n = len(pts)
    sx, sy = sum(xs), sum(ys)
    sxy = sum(x * y for x, y in zip(xs, ys))
    sxx = sum(x * x for x in xs)
    d = n * sxx - sx * sx
    if abs(d) < 1e-9:
        return None
    slope = (n * sxy - sx * sy) / d
    intercept = (sy - slope * sx) / n
    return slope, intercept


def inline_svg_body(path: Path, prefix: str, strip_text: bool = False,
                    y_remap_target: tuple[float, float] | None = None) -> str:
    text = path.read_text(encoding="utf-8")
    match = re.search(r"<svg\b[^>]*>(.*)</svg>", text, flags=re.DOTALL)
    if not match:
        raise ValueError(f"Could not parse source SVG: {path}")
    body = match.group(1)
    if strip_text:
        src_map = _fit_y_mapping(body) if y_remap_target is not None else None
        elements = []
        centroid_pts: dict[str, list[tuple[float, float]]] = {}
        dot_radii: list[float] = []
        for element in re.findall(r"<circle\b[^>]*/>", body):
            # Remap cy to common y-axis coordinate system
            if src_map is not None:
                cy_raw = re.search(r"\bcy='([^']+)'", element)
                if cy_raw:
                    data_y = (float(cy_raw.group(1)) - src_map[1]) / src_map[0]
                    cy_new = y_remap_target[0] * data_y + y_remap_target[1]
                    element = element[:cy_raw.start()] + f"cy='{cy_new:.3f}'" + element[cy_raw.end():]
            cx_m = re.search(r"\bcx=['\"]([^'\"]+)['\"]", element)
            cy_m = re.search(r"\bcy=['\"]([^'\"]+)['\"]", element)
            fill_m = re.search(r"fill:\s*(#[A-Fa-f0-9]{6})", element)
            r_m = re.search(r"\br=['\"]([^'\"]+)['\"]", element)
            if cx_m and cy_m and fill_m:
                centroid_pts.setdefault(fill_m.group(1).upper(), []).append(
                    (float(cx_m.group(1)), float(cy_m.group(1)))
                )
            if "r='6.43'" in element or 'r="6.43"' in element:
                fill_match = re.search(r"fill:\s*(#[A-Fa-f0-9]{6})", element)
                stroke = fill_match.group(1) if fill_match else "#2B2B2B"
                element = re.sub(r"style='[^']*'", f"style='fill: none; stroke: {stroke}; stroke-width: 1.55; stroke-dasharray: 3.2,2.2;'", element)
                element = re.sub(r"style=\"[^\"]*\"", f"style=\"fill: none; stroke: {stroke}; stroke-width: 1.55; stroke-dasharray: 3.2,2.2;\"", element)
            else:
                if r_m:
                    dot_radii.append(float(r_m.group(1)))
            elements.append(element)
        dot_r = sorted(dot_radii)[len(dot_radii) // 2] if dot_radii else 5.0
        marker_r = dot_r + 2.5
        for pts in centroid_pts.values():
            mcx = sum(p[0] for p in pts) / len(pts)
            mcy = sum(p[1] for p in pts) / len(pts)
            elements.append(
                f"<circle cx='{mcx:.2f}' cy='{mcy:.2f}' r='{marker_r:.2f}' "
                f"fill='none' stroke='#111111' stroke-width='1.5' stroke-dasharray='3,2'/>"
            )
        body = "<g>" + "\n".join(elements) + "</g>"

    def prefix_id(match_obj: re.Match[str]) -> str:
        quote = match_obj.group(1)
        value = match_obj.group(2)
        return f"id={quote}{prefix}-{value}{quote}"

    def prefix_url(match_obj: re.Match[str]) -> str:
        return f"url(#{prefix}-{match_obj.group(1)})"

    def prefix_href(match_obj: re.Match[str]) -> str:
        attr = match_obj.group(1)
        quote = match_obj.group(2)
        value = match_obj.group(3)
        return f"{attr}={quote}#{prefix}-{value}{quote}"

    body = re.sub(r"id=(['\"])([^'\"]+)\1", prefix_id, body)
    body = re.sub(r"url\(#([^)]+)\)", prefix_url, body)
    body = re.sub(r"\b(clip-path)=(['\"])#([^'\"]+)\2", prefix_href, body)
    body = re.sub(r"\b(xlink:href|href)=(['\"])#([^'\"]+)\2", prefix_href, body)
    return body


def od_sort_key(od_label: str) -> int:
    match = re.match(r"(\d+)OD$", od_label.upper())
    if not match:
        raise ValueError(f"Invalid OD label: {od_label}")
    return int(match.group(1))


def source_svg_path(metric: str, od_label: str, cluster_source: str) -> Path:
    suffix = "_features" if cluster_source == "features" else ""
    path = FIGURE_DIR / f"bubble_single_{metric}_nc_{od_label}{suffix}.svg"
    if not path.exists():
        raise FileNotFoundError(f"Missing source SVG: {path}")
    return path


def line(points: list[tuple[float, float]], color: str = "#CFCFCF", width: float = 1.2, dash: str = "") -> str:
    coords = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
    dash_attr = f" stroke-dasharray='{dash}'" if dash else ""
    return (
        f"<polyline points='{coords}' fill='none' stroke='{color}' "
        f"stroke-width='{width}' stroke-linecap='round' stroke-linejoin='round'{dash_attr}/>"
    )


def text(
    x: float,
    y: float,
    value: str,
    size: float = 18,
    anchor: str = "middle",
    weight: str = "400",
    rotate: float | None = None,
    color: str = "#222222",
) -> str:
    transform = f" transform='rotate({rotate:.2f} {x:.2f} {y:.2f})'" if rotate is not None else ""
    return (
        f"<text x='{x:.2f}' y='{y:.2f}' text-anchor='{anchor}'{transform} "
        f"font-family='Arial' font-size='{size:.1f}' font-weight='{weight}' fill='{color}'>"
        f"{value}</text>"
    )


def draw_depth_frame(x: float, y: float, w: float, h: float, dx: float, dy: float) -> str:
    back = [(x + dx, y + dy), (x + w + dx, y + dy), (x + w + dx, y + h + dy), (x + dx, y + h + dy), (x + dx, y + dy)]
    connectors = [
        [(x, y), (x + dx, y + dy)],
        [(x, y + h), (x + dx, y + h + dy)],
        [(x + w, y), (x + w + dx, y + dy)],
        [(x + w, y + h), (x + w + dx, y + h + dy)],
    ]
    top_front = [(x, y), (x + w, y)]
    back_right = [(x + w + dx, y + dy), (x + w + dx, y + h + dy)]
    pieces = [
        line(back, "#D2D2D2", 1.0),
        line(top_front, "#D2D2D2", 1.0),
        line(back_right, "#CFCFCF", 1.05),
        *(line(connector, "#D8D8D8", 0.9) for connector in connectors),
    ]

    for i in range(1, 5):
        t = i / 5
        pieces.append(line([(x + w * t + dx, y + dy), (x + w * t + dx, y + h + dy)], "#E6E6E6", 0.7))
        pieces.append(line([(x + dx, y + h * t + dy), (x + w + dx, y + h * t + dy)], "#E6E6E6", 0.7))
        pieces.append(line([(x + w * t, y), (x + w * t + dx, y + dy)], "#EAEAEA", 0.7))

    # Three highlighted edges drawn in black on top
    pieces.append(line([(x, y), (x + dx, y + dy)], "#111111", 1.45))
    pieces.append(line([(x + dx, y + dy), (x + w + dx, y + dy)], "#111111", 1.45))
    pieces.append(line([(x + w + dx, y + dy), (x + w + dx, y + h + dy)], "#111111", 1.45))
    return "\n".join(pieces)


def draw_3d_axis_labels(
    x: float,
    y: float,
    w: float,
    h: float,
    dx: float,
    dy: float,
    x_ticks: list[str],
    y_range: tuple[float, float] | None = None,
) -> str:
    pieces = []
    axis_color = "#303030"
    tick_color = "#4A4A4A"
    front_bottom_y = y + h
    back_x = x + dx
    back_y = y + dy

    pieces.append(line([(x, front_bottom_y), (x + w, front_bottom_y)], axis_color, 1.45))
    pieces.append(line([(x, y), (x, front_bottom_y)], axis_color, 1.45))
    pieces.append(line([(x + w, front_bottom_y), (x + w + dx, front_bottom_y + dy)], axis_color, 1.45))

    for idx, tick in enumerate(x_ticks):
        t = (idx + 0.5) / len(x_ticks)
        tx = x + w * t
        pieces.append(line([(tx, front_bottom_y), (tx, front_bottom_y + 7)], tick_color, 1.05))
        pieces.append(text(tx, front_bottom_y + 24, tick, size=23.3, weight="700"))

    y_ticks = ["0.10", "0.15", "0.20", "0.25", "0.30"]
    for idx, tick in enumerate(y_ticks):
        if y_range is not None:
            y_min, y_max = y_range
            ty = front_bottom_y - h * (float(tick) - y_min) / (y_max - y_min)
        else:
            t = idx / (len(y_ticks) - 1)
            ty = front_bottom_y - h * (0.18 + t * 0.64)
        pieces.append(line([(x - 7, ty), (x, ty)], tick_color, 1.05))
        pieces.append(line([(x, ty), (x + w, ty)], "#DADADA", 0.75, "2 4"))
        pieces.append(text(x - 12, ty + 5, tick, size=23.3, anchor="end", weight="700"))

    pieces.append(line([(back_x, back_y), (back_x + w, back_y)], "#DDDDDD", 0.8))
    return "\n".join(pieces)


def svg_layer(
    body: str,
    x: float,
    y: float,
    scale_x: float,
    scale_y: float,
    opacity: float,
) -> str:
    return (
        f"<g transform='translate({x:.2f},{y:.2f}) scale({scale_x:.5f},{scale_y:.5f})' "
        f"opacity='{opacity:.2f}'>\n"
        f"{body}\n"
        "</g>"
    )


def shadow_plane(x: float, y: float, scale_x: float, scale_y: float, idx: int) -> str:
    fills = ["#D8D8D8", "#CECECE", "#C4C4C4"]
    fill = fills[idx % len(fills)]
    px = x + PLOT_X * scale_x
    py = y + PLOT_Y * scale_y
    return (
        f"<rect x='{px:.2f}' y='{py:.2f}' width='{PLOT_W * scale_x:.2f}' height='{PLOT_H * scale_y:.2f}' "
        f"fill='{fill}' fill-opacity='0.25' stroke='none'/>"
    )


def draw_panel(
    panel_x: float,
    panel_y: float,
    metric: str,
    x_ticks: list[str],
    panel_letter: str,
    od_labels: list[str],
    cluster_source: str,
) -> str:
    scale_x = 0.86 * 1.30                      # x-axis width
    scale_y = PLOT_W * scale_x / PLOT_H        # y-axis same length as x-axis (1:1)
    layer_dx = 100             # z-depth
    layer_dy = -80             # ~38° perspective angle
    base_x = panel_x
    base_y = panel_y + 184

    parts = [
        f"<g id='panel-{panel_letter}'>",
        draw_depth_frame(
            base_x + PLOT_X * scale_x,
            base_y + PLOT_Y * scale_y,
            PLOT_W * scale_x,
            PLOT_H * scale_y,
            layer_dx * 2,
            layer_dy * 2,
        ),
    ]

    ordered = sorted([od.upper() for od in od_labels], key=od_sort_key)

    # Build a common y-axis: find the reference mapping (widest range = smallest |slope|),
    # then construct a NEW target that maps [y_min=0.10, y_max] exactly onto the plot area
    # [PLOT_Y, PLOT_Y+PLOT_H] so data never overflows and axis labels align with data.
    y_mappings = []
    for od_label in ordered:
        try:
            raw = source_svg_path(metric, od_label, cluster_source).read_text(encoding="utf-8")
            m = _fit_y_mapping(raw)
            if m:
                y_mappings.append(m)
        except FileNotFoundError:
            pass
    y_remap_target = None
    if y_mappings:
        ref_s, ref_b = min(y_mappings, key=lambda m: abs(m[0]))
        y_max = (PLOT_Y - ref_b) / ref_s          # data value at top of plot area
        y_min_axis = 0.10
        new_slope = -PLOT_H / (y_max - y_min_axis)
        new_intercept = PLOT_Y - new_slope * y_max  # == PLOT_Y + PLOT_H * y_max / (y_max - y_min_axis)
        y_remap_target = (new_slope, new_intercept)

    layer_positions = [
        (base_x + idx * layer_dx, base_y + idx * layer_dy)
        for idx, _ in enumerate(ordered)
    ]
    for idx, od_label in enumerate(ordered):
        source = source_svg_path(metric, od_label, cluster_source)
        body = inline_svg_body(source, f"{panel_letter}-{idx}-{metric}-{od_label}", strip_text=True,
                               y_remap_target=y_remap_target)
        x, y = layer_positions[idx]
        opacity = 0.98 if idx == len(ordered) - 1 else 0.78
        parts.append(shadow_plane(x, y, scale_x, scale_y, idx))
        parts.append(svg_layer(body, x, y, scale_x, scale_y, opacity))

    y_data_range: tuple[float, float] | None = None
    if y_remap_target is not None:
        y_data_range = (y_min_axis, y_max)

    parts.append(
        draw_3d_axis_labels(
            base_x + PLOT_X * scale_x,
            base_y + PLOT_Y * scale_y,
            PLOT_W * scale_x,
            PLOT_H * scale_y,
            layer_dx * 2,
            layer_dy * 2,
            x_ticks,
            y_range=y_data_range,
        )
    )

    parts.append("</g>")
    return "\n".join(parts)


def draw_legend() -> str:
    y = CANVAS_H - 55
    return "\n".join(
        [
            "<g id='legend' font-family='Arial' font-size='24' fill='#111111'>",
            f"<circle cx='{CANVAS_W / 2 - 140:.2f}' cy='{y:.2f}' r='11' fill='#FBD9BD' stroke='#2B2B2B' stroke-width='2'/>",
            f"<text x='{CANVAS_W / 2 - 105:.2f}' y='{y + 8:.2f}'>Resilient</text>",
            f"<circle cx='{CANVAS_W / 2 + 85:.2f}' cy='{y:.2f}' r='11' fill='#ADE7A8' stroke='#2B2B2B' stroke-width='2'/>",
            f"<text x='{CANVAS_W / 2 + 120:.2f}' y='{y + 8:.2f}'>Sensitive</text>",
            "</g>",
        ]
    )


def make_figure(od_labels: list[str], cluster_source: str) -> Path:
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    od_labels = [od.upper() for od in od_labels]
    od_suffix = "_".join(od_labels)
    suffix = "_features" if cluster_source == "features" else ""
    out_svg = FIGURE_DIR / f"bubble_single_3d_svg_layers_4panels_{od_suffix}{suffix}.svg"

    panel_positions = [(50, 10), (650, 10), (1250, 10), (1850, 10)]
    panels = [
        draw_panel(x, y, metric, x_ticks, chr(97 + idx), od_labels, cluster_source)
        for idx, ((metric, _label, x_ticks), (x, y)) in enumerate(zip(PANEL_SPECS, panel_positions))
    ]
    content = "\n".join(panels)
    svg = (
        "<?xml version='1.0' encoding='UTF-8'?>\n"
        f"<svg xmlns='http://www.w3.org/2000/svg' xmlns:xlink='http://www.w3.org/1999/xlink' "
        f"width='{CANVAS_W}' height='{CANVAS_H}' viewBox='0 0 {CANVAS_W} {CANVAS_H}'>\n"
        "<style>text { font-family: Arial; }</style>\n"
        "<rect width='100%' height='100%' fill='none'/>\n"
        f"{content}\n"
        "</svg>\n"
    )
    out_svg.write_text(svg, encoding="utf-8")
    return out_svg


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Arrange existing 2D bubble SVGs as 3D-stacked SVG layers.")
    parser.add_argument(
        "--od-labels",
        nargs="+",
        default=DEFAULT_OD_LABELS,
        help="Existing OD SVGs to stack. Default: 1OD 5OD 10OD.",
    )
    parser.add_argument(
        "--cluster-source",
        choices=["features", "all_scenarios"],
        default="features",
        help="Use feature-based source SVGs or original scenario-kind source SVGs.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    out_path = make_figure(args.od_labels, args.cluster_source)
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    main()
