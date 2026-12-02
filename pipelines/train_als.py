"""ALS (implicit feedback) on the train split, cosine neighbors from the item factors, evaluation.

ALS factorizes the user x artist matrix into user and artist vectors (embeddings). With implicit
feedback the input value is a confidence, not a rating: here weight = ln(1 + plays), and Spark
uses confidence = 1 + alpha * weight. Two artists are similar if their vectors point the same way.

Neighbors: top-k cosine per artist, computed on the driver with numpy in blocks (185k x rank
floats fit in memory; a Spark cross join of 185k x 185k would not). Written to
ml.neighbors_als(item, neighbor, rank, similarity) and ml.als_item_factors.
"""

from __future__ import annotations

import argparse
import os
import sys
import time

# Serverless runs the file through exec(), so __file__ may be undefined: fall back to argv[0].
sys.path.insert(0, os.path.dirname(os.path.abspath(globals().get("__file__") or sys.argv[0])))

import common  # noqa: E402

BLOCK = 512
CHUNK_ROWS = 1_000_000


def top_k_cosine(ids, factors, k: int):
    """Yield (item, neighbor, rank, similarity) arrays, block by block, excluding self."""
    import numpy as np

    norms = np.linalg.norm(factors, axis=1, keepdims=True)
    unit = (factors / np.maximum(norms, 1e-12)).astype(np.float32)
    for start in range(0, len(unit), BLOCK):
        block = unit[start : start + BLOCK]
        sims = block @ unit.T
        rows = np.arange(len(block))
        sims[rows, start + rows] = -np.inf  # not your own neighbor
        part = np.argpartition(-sims, k, axis=1)[:, :k]
        part_sims = np.take_along_axis(sims, part, axis=1)
        order = np.argsort(-part_sims, axis=1, kind="stable")
        nbr = np.take_along_axis(part, order, axis=1)
        nbr_sims = np.take_along_axis(part_sims, order, axis=1)
        yield (
            np.repeat(ids[start : start + BLOCK], k),
            ids[nbr].ravel(),
            np.tile(np.arange(1, k + 1, dtype=np.int32), len(block)),
            nbr_sims.ravel().astype(np.float64),
        )


def main() -> None:
    import numpy as np
    import pandas as pd
    from pyspark.ml.recommendation import ALS

    parser = argparse.ArgumentParser()
    parser.add_argument("--rank", type=int, default=64)
    parser.add_argument("--reg", type=float, default=0.1)
    parser.add_argument("--alpha", type=float, default=1.0)
    parser.add_argument("--max-iter", type=int, default=10)
    parser.add_argument("--top-k", type=int, default=100)
    args = parser.parse_args()
    spark = common.get_spark()

    started = time.time()
    als = ALS(
        userCol="user_id",
        itemCol="item",
        ratingCol="weight",
        implicitPrefs=True,
        rank=args.rank,
        regParam=args.reg,
        alpha=args.alpha,
        maxIter=args.max_iter,
        seed=42,
        coldStartStrategy="drop",
    )
    model = als.fit(spark.table(common.ml("train")))
    train_seconds = time.time() - started
    print(f"ALS trained in {train_seconds:.0f} s")

    factors_df = model.itemFactors.toPandas().sort_values("id")
    ids = factors_df["id"].to_numpy(dtype=np.int32)
    factors = np.vstack(factors_df["features"].to_numpy()).astype(np.float32)
    common.save(
        spark.createDataFrame(
            pd.DataFrame({"item": ids, "features": list(factors.astype(float))}),
            "item int, features array<double>",
        ),
        "als_item_factors",
    )

    started = time.time()
    first, buffer, buffered = True, [], 0
    schema = "item int, neighbor int, rank int, similarity double"

    def flush() -> None:
        nonlocal first, buffer, buffered
        frame = pd.DataFrame(
            {
                "item": np.concatenate([b[0] for b in buffer]),
                "neighbor": np.concatenate([b[1] for b in buffer]),
                "rank": np.concatenate([b[2] for b in buffer]),
                "similarity": np.concatenate([b[3] for b in buffer]),
            }
        )
        writer = spark.createDataFrame(frame, schema).write.format("delta")
        if first:
            writer.mode("overwrite").option("overwriteSchema", "true")
        else:
            writer.mode("append")
        writer.saveAsTable(common.ml("neighbors_als"))
        first, buffer, buffered = False, [], 0

    for chunk in top_k_cosine(ids, factors, args.top_k):
        buffer.append(chunk)
        buffered += len(chunk[0])
        if buffered >= CHUNK_ROWS:
            flush()
    if buffer:
        flush()
    neighbor_seconds = time.time() - started
    print(f"neighbors_als: {len(ids) * args.top_k:,} rows in {neighbor_seconds:.0f} s")

    metrics = common.evaluate(
        spark, common.candidates_from_neighbors(spark, common.ml("neighbors_als"))
    )
    common.log_run(
        spark,
        f"als_r{args.rank}_a{args.alpha:g}",
        {"model": "als", **vars(args)},
        {
            **metrics,
            "train_seconds": train_seconds,
            "neighbor_seconds": neighbor_seconds,
            "items_with_neighbors": float(len(ids)),
        },
    )


if __name__ == "__main__":
    main()
