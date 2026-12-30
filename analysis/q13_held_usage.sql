-- What was received but not billed, and why?
select reason, requests, round(known_value_usd, 2) as known_value_usd from ${published}.held_usage order by requests desc
