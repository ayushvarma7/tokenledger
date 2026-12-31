# Steps only you can do

Everything below is optional. The project runs without it.

1. **Databricks screenshots.** They need your login. The repository already has pictures drawn from the recorded run; these would add the real screens. Use the new names below so nothing is overwritten.

   | Screen | Where | Save in `docs/img/` as |
   |---|---|---|
   | Dashboard, three pages | Dashboards, TokenLedger | `databricks_spend.png`, `databricks_control.png`, `databricks_reliability.png` |
   | Job run | Jobs, `tokenledger-metering`, latest run | `databricks_job.png` |
   | Lineage | Catalog, `workspace.tokenledger_published.fct_charge`, tab Lineage | `databricks_lineage.png` |

   Hide the workspace address and your email first. Then add them to the README and [databricks.md](databricks.md).
2. **Serve the pages live.** GitHub shows the HTML pages as code. To make them open in a browser: Settings, Pages, deploy from branch `main`, folder `/docs`. They then open at `/report.html`, `/pipeline.html` and `/dashboard.html`.
3. **Schedule.** The daily schedule is deployed paused so it uses none of your free quota. Leave it paused unless you want it.
4. **Tell the dataset authors.** The copied days in `BurstGPT_2.csv` are worth a GitHub issue at HPMLL/BurstGPT. Check first whether someone has already reported it. `results/profile.json` has the evidence.
