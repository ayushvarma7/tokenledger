-- Rules that must all pass before billing tables are published. Read by jobs/publish_gate.py.
{% set published = adapter.get_relation(database=var('catalog'), schema=var('prefix') ~ '_published', identifier='fct_charge') %}
with latest as (select max(arrival_local) as seen_until from {{ ref('billable_event') }}),
offsets as (
    select count(*) as partitions, sum(messages) as messages, sum(expected) as expected, sum(unique_offsets) as unique_offsets from (
        select kafka_partition, count(*) as messages, max(kafka_offset) + 1 as expected,
               count(distinct kafka_offset) as unique_offsets
        from {{ ref('stg_usage_message') }} group by kafka_partition)
),
control as (
    select sum(gateway_requests) as gateway, sum(missing_requests) as missing, min(missing_requests) as least_missing,
           max(abs(missing_usd)) as worst_day_usd
    from {{ ref('recon_control_total') }}, latest
    where add_months(trunc(usage_date, 'MM'), 1) + interval {{ var('close_days') }} days <= seen_until
),
totals as (
    select (select sum(cost_usd) from {{ ref('fct_charge') }}) as charged,
           (select sum(list_value_usd) from {{ ref('billable_event') }} where decision = 'BILLED') as valued
),
invoice as (select max(abs(unexplained_usd)) as unexplained from {{ ref('recon_invoice') }})
select 'every_kafka_offset_once' as check_name, messages = expected and unique_offsets = messages and partitions = {{ var('kafka_partitions') }} as passed,
       concat(messages, ' messages, ', expected, ' expected, ', partitions, ' partitions') as measured,
       'no gap, no repeat, no partition absent' as rule from offsets
union all
select 'no_day_over_counted', coalesce(least_missing, 0) >= 0, concat('lowest shortfall ', coalesce(least_missing, 0)),
       'metered never above the gateway counter' from control
union all
select 'closed_months_complete', coalesce(missing, 0) <= 0.001 * coalesce(gateway, 0),
       concat(coalesce(missing, 0), ' of ', coalesce(gateway, 0), ' requests missing'), 'at most 0.1% missing' from control
union all
select 'no_day_missing_value', coalesce(worst_day_usd, 0) <= {{ var('max_missing_usd') }},
       concat('largest day and model ', coalesce(worst_day_usd, 0), ' USD'),
       'at most {{ var('max_missing_usd') }} USD unread on any closed day and model' from control
union all
select 'charges_equal_events', charged = valued, concat(charged, ' against ', valued), 'exactly equal' from totals
union all
select 'invoice_explained', coalesce(unexplained, 0) <= 0.01, concat('largest unexplained line ', coalesce(unexplained, 0)),
       'at most 0.01 USD on any line' from invoice
{% if published %}
union all
select 'closed_months_not_restated', count(*) = 0, concat(count(*), ' closed months changed'),
       'posted totals of closed months never move'
from (
    select posting_month, sum(cost_usd) as usd from {{ ref('fct_charge') }} group by posting_month
) n full outer join (
    -- only months already closed at the time of the last publish are compared
    select posting_month, sum(cost_usd) as usd from {{ published }} group by posting_month
) o on o.posting_month = n.posting_month
where add_months(coalesce(o.posting_month, n.posting_month), 1) + interval {{ var('close_days') }} days
      <= (select max(usage_date) from {{ published }})
  and not (o.usd <=> n.usd)   -- also true when a closed month appears or disappears
{% endif %}
