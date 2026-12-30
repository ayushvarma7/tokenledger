-- Why did GPT-4 cost jump in September 2024: more calls or bigger calls?
select workload, trunc(usage_date, 'MM') as usage_month,
       sum(case when token_direction = 'Input' then requests end) as requests, round(sum(cost_usd), 2) as cost_usd,
       round(sum(case when token_direction = 'Input' then tokens end)
             / sum(case when token_direction = 'Input' then requests end), 0) as input_per_request,
       round(sum(case when token_direction = 'Output' then tokens end)
             / sum(case when token_direction = 'Input' then requests end), 0) as output_per_request
from ${published}.fct_charge where model = 'gpt-4' and usage_date >= '2024-07-01' group by 1, 2 order by 1, 2
