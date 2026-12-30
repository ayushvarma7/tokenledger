"""Print each task of the latest run: state, seconds, any error. --wait polls until done."""
from __future__ import annotations

import sys
import time

from databricks.sdk import WorkspaceClient


def main() -> int:
    w = WorkspaceClient()
    job = next(j for j in w.jobs.list(name="tokenledger-metering"))
    while True:
        latest = next(iter(w.jobs.list_runs(job_id=job.job_id, limit=1)))
        run = w.jobs.get_run(latest.run_id)
        if "--wait" not in sys.argv or run.state.result_state:
            break
        time.sleep(5)
    print(run.run_id, run.state.life_cycle_state.value,
          run.state.result_state.value if run.state.result_state else "",
          f"{((run.end_time or time.time() * 1000) - run.start_time) / 1000:.0f}s")
    for t in sorted(run.tasks, key=lambda t: t.start_time or 0):
        state = (t.state.result_state or t.state.life_cycle_state).value
        seconds = ((t.end_time or time.time() * 1000) - t.start_time) / 1000 if t.start_time else 0
        print(f"  {t.task_key:16} {state:12} {seconds:.0f}s")
        if state == "FAILED":
            out = w.jobs.get_run_output(t.run_id)
            print((out.error or "")[-1500:], (out.logs or "")[-3500:])
            if out.dbt_output:
                print("dbt artifacts available")
    return 0 if run.state.result_state and run.state.result_state.value == "SUCCESS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
