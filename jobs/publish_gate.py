"""Publish billing tables only if every gate check passes; else keep the last good version."""
import sys
from concurrent.futures import ThreadPoolExecutor

from pyspark.sql import SparkSession

TABLES = ["fct_charge", "fct_usage_hourly", "fct_session_turn", "fct_failure_incident",
          "dim_price", "dim_team", "recon_control_total", "recon_invoice", "replayed_day",
          "held_usage", "spend_alert", "focus_cost_and_usage"]


def main() -> None:
    catalog, prefix = sys.argv[1:3]
    spark = SparkSession.builder.getOrCreate()
    gold, out, ops = (f"{catalog}.{prefix}_{s}" for s in ("gold", "published", "ops"))
    checks = spark.table(f"{gold}.gate_check").collect()
    spark.sql(f"CREATE TABLE IF NOT EXISTS {ops}.gate_history (run_at TIMESTAMP, "
              "check_name STRING, passed BOOLEAN, measured STRING, rule STRING)")
    spark.sql(f"INSERT INTO {ops}.gate_history SELECT current_timestamp(), check_name, passed, "
              f"measured, rule FROM {gold}.gate_check")
    for c in checks:
        print("PASS" if c["passed"] else "FAIL", c["check_name"], c["measured"])
    failed = [c["check_name"] for c in checks if not c["passed"]]
    if failed or not checks:
        raise SystemExit(f"not published, failed checks: {failed or 'no checks found'}")

    def publish(table: str) -> None:
        spark.sql(f"CREATE OR REPLACE TABLE {out}.{table} DEEP CLONE {gold}.{table}")

    with ThreadPoolExecutor(6) as pool:
        list(pool.map(publish, TABLES))
    print(f"published {len(TABLES)} tables")


if __name__ == "__main__":
    main()
