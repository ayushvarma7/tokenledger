# Steps only you can do

Everything below is optional. The project runs without it.

1. **Dashboard screenshots.** Open Databricks, then Dashboards, then TokenLedger. Check the three pages, save screenshots to `docs/img/dashboard_spend.png`, `dashboard_control.png` and `dashboard_reliability.png`, and add them to the README. I checked that every dataset returns rows and every field exists, but could not see the page.
2. **Lineage and job screenshots.** In Catalog open `workspace.tokenledger_published.fct_charge`, tab Lineage. In Jobs open `tokenledger-metering`.
3. **GitHub.** Create an empty repository and push. CI needs no secrets. It has not run on GitHub yet.
4. **Schedule.** The daily schedule is deployed paused so it uses none of your free quota. Leave it paused unless you want it.
5. **Tell the dataset authors.** The copied days in `BurstGPT_2.csv` are worth a GitHub issue at HPMLL/BurstGPT. Check first whether someone has already reported it. `results/profile.json` has the evidence.
