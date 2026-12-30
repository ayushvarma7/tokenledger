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
    for k, v in {"CARDS": cards, "BARS": bars, "RUNS": runs, "LAYERS": layers, "TOTAL": str(total),
                 "DAY": d["run_started_utc"][:10], "TABLES": str(len(d["tables"])),
                 "FAILED": str(sum(r["result"] != "SUCCESS" for r in history)), "COUNT": str(len(history))}.items():
        page = page.replace("{{" + k + "}}", v)
    (ROOT / "docs" / "pipeline.html").write_text(page)
    print("pipeline.html")


if __name__ == "__main__":
    main()
