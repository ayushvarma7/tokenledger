{{ config(materialized='table') }}
select invoice_id, cast(billing_month as date) as billing_month, model,
       initcap(token_direction) as token_direction, cast(tokens as bigint) as tokens,
       cast(amount_usd as decimal(18, 6)) as amount_usd
from read_files('/Volumes/{{ var("catalog") }}/{{ var("prefix") }}_bronze/files/control/invoice.csv',
                format => 'csv', header => true)
