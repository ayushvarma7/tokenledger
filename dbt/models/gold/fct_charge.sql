-- One row per usage day, posting month, team, workload, price, token direction and entry.
-- entry is Usage, or Credit when a closed charge is taken back in a later month.
with entries as (
    select *, posting_month as charge_month, 1 as direction, 'Usage' as entry
    from {{ ref('billable_event') }} where decision = 'BILLED' or credit_month is not null
    union all
    select *, credit_month, -1, 'Credit'
    from {{ ref('billable_event') }} where credit_month is not null
),
long as (
    select usage_date, charge_month, team, workload, model, model_version, direction, entry,
           stack(2, 'Input', input_tokens, input_per_1m, 'Output', output_tokens, output_per_1m)
               as (token_direction, tokens, unit_price)
    from entries
)
select usage_date, charge_month as posting_month, team, workload, model, model_version, token_direction,
       cast(unit_price as decimal(18, 6)) as list_unit_price_per_1m,
       cast(sum(direction) as bigint) as requests,
       cast(sum(direction * tokens) as bigint) as tokens,
       {{ usd('sum(direction * tokens)', 'unit_price') }} as cost_usd,
       case when charge_month > trunc(usage_date, 'MM') then 'Correction' end as charge_class, entry
from long
group by usage_date, charge_month, team, workload, model, model_version, token_direction, unit_price, entry
