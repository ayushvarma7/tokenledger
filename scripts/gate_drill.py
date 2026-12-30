"""Prove that each publish rule can fail: run the gate on real data, damaging one thing at a time.

Read only. Damage is a subquery put in place of a table name; no table is changed.
"""
from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor

from dbt_run import run
from warehouse import CATALOG, PREFIX, ROOT, cursor, query

sys.path.insert(0, str(ROOT / "ingest"))

from common import save

MODELS = ROOT / "dbt" / "target" / "compiled" / "tokenledger" / "models" / "gold"
MESSAGES = f"`{CATALOG}`.`{PREFIX}_silver`.`stg_usage_message`"
EVENTS = f"`{CATALOG}`.`{PREFIX}_gold`.`billable_event`"
CHARGES = f"`{CATALOG}`.`{PREFIX}_gold`.`fct_charge`"
INVOICE = f"`{CATALOG}`.`{PREFIX}_silver`.`stg_invoice`"
CONTROL = f"`{CATALOG}`.`{PREFIX}_gold`.`recon_control_total`"
BRIDGE = f"`{CATALOG}`.`{PREFIX}_gold`.`recon_invoice`"
COPY = "select * from {t}"
ONE = "kafka_partition = 2 and kafka_offset = 1000"

# name: (table, damaged version, rules that must fail)
DAMAGE = {
    "nothing damaged": (MESSAGES, COPY, set()),
    "one message lost": (MESSAGES, COPY + f" where not ({ONE})",
                         {"every_kafka_offset_once"}),
    "one message stored twice": (
        MESSAGES, COPY + " union all select * from {t} where " + ONE,
        {"every_kafka_offset_once"}),
    "one partition absent": (MESSAGES, COPY + " where kafka_partition <> 5",
                             {"every_kafka_offset_once"}),
    "one event counted twice": (
        EVENTS, COPY + " union all (select * from {t} where usage_date = '2024-02-10' "
        "and decision = 'BILLED' limit 1)", {"no_day_over_counted", "charges_equal_events"}),
    "a December day missing": (
        EVENTS, COPY + " where not (usage_date <=> date'2023-12-14')",
        {"closed_months_complete", "charges_equal_events", "no_day_missing_value"}),
    "a renamed model leaves one day of GPT-4 unpriced": (
        EVENTS, "select * except (decision), case when usage_date = '2024-09-01' and "
        "model = 'gpt-4' then 'UNKNOWN_MODEL' else decision end as decision from {t}",
        {"no_day_missing_value", "charges_equal_events"}),
    "one charge off by a millionth of a dollar": (
        CHARGES, "select * except (cost_usd), cost_usd + case when row_number() over "
        "(order by usage_date desc, cost_usd desc) = 1 then 0.000001 else 0 end as cost_usd "
        "from {t}",
        {"charges_equal_events"}),
    "invoice bills 1% too many tokens on one line": (
        INVOICE, "select * except (tokens, amount_usd), "
        "case when n = 1 then cast(tokens * 1.01 as bigint) else tokens end as tokens, "
        "case when n = 1 then amount_usd * 1.01 else amount_usd end as amount_usd "
        "from (select *, row_number() over (order by amount_usd desc) as n from {t})",
        {"invoice_explained"}),
    "invoice uses a price that never existed": (
        INVOICE, "select * except (amount_usd), case when billing_month = '2024-09-01' "
        "and model = 'gpt-4' then amount_usd * 1.1 else amount_usd end as amount_usd from {t}",
        {"invoice_explained"}),
    "invoice bills a model nobody used": (
        INVOICE, COPY + " union all select 'INV-X', date'2024-08-01', 'gpt-4-32k', 'Input', "
        "1000, cast(0.06 as decimal(18, 6))", {"invoice_explained"}),
    "a closed month moved by one cent": (
        CHARGES, "select * except (cost_usd), cost_usd + case when row_number() over "
        "(order by posting_month, cost_usd desc) = 1 then 0.01 else 0 end as cost_usd from {t}",
        {"charges_equal_events", "closed_months_not_restated"}),
    "a closed month vanished": (CHARGES, COPY + " where posting_month <> '2023-12-01'",
                                {"charges_equal_events", "closed_months_not_restated"}),
}


def damaged_gate(table: str, version: str) -> str:
    """The gate query with its two reconciliation models written inline, then one table damaged."""
    text = (MODELS / "gate_check.sql").read_text()
    for name, file in ((CONTROL, "recon_control_total"), (BRIDGE, "recon_invoice")):
        text = text.replace(name, f"(\n{(MODELS / f'{file}.sql').read_text()}\n)")
    if table not in text:
        raise SystemExit(f"{table} is not read by the gate")
    return text.replace(table, f"({version.format(t=table)})")


def check(item: tuple[str, tuple[str, str, set[str]]]) -> dict:
    name, (table, version, expected) = item
    with cursor() as cur:
        rows = query(cur, damaged_gate(table, version)).to_pylist()
    failed = {r["check_name"] for r in rows if not r["passed"]}
    return {"damage": name, "rules_checked": len(rows), "expected_to_fail": sorted(expected),
            "failed": sorted(failed), "as_expected": failed == expected,
            "publish_blocked": bool(failed)}


def main() -> None:
    if run(["compile", "--select", "gate_check", "recon_control_total", "recon_invoice"]):
        raise SystemExit("dbt compile failed")
    with ThreadPoolExecutor(6) as pool:
        out = list(pool.map(check, DAMAGE.items()))
    for r in out:
        print("OK  " if r["as_expected"] else "LOOK", r["damage"], "->", r["failed"])
    save("gate_drill.json", out)
    if not all(r["as_expected"] for r in out):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
