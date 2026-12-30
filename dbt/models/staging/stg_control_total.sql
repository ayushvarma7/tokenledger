{{ config(materialized='table') }}
-- Gateway counters per usage day and model, published separately from the events.
select cast(usage_date as date) as usage_date, model, cast(requests as bigint) as requests,
       cast(ok_requests as bigint) as ok_requests, cast(input_tokens as bigint) as input_tokens,
       cast(output_tokens as bigint) as output_tokens
from read_files('/Volumes/{{ var("catalog") }}/{{ var("prefix") }}_bronze/files/control/control_totals.csv',
                format => 'csv', header => true)
