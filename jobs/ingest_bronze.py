"""Auto Loader: append each landed Kafka message to bronze once, payload untouched.

Files are read as text, so a broken payload is still kept as evidence. The stream checkpoint
records which files were read; (kafka_partition, kafka_offset) proves it afterwards in dbt tests.
"""
import sys

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

ENVELOPE = "partition INT, offset BIGINT, arrival_ms BIGINT, payload STRING"


def main() -> None:
    catalog, prefix = sys.argv[1:3]
    spark = SparkSession.builder.getOrCreate()
    root = f"/Volumes/{catalog}/{prefix}_bronze/files"
    raw = (spark.readStream.format("cloudFiles")
           .option("cloudFiles.format", "text")
           .load(f"{root}/landing")
           .select(F.from_json("value", ENVELOPE).alias("m"),
                   F.col("_metadata.file_name").alias("source_file")))
    query = (raw.select(F.col("m.partition").alias("kafka_partition"),
                        F.col("m.offset").alias("kafka_offset"),
                        F.timestamp_millis("m.arrival_ms").alias("arrival_time"),
                        F.col("m.payload").alias("payload"), "source_file",
                        F.current_timestamp().alias("loaded_at"))
             .writeStream.option("checkpointLocation", f"{root}/_checkpoints/usage_raw")
             .trigger(availableNow=True)
             .toTable(f"{catalog}.{prefix}_bronze.usage_raw"))
    query.awaitTermination()
    row = spark.sql(f"SELECT count(*) AS n, max(arrival_time) AS latest "
                    f"FROM {catalog}.{prefix}_bronze.usage_raw").collect()[0]
    print(row)


if __name__ == "__main__":
    main()
