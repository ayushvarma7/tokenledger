"""Run SQL on the free SQL warehouse using the Databricks CLI login. No secret is stored."""
from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path

from databricks import sql
from databricks.sdk import WorkspaceClient

ROOT = Path(__file__).resolve().parents[1]
CATALOG = os.environ.get("TL_CATALOG", "workspace")
PREFIX = os.environ.get("TL_PREFIX", "tokenledger")
NAMES = {layer: f"{CATALOG}.{PREFIX}_{layer}"
         for layer in ("bronze", "silver", "gold", "published", "ops")}


def settings() -> tuple[str, str, str]:
    w = WorkspaceClient()
    warehouse = next(iter(w.warehouses.list()))
    token = w.config.authenticate()["Authorization"].removeprefix("Bearer ")
    return w.config.host.removeprefix("https://"), f"/sql/1.0/warehouses/{warehouse.id}", token


@contextmanager
def cursor():
    host, path, token = settings()
    with sql.connect(server_hostname=host, http_path=path, access_token=token) as con, \
            con.cursor() as cur:
        yield cur


def fill(text: str) -> str:
    for layer, name in NAMES.items():
        text = text.replace("${" + layer + "}", name)
    return text


def query(cur, text: str):
    cur.execute(fill(text))
    return cur.fetchall_arrow()
