"""Export the artist-level serving tables to the ``serving`` Volume as single Parquet files.

Only artist-level data leaves Databricks: no user ids, no user x artist rows. The universe is the
set of artists that appear in ``gold.artist_neighbors`` (as artist or neighbor), each with a
compact integer ``artist_id`` (most listened first) so the app's files stay small:

* ``artist_index``: artist_id, artist_mbid, name, sort_name, disambiguation, listeners
  (autocomplete and links);
* ``artist_popularity``: artist_id, listeners, tier, is_recommendable, top_genre, country,
  artist_type, begin_year;
* ``artist_neighbors``: artist_id, neighbor_id, rank, similarity, co_listeners;
* ``artist_relations``: artist_id, related_id, relation_types (MusicBrainz "same project"
  relationships: band members, aliases, collaborations; both directions);
* ``artist_aliases``: artist_id, alias (other MusicBrainz names, for search: "방탄소년단" for
  BTS); the main name itself is left out.

Output: /Volumes/workspace/out_of_the_bubble/serving/<snapshot>/<table>/part-*.parquet
"""

from __future__ import annotations

import argparse
import os
import sys

# Serverless runs the file through exec(), so __file__ may be undefined: fall back to argv[0].
sys.path.insert(0, os.path.dirname(os.path.abspath(globals().get("__file__") or sys.argv[0])))

import common  # noqa: E402

SILVER = "workspace.out_of_the_bubble_silver"
VOLUME = "workspace.out_of_the_bubble.serving"


def main() -> None:
    from pyspark.sql import Window
    from pyspark.sql import functions as F

    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", required=True)
    args = parser.parse_args()
    spark = common.get_spark()
    spark.sql(f"CREATE VOLUME IF NOT EXISTS {VOLUME}")
    out = f"/Volumes/{VOLUME.replace('.', '/')}/{args.snapshot}"

    neighbors = spark.table(f"{common.GOLD}.artist_neighbors")
    popularity = spark.table(f"{common.GOLD}.artist_popularity")
    universe = (
        neighbors.select("artist_mbid")
        .union(neighbors.select(F.col("neighbor_mbid").alias("artist_mbid")))
        .distinct()
    )
    ids = (
        universe.join(popularity.select("artist_mbid", "listeners"), "artist_mbid")
        .withColumn(
            "artist_id",
            (F.row_number().over(Window.orderBy(F.desc("listeners"), "artist_mbid")) - 1).cast(
                "int"
            ),
        )
        .select("artist_id", "artist_mbid")
    )
    meta = spark.table(f"{SILVER}.stg_artist_metadata")
    tables = {
        "artist_index": ids.join(popularity, "artist_mbid")
        .join(meta.select("artist_mbid", "sort_name", "disambiguation"), "artist_mbid", "left")
        .select(
            "artist_id",
            "artist_mbid",
            "name",
            "sort_name",
            "disambiguation",
            F.col("listeners").cast("int"),
        ),
        "artist_popularity": ids.join(popularity, "artist_mbid").select(
            "artist_id",
            F.col("listeners").cast("int"),
            "tier",
            "is_recommendable",
            "top_genre",
            "country",
            "artist_type",
            F.col("begin_year").cast("int"),
        ),
        "artist_neighbors": neighbors.join(ids, "artist_mbid")
        .join(
            ids.select(
                F.col("artist_mbid").alias("neighbor_mbid"),
                F.col("artist_id").alias("neighbor_id"),
            ),
            "neighbor_mbid",
        )
        .select(
            "artist_id",
            "neighbor_id",
            F.col("rank").cast("smallint"),
            F.col("similarity").cast("float"),
            F.col("co_listeners").cast("int"),
        ),
    }
    pairs = spark.table(f"{SILVER}.int_same_project_pairs")
    tables["artist_relations"] = (
        pairs.join(ids, "artist_mbid")
        .join(
            ids.select(
                F.col("artist_mbid").alias("related_mbid"),
                F.col("artist_id").alias("related_id"),
            ),
            "related_mbid",
        )
        .select(
            "artist_id",
            "related_id",
            F.array_join("relation_types", ", ").alias("relation_types"),
        )
    )
    names = tables["artist_index"].select("artist_id", "name")
    tables["artist_aliases"] = (
        spark.table(f"{SILVER}.stg_artist_aliases")
        .join(ids, "artist_mbid")
        .join(names, "artist_id")
        .where(F.lower("alias") != F.lower("name"))
        .select("artist_id", "alias")
        .distinct()
    )
    sort_keys = {
        "artist_index": ["artist_id"],
        "artist_popularity": ["artist_id"],
        "artist_neighbors": ["artist_id", "rank"],
        "artist_relations": ["artist_id", "related_id"],
        "artist_aliases": ["artist_id", "alias"],
    }
    for name, df in tables.items():
        forbidden = {c for c in df.columns if "user" in c.lower()}
        if forbidden:
            raise RuntimeError(f"{name} must not contain user columns: {forbidden}")
        path = f"{out}/{name}"
        (
            df.orderBy(*sort_keys[name])
            .coalesce(1)
            .write.mode("overwrite")
            .option("compression", "zstd")
            .parquet(path)
        )
        print(f"{name}: {spark.read.parquet(path).count():,} rows -> {path}")


if __name__ == "__main__":
    main()
