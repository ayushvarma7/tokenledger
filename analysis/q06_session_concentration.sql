-- How concentrated is chat cost across sessions?
with s as (select session_id, sum(list_value_usd) as usd, count(*) as turns
           from ${published}.fct_session_turn group by 1),
r as (select *, row_number() over (order by usd desc) / count(*) over () as position,
             sum(usd) over () as total from s)
select p as top_share_of_sessions, round(sum(case when position <= p then usd end) / max(total), 4) as share_of_cost,
       round(avg(case when position <= p then turns end), 1) as average_turns
from r cross join (select explode(array(0.01, 0.05, 0.10, 0.20, 0.50)) as p) group by p order by p
