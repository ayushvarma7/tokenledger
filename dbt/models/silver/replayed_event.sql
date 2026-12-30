{{ config(materialized='table') }}
-- Requests that repeat an earlier day second for second under new ids. Id checks cannot see them.
-- A day is held only when at least {{ var('replay_min_share') }} of the smaller day matches one for one.
-- copy_known_at is when the evidence was complete: both twins and enough of the day had arrived.
with signed as (
    -- A conflicting event still shows that its day happened, so it can be an original.
    select event_id, usage_date, arrival_time, hold_reason is null as usable,
           xxhash64(date_format(from_utc_timestamp(event_time, '{{ var("billing_timezone") }}'), 'HHmmss'),
                    model, workload, status, input_tokens, output_tokens,
                    row_number() over (partition by event_time, model, workload, status,
                                       input_tokens, output_tokens order by arrival_time, event_id)) as signature
    from {{ ref('usage_event') }} where hold_reason is null or hold_reason = 'CONFLICTING_PAYLOAD'
),
per_day as (select usage_date, count(*) as requests from signed group by usage_date),
pairs as (
    select b.event_id, b.usage_date, a.usage_date as copy_of_date, b.usable,
           greatest(a.arrival_time, b.arrival_time) as pair_known_at
    from signed a join signed b
      on a.signature = b.signature and b.usage_date > a.usage_date
     and datediff(b.usage_date, a.usage_date) <= 35
),
ranked as (
    select p.*, l.requests as requests_on_day,
           ceil({{ var('replay_min_share') }} * least(l.requests, e.requests)) as needed,
           row_number() over (partition by p.usage_date, p.copy_of_date
                              order by p.pair_known_at, p.event_id) as nth,
           count(*) over (partition by p.usage_date, p.copy_of_date) as matched
    from pairs p
    join per_day l on l.usage_date = p.usage_date
    join per_day e on e.usage_date = p.copy_of_date
    where least(l.requests, e.requests) >= {{ var('replay_min_requests') }}
),
held as (
    select *, greatest(pair_known_at, max(case when nth = needed then pair_known_at end)
                           over (partition by usage_date, copy_of_date)) as copy_known_at
    from ranked where matched >= needed
)
-- A day copied more than once is a copy of the earliest one.
select event_id, usage_date, copy_of_date, requests_on_day, matched, copy_known_at
from held where usable
qualify row_number() over (partition by event_id order by copy_of_date) = 1
