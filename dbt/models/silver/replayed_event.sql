{{ config(materialized='table') }}
-- Requests that repeat an earlier day second for second under new ids. Id checks cannot see them.
-- A day is held only when at least {{ var('replay_min_share') }} of the smaller day matches one for one.
with signed as (
    select event_id, usage_date,
           xxhash64(date_format(from_utc_timestamp(event_time, '{{ var("billing_timezone") }}'), 'HHmmss'),
                    model, workload, status, input_tokens, output_tokens,
                    row_number() over (partition by event_time, model, workload, status,
                                       input_tokens, output_tokens order by event_id)) as signature
    from {{ ref('usage_event') }} where hold_reason is null
),
per_day as (select usage_date, count(*) as requests from signed group by usage_date),
pairs as (
    select b.event_id, b.usage_date, a.usage_date as copy_of_date
    from signed a join signed b
      on a.signature = b.signature and b.usage_date > a.usage_date
     and datediff(b.usage_date, a.usage_date) <= 35
),
day_pairs as (
    select p.usage_date, p.copy_of_date, count(*) as matched
    from pairs p group by p.usage_date, p.copy_of_date
),
held_days as (
    select d.*, count_later.requests as requests
    from day_pairs d
    join per_day count_later on count_later.usage_date = d.usage_date
    join per_day count_earlier on count_earlier.usage_date = d.copy_of_date
    where d.matched >= {{ var('replay_min_share') }} * least(count_later.requests, count_earlier.requests)
      and least(count_later.requests, count_earlier.requests) >= {{ var('replay_min_requests') }}
)
select p.event_id, p.usage_date, p.copy_of_date, h.requests as requests_on_day, h.matched
from pairs p join held_days h on h.usage_date = p.usage_date and h.copy_of_date = p.copy_of_date
