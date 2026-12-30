-- Metered cost, requests and failures per local day. Feeds the forecast and the report.
select h.usage_date, round(sum(case when model = 'gpt-4' then cost_usd else 0 end), 2) as gpt4_usd,
       round(sum(case when model = 'gpt-3.5-turbo' then cost_usd else 0 end), 2) as gpt35_usd,
       sum(requests) as requests, sum(failed_requests) as failed_requests,
       max(case when r.usage_date is not null then 1 else 0 end) as copied_day
from ${published}.fct_usage_hourly h left join (select distinct usage_date from ${published}.replayed_day) r
     on r.usage_date = h.usage_date
group by h.usage_date order by h.usage_date
