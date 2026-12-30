"""Run the whole job again with no new data. Published charges must not change by a single row."""
from __future__ import annotations

import os
import subprocess
import sys

from databricks.sdk import WorkspaceClient

from warehouse import ROOT, cursor, query

sys.path.insert(0, str(ROOT / "ingest"))

from common import save

STATE = """select count(*) as charge_rows, cast(sum(cost_usd) as string) as cost_usd,
    sum(tokens) as tokens, cast(sum(xxhash64(*)::decimal(38, 0)) as string) as fingerprint
    from ${published}.fct_charge"""


def main() -> None:
    w = WorkspaceClient()
    with cursor() as cur:
        before = query(cur, STATE).to_pylist()[0]
    env = os.environ | {"BUNDLE_VAR_warehouse_id": next(iter(w.warehouses.list())).id}
    code = subprocess.run(["databricks", "bundle", "run", "metering"], cwd=ROOT, env=env,
                          capture_output=True).returncode
    with cursor() as cur:
        after = query(cur, STATE).to_pylist()[0]
        gate = query(cur, "select check_name, passed, measured, rule from ${ops}.gate_history "
                          "where run_at = (select max(run_at) from ${ops}.gate_history)")
        history = query(cur, "select date_format(run_at, 'yyyy-MM-dd HH:mm') as run_at_utc, "
                             "count(*) as checks, count_if(not passed) as failed "
                             "from ${ops}.gate_history group by run_at order by run_at")
    job = next(iter(w.jobs.list(name="tokenledger-metering")))
    runs = []
    for r in w.jobs.list_runs(job_id=job.job_id, limit=20, expand_tasks=True):
        runs.append({"result": r.state.result_state.value if r.state.result_state else None,
                     "seconds": round(((r.end_time or r.start_time) - r.start_time) / 1000),
                     "tasks": {t.task_key: round((t.end_time - t.start_time) / 1000)
                               for t in r.tasks if t.end_time and t.start_time}})
    out = {"job_succeeded": code == 0, "before": before, "after": after,
           "unchanged": before == after, "gate": gate.to_pylist()}
    save("rerun_drill.json", out)
    save("job_runs.json", {"newest_first": runs, "gate_history": history.to_pylist()})
    print(out)


if __name__ == "__main__":
    main()
