"""Save what Databricks itself recorded: the latest run, its step output, tables and lineage.

No address, id, email or path of the workspace is kept.
"""
from __future__ import annotations

import re
import sys
from concurrent.futures import ThreadPoolExecutor

from databricks.sdk import WorkspaceClient

from warehouse import CATALOG, PREFIX, ROOT, cursor, query

sys.path.insert(0, str(ROOT / "ingest"))

from common import save

COLOR = re.compile(r"\x1b?\[\d+m")
LINEAGE = f"""
    select distinct source_table_schema as from_schema, source_table_name as from_table,
           target_table_schema as to_schema, target_table_name as to_table
    from system.access.table_lineage
    where target_table_catalog = '{CATALOG}' and target_table_schema like '{PREFIX}%'
      and source_table_schema like '{PREFIX}%' and event_time >= '{{since}}'
      and concat(source_table_schema, source_table_name)
          <> concat(target_table_schema, target_table_name)
    order by all"""


def output(w: WorkspaceClient, task) -> list[str]:
    lines = [COLOR.sub("", x).rstrip() for x in
             (w.jobs.get_run_output(task.run_id).logs or "").splitlines()]
    count = re.search(r"Row\(n=(\d+)", " ".join(lines))
    lines = [x for x in lines if x and not x.startswith("Row(")]
    if count:
        lines.append(f"{int(count[1]):,} rows in bronze")
    if task.task_key == "dbt_build":
        keep = [x for x in lines if re.search(r"Finished running|Done\.", x)]
        return [re.sub(r"^\S*\d\d:\d\d:\d\d\s+", "", x) for x in keep]
    return lines


def rows_of(name: str) -> tuple[str, int]:
    with cursor() as cur:
        return name, query(cur, f"select count(*) as n from {name}").to_pylist()[0]["n"]


def main() -> None:
    w = WorkspaceClient()
    job = next(iter(w.jobs.list(name="tokenledger-metering")))
    run = next(r for r in w.jobs.list_runs(job_id=job.job_id, limit=10, expand_tasks=True)
               if r.state.result_state and r.state.result_state.value == "SUCCESS")
    steps = [{"step": t.task_key, "after": [d.task_key for d in t.depends_on or []],
              "start_s": round((t.start_time - run.start_time) / 1000),
              "seconds": round((t.end_time - t.start_time) / 1000),
              "result": t.state.result_state.value, "output": output(w, t)}
             for t in sorted(run.tasks, key=lambda t: t.start_time)]
    with cursor() as cur:
        since = query(cur, f"select date_format(timestamp_millis({run.start_time}), "
                           "'yyyy-MM-dd HH:mm:ss') as t").to_pylist()[0]["t"]
        lineage = query(cur, LINEAGE.format(since=since)).to_pylist()
        tables = query(cur, f"select table_schema as s, table_name as t from {CATALOG}."
                            "information_schema.tables where table_schema like "
                            f"'{PREFIX}%' order by 1, 2").to_pylist()
    with ThreadPoolExecutor(6) as pool:
        counts = dict(pool.map(rows_of, [f"{CATALOG}.{r['s']}.{r['t']}" for r in tables]))
    save("platform.json", {
        "run_started_utc": since, "run_seconds": round((run.end_time - run.start_time) / 1000),
        "steps": steps,
        "tables": [{"schema": r["s"], "table": r["t"],
                    "rows": counts[f"{CATALOG}.{r['s']}.{r['t']}"]} for r in tables],
        "lineage": lineage})
    print(len(steps), "steps", len(tables), "tables", len(lineage), "lineage links")


if __name__ == "__main__":
    main()
