-- How often do requests fail, and are failures spread out or bunched?
with h as (select trunc(usage_date, 'MM') as usage_month, sum(requests) as requests, sum(failed_requests) as failed
           from ${published}.fct_usage_hourly group by 1),
i as (select trunc(started_local, 'MM') as usage_month, count(*) as incidents, sum(failed_requests) as failed_in_incidents,
             sum(minutes) as incident_minutes from ${published}.fct_failure_incident group by 1)
select h.usage_month, requests, failed, round(failed / requests, 4) as failure_rate,
       coalesce(incidents, 0) as incidents, round(coalesce(failed_in_incidents, 0) / failed, 4) as share_in_incidents,
       coalesce(incident_minutes, 0) as incident_minutes
from h left join i using (usage_month) order by 1
