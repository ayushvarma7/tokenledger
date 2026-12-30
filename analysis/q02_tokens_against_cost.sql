-- Are the biggest token flows also the biggest costs?
select model, token_direction, sum(tokens) as tokens,
       round(sum(tokens) / sum(sum(tokens)) over (), 4) as share_of_tokens,
       round(sum(cost_usd), 2) as cost_usd,
       round(sum(cost_usd) / sum(sum(cost_usd)) over (), 4) as share_of_cost
from ${published}.fct_charge group by 1, 2 order by cost_usd desc
