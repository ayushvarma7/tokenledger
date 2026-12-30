-- One row per local hour, workload and model. Copied days are left out; failures are counted.
select date_trunc('HOUR', from_utc_timestamp(event_time, '{{ var("billing_timezone") }}')) as usage_hour,
       usage_date, workload, model, count(*) as requests,
       count_if(decision = 'FAILED_REQUEST') as failed_requests,
       sum(input_tokens) as input_tokens, sum(output_tokens) as output_tokens,
       cast(sum(case when decision = 'BILLED' then list_value_usd else 0 end) as decimal(18, 6)) as cost_usd
from {{ ref('billable_event') }} where decision in ('BILLED', 'FAILED_REQUEST')
group by 1, 2, 3, 4
