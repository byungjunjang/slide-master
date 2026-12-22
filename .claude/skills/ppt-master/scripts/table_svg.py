#!/usr/bin/env python3
"""
PPT Master - Native Table Drawing Tool

Draw the visible SVG of every `data-pptx-native="table"` group from the JSON
the group already carries, so the page author writes the table once. Measures
text, wraps cells, sizes rows, and completes the JSON (style, row heights) so
the drawing and the PowerPoint table agree. Everything else on the page stays
byte-identical.

Usage:
    python3 scripts/table_svg.py <page.svg> [<page.svg> ...]

Examples:
    python3 scripts/table_svg.py projects/demo/svg_output/07_cycle_lag.svg

Authoring contract: references/native-objects.md §3 "Drawing a table from its
metadata". Colors may be HEX or a spec_lock `colors` name. A group that holds
a hand-drawn table is left alone.

Dependencies:
    None (only uses standard library and local PPT Master modules)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from html import escape, unescape
from itertools import groupby
from pathlib import Path
from typing import Any, Optional

from console_encoding import configure_utf8_stdio
from svg_to_pptx.native_objects.table import (
    _cell_payload,
    _table_cell_paragraphs,
    _table_header_rows,
    _table_row_looks,
    _validate_table_payload,
)
from text_fit import GEOM_ASCENT, text_width
from update_spec import parse_lock

STAMP = "<!-- drawn by table_svg.py: edit the JSON, then run it again -->"
GROUP_RE = re.compile(r'<g\b(?=[^>]*\bdata-pptx-native="table")[^>]*>')
METADATA_RE = re.compile(r"(<metadata\b[^>]*>)(.*?)(</metadata>)", re.DOTALL)
COLOR_KEYS = {
    "color", "fill", "border_color", "header_fill", "header_text", "header_rule",
    "body_fill", "body_text", "band_fill", "highlight_fill", "highlight_text", "highlight_bar",
}
# A break may fall at whitespace or between CJK ideographs / kana; Hangul words stay whole.
UNIT_RE = re.compile(r"\s+|[぀-ヿ㐀-鿿][、-〟！-／：-？]*|[^\s぀-ヿ㐀-鿿]+")
LINE_HEIGHT = 1.45
HIGHLIGHT_BAR = 4  # px; accent bar on the left edge of a highlighted row
ROW_AIR = 10  # px added per row when the author gives no height
ANCHORS = {"ctr": "middle", "r": "end"}


class TableError(ValueError):
    """A table that cannot be drawn as written; the message says what to change."""


def resolve_colors(node: Any, colors: dict[str, str]) -> None:
    """Replace spec_lock color names with their HEX values, in place."""
    if isinstance(node, list):
        for item in node:
            resolve_colors(item, colors)
    elif isinstance(node, dict):
        for key, value in node.items():
            if key in COLOR_KEYS and value is not None:
                node[key] = colors.get(value, value)
                if not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(node[key])):
                    raise TableError(f"{key} `{value}` is neither #RRGGBB nor a spec_lock color")
            else:
                resolve_colors(value, colors)


def complete_style(payload: dict[str, Any], colors: dict[str, str], typo: dict[str, str]) -> dict:
    """Fill the style keys the author left out from spec_lock."""
    style = payload.setdefault("style", {})
    background = colors.get("bg", "#FFFFFF")
    tint = colors.get("secondary_bg", "#F2F2F2")
    strong = colors.get("primary", colors.get("text", "#1A1A1A"))
    filled = "header_fill" in style
    # Flush-left text suits a plain table; centred cells and a highlight bar need equal sides.
    inset = filled or payload.get("highlight_rows") or "ctr" in payload.get("column_align", ())
    body = float(typo.get("body", 18))
    small = float(typo.get("annotation", typo.get("footnote", body * 0.8)))
    for key, value in {
        "font_family": typo.get("font_family", "Pretendard").split(",")[0].strip("\"' "),
        "font_size": body,
        "header_font_size": min(small, style.get("font_size", body)),
        "header_fill": background,
        "header_text": background if filled else colors.get("text_secondary", "#666666"),
        "header_rule": strong,
        "body_fill": background,
        "body_text": colors.get("text", "#1A1A1A"),
        "band_row": False,
        "band_fill": tint,
        "highlight_fill": tint,
        "highlight_text": strong,
        "highlight_bar": colors.get("accent", strong),
        "border_color": colors.get("border", colors.get("grid", "#D9DEE7")),
        "border_width": 1,
        "border_sides": "horizontal",
        "padding": {"left": 12 if inset else 0, "right": 12, "top": 6, "bottom": 6},
        "valign": "middle",
    }.items():
        style.setdefault(key, value)
    return style


def wrap(chars: list[tuple], size: float, width: float) -> list[list[tuple]]:
    """Break styled characters into lines no wider than `width`."""
    lines: list[list[tuple]] = [[]]
    used = 0.0
    for match in UNIT_RE.finditer("".join(ch for ch, _, _ in chars)):
        unit = chars[match.start():match.end()]
        unit_width = sum(text_width(ch, size, heavy=bold) for ch, bold, _ in unit)
        if not match.group().isspace():
            if unit_width > width:
                raise TableError(
                    f"`{match.group()}` is wider than its column ({unit_width:.0f} > {width:.0f}px)"
                    " — widen the column or shorten the text")
            if lines[-1] and used + unit_width > width:
                lines.append([])
                used = 0.0
        lines[-1].extend(unit)
        used += unit_width
    return lines


def cell_padding(cell: dict[str, Any], style: dict[str, Any], side: str) -> float:
    padding = cell.get("padding", style["padding"])
    return float(padding.get(side, 0) if isinstance(padding, dict) else padding)


def lay_out(payload: dict, style: dict, base: float, widths: list[float]) -> tuple[list, list]:
    """Wrap every cell at body size `base`; return the cells and each row's needed height."""
    rows, _, merges = _validate_table_payload(payload)
    header_rows = _table_header_rows(payload, len(rows))
    banded, highlighted = _table_row_looks(payload, len(rows), merges)
    column_align = payload["column_align"]
    needs = [0.0] * len(rows)
    cells, spanning = [], []
    for r, row in enumerate(rows):
        for c, raw in enumerate(row):
            region = merges.get((r, c))
            if region and (r, c) != (region.row, region.col):
                continue
            row_span, col_span = (region.row_span, region.col_span) if region else (1, 1)
            cell = _cell_payload(raw)
            if "borders" in cell or "border_color" in cell or "border_width" in cell:
                raise TableError("cell-level borders are not drawn here — set style.border_color / border_width")
            header, highlight = r < header_rows, r in highlighted
            size = float(cell.get("font_size", style["header_font_size"] if header else base))
            color = cell.get("color", style[
                "header_text" if header else "highlight_text" if highlight else "body_text"])
            bold = bool(cell.get("bold", header or highlight))
            align = cell.get("align") or column_align[c]
            left, right = (cell_padding(cell, style, side) for side in ("left", "right"))
            if highlight and c == 0:
                left = max(left, HIGHLIGHT_BAR + 12)
            width = sum(widths[c:c + col_span]) - left - right
            blocks = []
            for paragraph in _table_cell_paragraphs(cell) or ():
                for run in paragraph.runs or ():
                    if run.italic or run.underline or run.strike or run.font_size or run.font_family:
                        raise TableError("runs take text / bold / color only")
                chars = [
                    (ch, bold if run.bold is None else run.bold, f"#{run.color}" if run.color else color)
                    for run in paragraph.runs for ch in run.text
                ] if paragraph.runs else [(ch, bold, color) for ch in paragraph.text]
                blocks.append((paragraph.align or align, wrap(chars, size, width)))
            if "paragraphs" not in cell:
                text = str(cell.get("text") or "")
                blocks.append((align, wrap([(ch, bold, color) for ch in text], size, width)))
            fill = cell.get("fill") or style[
                "header_fill" if header else "highlight_fill" if highlight else
                "band_fill" if style["band_row"] and r in banded else "body_fill"]
            entry = {
                "r": r, "c": c, "rows": row_span, "cols": col_span, "size": size, "fill": fill,
                "blocks": blocks, "left": left, "right": right,
                "top": cell_padding(cell, style, "top"), "bottom": cell_padding(cell, style, "bottom"),
                "valign": cell.get("valign", style["valign"]),
                "height": sum(len(lines) for _, lines in blocks) * size * LINE_HEIGHT,
            }
            cells.append(entry)
            if row_span > 1:
                spanning.append(entry)
            else:
                needs[r] = max(needs[r], entry["height"] + entry["top"] + entry["bottom"])
    for entry in spanning:
        last = entry["r"] + entry["rows"]
        shortage = entry["height"] + entry["top"] + entry["bottom"] - sum(needs[entry["r"]:last])
        needs[last - 1] += max(shortage, 0.0)
    return cells, needs


def text_svg(x: float, y: float, size: float, align: str, lines: list, fonts: dict[str, str]) -> str:
    """One paragraph as one <text>; wrapped lines are dy-stacked tspans."""
    def paint(bold: bool, color: str) -> str:
        return f'{fonts["bold" if bold else "regular"]} fill="{color}"'

    styles = {(bold, color) for line in lines for _, bold, color in line}
    base = lines[0][0][1:]
    anchor = f' text-anchor="{ANCHORS[align]}"' if align in ANCHORS else ""
    head = f'<text x="{x:g}" y="{y:g}"{anchor} font-size="{size:g}" {paint(*base)}>'
    if len(lines) == 1 and len(styles) == 1:
        return head + escape("".join(ch for ch, _, _ in lines[0]), quote=False) + "</text>"
    body = ""
    for index, line in enumerate(lines):
        position = f' x="{x:g}" dy="{size * LINE_HEIGHT if index else 0:g}"'
        for style, group in groupby(line, key=lambda item: item[1:]):
            own = "" if style == base else f" {paint(*style)}"
            body += f"<tspan{position}{own}>{escape(''.join(item[0] for item in group), quote=False)}</tspan>"
            position = ""
    return head + body + "</text>"


def draw_table(payload: dict[str, Any], lock: dict[str, dict]) -> tuple[list[str], str]:
    """Complete `payload` in place; return its SVG elements and a one-line report."""
    colors, typo = lock.get("colors", {}), lock.get("typography", {})
    resolve_colors(payload, colors)
    style = complete_style(payload, colors, typo)
    for key in ("x", "y", "width", "column_widths"):
        if key not in payload:
            raise TableError(f"metadata needs `{key}`")
    payload.setdefault("column_align", ["l"] * len(payload["column_widths"]))
    rows, _, merges = _validate_table_payload(payload)
    x0, y0, width = (float(payload[key]) for key in ("x", "y", "width"))
    weights = payload["column_widths"]
    widths = [width * weight / sum(weights) for weight in weights]

    wanted = float(style["font_size"])
    floor = min(wanted, float(typo.get("annotation", 12)))
    ramp = {float(v) for k, v in typo.items() if re.fullmatch(r"[\d.]+", str(v))}
    problem = None
    for base in sorted({wanted} | {size for size in ramp if floor <= size < wanted}, reverse=True):
        try:
            cells, needs = lay_out(payload, style, base, widths)
        except TableError as error:
            problem = error
            continue
        height = float(payload.get("height") or sum(needs) + ROW_AIR * len(needs))
        if sum(needs) <= height + 0.5:
            break
        problem = TableError(
            f"needs {sum(needs):.0f}px at {base:g}px text, has {height:.0f}px"
            " — raise height, cut rows, or shorten the text")
    else:
        raise problem
    air = (height - sum(needs)) / len(needs)
    heights = [need + air for need in needs]
    style["font_size"] = base
    payload["height"] = round(height, 1)
    payload["row_heights"] = [round(value, 1) for value in heights]

    left = [x0 + sum(widths[:i]) for i in range(len(widths) + 1)]
    top = [y0 + sum(heights[:i]) for i in range(len(heights) + 1)]
    regular, heavy = (
        str(typo[key]).replace('"', "'") if key in typo else "" for key in ("font_family", "emphasis_family"))
    regular = regular or style["font_family"]
    fonts = {
        "regular": f'font-family="{regular}"',
        "bold": f'font-family="{heavy}"' if heavy else f'font-family="{regular}" font-weight="700"',
    }

    out: list[str] = []
    background = colors.get("bg", "#FFFFFF").upper()
    bands: list[list] = []  # [row, end row, column, end column, fill]; equal neighbours share one rect
    for e in cells:
        band = [e["r"], e["r"] + e["rows"], e["c"], e["c"] + e["cols"], e["fill"]]
        if bands and bands[-1][:2] == band[:2] and bands[-1][3] == band[2] and bands[-1][4] == band[4]:
            bands[-1][3] = band[3]
        else:
            bands.append(band)
    for r1, r2, c1, c2, fill in bands:
        if fill.upper() != background:
            out.append(
                f'<rect x="{left[c1]:g}" y="{top[r1]:g}" width="{left[c2] - left[c1]:g}"'
                f' height="{top[r2] - top[r1]:g}" fill="{fill}"/>')

    for r in sorted(_table_row_looks(payload, len(rows), merges)[1]):
        out.append(
            f'<rect x="{x0:g}" y="{top[r]:g}" width="{HIGHLIGHT_BAR}" height="{heights[r]:g}"'
            f' fill="{style["highlight_bar"]}"/>')

    header_rows = _table_header_rows(payload, len(rows))
    for r in range(1, len(rows) + 1):
        rule = r == header_rows
        stroke, line_width = (style["header_rule"], 2) if rule else (style["border_color"], style["border_width"])
        if not line_width:
            continue
        crossed = {c for e in cells if e["r"] < r < e["r"] + e["rows"] for c in range(e["c"], e["c"] + e["cols"])}
        for blocked, group in groupby(range(len(widths)), key=lambda c: c in crossed):
            columns = list(group)
            if not blocked:
                out.append(
                    f'<line x1="{left[columns[0]]:g}" y1="{top[r]:g}" x2="{left[columns[-1] + 1]:g}"'
                    f' y2="{top[r]:g}" stroke="{stroke}" stroke-width="{line_width:g}"/>')

    for e in cells:
        x1, x2 = left[e["c"]] + e["left"], left[e["c"] + e["cols"]] - e["right"]
        y1, y2 = top[e["r"]] + e["top"], top[e["r"] + e["rows"]] - e["bottom"]
        y = {"top": y1, "bottom": y2 - e["height"]}.get(e["valign"], (y1 + y2 - e["height"]) / 2)
        step = e["size"] * LINE_HEIGHT
        for align, lines in e["blocks"]:
            if lines[0]:
                x = {"ctr": (x1 + x2) / 2, "r": x2}.get(align, x1)
                baseline = y + (step - e["size"]) / 2 + GEOM_ASCENT * e["size"]
                out.append(text_svg(round(x, 1), round(baseline, 1), e["size"], align, lines, fonts))
            y += len(lines) * step
    note = "" if base == wanted else f", text reduced from {wanted:g}px"
    loose = f", rows loose: {sum(needs):.0f}px would do" if air > 30 else ""
    return out, f"{len(rows)} rows, {base:g}px text, {height:.0f}px high{note}{loose}"


def dump_payload(payload: dict[str, Any], indent: str) -> str:
    """One key per line and one table row per line, so a later edit is a one-line change."""
    parts = []
    for key, value in payload.items():
        if key == "rows":
            rows = f",\n{indent}  ".join(json.dumps(row, ensure_ascii=False) for row in value)
            parts.append(f'"rows": [\n{indent}  {rows}\n{indent}]')
        else:
            parts.append(f"{json.dumps(key)}: {json.dumps(value, ensure_ascii=False)}")
    return "{\n" + indent + f",\n{indent}".join(parts) + "\n" + indent[2:] + "}"


def redraw_page(page: Path) -> list[str]:
    """Redraw every table group of one page; return one report line per table."""
    lock_path = page.resolve().parent.parent / "spec_lock.md"
    if not lock_path.is_file():
        raise TableError(f"no spec_lock.md at {lock_path}")
    lock = parse_lock(lock_path)
    text = page.read_text(encoding="utf-8")
    reports, position = [], 0
    while match := GROUP_RE.search(text, position):
        depth, end = 1, match.end()
        for tag in re.finditer(r"<g\b[^>]*?(/?)>|</g\s*>", text[match.end():]):
            depth += -1 if tag.group().startswith("</") else 0 if tag.group(1) else 1
            if depth == 0:
                end = match.end() + tag.start()
                break
        position = end
        opening, inner = match.group(), text[match.end():end]
        name = (re.search(r'\bid="([^"]+)"', opening) or ["", "table"])[1]
        metadata = METADATA_RE.search(inner)
        if 'data-pptx-native-source="pptx"' in opening or not metadata:
            continue
        drawn = (inner[:metadata.start()] + inner[metadata.end():]).strip()
        if drawn and STAMP not in drawn:
            reports.append(f"{name}: hand-drawn, left alone (delete its drawing to have it redrawn)")
            continue
        if "transform=" in opening:
            raise TableError(f"{name}: remove the transform; x / y already place the table")
        try:
            payload = json.loads(re.sub(r"^\s*<!\[CDATA\[|\]\]>\s*$", "", unescape(metadata.group(2))))
            elements, report = draw_table(payload, lock)
        except (json.JSONDecodeError, RuntimeError, TableError) as error:
            raise TableError(f"{name}: {error}") from error
        body = "\n    ".join([
            metadata.group(1) + escape(dump_payload(payload, " " * 6), quote=False) + metadata.group(3),
            STAMP, *elements])
        text = text[:match.end()] + "\n    " + body + "\n  " + text[end:]
        position = match.end() + len(body)
        reports.append(f"{name}: {report}")
    if not reports:
        raise TableError('no data-pptx-native="table" group with metadata')
    page.write_text(text, encoding="utf-8")
    return reports


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Draw native-table groups from their metadata JSON.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("pages", nargs="+", type=Path, help="svg_output page(s) to update in place")
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    configure_utf8_stdio()
    args = build_parser().parse_args(argv)
    failed = False
    for page in args.pages:
        try:
            for report in redraw_page(page):
                print(f"[table_svg] {page.name} — {report}")
        except (OSError, TableError) as error:
            failed = True
            print(f"[table_svg] FAIL {page.name} — {error}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
