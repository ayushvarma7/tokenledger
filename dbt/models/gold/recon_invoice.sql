-- Why the provider invoice differs from metered cost, by usage month, model and token direction.
-- Difference = copied days + usage held or unreadable + price. Whatever is left is unexplained.
with priced as (
    select usage_date, trunc(usage_date, 'MM') as billing_month, model, decision,
           stack(2, 'Input', input_tokens, input_per_1m, 'Output', output_tokens, output_per_1m)
               as (token_direction, tokens, unit_price)
    from {{ ref('billable_event') }} where decision in ('BILLED', 'REPLAYED_BLOCK')
),
metered as (
    select billing_month, model, token_direction,
           sum(case when decision = 'BILLED' then tokens else 0 end) as billed_tokens,
           sum(case when decision = 'BILLED' then {{ usd('tokens', 'unit_price') }} else 0 end) as billed_usd,
           sum(case when decision = 'REPLAYED_BLOCK' then tokens else 0 end) as copied_tokens,
           sum(case when decision = 'REPLAYED_BLOCK' then {{ usd('tokens', 'unit_price') }} else 0 end) as copied_usd
    from priced group by billing_month, model, token_direction
),
-- Gateway counters valued at the right price: what the usage is worth, however it arrived.
gateway as (
    select trunc(c.usage_date, 'MM') as billing_month, c.model, d.token_direction, sum(d.tokens) as tokens,
           sum({{ usd('d.tokens', 'd.unit_price') }}) as usd
    from {{ ref('stg_control_total') }} c
    join {{ ref('dim_price') }} p on p.model = c.model
     and c.usage_date >= p.effective_from and c.usage_date < p.effective_to
    lateral view stack(2, 'Input', c.input_tokens, p.input_per_1m, 'Output', c.output_tokens, p.output_per_1m)
        d as token_direction, tokens, unit_price
    group by 1, 2, 3
)
select i.invoice_id, i.billing_month, i.model, i.token_direction,
       i.amount_usd as invoice_usd, cast(m.billed_usd as decimal(18, 6)) as metered_usd,
       cast(i.amount_usd - m.billed_usd as decimal(18, 6)) as difference_usd,
       cast(m.copied_usd as decimal(18, 6)) as copied_days_usd,
       cast(g.usd - m.billed_usd - m.copied_usd as decimal(18, 6)) as held_or_unreadable_usd,
       cast(i.amount_usd - g.usd * (cast(i.tokens as double) / g.tokens) as decimal(18, 6)) as price_usd,
       cast(g.usd * (cast(i.tokens as double) / g.tokens) - g.usd as decimal(18, 6)) as unexplained_volume_usd,
       i.tokens as invoice_tokens, m.billed_tokens, m.copied_tokens
from {{ ref('stg_invoice') }} i
join metered m on m.billing_month = i.billing_month and m.model = i.model and m.token_direction = i.token_direction
join gateway g on g.billing_month = i.billing_month and g.model = i.model and g.token_direction = i.token_direction
