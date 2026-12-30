-- One row per copied day held back from billing.
select r.usage_date, r.copy_of_date, max(r.requests_on_day) as requests_on_day,
       count(*) as copied_requests, cast(sum(b.list_value_usd) as decimal(18, 6)) as held_usd
from {{ ref('replayed_event') }} r join {{ ref('billable_event') }} b on b.event_id = r.event_id
group by r.usage_date, r.copy_of_date
