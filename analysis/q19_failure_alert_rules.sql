-- Would a lower, slower failure alert have caught the July stretch? One row per rule, tested on every hour.
with h as (
    select usage_date, usage_hour, sum(requests) as requests, sum(failed_requests) as failed
    from ${published}.fct_usage_hourly group by 1, 2
), r as (
    select '1 over 20% for one hour' as rule, 0.2 as limit_rate union all
    select '2 over 10% for one hour', 0.1 union all
    select '3 over 5% for one hour', 0.05
)
select rule, count_if(fires) as hours_alerting, count(distinct case when fires then usage_date end) as days_alerting,
       round(sum(case when fires then failed end) / sum(failed), 4) as share_of_failures_caught,
       round(sum(case when fires and usage_date between '2024-07-01' and '2024-07-12' then failed end)
             / sum(case when usage_date between '2024-07-01' and '2024-07-12' then failed end), 4) as share_of_july_stretch_caught
from (select *, requests >= 100 and failed > limit_rate * requests as fires from h cross join r)
group by rule order by rule
