-- One row per successful turn of a chat session (June to September 2024, the only traced part).
select session_id, event_id, usage_date, model, event_time,
       row_number() over (partition by session_id order by event_time, event_id) as turn,
       input_tokens, output_tokens, latency_s, list_value_usd,
       lag(input_tokens + output_tokens) over (partition by session_id order by event_time, event_id)
           as previous_total_tokens
from {{ ref('billable_event') }} where decision = 'BILLED' and session_id is not null
