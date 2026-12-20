"""Ingest landing files into the bronze Delta tables with Auto Loader."""

from __future__ import annotations

import argparse

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql.functions import col, current_timestamp


DEFAULT_LANDING_PATH = "/Volumes/workspace/recon/landing"
CHECKPOINT_ROOT = "/Volumes/workspace/recon/_checkpoints"


def add_ingestion_metadata(df: DataFrame) -> DataFrame:
    """Add the source path and ingestion timestamp to an Auto Loader frame."""
    return df.withColumn("_source_file", col("_metadata.file_path")).withColumn(
        "_ingested_at", current_timestamp()
    )


def start_stream(
    spark: SparkSession,
    *,
    source_path: str,
    file_format: str,
    table_name: str,
    schema_location: str,
    checkpoint_location: str,
    path_glob_filter: str | None = None,
    header: bool = False,
):
    reader = (
        spark.readStream.format("cloudFiles")
        .option("cloudFiles.format", file_format)
        .option("cloudFiles.schemaLocation", schema_location)
        .option("cloudFiles.inferColumnTypes", "false")
        .option("cloudFiles.schemaEvolutionMode", "rescue")
        .option("rescuedDataColumn", "_rescued_data")
    )
    if path_glob_filter:
        reader = reader.option("pathGlobFilter", path_glob_filter)
    if header:
        reader = reader.option("header", "true")

    return (
        add_ingestion_metadata(reader.load(source_path))
        .writeStream
        .format("delta")
        .option("checkpointLocation", checkpoint_location)
        .trigger(availableNow=True)
        .toTable(table_name)
    )


def ingest(spark: SparkSession, landing_path: str = DEFAULT_LANDING_PATH) -> None:
    landing_path = landing_path.rstrip("/")
    streams = (
        {
            "source_path": f"{landing_path}/gateway",
            "file_format": "json",
            "table_name": "workspace.recon.bronze_gateway_events",
            "path_glob_filter": "events.jsonl",
        },
        {
            "source_path": f"{landing_path}/banks",
            "file_format": "csv",
            "table_name": "workspace.recon.bronze_bank_settlements",
            "path_glob_filter": "settlement*.csv",
            "header": True,
        },
        {
            "source_path": f"{landing_path}/ledger",
            "file_format": "csv",
            "table_name": "workspace.recon.bronze_ledger_initial",
            "path_glob_filter": "ledger.csv",
        },
    )
    queries = []
    table_names = []
    for config in streams:
        table_suffix = config["table_name"].rsplit(".", 1)[-1]
        table_checkpoint = f"{CHECKPOINT_ROOT}/{table_suffix}"
        query = start_stream(
            spark,
            **config,
            schema_location=f"{table_checkpoint}/schema",
            checkpoint_location=f"{table_checkpoint}/checkpoint",
        )
        queries.append(query)
        table_names.append(config["table_name"])

    for query in queries:
        query.awaitTermination()

    for table_name in table_names:
        count = spark.table(table_name).count()
        print(f"{table_name} row count: {count}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--landing-path", default=DEFAULT_LANDING_PATH)
    args, _ = parser.parse_known_args()
    spark = SparkSession.builder.getOrCreate()
    ingest(spark, args.landing_path)


if __name__ == "__main__":
    main()
