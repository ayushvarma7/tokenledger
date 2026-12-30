-- What does usage cost each month, and which model drives it? By month of use.
select trunc(usage_date, 'MM') as usage_month, model,
       sum(case when token_direction = 'Input' then requests end) as requests,
       sum(tokens) as tokens, round(sum(cost_usd), 2) as cost_usd,
       round(sum(cost_usd) / sum(sum(cost_usd)) over (partition by trunc(usage_date, 'MM')), 4) as share_of_month
from ${published}.fct_charge group by 1, 2 order by 1, 2
