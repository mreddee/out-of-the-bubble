"""Blend of the PMI and ALS neighbor tables: similarity = w * NPMI + (1 - w) * ALS cosine.

A pair missing from one table contributes 0 for that model, so pairs found by both models are
favored. Keeps the top-k per artist, writes ml.neighbors_blend and evaluates it.
"""

from __future__ import annotations

import argparse
import os
import sys

# Serverless runs the file through exec(), so __file__ may be undefined: fall back to argv[0].
sys.path.insert(0, os.path.dirname(os.path.abspath(globals().get("__file__") or sys.argv[0])))

import common  # noqa: E402


def main() -> None:
    from pyspark.sql import Window
    from pyspark.sql import functions as F

    parser = argparse.ArgumentParser()
    parser.add_argument("--pmi-weight", type=float, default=0.5)
    parser.add_argument("--top-k", type=int, default=100)
    args = parser.parse_args()
    spark = common.get_spark()
    w = args.pmi_weight

    pmi = spark.table(common.ml("neighbors_pmi")).select(
        "item", "neighbor", (F.col("similarity") * w).alias("s")
    )
    als = spark.table(common.ml("neighbors_als")).select(
        "item", "neighbor", (F.col("similarity") * (1 - w)).alias("s")
    )
    best = Window.partitionBy("item").orderBy(F.desc("similarity"), "neighbor")
    blend = (
        pmi.unionByName(als)
        .groupBy("item", "neighbor")
        .agg(F.sum("s").alias("similarity"))
        .withColumn("rank", F.row_number().over(best))
        .where(F.col("rank") <= args.top_k)
        .select("item", "neighbor", F.col("rank").cast("int"), "similarity")
    )
    common.save(blend, "neighbors_blend")
    metrics = common.evaluate(
        spark, common.candidates_from_neighbors(spark, common.ml("neighbors_blend"))
    )
    common.log_run(spark, f"blend_w{w:g}", {"model": "blend", **vars(args)}, metrics)


if __name__ == "__main__":
    main()
