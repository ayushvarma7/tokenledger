"""How much of the input could prefix caching reuse, and what is it worth?

Data: Mooncake traces (one hour each). `hash_ids` name each 512-token block of a request; equal
ids mean the same prefix. A block is reusable only if every block before it is also cached.
Prices are ratios to the input price (config below), so no single vendor price is assumed.
Aggregates only: the traces carry no stated licence and are not in the repository.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ingest"))

from common import RESULTS, SOURCE

BLOCK = 512
READ, WRITE = 0.10, 1.25          # typical published terms, December 2026 (docs/prices.md)
SIZES = [1_000, 5_000, 10_000, 50_000, None]  # cached blocks; None = unlimited


def simulate(requests: list[dict], capacity: int | None) -> dict:
    cache: OrderedDict[int, None] = OrderedDict()
    total = read = 0
    for r in requests:
        tokens, ids = r["input_length"], r["hash_ids"]
        total += tokens
        hits = 0
        for block in ids:
            if block not in cache:
                break
            hits += 1
        read += min(hits * BLOCK, tokens)
        for block in ids:
            cache[block] = None
            cache.move_to_end(block)
        while capacity is not None and len(cache) > capacity:
            cache.popitem(last=False)
    return {"requests": len(requests), "input_tokens": total, "read_tokens": read,
            "hit_share": read / total}


def input_cost(hit: float, write: float = WRITE) -> float:
    """Input cost relative to no caching. Every token not read is written to the cache."""
    return hit * READ + (1 - hit) * write


def break_even(write: float = WRITE) -> float:
    return (write - 1) / (write - READ)


def main() -> None:
    rows = []
    for name in ("conversation", "toolagent", "synthetic"):
        lines = (SOURCE / f"mooncake_{name}.jsonl").read_text().splitlines()
        requests = sorted((json.loads(x) for x in lines), key=lambda r: r["timestamp"])
        for size in SIZES:
            s = simulate(requests, size)
            rows.append({"trace": name, "cached_blocks": size or "unlimited", **s,
                         "hit_share": round(s["hit_share"], 4),
                         "input_cost_with_write_fee": round(input_cost(s["hit_share"]), 4),
                         "input_cost_no_write_fee": round(input_cost(s["hit_share"], 1.0), 4)})
    (RESULTS / "analysis").mkdir(parents=True, exist_ok=True)
    with (RESULTS / "analysis" / "cache_simulation.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, rows[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)
    print("break-even hit share with a write fee:", round(break_even(), 4))


if __name__ == "__main__":
    main()
