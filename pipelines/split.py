"""Temporal split for the backtest (see common.build_split) and the popularity baseline."""

from __future__ import annotations

import argparse
import os
import sys

# Serverless runs the file through exec(), so __file__ may be undefined: fall back to argv[0].
sys.path.insert(0, os.path.dirname(os.path.abspath(globals().get("__file__") or sys.argv[0])))

import common  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cutoff", default=common.CUTOFF)
    parser.add_argument("--skip-baseline", action="store_true")
    parser.add_argument("--skip-split", action="store_true", help="reuse the existing split")
    args = parser.parse_args()
    spark = common.get_spark()
    stats = common.split_stats(spark) if args.skip_split else common.build_split(spark, args.cutoff)
    for key, value in stats.items():
        print(f"{key}: {value:,}")
    if not args.skip_baseline:
        metrics = common.evaluate(spark, common.candidates_popular(spark))
        common.log_run(spark, "popular", {"model": "popular"}, metrics, extra=stats)


if __name__ == "__main__":
    main()
