{{ config(materialized='incremental', incremental_strategy='append') }}
-- One row per Kafka message. Parsing never drops a row: a bad message keeps its reason.
with raw as (
    select *,
           from_json(payload, 'event_id string, schema_version int, event_time string, team string,
               session_id string, workload string, model string, input_tokens bigint,
               output_tokens bigint, latency_s double, status string, _corrupt string',
               map('mode', 'PERMISSIVE', 'columnNameOfCorruptRecord', '_corrupt')) as j
    from {{ source('bronze', 'usage_raw') }}
    {% if is_incremental() %}
    where loaded_at > (select coalesce(max(loaded_at), timestamp '1970-01-01') from {{ this }})
    {% endif %}
),
typed as (
    select kafka_partition, kafka_offset, arrival_time, loaded_at,
           -- event_id is the first field, so it can often be read from a broken payload
           coalesce(j.event_id, nullif(regexp_extract(payload, '"event_id":"([^"]+)"', 1), '')) as event_id,
           j._corrupt is not null as is_corrupt,
           try_cast(j.event_time as timestamp) as event_time,
           j.team, j.session_id, j.workload, j.model, j.input_tokens, j.output_tokens,
           j.latency_s, j.status, j.schema_version
    from raw
)
select t.*,
       cast(from_utc_timestamp(t.event_time, '{{ var("billing_timezone") }}') as date) as usage_date,
       case
         when is_corrupt or event_id is null then 'UNREADABLE'
         when event_time is null or workload is null or t.model is null or status is null
              or input_tokens is null or output_tokens is null then 'MISSING_FIELD'
         when input_tokens < 0 or output_tokens < 0 then 'NEGATIVE_TOKENS'
         when m.model is null then 'UNKNOWN_MODEL'
       end as reject_reason
from typed t
left join (select distinct model from {{ ref('price_book') }}) m on m.model = t.model
