select event_id from {{ ref('billable_event') }} where decision = 'BILLED' and list_value_usd is null
