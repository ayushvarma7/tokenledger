-- One row per model version and period it was the price used. effective_to is exclusive.
-- added_on is when the price entered the book; usage held for want of it posts from that day.
select model, model_version, effective_from, effective_to, added_on, input_per_1m, output_per_1m, source_url,
       effective_to = date '9999-12-31' as is_current
from {{ ref('price_book') }}
