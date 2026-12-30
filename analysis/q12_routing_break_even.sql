-- What would moving small GPT-4 API calls to GPT-3.5 save, and how wrong may it be before it loses money?
-- The trace has no answer quality, so this gives the break-even cost of one extra mistake, not a verdict.
-- gpt4_turbo_usd is the same calls at the GPT-4 Turbo price: the saving shrinks if they already used Turbo.
with small as (
    select e.*, p.input_per_1m as cheap_in, p.output_per_1m as cheap_out
    from ${gold}.billable_event e join ${published}.dim_price p
      on p.model = 'gpt-3.5-turbo' and e.usage_date >= p.effective_from and e.usage_date < p.effective_to
    where e.decision = 'BILLED' and e.model = 'gpt-4' and e.workload = 'api'
), sized as (
    select case when input_tokens <= 500 and output_tokens <= 50 then '1 small: up to 500 in, 50 out'
                when input_tokens <= 2000 and output_tokens <= 300 then '2 medium: up to 2000 in, 300 out'
                else '3 large' end as size, *,
           (input_tokens * cheap_in + output_tokens * cheap_out) / 1000000 as cheap_usd from small
)
select size, count(*) as requests, round(sum(list_value_usd), 2) as gpt4_usd, round(sum(cheap_usd), 2) as gpt35_usd,
       round(sum(input_tokens * 10 + output_tokens * 30) / 1000000, 2) as gpt4_turbo_usd,
       round(sum(list_value_usd) - sum(cheap_usd), 2) as saving_usd,
       round((sum(list_value_usd) - sum(cheap_usd)) / count(*), 5) as saving_per_request,
       round((sum(list_value_usd) - sum(cheap_usd)) / count(*) / 0.01, 2) as break_even_cost_per_mistake_at_1pct,
       round((sum(list_value_usd) - sum(cheap_usd)) / count(*) / 0.05, 2) as break_even_cost_per_mistake_at_5pct
from sized group by size order by size
