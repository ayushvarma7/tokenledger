{{ config(materialized='incremental', unique_key='event_id', incremental_strategy='merge') }}
-- One row per event id, whatever the number of deliveries. For every id touched by the new load,
-- all of its messages are read again, so the result does not depend on how loads were split.
with affected as (
    select distinct event_id from {{ ref('stg_usage_message') }}
    where event_id is not null
    {% if is_incremental() %}
      and loaded_at > (select coalesce(max(last_loaded_at), timestamp '1970-01-01') from {{ this }})
    {% endif %}
),
messages as (
    select s.* from {{ ref('stg_usage_message') }} s
    left semi join affected a on a.event_id = s.event_id
),
per_event as (
    select event_id,
           count(*) as deliveries,
           count_if(reject_reason is null) as valid_deliveries,
           count(distinct case when reject_reason is null then
               struct(event_time, model, workload, status, input_tokens, output_tokens) end) as versions,
           min(reject_reason) as reject_reason,
           max(loaded_at) as last_loaded_at,
           min_by(struct(event_time, usage_date, arrival_time, team, session_id, workload, model,
                         input_tokens, output_tokens, latency_s, status),
                  struct(reject_reason is not null, arrival_time, kafka_offset)) as f
    from messages group by event_id
)
select event_id, f.event_time, f.usage_date, f.arrival_time,
       from_utc_timestamp(f.arrival_time, '{{ var("billing_timezone") }}') as arrival_local,
       coalesce(f.team, 'Unallocated') as team, f.session_id, f.workload, f.model,
       f.input_tokens, f.output_tokens, f.latency_s, f.status, deliveries,
       case when valid_deliveries = 0 then reject_reason
            when versions > 1 then 'CONFLICTING_PAYLOAD' end as hold_reason,
       last_loaded_at
from per_event
