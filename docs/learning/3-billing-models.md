# 3. Billing models

## What we built
dbt models from raw message to charge: parse, one row per event, hold what is unsafe, price by date, post to a month.

## What to remember
- **Incremental logic that rebuilds affected keys.** Appending new events only would be wrong when a retry or a conflicting copy arrives in a later load.
- Two dates matter: when usage happened (price) and when it arrived (which month it is billed in).
- Decimal division in Spark can lose digits without an error. See incident 1.
- A unit test states the rule in five rows. The 10-million-row run only shows that nothing broke.

## Interview questions
1. *Merge or append?* Append for messages, which never change. Merge for events, which can.
2. *A price changes mid-month. What happens?* The price book has dated rows and usage joins on its own day. A test forbids overlapping dates.
3. *Usage arrives after month close?* It posts to the month it arrived in as a correction. The closed month does not move, and the gate checks that.
4. *Why hold conflicting events?* Choosing one is a guess about money. Held usage is listed with its value so someone can decide.
