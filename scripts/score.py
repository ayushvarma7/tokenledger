"""Compare what the platform decided with the answer key of injected faults. Runs locally only."""
from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ingest"))

from common import KEY, connect, save
from warehouse import cursor, query

EXPECTED = {"truncated": "UNREADABLE", "missing_time": "MISSING_FIELD",
            "negative_tokens": "NEGATIVE_TOKENS", "unknown_model": "UNKNOWN_MODEL",
            "conflict": "CONFLICTING_PAYLOAD"}
QUERIES = {
    "held": "select event_id, decision from ${gold}.billable_event "
            "where decision not in ('BILLED', 'FAILED_REQUEST', 'REPLAYED_BLOCK')",
    "copied": "select event_id from ${silver}.replayed_event",
    "daily": "select usage_date, model, decision, count(*) as n, "
             "sum(input_tokens + output_tokens) as tokens from ${gold}.billable_event "
             "where decision in ('BILLED', 'FAILED_REQUEST') group by all",
    "repeats": "select count(*) as events, sum(deliveries) as messages, "
               "count_if(deliveries > 1) as repeated from ${silver}.usage_event",
    "late": "select count(*) as events from ${gold}.billable_event "
            "where decision = 'BILLED' and posting_month > trunc(usage_date, 'MM')",
    "credits": "select count(*) as requests, cast(sum(list_value_usd) as double) as usd "
               "from ${gold}.billable_event where credit_month is not null",
    # The same list prices applied with less care, to show what each control is worth.
    "naive": """
        select cast(sum(b.list_value_usd * b.deliveries) as double) as every_message_usd,
               cast(sum(b.list_value_usd) as double) as unique_ids_usd,
               cast(sum(case when b.decision = 'BILLED' then b.list_value_usd end) as double)
                   as ledger_usd
        from ${gold}.billable_event b
        where b.decision in ('BILLED', 'REPLAYED_BLOCK', 'CONFLICTING_PAYLOAD')""",
}


def fetch(item):
    with cursor() as cur:
        return item[0], query(cur, item[1])


def main() -> None:
    with ThreadPoolExecutor(6) as pool:
        got = dict(pool.map(fetch, QUERIES.items()))
    con = connect()
    for name, table in got.items():
        con.register(name, table)
    con.execute(f"create table key as select * from '{KEY}/answer_key.parquet'")
    rows = []
    for fault, reason in EXPECTED.items():
        tp, fp, fn = con.execute("""
            select count(*) filter (k.fault = $f and h.decision = $r),
                   count(*) filter (k.fault is distinct from $f and h.decision = $r),
                   count(*) filter (k.fault = $f and h.decision is distinct from $r)
            from key k full join held h using (event_id)""", {"f": fault, "r": reason}).fetchone()
        rows.append({"fault": fault, "held_as": reason, "correct": tp, "wrongly_held": fp,
                     "missed": fn})
    # Copied requests, from the source itself: same second, model, tokens and type on both days.
    con.execute("""
        create table sig as select event_id, event_time::date as d,
            row_number() over (partition by event_time, model, workload, status, input_tokens,
                               output_tokens order by event_id) as k,
            strftime(event_time, '%H%M%S') as s, model, workload, status, input_tokens,
            output_tokens from key;
        create table truth as select b.event_id from sig a join sig b
            using (s, model, workload, status, input_tokens, output_tokens, k)
            where (b.d between date '2024-01-08' and date '2024-01-11' and a.d = b.d - 7)
               or (b.d between date '2024-01-26' and date '2024-01-31' and a.d = b.d - 6)""")
    tp, fp, fn = con.execute("""
        select count(*) filter (t.event_id is not null and c.event_id is not null),
               count(*) filter (t.event_id is null), count(*) filter (c.event_id is null)
        from truth t full join copied c using (event_id)""").fetchone()
    # Copies not flagged: held for another reason, or billed because their twin was held.
    slipped = con.execute("""
        select count(*) filter (h.event_id is not null), count(*) filter (h.event_id is null),
               sum(case when h.event_id is null then (k.input_tokens
                   * (case k.model when 'gpt-4' then 30 else 1 end) + k.output_tokens
                   * (case k.model when 'gpt-4' then 60 else 2 end)) / 1e6 end)
        from truth t anti join copied c using (event_id) join key k using (event_id)
        left join held h using (event_id)""").fetchone()
    # What should be billed comes from the source and the answer key alone, never from the platform:
    # every request except damaged ones and copies. Differences are counted, not explained away.
    diff = con.execute("""
        with want as (select event_time::date as usage_date, model, count(*) as n,
                             sum(input_tokens + output_tokens) as tokens
                      from key anti join truth using (event_id)
                      where fault is null or not list_contains($damaged, fault) group by all),
             have as (select usage_date, model, sum(n) as n, sum(tokens) as tokens
                      from daily group by all)
        select count(*), count(*) filter (w.n is distinct from h.n
                                          or w.tokens is distinct from h.tokens),
               sum(abs(coalesce(w.n, 0) - coalesce(h.n, 0))), sum(w.n)
        from want w full join have h using (usage_date, model)""",
                       {"damaged": list(EXPECTED)}).fetchone()
    # Every delivery must be counted: the stream has one extra message per duplicate or conflict.
    sent_twice = con.execute("select count(*) from key where fault in ('duplicate', 'conflict')"
                             ).fetchone()[0]
    out = {"faults": rows, "copied_requests": {"correct": tp, "wrongly_held": fp, "missed": fn,
                               "missed_but_held_anyway": slipped[0],
                               "missed_and_billed": slipped[1],
                               "missed_and_billed_usd": round(slipped[2], 2)},
           "cost_by_method": got["naive"].to_pylist()[0],
           "day_model_groups": diff[0], "day_model_groups_that_differ": diff[1],
           "requests_that_differ": int(diff[2]), "requests_expected": int(diff[3]),
           "repeats_in_answer_key": sent_twice,
           "events_messages_repeated": got["repeats"].to_pylist()[0],
           "requests_posted_as_corrections": got["late"].to_pylist()[0]["events"],
           "charges_credited_later": got["credits"].to_pylist()[0]}
    save("scores.json", out)
    for k, v in out.items():
        print(k, v)


if __name__ == "__main__":
    main()
