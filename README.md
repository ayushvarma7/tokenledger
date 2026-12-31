# TokenLedger

[![ci](https://github.com/ayushvarma7/tokenledger/actions/workflows/ci.yml/badge.svg)](https://github.com/ayushvarma7/tokenledger/actions/workflows/ci.yml)

**Can you trust an AI bill?** TokenLedger meters 10.6 million real ChatGPT and GPT-4 requests from raw event to invoice. It counts each request once, prices it by date, explains every dollar of difference with a provider invoice, and shows where the money goes.

Kafka · Databricks Free Edition · Auto Loader · dbt · Delta · Python · Excel. It cost nothing to run.

![Interactive report: cost per day, copied days, and tokens against cost](docs/img/report_overview.png)

*The interactive report, [docs/report.html](docs/report.html): one file, no login. Download it and open it in a browser.*

## What it found
- **The public dataset contains ten copied days.** 1,379,880 requests in `BurstGPT_2.csv` repeat an earlier day to the second and the token. They have new row positions, so removing duplicate ids cannot find them. Left in, January 2024 cost is overstated by **65%**.
- **GPT-4 is 27% of tokens and 94% of cost.**
- **September cost tripled mostly because calls got bigger.** GPT-4 API calls rose 28%; their cost rose 250%.
- **61% of all failures came from one 12-day stretch** averaging 18%. An hourly alert at 20% would have caught 31% of all failures; at 10%, 93%, with more noise.
- **A small prompt cache can cost more than none.** With a write fee it needs a 22% hit share to break even.
- **Next week's cost cannot be forecast well.** The best of five simple methods is off by 48% of cost, so the advice is caps and alerts.

**[One-page memo with recommendations and confidence](docs/memo.md)**

![Requests per day in January 2024, with ten copied days](docs/img/copied_days.png)

## Can the numbers be trusted?
I added known delivery faults to the real events, then checked every decision against an answer key the pipeline never sees.

| Check | Result | Source |
|---|---|---|
| Messages processed | 10,793,469 for 10,632,194 requests | [scores](results/scores.json) |
| Damaged or conflicting events held | 7,464 of 7,464, none held wrongly | [scores](results/scores.json) |
| Billed requests against source and answer key | 684 of 9,245,756 differ: copies whose original arrived damaged ($0.97) | [scores](results/scores.json) |
| Invoice difference with no known cause | $0.00 of $1,615.10 (invoice is generated) | [bridge](results/analysis/q10_invoice_bridge.csv) |
| Each publish rule made to fail on real data | 12 kinds of damage, all blocked | [gate drill](results/gate_drill.json) |
| Each month rebuilt as it stood when it closed | 8 of 8 months identical in every row | [close drill](results/close_drill.json) |
| Landing killed 5 times with `kill -9` | 1.2M of 1.2M messages, none lost or doubled | [kill drill](results/kill_drill.json) |
| Three loads against one full rebuild | same 10,632,194 rows | [check](results/incremental_check.json) |
| Whole job run again with no new data | all 17,162 charges unchanged, 7 of 7 rules pass | [rerun drill](results/rerun_drill.json) |

![Publish rules made to fail on real data, and months rebuilt as they closed](docs/img/report_controls.png)

Perfect fault scores cover the faults I thought of. They do not prove unknown faults would be caught. A separate [automated review](docs/incidents.md) before release found controls that could not fail; each is fixed and now has a test or drill.

**What each control is worth:** adding up every message gives $49,822. Unique ids give $49,069. The ledger gives **$47,482**.

## See it run on Databricks
**[Full walkthrough with every flow](docs/databricks.md)**: the job, the tables, the decision for each event, and what a failed run looks like.

![Databricks job page: eight runs, the first three stopped at the publish step](docs/img/databricks_job.png)

*The job in Databricks. The first three runs stopped at the publish step: two on a failed check, one on an error while copying tables. Each led to a fix.*

![Databricks output of the publish gate: seven checks passed, 12 tables published](docs/img/databricks_gate_passed.png)

*What the gate printed on the latest run.*

![Databricks dashboard, Spend page: cost, requests, tokens, cost by month and prompt size](docs/img/databricks_spend.png)

*The dashboard's Spend page. [Billing control and Reliability](docs/databricks.md#4-the-dashboard) are in the walkthrough. Screenshots taken on 2026-12-30; my email is covered.*

![dbt lineage graph from the raw Kafka messages to charges, reconciliation and the publish gate](docs/img/dbt_lineage.png)

*Screenshot of the dbt docs generated from the Databricks tables.*

## How it works
```mermaid
flowchart LR
  subgraph laptop [Laptop]
    A[Request logs<br/>10.6M real] --> B[Events with<br/>known faults] --> K[(Kafka<br/>6 partitions)] --> F[Landing files<br/>named by offset]
  end
  F -->|marker last| V[Volume]
  subgraph dbx [Databricks job]
    V --> C{Delivery<br/>complete?} --> R[Bronze<br/>Auto Loader] --> S[Silver<br/>one row per event] --> G[Gold<br/>charges, reconciliation] --> P{Publish gate<br/>7 rules}
  end
  I[Gateway counters<br/>invoice] --> G
  P -->|pass| T[Published tables] --> D[Dashboard, report,<br/>Excel pack, 20 SQL questions]
  P -->|fail| X[Last good version stays]
```

| Hard part | How it is handled |
|---|---|
| Crash during landing | The file name holds the offsets and appears by atomic rename, so data and progress commit together |
| Repeats, late and conflicting messages | One row per event over all history; conflicts are held, not guessed |
| Copied days under new ids | Day to day matching, held at 95% |
| Late usage after a month closes | Posted to the open month as a correction; closed months never move |
| A charge found wrong after the close | Credit in the open month |
| Price changes | Dated price book; exact decimal arithmetic through one macro |
| A bad load | Seven rules must pass before tables people read are replaced |

## What is real and what is not
| Real | Generated |
|---|---|
| Time, model, tokens, chat or API, sessions, latency, failures ([BurstGPT](https://github.com/HPMLL/BurstGPT)) | Teams, budgets, provider invoice, delivery faults |
| List prices and their dates ([sources](docs/prices.md)) | Which GPT-4 version was used is **assumed**; at Turbo prices GPT-4 cost is $17.1K, not $44.6K |

This is a replay of history in three loads, not a live stream. Dollars are a valuation, not what anyone paid.

## Run it
Needs Python 3.12, Docker, a free Databricks workspace and the Databricks CLI, logged in.
```bash
make setup test
```
```bash
make download profile events kafka-up deploy
```
```bash
make wave N=1 && make run
```
Repeat the last step with `N=2` and `N=3`, then:
```bash
make score drills analysis charts workbook dashboard report
```
```bash
make kafka-down
```
The Databricks job takes about three minutes ([timings](results/job_runs.json)). Open `finance/month_end_pack.xlsx` in Excel, which calculates the formulas on opening.

## Read more
[Databricks walkthrough](docs/databricks.md) · [Decisions](docs/decision-log.md) · [Data dictionary](docs/data-dictionary.md) · [Data contract](contracts/usage_event.yaml) · [Runbook](docs/runbook.md) · [Incidents](docs/incidents.md) · [Job postings it answers](docs/job-fit.md) · [Coursework behind it](docs/activity-lessons.md) · [Learning notes](docs/learning/) · [Steps left for me](docs/needs-human.md)

## Limits
- One dataset, with no data from March to 12 June 2024 and no user or quality information.

## Data and licences
BurstGPT, CC BY 4.0: Wang et al., [arXiv 2401.17644](https://arxiv.org/abs/2401.17644). [Mooncake traces](https://github.com/kvcache-ai/Mooncake): the traces state no licence, so only totals are published here. No raw data is in this repository.
