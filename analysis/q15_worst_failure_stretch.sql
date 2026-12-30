-- Long stretches of failure: days in a row with at least 10% failed, inside or outside incidents.
with d as (
    select usage_date, sum(requests) as requests, sum(failed_requests) as failed
    from ${published}.fct_usage_hourly group by 1
), bad as (
    select *, date_sub(usage_date, row_number() over (order by usage_date)) as run_key
    from d where failed >= 0.1 * requests and requests >= 1000
)
select min(usage_date) as first_day, max(usage_date) as last_day, count(*) as days, sum(requests) as requests,
       sum(failed) as failed_requests, round(sum(failed) / sum(requests), 4) as failure_rate,
       round(sum(failed) / (select sum(failed) from d), 4) as share_of_all_failures
from bad group by run_key order by failed_requests desc
