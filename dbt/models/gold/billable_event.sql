{{ config(materialized='table') }}
-- One row per event id with its billing decision and list-price value. Only BILLED rows are charged.
-- credit_month is set when a reason to hold was found after the charge had been closed: the closed
-- month keeps its charge and an open month gets a credit (see fct_charge).
with decided as (
    select u.*, p.model_version, p.input_per_1m, p.output_per_1m,
           coalesce(u.hold_reason, case when p.model is null then 'UNKNOWN_MODEL' end,
                    case when r.event_id is not null then 'REPLAYED_BLOCK' end,
                    case when u.status = 'error' then 'FAILED_REQUEST' end, 'BILLED') as decision,
           case when u.hold_reason = 'CONFLICTING_PAYLOAD' then u.conflict_known_at
                when u.hold_reason is null then r.copy_known_at end as held_from,
           -- usage of a model with no price waits until the price is in the book
           {{ posting_month('u.usage_date', 'greatest(u.arrival_local, p.added_on)') }} as posting_month
    from {{ ref('usage_event') }} u
    left join {{ ref('replayed_event') }} r on r.event_id = u.event_id
    left join {{ ref('dim_price') }} p
      on p.model = u.model and u.usage_date >= p.effective_from and u.usage_date < p.effective_to
)
select event_id, event_time, usage_date, arrival_time, arrival_local, team, session_id, workload, model,
       input_tokens, output_tokens, latency_s, status, deliveries, decision, posting_month,
       case when decision in ('REPLAYED_BLOCK', 'CONFLICTING_PAYLOAD') and status = 'ok'
             and from_utc_timestamp(held_from, '{{ var("billing_timezone") }}')
                 >= add_months(posting_month, 1) + interval {{ var('close_days') }} days
            then cast(trunc(from_utc_timestamp(held_from, '{{ var("billing_timezone") }}'), 'MM') as date)
       end as credit_month,
       model_version, input_per_1m, output_per_1m,
       cast({{ usd('input_tokens', 'input_per_1m') }} + {{ usd('output_tokens', 'output_per_1m') }}
            as decimal(18, 9)) as list_value_usd
from decided
