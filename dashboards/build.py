"""Write tokenledger.lvdash.json. It reads published tables only, so it never shows a failed run.

Usage: python dashboards/build.py [--catalog workspace] [--prefix tokenledger]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
USD = {"type": "number-currency", "currencyCode": "USD", "abbreviation": "compact",
       "decimalPlaces": {"type": "max", "places": 2}}
COUNT = {"type": "number-plain", "abbreviation": "compact",
         "decimalPlaces": {"type": "max", "places": 1}}
PERCENT = {"type": "number-percent", "decimalPlaces": {"type": "max", "places": 1}}


def sql(name: str, p: str, g: str) -> str:
    text = (ROOT / "analysis" / f"{name}.sql").read_text().strip()
    return text.replace("${published}", p).replace("${gold}", g)


def datasets(p: str, g: str, ops: str) -> dict[str, str]:
    return {
        "totals": f"""select sum(cost_usd) as metered_usd, sum(tokens) as tokens,
            sum(case when token_direction = 'Input' then requests end) as requests,
            (select sum(difference_usd) from {p}.recon_invoice) as over_invoiced_usd,
            (select sum(held_usd) from {p}.replayed_day) as copied_usd,
            (select sum(failed_requests) / sum(requests) from {p}.fct_usage_hourly) as failure_rate
            from {p}.fct_charge""",
        "monthly": f"""select date_format(posting_month, 'yyyy-MM') as month, model,
            sum(cost_usd) as cost_usd from {p}.fct_charge group by 1, 2 order by 1""",
        "shares": f"""select concat(model, ' ', lower(token_direction)) as flow,
            stack(2, 'Share of tokens', double(share_of_tokens), 'Share of cost', double(share_of_cost))
            as (measure, share) from ({sql('q02_tokens_against_cost', p, g)})""",
        "turns": sql("q05_conversation_growth", p, g),
        "bridge": f"""select date_format(billing_month, 'yyyy-MM') as month,
            stack(3, 'Copied days', double(copied_days_usd),
            'Held or unreadable', double(held_usd + unreadable_usd),
            'Old price charged', double(old_price_usd)) as (cause, usd)
            from ({sql('q10_invoice_bridge', p, g)})""",
        "copied": f"""select usage_date, copy_of_date, copied_requests,
            round(held_usd, 2) as held_usd from {p}.replayed_day order by usage_date""",
        "gate": f"""select check_name, passed, measured, rule from {ops}.gate_history
            where run_at = (select max(run_at) from {ops}.gate_history)""",
        "held": sql("q13_held_usage", p, g),
        "teams": sql("q14_team_budget", p, g),
        "failures": f"""select date_trunc('WEEK', usage_date) as week,
            sum(failed_requests) / sum(requests) as failure_rate from {p}.fct_usage_hourly
            group by 1 order by 1""",
        "incidents": sql("q08_largest_incidents", p, g),
        "alerts": f"""select monitor, stack(3, 'Right', right_alerts, 'False', false_alerts,
            'Missed', missed) as (outcome, alerts) from ({sql('q09_spend_alerts', p, g)})""",
        "hours": f"""select hour(usage_hour) as local_hour, workload, sum(requests) as requests
            from {p}.fct_usage_hourly group by 1, 2 order by 1""",
    }


def query(dataset: str, fields: list[str]) -> list[dict]:
    return [{"name": "main_query", "query": {
        "datasetName": dataset, "disaggregated": True,
        "fields": [{"name": f, "expression": f"`{f}`"} for f in fields]}}]


def place(widget: dict, pos: tuple[int, int, int, int]) -> dict:
    return {"widget": widget, "position": dict(zip(("x", "y", "width", "height"), pos,
                                                   strict=True))}


def text(name: str, body: str, y: int, height: int = 1) -> dict:
    return place({"name": name, "multilineTextboxSpec": {"lines": [body]}}, (0, y, 6, height))


def counter(name: str, title: str, field: str, fmt: dict, x: int, y: int) -> dict:
    return place({"name": name, "queries": query("totals", [field]), "spec": {
        "version": 2, "widgetType": "counter", "frame": {"showTitle": True, "title": title},
        "encodings": {"value": {"fieldName": field, "displayName": title, "format": fmt}}}},
        (x, y, 2, 2))


def table(name: str, title: str, fields: list[str], pos: tuple[int, int, int, int]) -> dict:
    return place({"name": name, "queries": query(name, fields), "spec": {
        "version": 2, "widgetType": "table", "frame": {"showTitle": True, "title": title},
        "encodings": {"columns": [{"fieldName": f, "displayName": f.replace("_", " ")}
                                  for f in fields]}}}, pos)


def chart(name: str, kind: str, title: str, x: str, y: str, fmt: dict,
          pos: tuple[int, int, int, int], color: str = "", colors: dict | None = None,
          x_type: str = "categorical", grouped: bool = False) -> dict:
    fields = [x, y] + ([color] if color else [])
    enc: dict = {
        "x": {"fieldName": x, "scale": {"type": x_type}, "displayName": x.replace("_", " ")},
        "y": {"fieldName": y, "scale": {"type": "quantitative"}, "format": fmt,
              "displayName": y.replace("_", " ")}}
    spec: dict = {"version": 3, "widgetType": kind, "encodings": enc,
                  "frame": {"showTitle": True, "title": title}}
    if color:
        enc["color"] = {"fieldName": color, "displayName": color.replace("_", " "), "scale": {
            "type": "categorical",
            "mappings": [{"value": k, "color": v} for k, v in (colors or {}).items()]}}
    else:
        spec["mark"] = {"colors": [BLUE]}
    if grouped:
        spec["mark"] = {"layout": "group"}
    return place({"name": name, "queries": query(name, fields), "spec": spec}, pos)


def build(catalog: str, prefix: str) -> dict:
    p, g, ops = (f"{catalog}.{prefix}_{s}" for s in ("published", "gold", "ops"))
    models = {"gpt-4": BLUE, "gpt-3.5-turbo": ORANGE}
    spend = [
        text("note_spend", "Real request logs (BurstGPT) valued at published list prices. "
             "**Not what the operators paid.** The trace has no data for March to May 2024.", 0),
        counter("c_cost", "Metered cost", "metered_usd", USD, 0, 1),
        counter("c_requests", "Billed requests", "requests", COUNT, 2, 1),
        counter("c_tokens", "Billed tokens", "tokens", COUNT, 4, 1),
        chart("monthly", "bar", "Cost by billing month", "month", "cost_usd", USD,
              (0, 3, 3, 6), "model", models),
        chart("shares", "bar", "GPT-4 is a small share of tokens and most of the cost", "flow",
              "share", PERCENT, (3, 3, 3, 6), "measure",
              {"Share of tokens": ORANGE, "Share of cost": BLUE}, grouped=True),
        chart("turns", "line", "Average prompt size by turn of a chat", "turn", "average_input",
              COUNT, (0, 9, 6, 6), x_type="quantitative"),
    ]
    control = [
        text("note_control", "The invoice is generated, with two billing errors built in. The "
             "copied days are real and were found in the published source file.", 0),
        counter("c_over", "Invoice above metered cost", "over_invoiced_usd", USD, 0, 1),
        counter("c_copied", "Copied days held back", "copied_usd", USD, 2, 1),
        chart("bridge", "bar", "Why the invoice differs, by month", "month", "usd", USD,
              (0, 3, 6, 6), "cause", {"Copied days": BLUE, "Held or unreadable": ORANGE,
                                      "Old price charged": AQUA}),
        table("copied", "Days that repeat an earlier day second for second",
              ["usage_date", "copy_of_date", "copied_requests", "held_usd"], (0, 9, 3, 7)),
        table("held", "Received but not billed", ["reason", "requests", "known_value_usd"],
              (3, 9, 3, 7)),
        table("gate", "Latest publish gate", ["check_name", "passed", "measured", "rule"],
              (0, 16, 6, 5)),
        text("note_teams", "**Teams and budgets below are generated**, to show chargeback.", 21),
        table("teams", "September 2024 cost against budget",
              ["cost_center", "team", "monthly_budget_usd", "cost_usd", "over_budget_usd"],
              (0, 22, 6, 7)),
    ]
    reliability = [
        counter("c_failure", "Failed requests", "failure_rate", PERCENT, 0, 0),
        chart("failures", "line", "Weekly failure rate", "week", "failure_rate", PERCENT,
              (0, 2, 6, 6), x_type="temporal"),
        table("incidents", "Largest failure incidents",
              ["started_local", "minutes", "requests", "failed_requests", "failure_rate"],
              (0, 8, 6, 6)),
        chart("alerts", "bar", "Spend alerts: arrival time against event time", "monitor",
              "alerts", COUNT, (0, 14, 3, 6), "outcome",
              {"Right": BLUE, "False": ORANGE, "Missed": YELLOW}, grouped=True),
        chart("hours", "bar", "Requests by local hour", "local_hour", "requests", COUNT,
              (3, 14, 3, 6), "workload", {"api": BLUE, "chat": ORANGE}),
    ]
    return {"datasets": [{"name": n, "displayName": n, "queryLines": [q]}
                         for n, q in datasets(p, g, ops).items()],
            "pages": [{"name": "spend", "displayName": "Spend", "layout": spend},
                      {"name": "control", "displayName": "Billing control", "layout": control},
                      {"name": "reliability", "displayName": "Reliability",
                       "layout": reliability}]}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--catalog", default="workspace")
    ap.add_argument("--prefix", default="tokenledger")
    args = ap.parse_args()
    out = ROOT / "dashboards" / "tokenledger.lvdash.json"
    out.write_text(json.dumps(build(args.catalog, args.prefix), indent=1) + "\n")
    print(out.name)


if __name__ == "__main__":
    main()
