"""Kill the landing process without warning, several times, and prove no offset is lost or doubled.

Uses its own topic with 1.2M of the real wave 2 messages, so the main data is never touched.
"""
from __future__ import annotations

import gzip
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ingest"))

import orjson
import pyarrow as pa
import pyarrow.parquet as pq

import land
from common import EVENTS, config, save
from produce import ensure_topic, produce

TOPIC, KILLS, MESSAGES = "drill.usage", 5, 1_200_000


def main() -> None:
    k = config()["kafka"]
    work = Path(tempfile.mkdtemp(prefix="tokenledger-drill-"))
    folder = work / "landing"
    folder.mkdir()
    batches, count = [], 0
    for batch in pq.ParquetFile(EVENTS / "wave_2.parquet").iter_batches(batch_size=100_000):
        batches.append(batch)
        count += len(batch)
        if count >= MESSAGES:
            break
    pq.write_table(pa.Table.from_batches(batches), work / "messages.parquet")
    ensure_topic(k["bootstrap"], TOPIC, k["partitions"], reset=True)
    sent = produce(work / "messages.parquet", k["bootstrap"], TOPIC)["messages"]
    command = [sys.executable, str(ROOT / "ingest" / "land.py"), "--folder", str(folder),
               "--topic", TOPIC, "--chunk", "10000"]
    rng, progress, leftovers = random.Random(7), [], 0
    for _ in range(KILLS):
        before = len(list(folder.glob("p*.gz")))
        proc = subprocess.Popen(command)
        while proc.poll() is None and len(list(folder.glob("p*.gz"))) < before + 8:
            time.sleep(0.01)
        time.sleep(rng.random() * 0.08)
        proc.send_signal(signal.SIGKILL)
        proc.wait()
        leftovers += len(list(folder.glob(".*.tmp")))
        progress.append(sum(b - a + 1 for r in land.landed(folder).values() for a, b in r))
    subprocess.run(command, check=True)
    listed = [n for line in (folder / "runs.jsonl").read_text().splitlines()
              for n in orjson.loads(line)["names"]]
    on_disk = sorted(p.name for p in folder.glob("p*.gz"))
    problems = land.check_contiguous(land.landed(folder))
    seen, rows = set(), 0
    for path in folder.glob("p*.gz"):
        with gzip.open(path) as fh:
            for line in fh:
                m = orjson.loads(line)
                seen.add((m["partition"], m["offset"]))
                rows += 1
    out = {"messages_sent": sent, "kills": KILLS, "landed_after_each_kill": progress,
           "half_written_files_discarded": leftovers, "messages_landed": rows,
           "distinct_offsets": len(seen), "gaps_or_overlaps": problems, "files": len(on_disk),
           "every_file_queued_for_upload_once": sorted(listed) == on_disk,
           "passed": rows == sent == len(seen) and not problems and sorted(listed) == on_disk}
    save("kill_drill.json", out)
    print(out)
    shutil.rmtree(work)


if __name__ == "__main__":
    main()
