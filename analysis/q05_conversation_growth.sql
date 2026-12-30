-- How does a chat turn change as the conversation gets longer? (June to September 2024)
-- full_history_share: share of turns whose prompt is at least as long as the previous prompt plus answer.
select least(turn, 15) as turn, count(*) as turns, round(avg(input_tokens), 0) as average_input,
       percentile_approx(input_tokens, 0.5) as median_input, round(avg(output_tokens), 0) as average_output,
       round(avg(list_value_usd), 6) as average_cost_usd,
       round(avg(case when previous_total_tokens is null then null
                      when input_tokens >= previous_total_tokens then 1.0 else 0.0 end), 4) as full_history_share
from ${published}.fct_session_turn group by 1 order by 1
