"""Copy Kafka to landing files so that each offset is written exactly once.

The file name holds the partition and offset range, and the landed files are the only record of
progress. A file appears by atomic rename, so a file and its offsets commit together. After a
crash the next run resumes from the last landed offset; half-written files are ignored. Kafka's
own consumer group commits are not used, because they could disagree with the files.
"""
from __future__ import annotations

import argparse
import gzip
import os
import re
import time
from pathlib import Path

import orjson
from confluent_kafka import Consumer, KafkaException, TopicPartition

from common import LANDING, config

NAME = re.compile(r"p(\d+)-(\d{12})-(\d{12})\.jsonl\.gz$")


def landed(folder: Path) -> dict[int, list[tuple[int, int]]]:
    """Offset ranges already on disk, per partition, in order."""
    out: dict[int, list[tuple[int, int]]] = {}
    for path in folder.glob("p*.jsonl.gz"):
        match = NAME.search(path.name)
        if match:
            p, a, b = map(int, match.groups())
            out.setdefault(p, []).append((a, b))
    return {p: sorted(r) for p, r in out.items()}


def check_contiguous(ranges: dict[int, list[tuple[int, int]]]) -> list[str]:
    """Every partition must start at 0 with no gap and no overlap."""
    problems = []
    for p, items in sorted(ranges.items()):
        expected = 0
        for a, b in items:
            if a != expected:
                kind = "gap" if a > expected else "overlap"
                problems.append(f"partition {p}: {kind}, expected offset {expected}, found {a}")
            expected = b + 1
    return problems


def write(folder: Path, partition: int, rows: list[tuple[int, int, bytes]]) -> Path:
    final = folder / f"p{partition}-{rows[0][0]:012d}-{rows[-1][0]:012d}.jsonl.gz"
    tmp = folder / f".{final.name}.tmp"
    with tmp.open("wb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", compresslevel=3, mtime=0) as fh:
            for offset, ts, value in rows:
                fh.write(orjson.dumps({"partition": partition, "offset": offset, "arrival_ms": ts,
                                       "payload": value.decode("utf-8", "replace")}) + b"\n")
        raw.flush()
        os.fsync(raw.fileno())
    os.rename(tmp, final)
    return final


def land(folder: Path, bootstrap: str, topic: str, chunk: int = 100_000) -> dict:
    folder.mkdir(parents=True, exist_ok=True)
    for stale in folder.glob(".*.tmp"):
        stale.unlink()
    ranges = landed(folder)
    problems = check_contiguous(ranges)
    if problems:
        raise SystemExit("; ".join(problems))
    consumer = Consumer({"bootstrap.servers": bootstrap, "group.id": "landing",
                         "enable.auto.commit": False, "auto.offset.reset": "error",
                         "enable.partition.eof": False, "fetch.message.max.bytes": 10_000_000,
                         "queued.max.messages.kbytes": 200_000})
    topics = consumer.list_topics(topic, timeout=10).topics[topic].partitions
    position, end = {}, {}
    for p in topics:
        position[p] = ranges[p][-1][1] + 1 if p in ranges else 0
        end[p] = consumer.get_watermark_offsets(TopicPartition(topic, p), timeout=10)[1]
        if position[p] > end[p]:
            raise SystemExit(f"partition {p}: files are ahead of the topic. Was it recreated?")
    consumer.assign([TopicPartition(topic, p, position[p]) for p in topics])
    buffers: dict[int, list] = {p: [] for p in topics}
    todo = {p for p in topics if position[p] < end[p]}
    count, files, started = 0, 0, time.time()
    while todo:
        for msg in consumer.consume(10_000, timeout=5):
            if msg.error():
                raise KafkaException(msg.error())
            p, offset = msg.partition(), msg.offset()
            if p not in todo or offset >= end[p]:
                continue
            if offset != position[p]:
                raise SystemExit(f"partition {p}: expected offset {position[p]}, got {offset}")
            position[p] = offset + 1
            buffers[p].append((offset, msg.timestamp()[1], msg.value() or b""))
            count += 1
            if len(buffers[p]) >= chunk or position[p] == end[p]:
                write(folder, p, buffers[p])
                files += 1
                buffers[p] = []
                if position[p] == end[p]:
                    todo.discard(p)
    consumer.close()
    seconds = time.time() - started
    return {"messages": count, "files": files, "seconds": round(seconds, 1),
            "per_second": round(count / seconds) if count else 0}


def record(folder: Path, out: dict) -> list[str]:
    """List every file not listed before, one line per finished run, so each can be uploaded.

    Files left by a run that was killed are not listed yet, so the next run includes them.
    """
    runs = folder / "runs.jsonl"
    listed = {n for line in runs.read_bytes().splitlines() for n in orjson.loads(line)["names"]
              } if runs.exists() else set()
    new = sorted({p.name for p in folder.glob("p*.jsonl.gz")} - listed)
    if new:
        with runs.open("ab") as fh:
            fh.write(orjson.dumps({**out, "names": new}) + b"\n")
    return new


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--folder", type=Path, default=LANDING)
    ap.add_argument("--chunk", type=int, default=100_000)
    ap.add_argument("--topic", help="another topic than the configured one")
    ap.add_argument("--fresh", action="store_true", help="delete landed files, for a new topic")
    args = ap.parse_args()
    k = config()["kafka"]
    if args.fresh:
        for path in [*args.folder.glob("p*.jsonl.gz"), args.folder / "runs.jsonl"]:
            path.unlink(missing_ok=True)
    out = land(args.folder, k["bootstrap"], args.topic or k["topic"], args.chunk)
    record(args.folder, out)
    print(out)


if __name__ == "__main__":
    main()
