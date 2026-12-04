"""Bronze layer: the extractor's Parquet files as Delta tables, unchanged.

Runs on Databricks (serverless job, see ``jobs/run_databricks.py``). Reads one snapshot from the
landing Volume and writes ``<catalog>.<schema>.<table>`` for each table, adding only lineage
columns (``_snapshot``, ``_source_file``, ``_ingested_at``). Each run overwrites the tables; Delta
keeps the previous versions (``DESCRIBE HISTORY`` / time travel).
"""

from __future__ import annotations

import argparse

TABLES = (
    "user_artist_listens",
    "user_activity",
    "artist_metadata",
    "artist_relations",
    "artist_aliases",
)


def main() -> None:
    from pyspark.sql import SparkSession
    from pyspark.sql import functions as F

    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--catalog", default="workspace")
    parser.add_argument("--landing", default="/Volumes/workspace/out_of_the_bubble/landing")
    parser.add_argument("--schema", default="out_of_the_bubble_bronze")
    parser.add_argument(
        "--tables", nargs="+", choices=TABLES, default=TABLES, help="only rebuild these tables"
    )
    args = parser.parse_args()

    spark = SparkSession.builder.getOrCreate()
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {args.catalog}.{args.schema}")
    for table in args.tables:
        source = f"{args.landing}/{args.snapshot}/{table}.parquet"
        target = f"{args.catalog}.{args.schema}.{table}"
        df = (
            spark.read.parquet(source)
            .withColumn("_snapshot", F.lit(args.snapshot))
            .withColumn("_source_file", F.lit(source))
            .withColumn("_ingested_at", F.current_timestamp())
        )
        (
            df.write.format("delta")
            .mode("overwrite")
            .option("overwriteSchema", "true")
            .saveAsTable(target)
        )
        rows = spark.table(target).count()
        print(f"{target}: {rows:,} rows from {source}")


if __name__ == "__main__":
    main()
