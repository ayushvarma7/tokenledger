-- Teams, cost centres and budgets are generated. The source has no user or team.
select team, cost_center, monthly_budget_usd from {{ ref('team') }}
