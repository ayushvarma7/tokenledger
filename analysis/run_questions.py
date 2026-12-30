"""Run every q*.sql on the free SQL warehouse, several at a time, and save each answer."""
from __future__ import annotations

import csv
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from warehouse import cursor, query

OUT = ROOT / "results" / "analysis"


def run(path: Path) -> str:
    with cursor() as cur:
        table = query(cur, path.read_text().strip().rstrip(";"))
    with (OUT / f"{path.stem}.csv").open("w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(table.column_names)
        for row in table.to_pylist():
            w.writerow(["" if v is None else v for v in row.values()])
    return path.stem


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    only = sys.argv[1:]
    files = [p for p in sorted((ROOT / "analysis").glob("q*.sql"))
             if not only or p.stem.split("_")[0] in only]
    with ThreadPoolExecutor(4) as pool:
        for name in pool.map(run, files):
            print(name)


if __name__ == "__main__":
    main()
