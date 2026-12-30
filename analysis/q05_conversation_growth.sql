-- How does the cost of a chat turn grow as the conversation gets longer? (June to September 2024)
-- history_share is an upper estimate: the part of the prompt no longer than the previous prompt plus answer.
select least(turn, 15) as turn, count(*) as turns, round(avg(input_tokens), 0) as average_input,
       percentile_approx(input_tokens, 0.5) as median_input, round(avg(output_tokens), 0) as average_output,
       round(avg(list_value_usd), 6) as average_cost_usd,
       round(sum(case when input_tokens >= previous_total_tokens then previous_total_tokens else 0 end)
             / sum(input_tokens), 4) as history_share
from ${published}.fct_session_turn group by 1 order by 1
