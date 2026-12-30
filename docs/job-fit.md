# How this maps to current job postings

I read seven real postings in December 2026. That is a small sample, so read it as direction, not market data. Two were open when read; the rest had closed in the previous weeks or months.

| Posting | State | What it asks for that this project shows |
|---|---|---|
| [Alchemy, Senior Data Engineer](https://talent.emcap.com/companies/alchemy-2/jobs/96936775-senior-data-engineer) | open | Idempotent processing, backfills, tracing a discrepancy to its source, usage metering and billing data, dbt |
| [Kong, Metering and Billing](https://jobs.sapphireventures.com/companies/kong/jobs/98104527-staff-software-engineer-metering-and-billing) | open | LLM token usage and cost attribution, Kafka (role itself is backend, Go or Node) |
| [Big Wave Digital, Usage Metering](https://freehire.me/jobs/platform-engineer-python-kafka-redis-usage-metering-new-york-ny-on-site-210k-240k-equity-big-wave-digital-usa-jzyc5jo4) | closed | Usage counted once despite late, repeated and out-of-order events; charges that match usage |
| [Unchain Data, Data Engineer](https://freehire.me/jobs/data-engineer-unchain-data-uohvfcv5) | closed | Kafka, layered lakehouse, late and duplicate events, reconciliation to a ledger |
| [emagine, Data Engineer](https://freehire.me/jobs/data-engineer-airflow-snowflake-emagine-6ab6k3ou) | closed | dbt incremental models and tests, advanced SQL, pytest, CI |
| [Data Engineer, Snowflake](https://freehire.me/jobs/data-engineer-snowflake-islb73x4) | closed | dbt with tests and docs, data contracts, cost awareness |
| [AbsenceSoft, Data Engineer](https://builtin.com/job/data-engineer/7584783) | closed | Data quality, lineage, support for AI workloads |

For analyst roles I found mostly templates, not live postings. They stress SQL, a BI tool, Python and clear communication. This project answers with 20 SQL questions, a dashboard, an interactive report, an Excel pack, a forecast backtest and a one-page memo.

## Across the three projects
| Skill | ClaimsLake | CartToCash | TokenLedger |
|---|---|---|---|
| Domain | Healthcare claims | E-commerce | AI usage and billing |
| Ingestion | Weekly files | Monthly and daily files | **Kafka events, crash-safe landing** |
| Transform | PySpark, Lakeflow | dbt on DuckDB | **dbt on Databricks, unit tests, enforced contract** |
| Orchestration | Lakeflow Jobs | Airflow | Lakeflow Jobs with a dbt task |
| Trust | Reconcile to files | Metric defined once | **Reconcile to counters and an invoice; every control proven to fail** |
| Analysis | Spend per member | Retention, experiment | **Variance bridge, break-even, queue sizing, sensitivity** |
| For finance | Dashboard | Memo | **Excel pack with live formulas** |

## Not covered
Snowflake, Terraform, Azure, Kubernetes, vector search, and a broker running in the cloud.
