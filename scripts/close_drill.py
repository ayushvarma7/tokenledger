"""Prove that a closed month never moves: rebuild each month from what had arrived when it closed.

For every month, the whole ledger is recomputed from messages that arrived before the close and the
month's charges are compared with the final ledger. Read only: the models run as one query.
Messages from 70 days before the month are enough, as copies are looked for 35 days back. If the
window were too short, rows would differ and the drill would fail.
"""
from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from dbt_run import run
from warehouse import CATALOG, PREFIX, ROOT, cursor, query

sys.path.insert(0, str(ROOT / "ingest"))

from common import save

MODELS = ROOT / "dbt" / "target" / "compiled" / "tokenledger" / "models"
MONTHS = [date(2023, 11, 1), date(2023, 12, 1), date(2024, 1, 1), date(2024, 2, 1),
          date(2024, 6, 1), date(2024, 7, 1), date(2024, 8, 1), date(2024, 9, 1)]
CLOSE_DAYS, HISTORY_DAYS = 3, 70


def ledger(first: date, cutoff: str) -> str:
    def name(layer: str, table: str) -> str:
        return f"`{CATALOG}`.`{PREFIX}_{layer}`.`{table}`"

    def model(path: str) -> str:
        return (MODELS / f"{path}.sql").read_text()

    messages = name("silver", "stg_usage_message")
    events = model("silver/usage_event").replace(
        messages, f"(select * from {messages} where arrival_time >= '{first}' "
                  f"and arrival_time < timestamp'{cutoff}')")
    copies = model("silver/replayed_event").replace(name("silver", "usage_event"), "events_asof")
    billable = (model("gold/billable_event").replace(name("silver", "usage_event"), "events_asof")
                .replace(name("silver", "replayed_event"), "copies_asof"))
    charges = model("gold/fct_charge").replace(name("gold", "billable_event"), "billable_asof")
    return (f"with events_asof as ({events}\n), copies_asof as ({copies}\n), "
            f"billable_asof as ({billable}\n), charges_asof as ({charges}\n)")


def check(month: date) -> dict:
    closes = (month + timedelta(days=32)).replace(day=1) + timedelta(days=CLOSE_DAYS)
    keys = ("usage_date, posting_month, team, workload, model, model_version, token_direction, "
            "requests, tokens, cost_usd, entry")
    with cursor() as cur:
        got = query(cur, f"""
            {ledger(month - timedelta(days=HISTORY_DAYS), f'{closes} 00:00:00+08:00')},
            then_ as (select {keys} from charges_asof where posting_month = date'{month}'),
            now_ as (select {keys} from ${{gold}}.fct_charge where posting_month = date'{month}')
            select (select cast(sum(cost_usd) as string) from then_) as at_close_usd,
                   (select cast(sum(cost_usd) as string) from now_) as final_usd,
                   (select count(*) from now_) as rows,
                   (select count(*) from (select * from then_ except all select * from now_))
                 + (select count(*) from (select * from now_ except all select * from then_))
                       as rows_that_differ""").to_pylist()[0]
    return {"month": str(month), "closed_on": str(closes), **got}


def main() -> None:
    if run(["compile", "--full-refresh", "--quiet", "--select", "usage_event", "replayed_event",
            "billable_event", "fct_charge"]):
        raise SystemExit("dbt compile failed")
    with ThreadPoolExecutor(4) as pool:
        out = list(pool.map(check, MONTHS))
    for r in out:
        print(r)
    save("close_drill.json", out)
    if any(r["rows_that_differ"] for r in out):
        raise SystemExit("a closed month moved")


if __name__ == "__main__":
    main()
