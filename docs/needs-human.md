# Steps only you can do

Everything below is optional. The project runs without it.

1. **Databricks screenshots.** They need your login. Open Databricks, then Dashboards, then TokenLedger, and check the three pages. Save them as `docs/img/dashboard_spend.png`, `dashboard_control.png` and `dashboard_reliability.png`. Two more are worth having: the job run (Jobs, `tokenledger-metering`, latest run) as `job_run.png`, and lineage (Catalog, `workspace.tokenledger_published.fct_charge`, tab Lineage) as `lineage.png`. Hide the workspace address and your email first. Then add them to the README.
2. **Make the repository public** when you want employers to see it. With a public repository you can also serve the report: Settings, Pages, deploy from branch `main`, folder `/docs`. It then opens at `/report.html`.
3. **Schedule.** The daily schedule is deployed paused so it uses none of your free quota. Leave it paused unless you want it.
4. **Tell the dataset authors.** The copied days in `BurstGPT_2.csv` are worth a GitHub issue at HPMLL/BurstGPT. Check first whether someone has already reported it. `results/profile.json` has the evidence.
