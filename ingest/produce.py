"""Publish one wave of gateway events to Kafka in arrival order.

The Kafka timestamp is set to the arrival time from 2023 or 2024, so the topic must not expire
messages by age (retention.ms = -1). With the default 7 days the broker would delete them.
"""
from __future__ import annotations

import argparse
import time

import pyarrow.parquet as pq
from confluent_kafka import Producer
from confluent_kafka.admin import AdminClient, NewTopic

from common import EVENTS, config


def ensure_topic(bootstrap: str, topic: str, partitions: int, reset: bool = False) -> None:
    admin = AdminClient({"bootstrap.servers": bootstrap})
    if reset and topic in admin.list_topics(timeout=10).topics:
        for future in admin.delete_topics([topic]).values():
            future.result()
        while topic in admin.list_topics(timeout=10).topics:
            time.sleep(0.5)
        time.sleep(2)
    if topic not in admin.list_topics(timeout=10).topics:
        new = NewTopic(topic, num_partitions=partitions, replication_factor=1,
                       config={"retention.ms": "-1", "compression.type": "producer"})
        for future in admin.create_topics([new]).values():
            future.result()


def produce(path, bootstrap: str, topic: str) -> dict:
    failed: list[str] = []

    def report(err, _msg) -> None:
        if err is not None:
            failed.append(str(err))

    producer = Producer({"bootstrap.servers": bootstrap, "enable.idempotence": True,
                         "compression.type": "zstd", "linger.ms": 50, "batch.size": 1_000_000,
                         "queue.buffering.max.messages": 500_000, "on_delivery": report})
    sent, started = 0, time.time()
    for batch in pq.ParquetFile(path).iter_batches(batch_size=50_000):
        ids, times, payloads = (batch.column(i).to_pylist() for i in range(3))
        for event_id, ts, payload in zip(ids, times, payloads, strict=True):
            while True:
                try:
                    producer.produce(topic, value=payload, key=event_id, timestamp=ts)
                    break
                except BufferError:
                    producer.poll(0.1)
        sent += len(ids)
        producer.poll(0)
    producer.flush()
    if failed:
        raise SystemExit(f"{len(failed)} messages failed, first: {failed[0]}")
    seconds = time.time() - started
    return {"messages": sent, "seconds": round(seconds, 1), "per_second": round(sent / seconds)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("wave", type=int)
    ap.add_argument("--reset", action="store_true", help="delete and recreate the topic first")
    args = ap.parse_args()
    k = config()["kafka"]
    ensure_topic(k["bootstrap"], k["topic"], k["partitions"], args.reset)
    print(produce(EVENTS / f"wave_{args.wave}.parquet", k["bootstrap"], k["topic"]))


if __name__ == "__main__":
    main()
