-- Gateway counters against what was metered, per usage day and model, up to the last day received.
with metered as (
    select usage_date, model, count(*) as requests,
           sum(case when status = 'ok' then input_tokens + output_tokens else 0 end) as tokens
    from {{ ref('billable_event') }}
    where decision in ('BILLED', 'FAILED_REQUEST', 'REPLAYED_BLOCK', 'CONFLICTING_PAYLOAD')
    group by usage_date, model
)
select c.usage_date, c.model, c.requests as gateway_requests, coalesce(m.requests, 0) as metered_requests,
       c.requests - coalesce(m.requests, 0) as missing_requests,
       c.input_tokens + c.output_tokens as gateway_tokens,
       c.input_tokens + c.output_tokens - coalesce(m.tokens, 0) as missing_tokens
from {{ ref('stg_control_total') }} c
left join metered m on m.usage_date = c.usage_date and m.model = c.model
where c.usage_date <= (select max(usage_date) from {{ ref('usage_event') }} where hold_reason is null)
