"""Run every dashboard dataset, confirm each widget field exists and has rows, and save the rows."""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

from warehouse import cursor, query

ROOT = Path(__file__).resolve().parents[1]


def plain(v):
    return float(v) if isinstance(v, Decimal) else v


def main() -> None:
    board = json.loads((ROOT / "dashboards" / "tokenledger.lvdash.json").read_text())
    used: dict[str, set[str]] = {}
    for page in board["pages"]:
        for item in page["layout"]:
            for q in item["widget"].get("queries", []):
                used.setdefault(q["query"]["datasetName"], set()).update(
                    f["name"] for f in q["query"]["fields"])

    def check(d: dict) -> tuple[dict, list[dict]]:
        with cursor() as cur:
            got = query(cur, d["queryLines"][0])
        missing = sorted(used.get(d["name"], set()) - set(got.column_names))
        rows = [{k: plain(v) for k, v in r.items()} for r in got.to_pylist()]
        return {"dataset": d["name"], "rows": len(got), "missing_fields": missing}, rows

    with ThreadPoolExecutor(4) as pool:
        done = list(pool.map(check, board["datasets"]))
    out = [summary for summary, _ in done]
    (ROOT / "results" / "dashboard.json").write_text(json.dumps(
        {summary["dataset"]: rows for summary, rows in done}, indent=1, default=str) + "\n")
    (ROOT / "results" / "dashboard_check.json").write_text(json.dumps(out, indent=1) + "\n")
    bad = [r for r in out if r["missing_fields"] or not r["rows"]]
    print(f"{len(out)} datasets, {len(bad)} with a problem", bad)
    raise SystemExit(bool(bad))


if __name__ == "__main__":
    main()
