"""Baseline: artist neighbors by normalized pointwise mutual information (NPMI) of co-listening.

PMI(a, b) = ln( P(a, b) / (P(a) P(b)) ) with P estimated over users; NPMI divides it by
-ln P(a, b) so it lies in [-1, 1]. To bound the self-join, each user contributes at most their
top ``--max-items-per-user`` artists by plays; pairs need ``--min-co-listeners`` users.
Writes ml.neighbors_pmi(item, neighbor, rank, similarity) and evaluates it.
"""

from __future__ import annotations

import argparse
import os
import sys
import time

# Serverless runs the file through exec(), so __file__ may be undefined: fall back to argv[0].
sys.path.insert(0, os.path.dirname(os.path.abspath(globals().get("__file__") or sys.argv[0])))

import common  # noqa: E402

SAME_PROJECT_PAIRS = "workspace.out_of_the_bubble_silver.int_same_project_pairs"


def pmi_neighbors(
    listens, max_items_per_user: int, min_co_listeners: int, top_k: int, excluded=None
):
    """Top-k NPMI neighbors from a DataFrame(user_id, item, plays); item can be int or MBID.

    ``excluded``: optional DataFrame(item, neighbor) of pairs removed *before* ranking (shared
    credits), so each artist's top-k is refilled with real neighbors.
    """
    from pyspark.sql import Window
    from pyspark.sql import functions as F

    by_plays = Window.partitionBy("user_id").orderBy(F.desc("plays"), "item")
    capped = (
        listens.withColumn("r", F.row_number().over(by_plays))
        .where(F.col("r") <= max_items_per_user)
        .select("user_id", "item")
    )
    n_users = capped.select("user_id").distinct().count()
    item_counts = capped.groupBy("item").agg(F.count("*").alias("n"))
    a, b = capped.alias("a"), capped.alias("b")
    pairs = (
        a.join(b, (F.col("a.user_id") == F.col("b.user_id")) & (F.col("a.item") < F.col("b.item")))
        .groupBy(F.col("a.item").alias("i"), F.col("b.item").alias("j"))
        .agg(F.count("*").alias("c"))
        .where(F.col("c") >= min_co_listeners)
    )
    na = item_counts.select(F.col("item").alias("i"), F.col("n").alias("ni"))
    nb = item_counts.select(F.col("item").alias("j"), F.col("n").alias("nj"))
    p_ab = F.col("c") / F.lit(n_users)
    npmi = (
        pairs.join(na, "i")
        .join(nb, "j")
        .withColumn(
            "similarity",
            F.log(p_ab / ((F.col("ni") / F.lit(n_users)) * (F.col("nj") / F.lit(n_users))))
            / -F.log(p_ab),
        )
    )
    both = npmi.select(
        F.col("i").alias("item"), F.col("j").alias("neighbor"), "similarity", "c"
    ).unionByName(
        npmi.select(F.col("j").alias("item"), F.col("i").alias("neighbor"), "similarity", "c")
    )
    if excluded is not None:
        both = both.join(excluded, ["item", "neighbor"], "left_anti")
    best = Window.partitionBy("item").orderBy(F.desc("similarity"), F.desc("c"), "neighbor")
    return (
        both.withColumn("rank", F.row_number().over(best))
        .where(F.col("rank") <= top_k)
        .select("item", "neighbor", F.col("rank").cast("int"), "similarity", "c")
    )


def main() -> None:
    from pyspark.sql import functions as F

    parser = argparse.ArgumentParser()
    parser.add_argument("--max-items-per-user", type=int, default=250)
    parser.add_argument("--min-co-listeners", type=int, default=3)
    parser.add_argument("--top-k", type=int, default=100)
    parser.add_argument(
        "--full",
        action="store_true",
        help="production: all 24 months, by MBID, into gold.artist_neighbors (no evaluation)",
    )
    parser.add_argument(
        "--keep-related",
        action="store_true",
        help="do not remove same-project pairs (band members, aliases...): for comparison",
    )
    args = parser.parse_args()
    spark = common.get_spark()
    started = time.time()
    params = (args.max_items_per_user, args.min_co_listeners, args.top_k)
    related = spark.table(SAME_PROJECT_PAIRS).select(
        F.col("artist_mbid").alias("item"), F.col("related_mbid").alias("neighbor")
    )

    if args.full:
        matrix = spark.table(f"{common.GOLD}.user_artist_matrix").select(
            "user_id", F.col("artist_mbid").alias("item"), "plays"
        )
        excluded = None if args.keep_related else related
        neighbors = pmi_neighbors(matrix, *params, excluded=excluded).select(
            F.col("item").alias("artist_mbid"),
            F.col("neighbor").alias("neighbor_mbid"),
            "rank",
            "similarity",
            F.col("c").alias("co_listeners"),
            F.lit("pmi").alias("model"),
        )
        target = f"{common.GOLD}.artist_neighbors"
        (
            neighbors.write.format("delta")
            .mode("overwrite")
            .option("overwriteSchema", "true")
            .saveAsTable(target)
        )
        stats = (
            spark.table(target)
            .agg(F.countDistinct("artist_mbid").alias("artists"), F.count("*").alias("rows"))
            .first()
        )
        print(
            f"{target}: {stats['rows']:,} rows, {stats['artists']:,} artists, "
            f"built in {time.time() - started:.0f} s"
        )
        return

    excluded = None
    if not args.keep_related:  # MBID pairs -> integer item pairs of the train index
        index = spark.table(common.ml("artist_index"))
        a = index.select(F.col("artist_mbid").alias("a_mbid"), F.col("item").alias("a_id"))
        b = index.select(F.col("artist_mbid").alias("b_mbid"), F.col("item").alias("b_id"))
        excluded = (
            related.join(a, F.col("item") == F.col("a_mbid"))
            .join(b, F.col("neighbor") == F.col("b_mbid"))
            .select(F.col("a_id").alias("item"), F.col("b_id").alias("neighbor"))
        )
    neighbors = pmi_neighbors(spark.table(common.ml("train")), *params, excluded=excluded)
    common.save(neighbors, "neighbors_pmi")
    neighbors = spark.table(common.ml("neighbors_pmi"))
    stats = neighbors.agg(
        F.countDistinct("item").alias("items_with_neighbors"),
        F.count("*").alias("rows"),
        F.avg("similarity").alias("mean_similarity"),
    ).first()
    build_seconds = time.time() - started
    print(
        f"neighbors_pmi: {stats['rows']:,} rows, {stats['items_with_neighbors']:,} items, "
        f"mean NPMI {stats['mean_similarity']:.3f}, built in {build_seconds:.0f} s"
    )

    metrics = common.evaluate(
        spark, common.candidates_from_neighbors(spark, common.ml("neighbors_pmi"))
    )
    common.log_run(
        spark,
        f"pmi_u{args.max_items_per_user}_c{args.min_co_listeners}"
        + ("" if args.keep_related else "_xrel"),
        {"model": "pmi", **vars(args)},
        {
            **metrics,
            "build_seconds": build_seconds,
            "items_with_neighbors": float(stats["items_with_neighbors"]),
        },
    )


if __name__ == "__main__":
    main()
