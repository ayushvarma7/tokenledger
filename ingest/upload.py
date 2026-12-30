"""Upload one wave of landed files, or the control files, to the Unity Catalog volume.

Usage: python ingest/upload.py 1 [--volume /Volumes/workspace/tokenledger_bronze/files]
The answer key is never uploaded.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from common import EVENTS, LANDING


def copy(source: Path, target: str) -> None:
    subprocess.run(["databricks", "fs", "cp", str(source), f"dbfs:{target}", "--overwrite"],
                   check=True, capture_output=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("wave", type=int, help="landing run number, starting at 1")
    ap.add_argument("--volume", default="/Volumes/workspace/tokenledger_bronze/files")
    args = ap.parse_args()
    runs = [json.loads(line) for line in (LANDING / "runs.jsonl").read_text().splitlines()]
    for folder in ("landing", "control"):
        subprocess.run(["databricks", "fs", "mkdir", f"dbfs:{args.volume}/{folder}"], check=True)
    jobs = [(LANDING / n, f"{args.volume}/landing/{n}") for n in runs[args.wave - 1]["names"]]
    jobs += [(EVENTS / n, f"{args.volume}/control/{n}")
             for n in ("control_totals.csv", "invoice.csv")]
    # The marker goes last. Until it is there, the job knows the delivery is not complete.
    last: dict[str, int] = {}
    for name in (n for run in runs[:args.wave] for n in run["names"]):
        partition, _, end = name.removesuffix(".jsonl.gz").removeprefix("p").split("-")
        last[partition] = max(last.get(partition, -1), int(end))
    ready = LANDING / "ready.json"
    ready.write_text(json.dumps(last))
    with ThreadPoolExecutor(12) as pool:
        list(pool.map(lambda j: copy(*j), jobs))
    copy(ready, f"{args.volume}/control/ready.json")
    print(f"uploaded {len(jobs)} files")


if __name__ == "__main__":
    main()
