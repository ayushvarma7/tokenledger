"""Write docs/pipeline.html from what Databricks recorded for the latest run (results/platform.json)."""
from __future__ import annotations

import json
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ABOUT = {
    "check_landing": ("Is the delivery complete?", "Reads the marker and every file name. Any gap in Kafka offsets stops the run."),
    "ingest_bronze": ("Load new files once", "Auto Loader picks up files it has not seen and keeps each message as text."),
    "dbt_build": ("Clean, price, reconcile", "19 models from raw message to charge, tested as they are built."),
    "publish_gate": ("Is it safe to publish?", "Seven rules. All must pass before the tables people read are replaced."),
}
LAYERS = [("bronze", "Bronze", "Every message as it arrived"), ("silver", "Silver", "Parsed, one row per event, copies found"),
          ("gold", "Gold", "Charges, reconciliation and checks"), ("published", "Published", "Copied from gold after the gate passes")]


def dbt_lines(lines: list[str]) -> list[str]:
    done = next(x for x in lines if x.startswith("Done."))
    passed, failed = (done.split(f"{k}=")[1].split()[0] for k in ("PASS", "ERROR"))
    built = next(x for x in lines if x.startswith("Finished")).split(" in ")[0].removeprefix("Finished running ")
    return [*built.split(", "), f"{passed} steps passed, {failed} errors"]


def lineage(d: dict) -> str:
    """Draw the links Unity Catalog recorded. Copies to published tables are shown as a mark, not a line."""
    rows = {(t["schema"].split("_")[-1], t["table"]): t["rows"] for t in d["tables"]}
    links = [((x["from_schema"].split("_")[-1], x["from_table"]), (x["to_schema"].split("_")[-1], x["to_table"]))
             for x in d["lineage"]]
    copied = {a for a, b in links if b[0] == "published"}
    links = [(a, b) for a, b in links if "published" not in (a[0], b[0])]
    nodes = sorted({n for link in links for n in link} | copied)
    depth, main_line = dict.fromkeys(nodes, 0), {n for n in nodes if n[0] == "bronze"}
    for _ in nodes:
        for a, b in links:
            depth[b] = max(depth[b], depth[a] + 1)
            if a in main_line:
                main_line.add(b)
    for _ in nodes:  # side inputs sit just before the first table that reads them
        for n in set(nodes) - main_line:
            depth[n] = min(depth[b] for a, b in links if a == n) - 1
    # A link that skips columns gets a bend point in each, so it passes between boxes and not behind them.
    hops, routes = set(), {}
    for a, b in links:
        routes[a, b] = [a, *((a, i) for i in range(depth[a] + 1, depth[b])), b]
        hops |= set(zip(routes[a, b], routes[a, b][1:], strict=False))
    level = {**depth, **{p: p[1] for r in routes.values() for p in r[1:-1]}}
    columns = [sorted((n for n in level if level[n] == i), key=str) for i in range(max(depth.values()) + 1)]
    size = {n: 52 if n in depth else 18 for n in level}
    high = max(sum(size[n] for n in c) for c in columns)
    mid: dict = {}

    def stack(c: list) -> None:
        y = (high - sum(size[n] for n in c)) / 2
        for n in c:
            mid[n] = y + size[n] / 2
            y += size[n]

    def crossings() -> int:
        flat = [(level[a], mid[a], mid[b]) for a, b in hops]
        return sum(p[0] == q[0] and (p[1] - q[1]) * (p[2] - q[2]) < 0 for i, p in enumerate(flat) for q in flat[:i])

    for c in columns:
        stack(c)
    best, order = crossings(), [list(c) for c in columns]
    for turn in range(40):  # order each column by where its links go; keep the order with fewest crossings
        for c in columns if turn % 2 == 0 else columns[::-1]:
            near = {n: [mid[a] for a, b in hops if b == n and turn % 4 != 1] + [mid[b] for a, b in hops if a == n and turn % 4 != 0]
                    or [mid[n]] for n in c}
            c.sort(key=lambda n, near=near: sum(near[n]) / len(near[n]))
            stack(c)
        if crossings() < best:
            best, order = crossings(), [list(c) for c in columns]
    for c in order:
        stack(c)
    wide, tall, step = 150, 38, 190
    spot = {n: (depth[n] * step, mid[n] - tall / 2) for n in nodes}
    out = ""
    for (a, b), route in routes.items():
        path = f"M{level[a] * step + wide} {mid[a]:.0f}"
        for p, q in zip(route, route[1:], strict=False):
            x1, x2 = level[p] * step + wide, level[q] * step
            path += f"C{(x1 + x2) / 2:.0f} {mid[p]:.0f} {(x1 + x2) / 2:.0f} {mid[q]:.0f} {x2} {mid[q]:.0f}"
            path += f"H{x2 + wide}" if q != b else ""
        out += f'<path class="link" d="{path}"><title>{a[1]} to {b[1]}</title></path>'
    for n, (x, y) in spot.items():
        note = f'{rows[n]:,} rows' + (" &#10003; published" if n in copied else "")
        out += (f'<g class="{n[0]}"><rect x="{x}" y="{y:.0f}" width="{wide}" height="{tall}" rx="6"/>'
                f'<text x="{x + 10}" y="{y + 16:.0f}">{n[1]}</text><text class="sub" x="{x + 10}" y="{y + 30:.0f}">{note}</text></g>')
    return f'<svg viewBox="-2 0 {step * (len(columns) - 1) + wide + 4} {high}">{out}</svg>'


def main() -> None:
    d = json.loads((ROOT / "results" / "platform.json").read_text())
    history = json.loads((ROOT / "results" / "job_runs.json").read_text())["newest_first"][::-1]
    total = d["run_seconds"]
    cards, bars = "", ""
    for n, s in enumerate(d["steps"], 1):
        title, text = ABOUT[s["step"]]
        out = dbt_lines(s["output"]) if s["step"] == "dbt_build" else s["output"]
        cards += (f'<div class="card step"><div class="top"><span class="n">{n}</span><code>{s["step"]}</code>'
                  f'<span class="ok">&#10003; {s["seconds"]} s</span></div><h3>{title}</h3><p>{text}</p>'
                  f'<pre>{escape(chr(10).join(out))}</pre></div>')
        bars += (f'<div class="row"><code>{s["step"]}</code><div class="track"><i style="left:{100 * s["start_s"] / total:.1f}%;'
                 f'width:{100 * s["seconds"] / total:.1f}%"></i></div><b>{s["seconds"]} s</b></div>')
    runs = "".join(f'<div class="run {"good" if r["result"] == "SUCCESS" else "bad"}"><b>{"&#10003;" if r["result"] == "SUCCESS" else "&#10007;"}'
                   f'</b><span>Run {i}<br>{r["seconds"]} s</span></div>' for i, r in enumerate(history, 1))
    layers = ""
    for key, name, about in LAYERS:
        rows = sorted((t for t in d["tables"] if t["schema"].endswith("_" + key)), key=lambda t: -t["rows"])
        layers += (f'<div class="card"><h3>{name}</h3><p>{about}</p><table>' + "".join(
            f'<tr><td>{t["table"]}</td><td class="r">{t["rows"]:,}</td></tr>' for t in rows) + "</table></div>")
    page = (ROOT / "dashboards" / "pipeline_template.html").read_text()
    for k, v in {"CARDS": cards, "BARS": bars, "RUNS": runs, "LAYERS": layers, "LINEAGE": lineage(d), "LINKS": str(len(d["lineage"])), "TOTAL": str(total),
                 "DAY": d["run_started_utc"][:10], "TABLES": str(len(d["tables"])),
                 "FAILED": str(sum(r["result"] != "SUCCESS" for r in history)), "COUNT": str(len(history))}.items():
        page = page.replace("{{" + k + "}}", v)
    (ROOT / "docs" / "pipeline.html").write_text(page)
    print("pipeline.html")


if __name__ == "__main__":
    main()
