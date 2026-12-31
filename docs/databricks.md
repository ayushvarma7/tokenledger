# The pipeline on Databricks, step by step

Everything runs on Databricks Free Edition and is deployed as code from [databricks.yml](../databricks.yml) and [resources/](../resources). Nothing is set up by hand in the workspace. The Databricks screenshots were taken on 2026-12-30, with my email covered.

## 1. The job
Four steps, each waiting for the one before. If a step fails, the later ones do not start and the published tables stay as they were.

```mermaid
flowchart LR
  A["1. check_landing<br/>delivery complete?"] --> B["2. ingest_bronze<br/>Auto Loader"] --> C["3. dbt_build<br/>19 models, 27 tests"] --> D["4. publish_gate<br/>7 rules"]
  D -->|all pass| E[("12 published tables")]
  A -->|gap or no marker| X["Stop, nothing loaded"]
  D -->|any fails| Y["Stop, last good version stays"]
```

![The latest run in Databricks: four steps, all succeeded](img/databricks_run_graph.png)

*The latest run: 2 minutes 53 seconds. [pipeline.html](pipeline.html) shows the same run with each step's output.*

![The job page in Databricks with every run](img/databricks_job.png)

*Every run so far. Red runs stopped at the publish step: two on a failed check, one on an error while copying tables. Grey steps did not run in run 4.*

| Step | Code | Settings that matter |
|---|---|---|
| check_landing | [jobs/check_landing.py](../jobs/check_landing.py) | No automatic retry: a refused delivery must not slip through on a second try |
| ingest_bronze | [jobs/ingest_bronze.py](../jobs/ingest_bronze.py) | `availableNow`: load what is new, then stop, so no cluster stays on |
| dbt_build | [dbt/](../dbt) | Runs on the free SQL warehouse; tests run right after each model |
| publish_gate | [jobs/publish_gate.py](../jobs/publish_gate.py) | Writes every check to `gate_history`, pass or fail |

The job is defined in [resources/job.yml](../resources/job.yml). Its daily schedule is deployed paused, to save the free quota.

## 2. The tables
![Rows in each layer after the run](img/table_layers.png)

*Drawn from row counts read from the workspace after the run, not a screenshot.*

## 3. The lineage
![dbt lineage graph](img/dbt_lineage.png)

*Screenshot of the generated dbt docs. Green is the bronze source; names written as sentences are tests.*

Unity Catalog, the Databricks table catalog, also recorded which table feeds which while the job ran:

![Lineage graph in Databricks around the billable_event table](img/databricks_lineage.png)

*The Databricks lineage graph around `billable_event`, the table that decides what is billed. The whole pipeline in one picture:*

![Table lineage recorded by Unity Catalog](img/table_lineage.png)

*Drawn from the 47 links it recorded ([platform.json](../results/platform.json)), not a screenshot.*

Each table is documented with its columns and tests:

![dbt docs page of the charge table](img/dbt_charge_table.png)

## 4. The dashboard
Three pages, deployed as code from [tokenledger.lvdash.json](../dashboards/tokenledger.lvdash.json). It reads the published tables and the gate history, so its cost figures always come from data that passed the gate.

**Spend: what was used and what it cost**

![Spend page](img/databricks_spend.png)

**Billing control: why the invoice differs, what was held, and the latest gate**

![Billing control page](img/databricks_control.png)

**Reliability: failures, alerts and load**

![Reliability page](img/databricks_reliability.png)

## 5. What happens to one event
```mermaid
flowchart TD
  M["Kafka message"] --> P{"Can it be read?"}
  P -->|no| H1["Hold: UNREADABLE,<br/>MISSING_FIELD, NEGATIVE_TOKENS"]
  P -->|yes| D["Group all deliveries of the same id"]
  D --> C{"Do they agree?"}
  C -->|no| H2["Hold: CONFLICTING_PAYLOAD"]
  C -->|yes| R{"Is there a price for that day?"}
  R -->|no| H3["Hold: UNKNOWN_MODEL<br/>until a price is added"]
  R -->|yes| K{"Is the day a copy<br/>of an earlier day?"}
  K -->|yes| H4["Hold: REPLAYED_BLOCK"]
  K -->|no| F{"Did the request succeed?"}
  F -->|no| N["Count it, do not bill it"]
  F -->|yes| B["BILLED at that day's price"]
```
Nothing is dropped. Held events stay in `billable_event` with their reason.

## 6. Which month pays
```mermaid
flowchart TD
  U["Billable usage arrives"] --> Q{"Is its month still open?<br/>closes 3 days after month end"}
  Q -->|yes| A["Charge in the month of use"]
  Q -->|no| B["Charge in the current month,<br/>marked Correction"]
  A --> L{"Proof later that<br/>the charge was wrong?"}
  L -->|before close| Z["Never charged"]
  L -->|after close| C["Credit in the current month"]
```
A closed month never changes. I rebuilt all eight months from only what had arrived by each close, and [every row matched](../results/close_drill.json).

## 7. What a failure looks like
Three of the first eight runs stopped before publishing. This is the first one:

![The publish gate stopping the first run in Databricks](img/databricks_gate_blocked.png)

The charges and the events behind them differed by $0.0019, a rounding error in my own code. (There were five rules then; two were added after the review.) The other stops are in [incidents.md](incidents.md), and [gate_drill.json](../results/gate_drill.json) shows each rule stopping data damaged on purpose.

## 8. Deploy and run it
```bash
make deploy
```
```bash
make run
```
```bash
make pipeline dashboard
```
The last command reads the newest run and dashboard rows from your workspace and rebuilds [pipeline.html](pipeline.html) and [dashboard.html](dashboard.html).
