"""What makes a request slow: reading the prompt or writing the answer?

Real elapsed times, June to September 2024, successful requests. For each model and workload:
seconds = a + b * input tokens + c * output tokens. Intervals come from resampling whole days,
because requests on one day share the same load. An association, not a controlled test.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ingest"))

from common import KEY, SOURCE, connect, save, source_table  # noqa: F401


def fit(xtx: np.ndarray, xty: np.ndarray) -> np.ndarray:
    return np.linalg.solve(xtx, xty)


def main() -> None:
    con = connect()
    source_table(con)
    rng = np.random.default_rng(20261230)
    out = []
    groups = con.execute("select distinct model, log_type from source where file_no = 3 "
                         "order by 1, 2").fetchall()
    for model, workload in groups:
        # Sufficient statistics per day make the bootstrap cheap on millions of rows.
        d = con.execute("""
            select count(*) n, sum(x) sx, sum(y) sy, sum(x*x) sxx, sum(y*y) syy, sum(x*y) sxy,
                   sum(t) st, sum(x*t) sxt, sum(y*t) syt, sum(t*t) stt
            from (select ts // 86400 as d, input_tokens / 1000.0 as x, output_tokens / 1000.0 as y,
                         latency_s as t from source
                  where file_no = 3 and output_tokens > 0 and model = ? and log_type = ?)
            group by d""", [model, workload]).fetchnumpy()
        s = np.column_stack([np.asarray(d[k], dtype=float) for k in d])

        def solve(rows: np.ndarray) -> tuple[np.ndarray, float, float]:
            n, sx, sy, sxx, syy, sxy, st, sxt, syt, stt = rows.sum(axis=0)
            beta = fit(np.array([[n, sx, sy], [sx, sxx, sxy], [sy, sxy, syy]]),
                       np.array([st, sxt, syt]))
            ss_res = stt - beta @ np.array([st, sxt, syt])
            r2 = 1 - ss_res / (stt - st * st / n)
            explained_by_output = beta[2] * sy / st
            return beta, r2, explained_by_output

        beta, r2, share = solve(s)
        boot = [solve(s[rng.integers(0, len(s), len(s))]) for _ in range(1000)]
        b = np.array([x[0] for x in boot])
        lo, hi = np.percentile(b, [2.5, 97.5], axis=0)
        slo, shi = np.percentile([x[2] for x in boot], [2.5, 97.5])
        out.append({"model": model, "workload": workload, "requests": int(s[:, 0].sum()),
                    "days": len(s), "r2": round(float(r2), 3),
                    "seconds_per_1k_input": [round(float(v), 3) for v in (beta[1], lo[1], hi[1])],
                    "seconds_per_1k_output": [round(float(v), 3) for v in (beta[2], lo[2], hi[2])],
                    "share_of_time_from_output": [round(float(v), 3) for v in (share, slo, shi)]})
        print(out[-1])
    save("latency.json", {"interval": "95%, 1000 day resamples; value, low, high", "groups": out})


if __name__ == "__main__":
    main()
