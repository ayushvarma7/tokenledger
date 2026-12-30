-- Why did cost change from one month to the next: price, volume or mix?
-- volume: same mix and price, more tokens. mix: shift between models and directions at old prices.
-- June has 18 days of data, so the July row is not like for like and part of its volume is coverage.
-- February to June 2024 is skipped because the trace has no data in between.
with m as (
    select trunc(usage_date, 'MM') as usage_month, model, token_direction, cast(sum(tokens) as double) as q,
           cast(sum(cost_usd) as double) / sum(tokens) as p
    from ${published}.fct_charge group by 1, 2, 3
), pairs as (
    select b.usage_month, b.model, b.token_direction, a.q as q0, a.p as p0, b.q as q1, b.p as p1,
           sum(a.q) over (partition by b.usage_month) as total0, sum(b.q) over (partition by b.usage_month) as total1
    from m b join m a on a.usage_month = add_months(b.usage_month, -1) and a.model = b.model
     and a.token_direction = b.token_direction
)
select usage_month, round(sum(p0 * q0), 2) as previous_usd,
       round(sum(p0 * q0 * (total1 / total0 - 1)), 2) as volume_usd,
       round(sum(p0 * (q1 - q0 * total1 / total0)), 2) as mix_usd,
       round(sum((p1 - p0) * q1), 2) as price_usd, round(sum(p1 * q1), 2) as current_usd
from pairs group by usage_month order by usage_month
