"""How large a tokens-per-minute limit is needed, and what does a smaller one cost in waiting?

Real arrivals per model, June to September 2024 (copied days are all in January, so none here).
Requests above the limit wait in order. A minute's tokens are treated as one block of work.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ingest"))

from common import RESULTS, connect, source_table


def queue(tokens: np.ndarray, limit: float) -> tuple[float, float]:
    """Share of tokens pushed past the minute they arrived in, and the longest wait in minutes."""
    backlog, waited, longest = 0.0, 0.0, 0.0
    for t in tokens:
        backlog += t
        wait = backlog / limit
        if wait > 1:
            waited += min(t, backlog - limit)
            longest = max(longest, wait - 1)
        backlog = max(0.0, backlog - limit)
    return waited / tokens.sum(), longest


def main() -> None:
    con = connect()
    source_table(con)
    rows = []
    for model in ("ChatGPT", "GPT-4"):
        got = con.execute("""
            select ts // 60 as minute, sum(input_tokens + output_tokens) as tokens from source
            where file_no = 3 and model = ? group by 1 order by 1""", [model]).fetchnumpy()
        start = int(got["minute"].min())
        series = np.zeros(int(got["minute"].max()) - start + 1)
        series[got["minute"].astype(int) - start] = got["tokens"]
        for label, limit in [("peak", series.max())] + [
                (f"p{q}", np.percentile(series, q)) for q in (99.9, 99.5, 99, 98, 95)]:
            share, longest = queue(series, limit)
            rows.append({"model": model, "limit_set_at": label, "tokens_per_minute": round(limit),
                         "share_of_peak": round(limit / series.max(), 4),
                         "average_use_of_limit": round(series.mean() / limit, 4),
                         "share_of_tokens_waiting": round(share, 4),
                         "longest_wait_minutes": round(longest, 1)})
    with (RESULTS / "analysis" / "rate_limit.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, rows[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(*r.values())


if __name__ == "__main__":
    main()
