"""Quality gate of a refresh: the last task of the Databricks job, before anything is published.

Computes a few figures of the new snapshot and compares them with the last snapshot that
passed (table ``out_of_the_bubble_ml.refresh_metrics``). The task fails, and the refresh stops
before Hugging Face, when a figure is outside its absolute range or moved by more than
``MAX_CHANGE`` since the last good snapshot. Every run appends its figures and verdict.

Pure checks live in ``check()`` (tested offline); Spark is only used to compute the figures.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

# Serverless runs the file through exec(), so __file__ may be undefined: fall back to argv[0].
sys.path.insert(0, os.path.dirname(os.path.abspath(globals().get("__file__") or sys.argv[0])))

MAX_CHANGE = 0.25  # +-25% against the last good snapshot
# Absolute sanity ranges (min, max); None = no bound. From the 15 Nov 2026 snapshot:
# MBID share 0.851, 87,373 users, 177,230 recommendable artists (183,164 with less_known up to
# 2,999; mainstream from 2,000 since 12/12/2026), 11.3 M neighbor rows.
RANGES = {
    "share_with_artist_mbid": (0.80, 0.90),
    "matrix_users": (50_000, None),
    "matrix_pairs": (20_000_000, None),
    "recommendable_artists": (100_000, None),
    "neighbor_rows": (5_000_000, None),
    "artists_with_neighbors": (100_000, None),
    "bot_share": (0.0, 0.05),
}
COMPARED = ("matrix_users", "matrix_pairs", "recommendable_artists", "neighbor_rows")


def check(figures: dict[str, float], previous: dict[str, float] | None) -> list[str]:
    """Problems found (empty = pass)."""
    problems = []
    for name, (low, high) in RANGES.items():
        value = figures.get(name)
        if value is None:
            problems.append(f"{name}: missing")
        elif (low is not None and value < low) or (high is not None and value > high):
            problems.append(f"{name} = {value} outside [{low}, {high}]")
    for name in COMPARED if previous else ():
        old, new = previous.get(name), figures.get(name)
        if old and new is not None and abs(new - old) / old > MAX_CHANGE:
            problems.append(f"{name} changed {new / old - 1:+.0%} ({old} -> {new})")
    return problems


def main() -> None:
    import common
    from pyspark.sql import functions as F

    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--landing", default="/Volumes/workspace/out_of_the_bubble/landing")
    args = parser.parse_args()
    spark = common.get_spark()

    with open(f"{args.landing}/{args.snapshot}/listens_report.json") as report_file:
        report = json.load(report_file)
    matrix = spark.table(f"{common.GOLD}.user_artist_matrix")
    popularity = spark.table(f"{common.GOLD}.artist_popularity")
    neighbors = spark.table(f"{common.GOLD}.artist_neighbors")
    users = spark.table("workspace.out_of_the_bubble_silver.int_users")
    figures = {
        "share_with_artist_mbid": report["share_with_artist_mbid"],
        "matrix_users": matrix.select("user_id").distinct().count(),
        "matrix_pairs": matrix.count(),
        "recommendable_artists": popularity.where(F.col("is_recommendable")).count(),
        "neighbor_rows": neighbors.count(),
        "artists_with_neighbors": neighbors.select("artist_mbid").distinct().count(),
        "bot_share": users.where(F.col("is_bot")).count() / max(users.count(), 1),
    }
    table = f"{common.ML}.refresh_metrics"
    previous = None
    if spark.catalog.tableExists(table):
        rows = (
            spark.table(table)
            .where(F.col("passed") & (F.col("snapshot") != args.snapshot))
            .orderBy(F.col("checked_at").desc())
            .limit(1)
            .collect()
        )
        previous = json.loads(rows[0]["figures"]) if rows else None
    problems = check(figures, previous)
    print(
        json.dumps(
            {
                "snapshot": args.snapshot,
                "figures": figures,
                "previous": previous,
                "problems": problems,
            },
            indent=2,
        )
    )
    spark.createDataFrame(
        [(args.snapshot, json.dumps(figures), not problems, "; ".join(problems))],
        "snapshot string, figures string, passed boolean, problems string",
    ).withColumn("checked_at", F.current_timestamp()).write.mode("append").saveAsTable(table)
    if problems:
        raise SystemExit("Quality gate failed: " + "; ".join(problems))
    print("Quality gate passed")


if __name__ == "__main__":
    main()
