-- Cost per team against budget, September 2024. Teams and budgets are generated: a chargeback demonstration.
select t.cost_center, t.team, t.monthly_budget_usd, round(coalesce(sum(c.cost_usd), 0), 2) as cost_usd,
       round(coalesce(sum(c.cost_usd), 0) - t.monthly_budget_usd, 2) as over_budget_usd
from ${published}.dim_team t left join ${published}.fct_charge c
  on c.team = t.team and c.posting_month = date '2024-09-01'
group by all order by cost_usd desc
