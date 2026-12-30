-- Why the provider invoice differs from metered cost, by usage month, model and token direction.
-- Only closed months are compared. Each cause is measured on its own; the rest is unexplained:
--   copied_days_usd  usage on days that repeat an earlier day
--   held_usd         conflicting copies, valued at their first payload
--   unreadable_usd   counted by the gateway, received damaged (limited by the gate per day and model)
--   old_price_usd    the difference equals charging the previous price for the first N days after a change
with latest as (select max(arrival_local) as seen_until from {{ ref('billable_event') }}),
priced as (
    select trunc(usage_date, 'MM') as billing_month, model, decision,
           stack(2, 'Input', input_tokens, input_per_1m, 'Output', output_tokens, output_per_1m)
               as (token_direction, tokens, unit_price)
    from {{ ref('billable_event') }}
    where decision in ('BILLED', 'REPLAYED_BLOCK', 'CONFLICTING_PAYLOAD') and status = 'ok'
),
metered as (
    select billing_month, model, token_direction,
           {% for name, decision in [('billed', 'BILLED'), ('copied', 'REPLAYED_BLOCK'), ('held', 'CONFLICTING_PAYLOAD')] -%}
           sum(case when decision = '{{ decision }}' then tokens else 0 end) as {{ name }}_tokens,
           sum(case when decision = '{{ decision }}' then {{ usd('tokens', 'unit_price') }} else 0 end) as {{ name }}_usd{{ ',' if not loop.last }}
           {% endfor %}
    from priced group by billing_month, model, token_direction
),
prices as (
    select *, lag(input_per_1m) over (partition by model order by effective_from) as old_input,
           lag(output_per_1m) over (partition by model order by effective_from) as old_output
    from {{ ref('dim_price') }}
),
-- Gateway counters per day at the right price, and at the price before the latest change.
gateway_day as (
    select c.usage_date, trunc(c.usage_date, 'MM') as billing_month, c.model, p.effective_from,
           stack(2, 'Input', c.input_tokens, p.input_per_1m, p.old_input,
                    'Output', c.output_tokens, p.output_per_1m, p.old_output)
               as (token_direction, tokens, unit_price, old_price)
    from {{ ref('stg_control_total') }} c
    join prices p on p.model = c.model
     and c.usage_date >= p.effective_from and c.usage_date < p.effective_to
),
gateway as (
    select billing_month, model, token_direction, sum(tokens) as tokens,
           sum({{ usd('tokens', 'unit_price') }}) as usd
    from gateway_day group by billing_month, model, token_direction
),
stale as (
    select usage_date as old_price_until, billing_month, model, token_direction,
           sum({{ usd('tokens', 'old_price') }} - {{ usd('tokens', 'unit_price') }}) over
               (partition by billing_month, model, token_direction, effective_from order by usage_date) as stale_usd
    from gateway_day where old_price is not null and effective_from >= billing_month
),
matched as (
    select i.*, coalesce(m.billed_usd, 0) as billed_usd, coalesce(m.copied_usd, 0) as copied_usd,
           coalesce(m.held_usd, 0) as held_usd, m.billed_tokens, m.copied_tokens,
           coalesce(g.usd, 0) as gateway_usd, coalesce(g.tokens, 0) as gateway_tokens,
           s.stale_usd, s.old_price_until
    from {{ ref('stg_invoice') }} i cross join latest
    left join metered m on m.billing_month = i.billing_month and m.model = i.model and m.token_direction = i.token_direction
    left join gateway g on g.billing_month = i.billing_month and g.model = i.model and g.token_direction = i.token_direction
    left join stale s on s.billing_month = i.billing_month and s.model = i.model and s.token_direction = i.token_direction
     and i.tokens = g.tokens and s.stale_usd <> 0 and abs(i.amount_usd - g.usd - s.stale_usd) <= 0.001
    where add_months(i.billing_month, 1) + interval {{ var('close_days') }} days <= seen_until
    qualify row_number() over (partition by i.billing_month, i.model, i.token_direction order by s.old_price_until) = 1
)
select invoice_id, billing_month, model, token_direction,
       amount_usd as invoice_usd, cast(billed_usd as decimal(18, 6)) as metered_usd,
       cast(amount_usd - billed_usd as decimal(18, 6)) as difference_usd,
       cast(copied_usd as decimal(18, 6)) as copied_days_usd,
       cast(held_usd as decimal(18, 6)) as held_usd,
       cast(gateway_usd - billed_usd - copied_usd - held_usd as decimal(18, 6)) as unreadable_usd,
       cast(coalesce(stale_usd, 0) as decimal(18, 6)) as old_price_usd, old_price_until,
       cast(amount_usd - gateway_usd - coalesce(stale_usd, 0) as decimal(18, 6)) as unexplained_usd,
       tokens as invoice_tokens, gateway_tokens, billed_tokens, copied_tokens
from matched
