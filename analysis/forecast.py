"""How well can next week's cost be forecast from past days? Backtest on real daily cost.

Every day with 14 days of history and 7 days ahead is a forecast origin. No forecast crosses a gap
in the data (copied days in January, no trace from March to May).
"""
from __future__ import annotations

import csv
import sys
from datetime import date
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ingest"))

from common import save

HISTORY, AHEAD, SEED, RESAMPLES, BLOCK = 14, 7, 20261230, 2000, 14


def segments(days: list[tuple[date, float]]) -> list[list[tuple[date, float]]]:
    out: list[list[tuple[date, float]]] = []
    for d, usd in days:
        if out and (d - out[-1][-1][0]).days == 1:
            out[-1].append((d, usd))
        else:
            out.append([(d, usd)])
    return out


def smoothed(past: np.ndarray, weight: float = 0.2) -> float:
    level = past[0]
    for x in past[1:]:
        level = weight * x + (1 - weight) * level
    return float(level) * AHEAD


METHODS = {
    "last week again": lambda past: float(past[-7:].sum()),
    "average of last 14 days": lambda past: float(past[-14:].mean()) * AHEAD,
    "average of last 28 days": lambda past: float(past[-28:].mean()) * AHEAD,
    "smoothed average": smoothed,
    "median day of last 28": lambda past: float(np.median(past[-28:])) * AHEAD,
}


def backtest(parts: list[list[tuple[date, float]]]) -> list[dict]:
    rows = []
    for part in parts:
        usd = np.array([x[1] for x in part])
        for t in range(HISTORY, len(usd) - AHEAD + 1):
            rows.append({"origin": part[t][0], "actual": float(usd[t:t + AHEAD].sum()),
                         **{m: f(usd[:t]) for m, f in METHODS.items()}})
    return rows


def intervals(rows: list[dict], method: str, level: float = 0.8, warmup: int = 30) -> dict:
    """Range from past ratios of actual to forecast known at each origin; how often it held."""
    held, width, used = 0, [], 0
    for r in rows:
        known = [q["actual"] / q[method] for q in rows
                 if (r["origin"] - q["origin"]).days >= AHEAD and q[method] > 0]
        if len(known) < warmup:
            continue
        low, high = np.quantile(known, [(1 - level) / 2, (1 + level) / 2]) * r[method]
        held += low <= r["actual"] <= high
        width.append(high / low)
        used += 1
    return {"method": method, "stated": level, "held": round(held / used, 3), "forecasts": used,
            "median_high_over_low": round(float(np.median(width)), 1)}


def main() -> None:
    with (ROOT / "results/analysis/q20_daily_cost.csv").open() as fh:
        days = [(date.fromisoformat(r["usage_date"]), float(r["gpt4_usd"]) + float(r["gpt35_usd"]))
                for r in csv.DictReader(fh) if r["copied_day"] == "0"]
    parts = segments(days)
    rows = backtest(parts)
    actual = np.array([r["actual"] for r in rows])
    errors = {m: np.abs(np.array([r[m] for r in rows]) - actual) for m in METHODS}
    base = errors["last week again"]

    rng = np.random.default_rng(SEED)
    starts = np.arange(len(rows) - BLOCK + 1)
    picks = [np.concatenate([np.arange(s, s + BLOCK) for s in
                             rng.choice(starts, len(rows) // BLOCK + 1)])[:len(rows)]
             for _ in range(RESAMPLES)]
    table = []
    for m, e in errors.items():
        gain = float((e.sum() - base.sum()) / actual.sum())
        change = [(e[p].sum() - base[p].sum()) / actual[p].sum() for p in picks]
        table.append({"method": m, "error_share_of_cost": round(float(e.sum() / actual.sum()), 3),
                      "against_last_week_again": round(gain, 3),
                      "interval_95": [round(float(x), 3)
                                      for x in np.quantile(change, [.025, .975])],
                      "under_forecast_share": round(float(np.mean(
                          np.array([r[m] for r in rows]) < actual)), 3)})
    best = min(table, key=lambda r: r["error_share_of_cost"])["method"]
    save("forecast.json", {
        "question": "total cost of the next 7 days", "forecasts": len(rows),
        "separate_stretches": [[str(p[0][0]), str(p[-1][0]), len(p)] for p in parts],
        "methods": table, "lowest_error": best, "range_80": intervals(rows, best)})
    with (ROOT / "results/analysis/forecast_backtest.csv").open("w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["origin", "actual_usd", "forecast_usd", "method"])
        w.writerows([r["origin"], round(r["actual"], 2), round(r[best], 2), best] for r in rows)


if __name__ == "__main__":
    main()
