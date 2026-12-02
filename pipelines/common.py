"""Shared code for the Phase 3 Spark jobs: tables, temporal split, candidates and metrics.

All models are evaluated with the same protocol, which mirrors the product:

* the user's **top-5 train artists** (by plays) are the seeds, like the artists typed in the app;
* candidates are scored, artists already known in train are excluded, and only *recommendable*
  artists (hidden_gems / niche / less_known) are kept;
* the top-k list is compared with the artists the user **discovered after the cutoff**.

Runs on Databricks (Spark Connect); imported by the scripts in this folder.
"""

from __future__ import annotations

import math

GOLD = "workspace.out_of_the_bubble_gold"
ML = "workspace.out_of_the_bubble_ml"
TIERS = ("less_known", "niche", "hidden_gems")
CUTOFF = "2026-08-15"
N_SEEDS = 5
KS = (8, 50)
EVAL_USERS = 5000
MIN_TEST_ITEMS = 5
MIN_TRAIN_ITEMS = 5


def ml(name: str) -> str:
    return f"{ML}.{name}"


def get_spark():
    from pyspark.sql import SparkSession

    spark = SparkSession.builder.getOrCreate()
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {ML}")
    return spark


def save(df, name: str) -> None:
    (
        df.write.format("delta")
        .mode("overwrite")
        .option("overwriteSchema", "true")
        .saveAsTable(ml(name))
    )


# --------------------------------------------------------------------------- split


def build_split(spark, cutoff: str = CUTOFF) -> dict[str, int]:
    """Write artist_index, train, test, eval_users and eval_seeds for a cutoff date.

    train: pairs first listened before the cutoff. test: recommendable artists a user first
    listened to after the cutoff, restricted to artists that exist in train (a model cannot
    recommend an artist it has never seen; those are counted as cold start).
    """
    from pyspark.sql import Window
    from pyspark.sql import functions as F

    matrix = spark.table(f"{GOLD}.user_artist_matrix")
    popularity = spark.table(f"{GOLD}.artist_popularity")
    before = F.col("first_listen") < F.lit(cutoff).cast("timestamp")

    train_pairs = matrix.where(before)
    train_artists = train_pairs.groupBy("artist_mbid").agg(
        F.countDistinct("user_id").alias("train_listeners")
    )
    index = (
        train_artists.join(popularity, "artist_mbid")
        .withColumn(
            "item",
            (F.row_number().over(Window.orderBy(F.desc("train_listeners"), "artist_mbid")) - 1),
        )
        .select(
            F.col("item").cast("int"),
            "artist_mbid",
            "name",
            "listeners",
            "train_listeners",
            "tier",
            "is_recommendable",
            "top_genre",
        )
    )
    save(index, "artist_index")
    index = spark.table(ml("artist_index"))

    train = train_pairs.join(index.select("artist_mbid", "item"), "artist_mbid").select(
        F.col("user_id").cast("int"), "item", "plays", "weight"
    )
    save(train, "train")
    train = spark.table(ml("train"))

    after = matrix.where(~before).join(
        popularity.where("is_recommendable").select("artist_mbid"), "artist_mbid"
    )
    test = after.join(index.select("artist_mbid", "item"), "artist_mbid").select(
        F.col("user_id").cast("int"), "item"
    )
    save(test, "test")
    test = spark.table(ml("test"))

    counts = (
        test.groupBy("user_id")
        .agg(F.count("*").alias("test_items"))
        .join(train.groupBy("user_id").agg(F.count("*").alias("train_items")), "user_id")
        .where((F.col("test_items") >= MIN_TEST_ITEMS) & (F.col("train_items") >= MIN_TRAIN_ITEMS))
    )
    eval_users = counts.orderBy(F.xxhash64("user_id"), "user_id").limit(EVAL_USERS)
    save(eval_users, "eval_users")
    eval_users = spark.table(ml("eval_users"))

    by_plays = Window.partitionBy("user_id").orderBy(F.desc("plays"), "item")
    seeds = (
        train.join(eval_users.select("user_id"), "user_id")
        .withColumn("seed_rank", F.row_number().over(by_plays))
        .where(F.col("seed_rank") <= N_SEEDS)
        .select("user_id", F.col("item").alias("seed"), "seed_rank")
    )
    save(seeds, "eval_seeds")

    return split_stats(spark, after.count())


def split_stats(spark, test_pairs_incl_cold_start: int | None = None) -> dict[str, int]:
    train, test = spark.table(ml("train")), spark.table(ml("test"))
    stats = {
        "artists_in_train": spark.table(ml("artist_index")).count(),
        "train_pairs": train.count(),
        "test_pairs": test.count(),
        "eval_users": spark.table(ml("eval_users")).count(),
    }
    if test_pairs_incl_cold_start is not None:
        stats["test_pairs_cold_start"] = test_pairs_incl_cold_start - stats["test_pairs"]
    return stats


# --------------------------------------------------------------------------- candidates


def known_items(spark):
    """(user_id, item) pairs known in train, for the evaluation users only."""
    eval_users = spark.table(ml("eval_users")).select("user_id")
    return spark.table(ml("train")).join(eval_users, "user_id").select("user_id", "item")


def candidates_from_neighbors(spark, neighbors_table: str):
    """Score = sum of the similarities to the user's seeds; known artists excluded."""
    from pyspark.sql import functions as F

    neighbors = spark.table(neighbors_table)
    seeds = spark.table(ml("eval_seeds"))
    scored = (
        seeds.join(neighbors, seeds.seed == neighbors.item)
        .groupBy(seeds.user_id, neighbors.neighbor)
        .agg(F.sum("similarity").alias("score"))
        .withColumnRenamed("neighbor", "item")
    )
    return scored.join(known_items(spark), ["user_id", "item"], "left_anti")


def candidates_popular(spark, per_tier: int = 500):
    """Baseline: the most-listened recommendable artists (in train), the same for every user."""
    from pyspark.sql import Window
    from pyspark.sql import functions as F

    index = spark.table(ml("artist_index")).where("is_recommendable")
    in_tier = Window.partitionBy("tier").orderBy(F.desc("train_listeners"), "item")
    top = (
        index.withColumn("r", F.row_number().over(in_tier))
        .where(F.col("r") <= per_tier)
        .select("item", F.col("train_listeners").cast("double").alias("score"))
    )
    users = spark.table(ml("eval_users")).select("user_id")
    return users.crossJoin(top).join(known_items(spark), ["user_id", "item"], "left_anti")


# --------------------------------------------------------------------------- metrics


def evaluate(spark, candidates) -> dict[str, float]:
    """Metrics for all recommendable tiers together and for each tier, at each k in KS.

    candidates: DataFrame(user_id, item, score) for the evaluation users, known items removed.
    For a tier, both the candidates and the user's test items are restricted to that tier and
    only users with at least one test item in the tier are evaluated (as in the app, where the
    user picks one tier).
    """
    from pyspark.sql import Window
    from pyspark.sql import functions as F

    index = spark.table(ml("artist_index"))
    n_users = spark.table(ml("train")).select("user_id").distinct().count()
    test = spark.table(ml("test")).join(spark.table(ml("eval_users")).select("user_id"), "user_id")
    cands = candidates.join(
        index.where("is_recommendable").select("item", "tier", "train_listeners"), "item"
    )
    test = test.join(index.select("item", "tier"), "item")

    metrics: dict[str, float] = {}
    for tier in ("all", *TIERS):
        c = cands if tier == "all" else cands.where(F.col("tier") == tier)
        t = test if tier == "all" else test.where(F.col("tier") == tier)
        t_counts = t.groupBy("user_id").agg(F.count("*").alias("n_test"))
        rank = Window.partitionBy("user_id").orderBy(F.desc("score"), "item")
        top = (
            c.join(t_counts.select("user_id"), "user_id")
            .withColumn("rank", F.row_number().over(rank))
            .where(F.col("rank") <= max(KS))
            .join(
                t.select("user_id", "item").withColumn("hit", F.lit(1)), ["user_id", "item"], "left"
            )
            .fillna(0, ["hit"])
        )
        tier_items = (
            index.where("is_recommendable").count()
            if tier == "all"
            else index.where(F.col("tier") == tier).count()
        )
        for k in KS:
            per_user = (
                t_counts.join(
                    top.where(F.col("rank") <= k)
                    .groupBy("user_id")
                    .agg(F.sum("hit").alias("hits"), F.count("*").alias("n_recs")),
                    "user_id",
                    "left",
                )
                .fillna(0, ["hits", "n_recs"])
                .agg(
                    F.count("*").alias("users"),
                    F.avg(F.col("hits") / F.col("n_test")).alias("recall"),
                    F.avg(F.col("hits") / F.lit(k)).alias("precision"),
                    F.avg((F.col("hits") > 0).cast("double")).alias("hit_rate"),
                    F.avg((F.col("n_recs") < k).cast("double")).alias("short_lists"),
                )
                .first()
            )
            recs = (
                top.where(F.col("rank") <= k)
                .agg(
                    F.countDistinct("item").alias("distinct_items"),
                    F.avg("train_listeners").alias("mean_listeners"),
                    F.avg(-F.log2(F.col("train_listeners") / F.lit(n_users))).alias("novelty"),
                )
                .first()
            )
            prefix = f"{tier}.k{k}"
            metrics[f"{prefix}.users"] = float(per_user["users"])
            metrics[f"{prefix}.recall"] = float(per_user["recall"] or 0)
            metrics[f"{prefix}.precision"] = float(per_user["precision"] or 0)
            metrics[f"{prefix}.hit_rate"] = float(per_user["hit_rate"] or 0)
            metrics[f"{prefix}.short_lists"] = float(per_user["short_lists"] or 0)
            metrics[f"{prefix}.coverage"] = float(recs["distinct_items"] or 0) / max(tier_items, 1)
            metrics[f"{prefix}.mean_listeners"] = float(recs["mean_listeners"] or math.nan)
            metrics[f"{prefix}.novelty"] = float(recs["novelty"] or math.nan)
    return metrics


def log_run(
    spark, model: str, params: dict, metrics: dict[str, float], extra: dict | None = None
) -> None:
    """Log to the MLflow experiment and append to the ml.eval_results table."""
    import datetime as dt

    import mlflow

    user = spark.sql("select current_user()").first()[0]
    mlflow.set_experiment(f"/Users/{user}/out_of_the_bubble_experiments")
    with mlflow.start_run(run_name=model) as run:
        mlflow.log_params({**params, "cutoff": CUTOFF, "n_seeds": N_SEEDS})
        clean = {k: v for k, v in metrics.items() if not math.isnan(v)}
        mlflow.log_metrics({k.replace(".", "/"): v for k, v in clean.items()})
        if extra:
            mlflow.log_dict(extra, "extra.json")
    rows = [
        (model, run.info.run_id, dt.datetime.now(dt.UTC).replace(tzinfo=None), k, float(v))
        for k, v in metrics.items()
    ]
    df = spark.createDataFrame(
        rows, "model string, run_id string, at timestamp, metric string, value double"
    )
    df.write.format("delta").mode("append").saveAsTable(ml("eval_results"))
    print(f"MLflow run {run.info.run_id}")
    for tier in ("all", *TIERS):
        print(
            f"{model:<14} {tier:<12} "
            + " ".join(
                f"k{k}: recall={metrics[f'{tier}.k{k}.recall']:.4f} "
                f"hit={metrics[f'{tier}.k{k}.hit_rate']:.3f}"
                for k in KS
            )
            + f" | cov@8={metrics[f'{tier}.k8.coverage']:.4f}"
            f" listeners@8={metrics[f'{tier}.k8.mean_listeners']:.0f}"
            f" users={metrics[f'{tier}.k8.users']:.0f}"
        )
