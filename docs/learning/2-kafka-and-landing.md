# 2. Kafka and landing

## What we built
A producer, a six-partition topic, and a landing process that writes each offset to disk exactly once.

## What to remember
- "Exactly once" here is at-least-once delivery plus a sink that records its own position. The file name is the commit.
- Kafka gives order within a partition only. Keying by event id puts retries of one event in the same partition.
- Messages carry 2023 and 2024 timestamps. With the default seven-day retention the broker may delete them, so the topic keeps messages forever.
- Producer idempotence stops the client library from repeating a send. It does not stop an application from sending the same event twice.

## Interview questions
1. *Why not commit offsets to Kafka?* Data and offset would be two separate writes. A crash between them loses or repeats data. One atomic rename cannot be half done.
2. *What happens on `kill -9`?* The temporary file is ignored and the next run starts after the last finished file. Tested five times on 1.2M messages: `results/kill_drill.json`.
3. *What if someone recreates the topic?* Offsets restart at zero. Landing refuses to run when its files are ahead of the topic.
4. *How would this change with a managed broker?* Structured Streaming could read Kafka directly, with offsets in the checkpoint. The billing models would not change.
