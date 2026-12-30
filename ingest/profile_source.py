"""Profile the published trace before any modelling and save the facts the design relies on."""
from __future__ import annotations

from common import connect, save, source_table


def main() -> None:
    con = connect()
    source_table(con)

    def rows(sql: str) -> list[dict]:
        return con.sql(sql).df().to_dict("records")

    out = {
        "files": rows("""
            select file_no, count(*) as requests, min(ts) // 86400 as first_day,
                   max(ts) // 86400 as last_day, count(session_id) as with_session,
                   count(distinct session_id) as sessions, count(latency_s) as with_latency,
                   sum((output_tokens = 0)::int) as zero_response,
                   sum((output_tokens = 0 and input_tokens = 0)::int) as zero_both,
                   sum(input_tokens) as input_tokens, sum(output_tokens) as output_tokens
            from source group by all order by 1"""),
        "models": rows("""
            select model, log_type, count(*) as requests, max(input_tokens) as max_input,
                   median(input_tokens) as median_input, median(output_tokens) as median_output
            from source group by all order by 1, 2"""),
    }
    # Same second of day, model, tokens and log type on two different days, matched one for one.
    con.execute("""
        create table sig as select ts // 86400 as d, ts % 86400 as s, model, input_tokens,
            output_tokens, log_type, row_number() over (partition by ts, model, input_tokens,
            output_tokens, log_type) as k from source""")
    out["copied_days"] = rows("""
        with n as (select d, count(*) as n from sig group by 1),
        hit as (select a.d as d1, b.d as d2, count(*) as matched from sig a join sig b
                using (s, model, input_tokens, output_tokens, log_type, k)
                where b.d > a.d and b.d - a.d <= 35 group by all)
        select d1 as earlier_day, d2 as later_day, matched, x.n as earlier_requests,
               y.n as later_requests, round(matched / least(x.n, y.n), 5) as share_matched
        from hit join n x on x.d = d1 join n y on y.d = d2
        where matched / least(x.n, y.n) > 0.5 order by 1""")
    out["next_highest_day_overlap"] = rows("""
        with n as (select d, count(*) as n from sig group by 1),
        hit as (select a.d as d1, b.d as d2, count(*) as matched from sig a join sig b
                using (s, model, input_tokens, output_tokens, log_type, k)
                where b.d > a.d and b.d - a.d <= 35 group by all)
        select max(matched / least(x.n, y.n)) as share from hit
        join n x on x.d = d1 join n y on y.d = d2
        where matched / least(x.n, y.n) <= 0.5 and least(x.n, y.n) >= 1000""")
    daily = rows("select strftime(date '2023-11-01' + d::int, '%Y-%m-%d') as day, "
                 "count(*) as requests from sig where d between 61 and 91 group by 1 order by 1")
    held = {r["later_day"]: r["matched"] for r in out["copied_days"]}
    save("daily_january.json", [{**r, "copied": held.get(61 + i, 0)}
                                for i, r in enumerate(daily)])
    out["copied_requests"] = sum(r["matched"] for r in out["copied_days"])
    save("profile.json", out)
    print(out["copied_requests"], "requests repeat an earlier day;",
          len(out["copied_days"]), "days;", out["next_highest_day_overlap"])


if __name__ == "__main__":
    main()
