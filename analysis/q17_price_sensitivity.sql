-- The trace says only "GPT-4". How much do the conclusions depend on which GPT-4 it was?
-- Calls above 8,192 tokens cannot have used the 8K model. Turbo price: 10 in, 30 out per 1M (November 2023).
with t as (
    select model, sum(input_tokens) as i, sum(output_tokens) as o, sum(list_value_usd) as usd,
           sum(case when input_tokens + output_tokens > 8192 then 1 else 0 end) as big_calls,
           sum(case when input_tokens + output_tokens > 8192 then list_value_usd else 0 end) as big_usd,
           sum(case when input_tokens + output_tokens > 8192
                    then (input_tokens * 10 + output_tokens * 30) / 1000000 else 0 end) as big_turbo_usd
    from ${gold}.billable_event where decision = 'BILLED' group by model
), v as (
    select max(case when model = 'gpt-4' then usd end) as g4, max(case when model <> 'gpt-4' then usd end) as g35,
           max(case when model = 'gpt-4' then (i * 10 + o * 30) / 1000000 end) as g4_turbo,
           max(case when model = 'gpt-4' then big_usd end) as big, max(case when model = 'gpt-4' then big_turbo_usd end) as big_turbo,
           max(case when model = 'gpt-4' then big_calls end) as calls from t
)
select stack(3, '1 all GPT-4 at the 8K price (used here)', round(double(g4), 2), '2 only calls above 8K tokens at Turbo price', round(double(g4 - big + big_turbo), 2),
             '3 all GPT-4 at Turbo price', round(double(g4_turbo), 2)) as (assumption, gpt4_usd),
       round(g35, 2) as gpt35_usd, calls as calls_above_8k from v
