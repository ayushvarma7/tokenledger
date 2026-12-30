# Data dictionary

Schemas are `tokenledger_<layer>`. Column notes live in the dbt `schema.yml` files and are pushed to Unity Catalog.

| Table | One row per | Notes |
|---|---|---|
| bronze.usage_raw | Kafka message | Payload as text, partition, offset, arrival time, file |
| silver.stg_usage_message | Kafka message | Parsed; `reject_reason` when unusable |
| silver.usage_event | event id | Deliveries counted; `hold_reason` when not billable |
| silver.replayed_event | event on a copied day | With the day it repeats |
| silver.stg_control_total | usage day and model | Gateway counters |
| silver.stg_invoice | invoice line | Generated |
| gold.billable_event | event id | `decision`, posting month, price, list value |
| gold.fct_charge | usage day, posting month, team, workload, price, token direction, entry | Enforced contract. `Credit` rows take back a charge of a closed month |
| gold.fct_usage_hourly | local hour, workload, model | Requests, failures, tokens, cost |
| gold.fct_session_turn | successful chat turn | June to September 2024 only |
| gold.fct_failure_incident | run of bad 5-minute windows | At least 20% failed of 50 or more requests |
| gold.recon_control_total | usage day and model | Gateway against metered |
| gold.recon_invoice | invoice line | Difference split into causes; `unexplained_usd` must be zero |
| gold.replayed_day, held_usage | copied day, hold reason | What was not billed |
| gold.spend_alert | 5-minute window | Same rule on three views of time |
| gold.focus_cost_and_usage | charge | FOCUS 1.5 column names; aligned, not certified |
| gold.gate_check | rule | Must all pass before publishing |
| ops.gate_history | rule and run | Kept for every run |
| published.* | as gold | What people and the dashboard read |

**Decisions:** `BILLED`, `FAILED_REQUEST` (zero output, not billed), `REPLAYED_BLOCK`, `CONFLICTING_PAYLOAD`, `UNREADABLE`, `MISSING_FIELD`, `NEGATIVE_TOKENS`, `UNKNOWN_MODEL`.
