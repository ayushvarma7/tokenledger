-- Which failure incidents hurt most?
select date_format(started_local, 'yyyy-MM-dd HH:mm') as started_local, minutes, requests, failed_requests, round(failure_rate, 4) as failure_rate
from ${published}.fct_failure_incident order by failed_requests desc limit 10
