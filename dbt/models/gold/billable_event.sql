{{ config(materialized='table') }}
-- One row per event id with its billing decision and list-price value. Only BILLED rows are charged.
select u.event_id, u.event_time, u.usage_date, u.arrival_time, u.arrival_local, u.team,
       u.session_id, u.workload, u.model, u.input_tokens, u.output_tokens, u.latency_s, u.status,
       u.deliveries,
       coalesce(u.hold_reason, case when r.event_id is not null then 'REPLAYED_BLOCK' end,
                case when u.status = 'error' then 'FAILED_REQUEST' end, 'BILLED') as decision,
       {{ posting_month('u.usage_date', 'u.arrival_local') }} as posting_month,
       p.model_version, p.input_per_1m, p.output_per_1m,
       cast({{ usd('u.input_tokens', 'p.input_per_1m') }} + {{ usd('u.output_tokens', 'p.output_per_1m') }}
            as decimal(18, 9)) as list_value_usd
from {{ ref('usage_event') }} u
left join {{ ref('replayed_event') }} r on r.event_id = u.event_id
left join {{ ref('dim_price') }} p
  on p.model = u.model and u.usage_date >= p.effective_from and u.usage_date < p.effective_to
