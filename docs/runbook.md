# Runbook

`python scripts/job_status.py` shows each task of the latest run and the error, if any.

| What you see | Meaning | What to do |
|---|---|---|
| `check_landing`: marker says N | Upload unfinished | Run `ingest/upload.py <wave>` again, then rerun the job |
| `check_landing`: expected offset N, found M | A landing file is missing | Run `ingest/land.py`; it resumes from the last file. Upload, rerun |
| `land.py`: files are ahead of the topic | The topic was recreated | Land into a new folder. Do not mix two topics' offsets |
| `closed_months_complete` failed | Events missing against the gateway counters | Look at `recon_control_total` for the day and model, then ask the producer to resend. Resending is always safe |
| `no_day_over_counted` failed | More usage metered than the gateway counted | Look for new event ids on old usage. Do not publish |
| `closed_months_not_restated` failed | A closed month's total moved | Find the changed rule or price. Post a correction; never edit the month |
| `no_day_missing_value` failed | Costly usage could not be read or priced | Look at `recon_control_total` for the day. If `held_usage` shows `UNKNOWN_MODEL`, add the price with today's date in `added_on` |
| `charges_equal_events` failed | Charges and events disagree | Look for arithmetic outside the `usd()` macro |
| `invoice_explained` failed | The invoice has a cost with no known cause: extra tokens, an unknown model or a price that never existed | Send the `recon_invoice` lines to the provider |
| New rows in `replayed_day` | A day repeats an earlier one | Confirm with the producer, then keep it held or release it |

**After any failure** the published schema still holds the last good version.

**Rerun:** every step is safe to repeat. Landing resumes from files, Auto Loader remembers files it read, and dbt rebuilds affected event ids.

**Rebuild everything:** `databricks bundle destroy` removes the schemas and the job. Then follow the README from the first step.
