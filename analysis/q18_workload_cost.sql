-- Interactive chat or background API calls: where is the money, and what could a 50% batch price save at most?
-- Upper limit: it assumes every API call can wait up to 24 hours, which the trace cannot confirm.
select workload, model, round(sum(cost_usd), 2) as cost_usd,
       round(sum(cost_usd) / sum(sum(cost_usd)) over (), 4) as share_of_cost,
       round(case when workload = 'api' then 0.5 * sum(cost_usd) else 0 end, 2) as most_batch_could_save_usd
from ${published}.fct_charge group by 1, 2 order by cost_usd desc
