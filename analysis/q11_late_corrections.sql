-- What was posted after its usage month closed: late usage, and credits for charges found wrong later?
select posting_month, trunc(usage_date, 'MM') as usage_month, entry,
       sum(case when token_direction = 'Input' then requests end) as requests, round(sum(cost_usd), 2) as cost_usd
from ${published}.fct_charge where charge_class = 'Correction' group by 1, 2, 3 order by 1, 2, 3
