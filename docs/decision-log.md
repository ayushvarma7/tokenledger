# Decision log

Each entry gives the choice, the reason and what it costs.

## 1. The landed files are the only record of Kafka progress
A landing file is named with its partition and offset range and appears by atomic rename, so the data and its position commit together. Kafka consumer group commits are not used: a crash between writing data and committing an offset would repeat or lose messages. Cost: progress must be read from the folder at start-up.

## 2. A delivery is complete only when its marker arrives
`ready.json` is uploaded last and lists the final offset of each partition. An early run read a half-finished upload that happened to have no gaps, so a gap check alone is not enough (incident 2).

## 3. Bronze keeps the payload as text
A broken message is evidence. Parsing into columns at load time would drop it or fill it with nulls.

## 4. Duplicates are removed over all history, not a time window
A streaming dedupe with a time limit forgets old ids, and a retry can come days later. The ledger rebuilds every event id touched by a load from all of its messages, so the answer does not depend on how loads were split. Cost: more reading per load.

## 5. Conflicting copies are held, not guessed
If one event id arrives with two different payloads, neither is billed until someone decides. Taking the first, last or largest would be a guess about money.

## 6. Copied days are held at day level
Ten days in the source repeat an earlier day second for second under new ids. A single matching request means nothing, so a day is held only if at least 95% of the smaller day matches one for one. In all ten pairs every request of the smaller day has an exact match; the next closest pair of days shares 12%. The later day is the one held. The data cannot say which of the two is the original, and the cost is the same either way because no price changes between them.

## 7. Billing time is UTC+8
The trace maintainers state the time zone. Months, days and month close all use it. Using UTC would move eight hours of usage at every month end.

## 8. Late usage never reopens a closed month
A month closes three days after it ends. Later arrivals post to the month they arrive in, marked `Correction`. Finance can then rely on a closed month, and usage still reaches the ledger. The gate fails if a closed month's total ever changes. When proof that a charge was wrong (a copied day or a conflicting message) arrives after the close, the closed month keeps the charge and the open month gets a credit. `scripts/close_drill.py` rebuilds every month from only the messages that had arrived at its close and compares all rows with the final ledger.

## 9. Prices are list prices with dates
Usage is priced on its own day from `dbt/seeds/price_book.csv`. The trace names only "ChatGPT" and "GPT-4", so I assume GPT-3.5 workloads moved to each new version on its release day and that all GPT-4 calls used the 8K price. Some calls exceed 8K tokens, so GPT-4 cost is approximate. The result is a valuation, not what the operators paid. Sources: [prices.md](prices.md).

## 10. Exact arithmetic, one macro
All money goes through `usd()`. Dividing a decimal in Spark can silently cut it to six places (incident 1).

## 11. Publish by clone, after the gate
dbt writes candidate tables. Only when all seven checks pass are they cloned to the published schema that people read. The 12 tables are cloned in parallel but not as one transaction, so for some seconds a reader could see old and new versions side by side.

## 12. Alerts use event time
A spend alert on arrival time fires when held-back telemetry is released, which is an outage in the monitoring, not in the spending. Windows are placed by when the call happened and wait ten minutes for stragglers. Measured gain: all 10 false alerts after maintenance disappear, but overall it is modest (false alerts 16 to 6, missed 17 to 13).

## 13. Kafka runs on the laptop
Databricks Free Edition limits outbound access, so it cannot read a local broker, and hosted Kafka costs money. Landed files are uploaded to a Unity Catalog volume and read by Auto Loader. This is a replay of history in three loads, not a live feed.

## 14. dbt on Databricks rather than another PySpark project
ClaimsLake already shows PySpark and Lakeflow pipelines. Billing rules are mostly joins and sums that finance should be able to read, and dbt gives unit tests, contracts and lineage for them.

## 15. What is generated
Team, budget, invoice and every delivery fault. Time, model, tokens, workload, sessions, latency and failures are as published.

## 16. An invoice difference needs a named cause
Copied days, conflicting messages, damaged messages and an old price are each measured on their own. Damaged messages have no value of their own, so they are the gap to the gateway counters, and the gate limits that gap to $5 per day and model (the largest seen is $1.51). Anything else is unexplained and blocks publishing.

## 17. A price can be added late
Usage of a model without a price is held at pricing time, not at load time. Adding a row to `price_book.csv` with its `added_on` date releases it, posted from that date.

## 18. Forecasts are not used for control
A backtest showed that weekly cost is too bursty for simple methods. The project reports that result and relies on caps and alerts instead.
