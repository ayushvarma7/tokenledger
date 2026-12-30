# TokenLedger

**Can you trust an AI bill?** TokenLedger meters 10.6 million real ChatGPT and GPT-4 requests from raw event to invoice. It counts each request once, prices it by date, explains every dollar of difference with a provider invoice, and shows where the money goes.

Kafka · Databricks Free Edition · Auto Loader · dbt · Delta · Python · Excel. It cost nothing to run.

## What it found
- **The public dataset contains ten copied days.** 1,379,880 requests in `BurstGPT_2.csv` repeat an earlier day to the second and the token. They have new row positions, so removing duplicate ids cannot find them. Left in, January 2024 cost is overstated by **65%**.
- **GPT-4 is 27% of tokens and 94% of cost.**
- **September cost tripled mostly because calls got bigger, not because there were more of them.** GPT-4 API calls rose 28%; their cost rose 250%.
- **61% of all failures came from one 12-day stretch** at 18%, just under a typical 20% alert.
- **A small prompt cache can cost more than none.** With a write fee it needs a 22% hit share to break even.

**[One-page memo with recommendations and confidence](docs/memo.md)**

![Requests per day in January 2024, with ten copied days](docs/img/copied_days.png)

![Share of tokens against share of cost](docs/img/tokens_and_cost.png)

## Can the numbers be trusted?
I added known delivery faults to the real events, then checked every decision against an answer key the pipeline never sees.

| Check | Result | Source |
|---|---|---|
| Messages processed | 10,793,469 for 10,632,194 requests | [scores](results/scores.json) |
| Repeated deliveries removed | all 161,275 | [scores](results/scores.json) |
| Damaged or conflicting events held | 7,464 of 7,464, none held wrongly | [scores](results/scores.json) |
| Copied requests held | 1,378,018 found, 956 missed (worth $1.28) | [scores](results/scores.json) |
| Billed usage against source | equal in all 457 day and model groups | [scores](results/scores.json) |
| Difference with the (generated) invoice left unexplained | $0.00 of $1,614.78 | [bridge](results/analysis/q10_invoice_bridge.csv) |
| Landing killed 5 times with `kill -9` | 1.2M of 1.2M offsets, none lost or doubled | [drill](results/kill_drill.json) |
| Three loads against one full rebuild | same 10,632,194 rows | [check](results/incremental_check.json) |
| Whole job run again with no new data | all 17,036 charges unchanged, 6 of 6 rules pass | [drill](results/rerun_drill.json) |

Perfect scores cover the faults I thought of. They do not prove unknown faults would be caught.

**What each control is worth:** adding up every message gives $49,822. Unique ids give $49,069. The ledger gives **$47,482**.

## How it works
```
published logs -> events with known faults -> Kafka (local Docker, 6 partitions)
   -> landing files named by offset, atomic rename          exactly once, survives kill -9
   -> Unity Catalog volume, completeness marker last
Databricks job:
   check_landing -> Auto Loader to bronze -> dbt build -> publish gate -> published tables
                                               |                |
                      one row per event, holds with a reason    six rules: offsets, counters,
                      copied-day check, dated prices,           closed months, exact charges,
                      month close with corrections              invoice explained
   -> dashboard, Excel month-end pack, 19 SQL questions, memo
```
The gate stopped two bad publishes while I was building it: a $0.0019 rounding error in my own code, and a half-finished upload ([incidents](docs/incidents.md)).

## What is real and what is not
| Real | Generated |
|---|---|
| Time, model, tokens, chat or API, sessions, latency, failures ([BurstGPT](https://github.com/HPMLL/BurstGPT)) | Teams, budgets, provider invoice, delivery faults |
| List prices and their dates ([sources](docs/prices.md)) | Which GPT-4 version was used is **assumed**; see the sensitivity in the memo |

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
make score analysis charts workbook dashboard
```
```bash
make kafka-down
```
The Databricks job took 162 to 197 seconds per successful run ([timings](results/job_runs.json)). Open `finance/month_end_pack.xlsx` in Excel, which calculates the formulas on opening.

## Read more
[Decisions](docs/decision-log.md) · [Data dictionary](docs/data-dictionary.md) · [Data contract](contracts/usage_event.yaml) · [Runbook](docs/runbook.md) · [Incidents](docs/incidents.md) · [Job postings it answers](docs/job-fit.md) · [Coursework behind it](docs/activity-lessons.md) · [Learning notes](docs/learning/) · [Steps left for me](docs/needs-human.md)

## Limits
- One dataset, with no data for March to May 2024 and no user or quality information.
- The dashboard deploys and all its queries return data, but I have not added screenshots yet.
- CI is written and passes locally; it has not run on GitHub.

## Data and licences
BurstGPT, CC BY 4.0: Wang et al., [arXiv 2401.17644](https://arxiv.org/abs/2401.17644). [Mooncake traces](https://github.com/kvcache-ai/Mooncake): the traces state no licence, so only totals are published here. No raw data is in this repository.
