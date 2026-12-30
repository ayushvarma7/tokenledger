-- How much usage arrived after its month closed, and where was it posted?
select posting_month, trunc(usage_date, 'MM') as usage_month,
       sum(case when token_direction = 'Input' then requests end) as requests, round(sum(cost_usd), 2) as cost_usd
from ${published}.fct_charge where charge_class = 'Correction' group by 1, 2 order by 1, 2
