-- Everything received but not billed, with its reason and what is known of its value.
select decision as reason, count(*) as requests,
       cast(sum(case when decision in ('CONFLICTING_PAYLOAD', 'REPLAYED_BLOCK') then list_value_usd end)
            as decimal(18, 6)) as known_value_usd
from {{ ref('billable_event') }} where decision <> 'BILLED' group by decision
