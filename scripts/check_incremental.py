"""Three incremental loads must give the same events as one full rebuild.

Compiles usage_event as a full refresh, runs that SELECT, and compares every row both ways.
Nothing is written to the warehouse.
"""
from __future__ import annotations

import sys

from dbt_run import run
from warehouse import ROOT, cursor, query

sys.path.insert(0, str(ROOT / "ingest"))

from common import save

COLUMNS = ("event_id, event_time, usage_date, arrival_time, team, session_id, workload, model, "
           "input_tokens, output_tokens, latency_s, status, deliveries, hold_reason")


def main() -> None:
    if run(["compile", "--full-refresh", "--select", "usage_event", "--quiet"]):
        raise SystemExit("dbt compile failed")
    path = "dbt/target/compiled/tokenledger/models/silver/usage_event.sql"
    full = (ROOT / path).read_text()
    if "max(last_loaded_at)" in full:
        raise SystemExit("compiled as incremental, not as a full refresh")
    with cursor() as cur:
        got = query(cur, f"""
            with rebuilt as (select xxhash64({COLUMNS}) as h from ({full})),
                 kept as (select xxhash64({COLUMNS}) as h from ${{silver}}.usage_event)
            select (select count(*) from rebuilt) as rebuilt_rows,
                   (select count(*) from kept) as incremental_rows,
                   (select count(*) from (select h from rebuilt except all select h from kept))
                       as only_in_rebuild,
                   (select count(*) from (select h from kept except all select h from rebuilt))
                       as only_in_incremental""").to_pylist()[0]
        loads = query(cur, "select count(distinct loaded_at) as n from ${bronze}.usage_raw")
    out = {**got, "bronze_batches": loads.to_pylist()[0]["n"],
           "same": got["only_in_rebuild"] == got["only_in_incremental"] == 0}
    save("incremental_check.json", out)
    print(out)


if __name__ == "__main__":
    main()
