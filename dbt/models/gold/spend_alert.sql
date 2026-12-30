-- Would a spend alert have been right? The same rule on three views of each 5-minute window:
--   arrival: messages counted when they arrive (the naive monitor, duplicates included)
--   event:   unique events placed at the time they happened, waiting {{ var('grace_minutes') }} minutes for stragglers
--   actual:  every unique event, known only in hindsight
-- Rule: spend above {{ var('alert_floor_usd') }} USD and {{ var('alert_multiple') }} times the average window of the past 24 hours.
with arrival_view as (
    select window(m.arrival_time, '5 minutes').start as window_start,
           sum({{ usd('m.input_tokens', 'p.input_per_1m') }} + {{ usd('m.output_tokens', 'p.output_per_1m') }}) as usd
    from {{ ref('stg_usage_message') }} m
    join {{ ref('dim_price') }} p on p.model = m.model and m.usage_date >= p.effective_from
     and m.usage_date < p.effective_to
    where m.reject_reason is null and m.status = 'ok' group by 1
),
events as (
    select window(event_time, '5 minutes').start as window_start, arrival_time, list_value_usd
    from {{ ref('billable_event') }} where decision in ('BILLED', 'REPLAYED_BLOCK')
),
event_view as (
    select window_start, sum(list_value_usd) as usd from events
    where arrival_time <= window_start + interval 5 minutes + interval {{ var('grace_minutes') }} minutes
    group by window_start
),
actual_view as (select window_start, sum(list_value_usd) as usd from events group by window_start),
stacked as (
    select 'arrival' as view_name, window_start, usd from arrival_view
    union all select 'event', window_start, usd from event_view
    union all select 'actual', window_start, usd from actual_view
),
judged as (
    select view_name, window_start, cast(usd as double) as usd,
           coalesce(sum(cast(usd as double)) over (partition by view_name order by unix_timestamp(window_start)
               range between 86400 preceding and 300 preceding), 0) / 288 as usual_usd
    from stacked
)
select window_start, from_utc_timestamp(window_start, '{{ var("billing_timezone") }}') as window_local,
       max(case when view_name = 'arrival' then usd end) as arrival_usd,
       max(case when view_name = 'event' then usd end) as event_usd,
       max(case when view_name = 'actual' then usd end) as actual_usd,
       {% for v in ['arrival', 'event', 'actual'] -%}
       bool_or(view_name = '{{ v }}' and usd > {{ var('alert_floor_usd') }}
               and usd > {{ var('alert_multiple') }} * usual_usd) as {{ v }}_alert{{ ',' if not loop.last }}
       {% endfor %}
from judged group by window_start
