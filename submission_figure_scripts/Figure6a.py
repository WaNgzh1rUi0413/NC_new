#!/usr/bin/env python3
"""Draw a continent -> economic group -> carbon-resilience Sankey diagram."""

from __future__ import annotations

import csv
from collections import Counter
from html import escape
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile


PROJECT_ROOT = Path(__file__).resolve().parents[1]
INPUT_XLSX = PROJECT_ROOT / "data" / "数据_0307.xlsx"
OUTPUT_DIR = PROJECT_ROOT / "figures" / "submission_check" / "Figure6a"
OUTPUT_SVG = OUTPUT_DIR / "continent_economic_group_kind_sankey.svg"
OUTPUT_CSV = OUTPUT_DIR / "continent_economic_group_kind_counts.csv"

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}

CONTINENT_ORDER = [
    "Asia",
    "Europe",
    "North America",
    "Oceania",
    "South America",
    "Africa",
]
GROUP_ORDER = ["Global North", "Global South"]
KIND_ORDER = ["sensitive", "resilient"]

CONTINENT_COLORS = {
    "Asia": "#B23A59",
    "Europe": "#527EB7",
    "North America": "#68BF69",
    "Oceania": "#2F4285",
    "South America": "#F14624",
    "Africa": "#855333",
}
GROUP_COLORS = {
    "Global North": "#816DAE",
    "Global South": "#D3975B",
}
KIND_COLORS = {
    "sensitive": "#7FA6CE",
    "resilient": "#CB87C2",
}

GLOBAL_NORTH_COUNTRIES = {
    "United States",
    "Canada",
    "Japan",
    "South Korea",
    "Australia",
    "New Zealand",
}


def column_index(cell_ref: str) -> int:
    match = re.match(r"([A-Z]+)", cell_ref or "A")
    if not match:
        return 0
    value = 0
    for char in match.group(1):
        value = value * 26 + ord(char) - ord("A") + 1
    return value - 1


def load_first_sheet(path: Path) -> list[dict[str, str]]:
    with ZipFile(path) as archive:
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in archive.namelist():
            root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            for item in root.findall("m:si", NS):
                shared_strings.append("".join(t.text or "" for t in item.findall(".//m:t", NS)))
        worksheet = ET.fromstring(archive.read("xl/worksheets/sheet1.xml"))

    rows: list[list[str]] = []
    for row in worksheet.findall(".//m:sheetData/m:row", NS):
        values: list[str] = []
        for cell in row.findall("m:c", NS):
            idx = column_index(cell.attrib.get("r", "A1"))
            while len(values) <= idx:
                values.append("")
            value_node = cell.find("m:v", NS)
            value = "" if value_node is None or value_node.text is None else value_node.text
            if cell.attrib.get("t") == "s" and value:
                value = shared_strings[int(value)]
            elif cell.attrib.get("t") == "inlineStr":
                value = "".join(t.text or "" for t in cell.findall(".//m:t", NS))
            values[idx] = value.strip()
        rows.append(values)

    if not rows:
        return []
    width = max(len(row) for row in rows)
    normalized = [row + [""] * (width - len(row)) for row in rows]
    headers = normalized[0]
    return [dict(zip(headers, row)) for row in normalized[1:] if any(row)]


def economic_group(continent: str, country: str) -> str:
    if continent == "Europe" or country in GLOBAL_NORTH_COUNTRIES:
        return "Global North"
    return "Global South"


def summarize(
    records: list[dict[str, str]],
) -> tuple[
    Counter[tuple[str, str]],
    Counter[tuple[str, str]],
    Counter[str],
    Counter[str],
    Counter[str],
]:
    continent_group: Counter[tuple[str, str]] = Counter()
    group_kind: Counter[tuple[str, str]] = Counter()
    continent_counts: Counter[str] = Counter()
    group_counts: Counter[str] = Counter()
    kind_counts: Counter[str] = Counter()

    for record in records:
        continent = record.get("Continent", "").strip()
        country = record.get("Country", "").strip()
        kind = record.get("kind", "").strip().lower()
        if continent not in CONTINENT_ORDER or kind not in KIND_ORDER:
            continue
        group = economic_group(continent, country)
        continent_group[(continent, group)] += 1
        group_kind[(group, kind)] += 1
        continent_counts[continent] += 1
        group_counts[group] += 1
        kind_counts[kind] += 1

    return continent_group, group_kind, continent_counts, group_counts, kind_counts


def save_counts_csv(
    continent_group: Counter[tuple[str, str]],
    group_kind: Counter[tuple[str, str]],
    total: int,
    path: Path,
) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(["stage", "source", "target", "count", "percent_of_total"])
        for continent in CONTINENT_ORDER:
            for group in GROUP_ORDER:
                count = continent_group[(continent, group)]
                if count:
                    writer.writerow(
                        ["Continent to economic group", continent, group, count, f"{count / total:.6f}"]
                    )
        for group in GROUP_ORDER:
            for kind in KIND_ORDER:
                count = group_kind[(group, kind)]
                if count:
                    writer.writerow(
                        ["Economic group to resilience", group, kind, count, f"{count / total:.6f}"]
                    )


def fmt_pct(value: int, total: int) -> str:
    return f"{100 * value / total:.1f}%"


def rgba(hex_color: str, opacity: float) -> str:
    color = hex_color.lstrip("#")
    red, green, blue = (int(color[i : i + 2], 16) for i in (0, 2, 4))
    return f"rgba({red},{green},{blue},{opacity:.2f})"


def cubic_path(
    x0: float,
    y0a: float,
    y0b: float,
    x1: float,
    y1a: float,
    y1b: float,
) -> str:
    curve = (x1 - x0) * 0.50
    return (
        f"M {x0:.2f} {y0a:.2f} "
        f"C {x0 + curve:.2f} {y0a:.2f}, {x1 - curve:.2f} {y1a:.2f}, {x1:.2f} {y1a:.2f} "
        f"L {x1:.2f} {y1b:.2f} "
        f"C {x1 - curve:.2f} {y1b:.2f}, {x0 + curve:.2f} {y0b:.2f}, {x0:.2f} {y0b:.2f} Z"
    )


def node_positions(
    names: list[str], counts: Counter[str], top: float, bottom: float, gap: float, scale: float
) -> dict[str, tuple[float, float]]:
    total_height = sum(counts[name] * scale for name in names) + gap * (len(names) - 1)
    y = top + ((bottom - top) - total_height) / 2
    positions: dict[str, tuple[float, float]] = {}
    for name in names:
        height = counts[name] * scale
        positions[name] = (y, y + height)
        y += height + gap
    return positions


def draw_svg(
    continent_group: Counter[tuple[str, str]],
    group_kind: Counter[tuple[str, str]],
    continent_counts: Counter[str],
    group_counts: Counter[str],
    kind_counts: Counter[str],
    path: Path,
) -> None:
    width, height = 1400, 900
    top, bottom = 125.0, 815.0
    x_positions = {"continent": 230.0, "group": 675.0, "kind": 1120.0}
    bar_width = 46.0
    total = sum(continent_counts.values())

    continents = [name for name in CONTINENT_ORDER if continent_counts[name]]
    groups = [name for name in GROUP_ORDER if group_counts[name]]
    kinds = [name for name in KIND_ORDER if kind_counts[name]]
    available = bottom - top
    scale = min(
        (available - 18 * (len(continents) - 1)) / total,
        (available - 34 * (len(groups) - 1)) / total,
        (available - 34 * (len(kinds) - 1)) / total,
    )

    continent_nodes = node_positions(continents, continent_counts, top, bottom, 18, scale)
    group_nodes = node_positions(groups, group_counts, top, bottom, 34, scale)
    kind_nodes = node_positions(kinds, kind_counts, top, bottom, 34, scale)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
    ]

    headings = [
        (x_positions["continent"] + bar_width / 2, "Continent"),
        (x_positions["group"] + bar_width / 2, "Economic group"),
        (x_positions["kind"] + bar_width / 2, "Carbon resilience"),
    ]
    for x, label in headings:
        parts.append(
            f'<text x="{x:.1f}" y="88" text-anchor="middle" font-family="Arial" '
            f'font-size="28.8" font-weight="700" fill="#25282B">{label}</text>'
        )

    left_offsets = {name: continent_nodes[name][0] for name in continents}
    middle_in_offsets = {name: group_nodes[name][0] for name in groups}
    for continent in continents:
        for group in groups:
            count = continent_group[(continent, group)]
            if not count:
                continue
            height_px = count * scale
            y0a, y0b = left_offsets[continent], left_offsets[continent] + height_px
            y1a, y1b = middle_in_offsets[group], middle_in_offsets[group] + height_px
            left_offsets[continent] = y0b
            middle_in_offsets[group] = y1b
            color = CONTINENT_COLORS[continent]
            path_data = cubic_path(
                x_positions["continent"] + bar_width,
                y0a,
                y0b,
                x_positions["group"],
                y1a,
                y1b,
            )
            parts.append(
                f'<path d="{path_data}" fill="{rgba(color, 0.30)}" stroke="{color}" '
                f'stroke-width="0.65" stroke-opacity="0.28"><title>{escape(continent)} to '
                f'{escape(group)}: {count} cities</title></path>'
            )

    middle_out_offsets = {name: group_nodes[name][0] for name in groups}
    right_offsets = {name: kind_nodes[name][0] for name in kinds}
    for group in groups:
        for kind in kinds:
            count = group_kind[(group, kind)]
            if not count:
                continue
            height_px = count * scale
            y0a, y0b = middle_out_offsets[group], middle_out_offsets[group] + height_px
            y1a, y1b = right_offsets[kind], right_offsets[kind] + height_px
            middle_out_offsets[group] = y0b
            right_offsets[kind] = y1b
            color = GROUP_COLORS[group]
            path_data = cubic_path(
                x_positions["group"] + bar_width,
                y0a,
                y0b,
                x_positions["kind"],
                y1a,
                y1b,
            )
            parts.append(
                f'<path d="{path_data}" fill="{rgba(color, 0.31)}" stroke="{color}" '
                f'stroke-width="0.65" stroke-opacity="0.30"><title>{escape(group)} to '
                f'{escape(kind)}: {count} cities</title></path>'
            )

    def add_nodes(
        names: list[str],
        nodes: dict[str, tuple[float, float]],
        counts: Counter[str],
        colors: dict[str, str],
        x: float,
        label_side: str,
    ) -> None:
        label_centers = {name: sum(nodes[name]) / 2 for name in names}
        if label_side == "left" and names:
            min_gap = 69.12
            label_centers[names[-1]] = min(label_centers[names[-1]], bottom - 14)
            for index in range(len(names) - 2, -1, -1):
                name = names[index]
                next_name = names[index + 1]
                label_centers[name] = min(
                    label_centers[name],
                    label_centers[next_name] - min_gap,
                )
        for name in names:
            y0, y1 = nodes[name]
            node_height = y1 - y0
            center = (y0 + y1) / 2
            label_center = label_centers[name]
            color = colors[name]
            parts.append(
                f'<rect x="{x:.2f}" y="{y0:.2f}" width="{bar_width:.2f}" height="{node_height:.2f}" '
                f'rx="2" fill="{color}" stroke="#FFFFFF" stroke-width="1.1"/>'
            )
            pct = fmt_pct(counts[name], total)
            label = name.capitalize() if name in KIND_ORDER else name
            if label_side == "left":
                label_x, anchor = x - 14, "end"
                if abs(label_center - center) > 1:
                    parts.append(
                        f'<path d="M {x - 2:.2f} {center:.2f} L {x - 10:.2f} {label_center:.2f}" '
                        'fill="none" stroke="#7A7F82" stroke-width="0.8"/>'
                    )
            elif label_side == "right":
                label_x, anchor = x + bar_width + 14, "start"
            else:
                label_x, anchor = x + bar_width / 2, "middle"
            if label_side == "center":
                parts.append(
                    f'<text x="{label_x:.2f}" y="{center - 5.76:.2f}" text-anchor="{anchor}" '
                    'font-family="Arial" font-size="23.04" font-weight="700" fill="#FFFFFF">'
                    f'{escape(label)}</text>'
                )
                parts.append(
                    f'<text x="{label_x:.2f}" y="{center + 23.04:.2f}" text-anchor="{anchor}" '
                    'font-family="Arial" font-size="18.72" font-weight="700" fill="#FFFFFF">'
                    f'n={counts[name]} | {pct}</text>'
                )
            else:
                parts.append(
                    f'<text x="{label_x:.2f}" y="{label_center - 2.88:.2f}" text-anchor="{anchor}" '
                    'font-family="Arial" font-size="23.04" font-weight="700" fill="#25282B">'
                    f'{escape(label)}</text>'
                )
                parts.append(
                    f'<text x="{label_x:.2f}" y="{label_center + 24.48:.2f}" text-anchor="{anchor}" '
                    'font-family="Arial" font-size="18.72" fill="#5B6064">'
                    f'n={counts[name]} | {pct}</text>'
                )

    add_nodes(continents, continent_nodes, continent_counts, CONTINENT_COLORS, x_positions["continent"], "left")
    add_nodes(groups, group_nodes, group_counts, GROUP_COLORS, x_positions["group"], "center")
    add_nodes(kinds, kind_nodes, kind_counts, KIND_COLORS, x_positions["kind"], "right")

    parts.append("</svg>\n")
    path.write_text("\n".join(parts), encoding="utf-8")


def main() -> None:
    records = load_first_sheet(INPUT_XLSX)
    summaries = summarize(records)
    continent_group, group_kind, continent_counts, group_counts, kind_counts = summaries
    total = sum(continent_counts.values())
    if total == 0:
        raise SystemExit("No valid rows with Continent, Country, and kind were found.")
    if sum(group_counts.values()) != total or sum(kind_counts.values()) != total:
        raise RuntimeError("Sankey stage totals are inconsistent.")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    save_counts_csv(continent_group, group_kind, total, OUTPUT_CSV)
    draw_svg(continent_group, group_kind, continent_counts, group_counts, kind_counts, OUTPUT_SVG)
    print(f"Read {total} valid city records.")
    print("Economic groups:", dict(group_counts))
    print("Carbon resilience:", dict(kind_counts))
    print(f"Wrote {OUTPUT_SVG}")
    print(f"Wrote {OUTPUT_CSV}")


if __name__ == "__main__":
    main()
