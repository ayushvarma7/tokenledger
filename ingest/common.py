"""Paths, configuration and the source view shared by every local step."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import duckdb
import yaml

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "source"
EVENTS = ROOT / "data" / "events"
LANDING = ROOT / "data" / "landing"
KEY = ROOT / "data" / "answer_key"
RESULTS = ROOT / "results"


def config() -> dict[str, Any]:
    return yaml.safe_load((ROOT / "config.yaml").read_text())


def connect(memory: str = "8GB") -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    tmp = ROOT / "data" / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    con.execute(f"set memory_limit='{memory}'")
    con.execute(f"set temp_directory='{tmp}'")
    con.execute("set preserve_insertion_order=false")
    return con


def save(name: str, value: Any) -> None:
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / name).write_text(json.dumps(value, indent=1, default=str) + "\n")


def source_table(con: duckdb.DuckDBPyConnection, source: Path = SOURCE) -> None:
    """Create `source`: one row per published request, with its file and line number."""
    parts = []
    for number in (1, 2, 3):
        path = source / f"BurstGPT_{number}.csv"
        if not path.exists():
            continue
        has_session = "Session ID" in path.open().readline()
        session = '"Session ID"' if has_session else "null::varchar"
        elapsed = '"Elapsed time"::double' if has_session else "null::double"
        parts.append(f"""
            select {number} as file_no, row_number() over () + 1 as line_no,
                   floor("Timestamp"::double)::bigint as ts, {session} as session_id,
                   {elapsed} as latency_s, "Model" as model,
                   "Request tokens"::bigint as input_tokens,
                   "Response tokens"::bigint as output_tokens, "Log Type" as log_type
            from read_csv('{path}', header=true, parallel=false)""")
    con.execute("create or replace table source as " + " union all ".join(parts))
