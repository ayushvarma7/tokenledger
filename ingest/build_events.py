"""Turn the published trace into gateway events in arrival order, with known delivery faults.

Real: time, model, tokens, workload, session, latency and failures.
Generated: team, and every delivery fault. The answer key stays on this machine and is read
only by tests and scoring, never by the pipeline.
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from common import EVENTS, KEY, SOURCE, config, connect, save, source_table

TEAMS = [("search", 22), ("support-assistant", 17), ("research", 13), ("education", 11),
         ("content", 9), ("data-platform", 8), ("sales", 6), ("legal", 5), ("security", 4),
         ("finance", 3), ("hr", 1), ("sandbox", 1)]


def u(salt: str, seed: int, key: str = "event_id") -> str:
    """Uniform number in [0, 1), fixed by the event id, a salt and the seed."""
    return f"(hash({key} || '|{salt}|{seed}') / 18446744073709551616.0)"


def team_case(expr: str) -> str:
    total, upper, parts = sum(w for _, w in TEAMS), 0, []
    for name, weight in TEAMS:
        upper += weight
        parts.append(f"when {expr} < {upper / total} then '{name}'")
    return "case " + " ".join(parts) + f" else '{TEAMS[-1][0]}' end"


def build(source: Path, events: Path, key: Path) -> dict:
    cfg = config()
    seed, f, m = cfg["seed"], cfg["faults"], cfg["faults"]["maintenance"]
    offset = cfg["calendar"]["utc_offset_hours"]
    con = connect()
    source_table(con, source)
    for path in (events, key):
        shutil.rmtree(path, ignore_errors=True)
        path.mkdir(parents=True)

    edges, start = {}, 0.0
    for name in ("duplicate", "late", "after_close", "conflict", "truncated",
                 "negative_tokens", "unknown_model", "missing_time"):
        edges[name] = (start, start + f[name])
        start += f[name]
    fault = "case " + " ".join(
        f"when uf >= {a!r} and uf < {b!r} then '{n}'" for n, (a, b) in edges.items()) + " end"

    # Local wall-clock time is kept as a plain timestamp; the offset is added in the payload.
    con.execute(f"""
        create table base as
        select *, {fault} as fault from (
            select 'bg' || file_no || '-' || lpad(line_no::varchar, 7, '0') as event_id,
                   timestamp '{cfg['calendar']['day_zero']}' + to_seconds(ts) as t, ts,
                   session_id, latency_s, input_tokens, output_tokens,
                   case model when 'ChatGPT' then 'gpt-3.5-turbo' when 'GPT-4' then 'gpt-4' end
                       as model,
                   case log_type when 'API log' then 'api' else 'chat' end as workload,
                   case when output_tokens = 0 then 'error' else 'ok' end as status,
                   {u('fault', seed)} as uf, {u('delay', seed)} as ud, {u('lag', seed)} as ul
            from source)""")
    # Team is generated. Requests in one session, or in one hour of one workload, share a team.
    group = "coalesce(session_id, workload || model || (ts // 3600)::varchar)"
    con.execute(f"""
        create table teamed as select *, case when {u('none', seed)} < {cfg['unallocated_share']}
            then null else {team_case(u('team', seed, group))} end as team from base""")

    hold = (f"isodow(t) = {m['weekday']} and hour(t) = {m['start_hour']} "
            f"and minute(t) < {m['minutes']}")
    con.execute(f"""
        create table sent as select *,
            case when fault = 'late' then t + to_seconds(60 + 172740 * ud * ud)
                 when fault = 'after_close' then t + to_seconds(432000 + 1728000 * ud)
                 when {hold} then date_trunc('hour', t) + to_minutes({m['minutes']})
                                  + to_seconds({m['flush_seconds']} * ul)
                 else t + to_milliseconds((200 + 4800 * ul * ul)::bigint) end as arrival,
            {hold} and fault is distinct from 'late' and fault is distinct from 'after_close'
                as held from teamed""")

    def payload(output: str = "output_tokens") -> str:
        zone = f"+{offset:02d}:00"
        return f"""
        '{{"event_id":"' || event_id || '","schema_version":' ||
        case when t >= timestamp '{cfg['schema_v2_from']}' then '2' else '1' end ||
        case when fault = 'missing_time' then ''
             else ',"event_time":"' || strftime(t, '%Y-%m-%dT%H:%M:%S{zone}') || '"' end ||
        ',"team":' || coalesce('"' || team || '"', 'null') ||
        ',"session_id":' || coalesce('"' || session_id || '"', 'null') ||
        ',"workload":"' || workload || '","model":"' ||
        case when fault = 'unknown_model' then 'gpt-4-test' else model end ||
        '","input_tokens":' ||
        case when fault = 'negative_tokens' then -1 - input_tokens else input_tokens end ||
        ',"output_tokens":' || ({output}) ||
        ',"latency_s":' || coalesce(latency_s::integer::varchar, 'null') ||
        ',"status":"' || status || '"' ||
        case when t >= timestamp '{cfg['schema_v2_from']}'
             then ',"gateway_version":"2.1"' else '' end || '}}'"""

    con.execute(f"""
        create table messages as
        select event_id, arrival, case when fault = 'truncated'
               then left(p, (length(p) * (0.3 + 0.5 * ud))::integer) else p end as payload
        from (select *, {payload()} as p from sent)
        union all
        select event_id, arrival + to_seconds(1 + 259199 * pow(ud, 4)), {payload()}
        from sent where fault = 'duplicate'
        union all
        select event_id, arrival + to_seconds(30 + 3600 * ud), {payload('output_tokens + 7')}
        from sent where fault = 'conflict'""")

    waves, low = [], "2000-01-01"
    for number, high in enumerate(cfg["waves"], 1):
        con.execute(f"""
            copy (select event_id, epoch_ms(arrival - interval {offset} hour) as arrival_ms,
                         payload from messages
                  where arrival >= timestamp '{low}' and arrival < timestamp '{high}'
                  order by arrival, event_id, payload)
            to '{events}/wave_{number}.parquet' (format parquet, compression zstd)""")
        waves.append(con.execute(f"select count(*) from '{events}/wave_{number}.parquet'")
                     .fetchone()[0])
        low = high

    # Gateway counters (tokens of successful requests), known without the event stream.
    con.execute(f"""
        copy (select t::date as usage_date, model, count(*) as requests,
                     sum((status = 'ok')::int) as ok_requests,
                     sum(input_tokens) filter (status = 'ok')::bigint as input_tokens,
                     sum(output_tokens) filter (status = 'ok')::bigint as output_tokens
              from sent group by all order by 1, 2)
        to '{events}/control_totals.csv' (header)""")
    con.execute(f"""
        copy (select event_id, t as event_time, arrival, fault, held, model, workload, status,
                     input_tokens, output_tokens from sent)
        to '{key}/answer_key.parquet' (format parquet, compression zstd)""")
    faults = dict(con.execute("select fault, count(*) from sent where fault is not null "
                          "group by 1 order by 1").fetchall())
    total = con.execute("select count(*) from sent").fetchone()[0]
    return {"requests": total, "messages": sum(waves), "messages_by_wave": waves,
            "faults": faults,
            "held_by_maintenance": con.execute("select sum(held::int) from sent").fetchone()[0],
            "maintenance_windows": con.execute(
                "select count(distinct t::date) from sent where held").fetchone()[0]}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", type=Path, default=SOURCE)
    ap.add_argument("--events", type=Path, default=EVENTS)
    ap.add_argument("--key", type=Path, default=KEY)
    ap.add_argument("--no-save", action="store_true")
    args = ap.parse_args()
    summary = build(args.source, args.events, args.key)
    if not args.no_save:
        save("event_build.json", summary)
    print(summary)


if __name__ == "__main__":
    main()
