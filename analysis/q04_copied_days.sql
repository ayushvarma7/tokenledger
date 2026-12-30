-- How much do the ten copied days inflate January 2024?
with copied as (select sum(copied_requests) as requests, sum(held_usd) as usd from ${published}.replayed_day),
jan as (select sum(case when token_direction = 'Input' then requests end) as requests, sum(cost_usd) as usd
        from ${published}.fct_charge where trunc(usage_date, 'MM') = date '2024-01-01')
select copied.requests as copied_requests, jan.requests as real_billed_requests, round(copied.usd, 2) as copied_usd,
       round(jan.usd, 2) as real_usd, round(copied.usd / jan.usd, 4) as overstatement
from copied, jan
