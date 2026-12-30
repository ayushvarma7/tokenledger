"""Run dbt from this machine with the Databricks CLI login: python scripts/dbt_run.py build ..."""
from __future__ import annotations

import os
import subprocess
import sys

from warehouse import ROOT, settings


def run(args: list[str]) -> int:
    host, path, token = settings()
    env = os.environ | {"DBT_HOST": host, "DBT_HTTP_PATH": path, "DBT_TOKEN": token}
    return subprocess.run([str(ROOT / ".venv/bin/dbt"), *args, "--profiles-dir", "."],
                          cwd=ROOT / "dbt", env=env).returncode


if __name__ == "__main__":
    raise SystemExit(run(sys.argv[1:]))
