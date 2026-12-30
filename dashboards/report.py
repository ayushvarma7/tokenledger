"""Write docs/report.html: one self-contained page from the saved results. No server or login needed.

Usage: python dashboards/report.py
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def rows(name: str) -> list[dict]:
    with (RESULTS / "analysis" / f"{name}.csv").open() as fh:
        return [{k: number(v) for k, v in r.items()} for r in csv.DictReader(fh)]


def number(v: str) -> float | str:
    try:
        return float(v)
    except ValueError:
        return v


def saved(name: str) -> dict | list:
    return json.loads((RESULTS / f"{name}.json").read_text())


def data() -> dict:
    daily = rows("q20_daily_cost")
    return {
        "daily": [[r["usage_date"], r["gpt4_usd"], r["gpt35_usd"], r["requests"],
                   r["failed_requests"], r["copied_day"]] for r in daily],
        "january": saved("daily_january"), "copied": rows("q04_copied_days")[0],
        "shares": rows("q02_tokens_against_cost"), "bridge": rows("q10_invoice_bridge"),
        "routing": rows("q12_routing_break_even"), "price": rows("q17_price_sensitivity"),
        "cache": rows("cache_simulation"), "forecast": saved("forecast"),
        "backtest": rows("forecast_backtest"), "alert_rules": rows("q19_failure_alert_rules"),
        "scores": saved("scores"), "gate_drill": saved("gate_drill"),
        "close": saved("close_drill")}


def main() -> None:
    page = (ROOT / "dashboards" / "report_template.html").read_text()
    text = json.dumps(data(), separators=(",", ":")).replace("</", "<\\/")
    out = ROOT / "docs" / "report.html"
    out.write_text(page.replace("/*DATA*/null", text))
    print(out.name, f"{out.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
