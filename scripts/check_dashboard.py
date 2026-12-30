"""Run every dashboard dataset and confirm each widget field exists and has rows."""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from warehouse import cursor, query

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    board = json.loads((ROOT / "dashboards" / "tokenledger.lvdash.json").read_text())
    used: dict[str, set[str]] = {}
    for page in board["pages"]:
        for item in page["layout"]:
            for q in item["widget"].get("queries", []):
                used.setdefault(q["query"]["datasetName"], set()).update(
                    f["name"] for f in q["query"]["fields"])

    def check(d: dict) -> dict:
        with cursor() as cur:
            got = query(cur, d["queryLines"][0])
        missing = sorted(used.get(d["name"], set()) - set(got.column_names))
        return {"dataset": d["name"], "rows": len(got), "missing_fields": missing}

    with ThreadPoolExecutor(4) as pool:
        out = list(pool.map(check, board["datasets"]))
    (ROOT / "results" / "dashboard_check.json").write_text(json.dumps(out, indent=1) + "\n")
    bad = [r for r in out if r["missing_fields"] or not r["rows"]]
    print(f"{len(out)} datasets, {len(bad)} with a problem", bad)
    raise SystemExit(bool(bad))


if __name__ == "__main__":
    main()
