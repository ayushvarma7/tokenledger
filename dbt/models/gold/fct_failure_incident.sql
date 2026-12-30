-- Runs of 5-minute windows where at least 20% of 50 or more requests failed.
with windows as (
    select window(event_time, '5 minutes').start as window_start, count(*) as requests,
           count_if(decision = 'FAILED_REQUEST') as failed
    from {{ ref('billable_event') }} where decision in ('BILLED', 'FAILED_REQUEST') group by 1
),
bad as (
    select *, case when window_start - lag(window_start) over (order by window_start) <= interval 15 minutes
                   then 0 else 1 end as is_new
    from windows where requests >= 50 and failed >= 0.2 * requests
),
numbered as (select *, sum(is_new) over (order by window_start) as incident_no from bad)
select incident_no,
       from_utc_timestamp(min(window_start), '{{ var("billing_timezone") }}') as started_local,
       timestampdiff(MINUTE, min(window_start), max(window_start)) + 5 as minutes,
       sum(requests) as requests, sum(failed) as failed_requests, sum(failed) / sum(requests) as failure_rate
from numbered group by incident_no
