{# The billing month a charge is posted to. A month closes `close_days` after it ends; usage that
   arrives later is posted to the month it arrived in, as a correction. Closed months never move. #}
{% macro posting_month(usage_date, arrival_local) -%}
  cast(case
    when {{ arrival_local }} < add_months(trunc({{ usage_date }}, 'MM'), 1) + interval {{ var('close_days') }} days
      then trunc({{ usage_date }}, 'MM')
    else trunc({{ arrival_local }}, 'MM') end as date)
{%- endmacro %}

{# Exact value of tokens at a price per 1M. Do not divide decimals by 1000000: Spark cuts the result
   to 6 decimal places, which made charges differ from events (docs/incidents.md, incident 1). #}
{% macro usd(tokens, price_per_1m) -%}
  cast(cast({{ tokens }} as decimal(15, 0)) * cast({{ price_per_1m }} as decimal(9, 4)) * 0.000001BD
       as decimal(18, 9))
{%- endmacro %}
