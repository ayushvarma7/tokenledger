-- Is a spend alert on arrival time worse than one on event time? Judged against hindsight.
-- flush windows: the first 10 minutes after weekly telemetry maintenance, when held events arrive.
with w as (
    select *, dayofweek(window_local) = 1 and date_format(window_local, 'HH:mm') in ('11:00', '11:05') as is_flush
    from ${published}.spend_alert
), v as (
    select 'arrival time' as monitor, arrival_alert as raised, actual_alert as real, is_flush from w
    union all select 'event time, 10 minute wait', event_alert, actual_alert, is_flush from w
)
select monitor, count_if(raised and real) as right_alerts, count_if(raised and not real) as false_alerts,
       count_if(not raised and real) as missed, count_if(raised and not real and is_flush) as false_after_maintenance,
       round(count_if(raised and real) / count_if(raised), 4) as precision,
       round(count_if(raised and real) / count_if(real), 4) as recall
from v group by monitor order by monitor
