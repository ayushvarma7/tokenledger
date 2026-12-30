-- Gateway counters against what was metered, per usage day and model, up to the last day received.
-- missing_usd is the list value of usage the gateway counted and we could not read or price.
with metered as (
    select usage_date, model, count(*) as requests,
           sum(case when status = 'ok' then input_tokens end) as input_tokens,
           sum(case when status = 'ok' then output_tokens end) as output_tokens
    from {{ ref('billable_event') }}
    where decision in ('BILLED', 'FAILED_REQUEST', 'REPLAYED_BLOCK', 'CONFLICTING_PAYLOAD')
    group by usage_date, model
)
select c.usage_date, c.model, c.requests as gateway_requests, coalesce(m.requests, 0) as metered_requests,
       c.requests - coalesce(m.requests, 0) as missing_requests,
       c.input_tokens + c.output_tokens as gateway_tokens,
       c.input_tokens + c.output_tokens - coalesce(m.input_tokens, 0) - coalesce(m.output_tokens, 0) as missing_tokens,
       cast({{ usd('c.input_tokens - coalesce(m.input_tokens, 0)', 'p.input_per_1m') }}
            + {{ usd('c.output_tokens - coalesce(m.output_tokens, 0)', 'p.output_per_1m') }}
            as decimal(18, 6)) as missing_usd
from {{ ref('stg_control_total') }} c
left join metered m on m.usage_date = c.usage_date and m.model = c.model
left join {{ ref('dim_price') }} p
  on p.model = c.model and c.usage_date >= p.effective_from and c.usage_date < p.effective_to
where c.usage_date <= (select max(usage_date) from {{ ref('usage_event') }} where hold_reason is null)
