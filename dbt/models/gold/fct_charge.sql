-- One row per usage day, posting month, team, workload, price and token direction.
with long as (
    select usage_date, posting_month, team, workload, model, model_version,
           stack(2, 'Input', input_tokens, input_per_1m, 'Output', output_tokens, output_per_1m)
               as (token_direction, tokens, unit_price)
    from {{ ref('billable_event') }} where decision = 'BILLED'
)
select usage_date, posting_month, team, workload, model, model_version, token_direction,
       cast(unit_price as decimal(18, 6)) as list_unit_price_per_1m,
       count(*) as requests,
       cast(sum(tokens) as bigint) as tokens,
       {{ usd('sum(tokens)', 'unit_price') }} as cost_usd,
       case when posting_month > trunc(usage_date, 'MM') then 'Correction' end as charge_class
from long
group by usage_date, posting_month, team, workload, model, model_version, token_direction, unit_price
