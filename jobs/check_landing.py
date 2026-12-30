"""Stop the run unless the delivery is complete: no gap, no overlap, and every promised offset."""
import json
import re
import sys

NAME = re.compile(r"p(\d+)-(\d{12})-(\d{12})\.jsonl\.gz$")


def problems(names: list[str], ready: dict[str, int]) -> list[str]:
    ranges: dict[int, list[tuple[int, int]]] = {}
    for name in names:
        match = NAME.search(name)
        if not match:
            return [f"unexpected file name: {name}"]
        p, a, b = map(int, match.groups())
        ranges.setdefault(p, []).append((a, b))
    out = [] if ranges else ["no landing files"]
    for p, items in sorted(ranges.items()):
        expected = 0
        for a, b in sorted(items):
            if a != expected:
                out.append(f"partition {p}: expected offset {expected}, found {a}")
            expected = b + 1
        if ready.get(str(p)) != expected - 1:
            out.append(f"partition {p}: landed to {expected - 1}, marker says {ready.get(str(p))}")
    out += [f"partition {p}: no files" for p in ready if int(p) not in ranges]
    return out


def main() -> None:
    from pyspark.sql import SparkSession

    catalog, prefix = sys.argv[1:3]
    spark = SparkSession.builder.getOrCreate()
    root = f"/Volumes/{catalog}/{prefix}_bronze/files"
    names = [r["name"] for r in spark.sql(f"LIST '{root}/landing'").collect()]
    control = {r["name"] for r in spark.sql(f"LIST '{root}/control'").collect()}
    needed = ("control_totals.csv", "invoice.csv", "ready.json")
    found = [f"missing {n}" for n in needed if n not in control]
    if not found:
        with open(f"{root}/control/ready.json") as fh:
            found = problems(names, json.load(fh))
    if found:
        raise SystemExit("landing check failed: " + "; ".join(found))
    print(f"{len(names)} files, offsets contiguous")


if __name__ == "__main__":
    main()
