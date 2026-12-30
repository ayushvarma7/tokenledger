"""Write the provider invoice that metered usage is reconciled against.

The invoice is generated, but by a separate route: straight from the published CSV files, never
from the event stream or dbt. Two billing errors are built in, as a real invoice might have:
1. It bills everything in the source, including the ten copied days in January 2024.
2. It keeps charging the old GPT-3.5 price for the first 14 days after the 2024-02-01 cut.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ingest"))

from common import EVENTS, config, connect, source_table

STALE_DAYS = 14


def main() -> None:
    con = connect()
    source_table(con)
    con.execute(f"create table price as select * from '{ROOT}/dbt/seeds/price_book.csv'")
    con.execute(f"""
        create table used as
        select date '{config()['calendar']['day_zero']}' + (ts // 86400)::int as usage_date,
               case model when 'ChatGPT' then 'gpt-3.5-turbo' else 'gpt-4' end as model,
               sum(input_tokens) as input, sum(output_tokens) as output
        from source where output_tokens > 0 group by all""")
    con.execute(f"""
        copy (
            with long as (unpivot used on input, output into name token_direction value tokens),
            priced as (
                select l.*, case when l.token_direction = 'input' then p.input_per_1m
                                 else p.output_per_1m end as unit_price
                from long l join price p on p.model = l.model
                 -- the billed price date lags the real one for the stale window
                 and case when l.model = 'gpt-3.5-turbo' and l.usage_date >= date '2024-02-01'
                           and l.usage_date < date '2024-02-01' + {STALE_DAYS}
                          then date '2024-01-31' else l.usage_date end
                     between p.effective_from and p.effective_to - 1)
            select 'INV-' || strftime(usage_date, '%Y-%m') as invoice_id,
                   date_trunc('month', usage_date)::date as billing_month, model,
                   token_direction, sum(tokens)::bigint as tokens,
                   sum(tokens * unit_price::decimal(18, 6) / 1000000)::decimal(18, 6) as amount_usd
            from priced group by all order by 1, 3, 4)
        to '{EVENTS}/invoice.csv' (header)""")
    print(con.execute(f"select sum(amount_usd), count(*) from '{EVENTS}/invoice.csv'").fetchall())


if __name__ == "__main__":
    main()
