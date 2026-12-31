"""Write docs/dashboard.html: the Databricks dashboard drawn from its own definition and saved query rows.

The definition is tokenledger.lvdash.json (what gets deployed). The rows are results/dashboard.json,
saved by scripts/check_dashboard.py when it runs every dashboard query on Databricks.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from html import escape
from math import ceil, floor, log10
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROW = 54  # pixels per dashboard grid row
UNIT = 205  # chart units per dashboard grid column
LEFT, TOP, BOTTOM = 52, 10, 26
DAY = "%Y-%m-%d"


def show(v, fmt: dict | None) -> str:
    """Format a number the way the widget asks for."""
    if v is None:
        return ""
    fmt = fmt or {}
    kind = fmt.get("type", "number-plain")
    if kind == "number-percent":
        return f"{v * 100:.1f}".removesuffix(".0") + "%"
    places = fmt.get("decimalPlaces", {}).get("places", 2)
    unit = ""
    if fmt.get("abbreviation") == "compact":
        for size, name in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
            if abs(v) >= size:
                v, unit = v / size, name
                break
    text = f"{v:,.{places}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return ("$" if kind == "number-currency" else "") + text + unit


def ticks(top: float) -> list[float]:
    raw = top / 4
    base = 10 ** floor(log10(raw))
    step = next(m * base for m in (1, 2, 2.5, 5, 10) if m * base >= raw)
    return [i * step for i in range(ceil(top / step - 1e-9) + 1)]


def frame(w: int, h: int, marks: list[float], fmt: dict | None) -> tuple[str, float]:
    base = h - BOTTOM
    out = ""
    for t in marks:
        y = base - (base - TOP) * t / marks[-1]
        out += (f'<line class="grid" x1="{LEFT}" x2="{w}" y1="{y:.1f}" y2="{y:.1f}"/>'
                f'<text class="ax" x="{LEFT - 8}" y="{y + 4:.1f}" text-anchor="end">{show(t, fmt)}</text>')
    return out, (base - TOP) / marks[-1]


def legend(colors: dict[str, str]) -> str:
    return '<div class="legend">' + "".join(
        f'<span><i style="background:{c}"></i>{escape(n)}</span>' for n, c in colors.items()) + "</div>"


def bar(spec: dict, rows: list[dict], w: int, h: int) -> str:
    enc = spec["encodings"]
    x, y, c = (enc[k]["fieldName"] for k in ("x", "y", "color"))
    fmt = enc["y"].get("format")
    colors = {m["value"]: m["color"] for m in enc["color"]["scale"]["mappings"]}
    h -= 28  # room for the legend
    groups = list(dict.fromkeys(r[x] for r in rows))
    value = {(r[x], r[c]): r[y] or 0 for r in rows}
    grouped = spec.get("mark", {}).get("layout") == "group"
    tops = [max(value.get((g, k), 0) for k in colors) if grouped else
            sum(value.get((g, k), 0) for k in colors) for g in groups]
    marks = ticks(max(tops))
    out, scale = frame(w, h, marks, fmt)
    slot, base = (w - LEFT) / len(groups), h - BOTTOM
    size = min(slot * .72, 90)
    skip = ceil(max(len(str(g)) for g in groups) * 6.6 / slot)
    for i, g in enumerate(groups):
        start, level = LEFT + slot * i + (slot - size) / 2, base
        for j, (k, color) in enumerate(colors.items()):
            tall = value.get((g, k), 0) * scale
            if tall <= 0:
                continue
            wide = size / len(colors) - 2 if grouped else size
            left = start + j * size / len(colors) if grouped else start
            bottom = base if grouped else level
            gap = 0 if grouped or level == base else min(1.5, tall / 2)
            out += (f'<rect x="{left:.1f}" y="{bottom - tall:.1f}" width="{wide:.1f}" height="{tall - gap:.1f}" '
                    f'fill="{color}" rx="{min(2, tall / 2):.1f}"><title>{escape(f"{g}, {k}: {show(value[g, k], fmt)}")}</title></rect>')
            level -= tall
        if i % skip == 0:
            out += f'<text class="ax" x="{LEFT + slot * (i + .5):.1f}" y="{h - 8}" text-anchor="middle">{escape(str(g))}</text>'
    return legend(colors) + f'<svg viewBox="0 0 {w} {h}">{out}</svg>'


def line(spec: dict, rows: list[dict], w: int, h: int) -> str:
    enc = spec["encodings"]
    x, y, fmt = enc["x"]["fieldName"], enc["y"]["fieldName"], enc["y"].get("format")
    dated = enc["x"]["scale"]["type"] == "temporal"
    at = [datetime.strptime(r[x][:10], DAY).toordinal() if dated else r[x] for r in rows]
    marks = ticks(max(r[y] for r in rows))
    out, scale = frame(w, h, marks, fmt)
    span, base = w - LEFT - 30, h - BOTTOM
    px = [LEFT + 14 + span * (a - at[0]) / (at[-1] - at[0]) for a in at]
    path = ""
    for i, r in enumerate(rows):
        fresh = i == 0 or (dated and at[i] - at[i - 1] > 7)  # no line across weeks without data
        path += f'{"M" if fresh else "L"}{px[i]:.1f} {base - r[y] * scale:.1f}'
    color = spec["mark"]["colors"][0]
    out += f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round"/>'
    month = ""
    for i, r in enumerate(rows):
        label = r[x][:7] if dated else str(r[x])
        out += (f'<circle cx="{px[i]:.1f}" cy="{base - r[y] * scale:.1f}" r="4" fill="{color}" class="dot">'
                f'<title>{escape(f"{r[x][:10] if dated else label}: {show(r[y], fmt)}")}</title></circle>')
        if label != month and (not dated or r[x][8:10] <= "07"):
            out += f'<text class="ax" x="{px[i]:.1f}" y="{h - 8}" text-anchor="middle">{label}</text>'
            month = label
    return f'<svg viewBox="0 0 {w} {h}">{out}</svg>'


def table(spec: dict, rows: list[dict]) -> str:
    cols = spec["encodings"]["columns"]
    number = {c["fieldName"]: any(isinstance(r[c["fieldName"]], (int, float)) and
                                  not isinstance(r[c["fieldName"]], bool) for r in rows) for c in cols}

    def cell(name: str, v) -> str:
        if v is None:
            return "null"
        if isinstance(v, bool):
            return str(v).lower()
        if name.endswith("_usd"):
            return f"{v:,.2f}"
        return f"{v:,.4f}".rstrip("0").rstrip(".") if isinstance(v, float) else f"{v:,}" if isinstance(v, int) else escape(v)

    def tag(c: dict) -> str:
        return ' class="r"' if number[c["fieldName"]] else ""

    head = "".join(f"<th{tag(c)}>{escape(c['displayName'])}</th>" for c in cols)
    body = "".join("<tr>" + "".join(f"<td{tag(c)}>{cell(c['fieldName'], r[c['fieldName']])}</td>" for c in cols) + "</tr>" for r in rows)
    return f"<table><tr>{head}</tr>{body}</table>"


def widget(item: dict, data: dict) -> str:
    w, p = item["widget"], item["position"]
    place = (f'grid-column:{p["x"] + 1}/span {p["width"]};'
             f'grid-row:{p["y"] + 1}/span {p["height"]}')
    if "multilineTextboxSpec" in w:
        text = escape(" ".join(w["multilineTextboxSpec"]["lines"]))
        text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
        return f'<div class="note" style="{place}">{text}</div>'
    spec, rows = w["spec"], data[w["queries"][0]["query"]["datasetName"]]
    kind = spec["widgetType"]
    wide, tall = p["width"] * UNIT - 34, p["height"] * ROW + (p["height"] - 1) * 10 - 66
    if kind == "counter":
        value = spec["encodings"]["value"]
        body = f'<div class="big">{show(rows[0][value["fieldName"]], value.get("format"))}</div>'
    elif kind == "table":
        body = table(spec, rows)
    else:
        body = {"bar": bar, "line": line}[kind](spec, rows, wide, tall)
    return f'<div class="card {kind}" style="{place}"><h3>{escape(spec["frame"]["title"])}</h3>{body}</div>'


def main() -> None:
    board = json.loads((ROOT / "dashboards" / "tokenledger.lvdash.json").read_text())
    data = json.loads((ROOT / "results" / "dashboard.json").read_text())
    pages = "".join(
        f'<section id="{p["name"]}"><h2>{escape(p["displayName"])}</h2><div class="board">'
        + "".join(widget(i, data) for i in p["layout"]) + "</div></section>" for p in board["pages"])
    page = (ROOT / "dashboards" / "board_template.html").read_text()
    (ROOT / "docs" / "dashboard.html").write_text(page.replace("{{PAGES}}", pages).replace("{{ROW}}", str(ROW)))
    print("dashboard.html")


if __name__ == "__main__":
    main()
