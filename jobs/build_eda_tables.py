"""Build the small derived tables that go to BigQuery for SQL EDA (Phase 1).

BigQuery's sandbox has a *lifetime* storage quota of 10 GiB that deletions do not refund, so only
small derived tables are loaded, never the full user x artist table (see CLAUDE.md):

- ``artist_stats``: one row per artist (listeners, plays, first/last listen).
- ``user_activity``: one row per user (bot detection), copied from the extractor output.
- ``user_artist_sample``: all rows of a deterministic 5% of users (``hash(user_id)``).
- ``artist_metadata``: MusicBrainz metadata, restricted to artists that appear in our data.

Writes the Parquet files to ``data/eda/`` plus ``manifest.json`` with row counts and the
estimated BigQuery logical bytes of each table, which ``jobs/load_bigquery.py`` reads.

Usage::

    uv run python -m jobs.build_eda_tables \\
        --listens data/listens/user_artist_listens_20261115_24m.parquet \\
        --activity data/listens/user_activity_20261115_24m.parquet \\
        --metadata data/meta/artist_metadata.parquet
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import duckdb

log = logging.getLogger("build_eda_tables")

SAMPLE_PERCENT = 5
FIXED_SIZE_TYPES = {"BIGINT", "INTEGER", "DOUBLE", "TIMESTAMP", "DATE"}  # 8 logical bytes in BQ


def _q(path: Path) -> str:
    return "'" + str(path).replace("'", "''") + "'"


def bigquery_logical_bytes(con: duckdb.DuckDBPyConnection, parquet: Path) -> int:
    """Estimate BigQuery logical bytes of a Parquet file (BigQuery "Data type sizes").

    INT64 / FLOAT64 / TIMESTAMP / DATE: 8 bytes; BOOL: 1; STRING: 2 + UTF-8 bytes;
    ARRAY: sum of its elements; STRUCT: sum of its fields; NULL: 0.
    """
    terms = []
    for name, dtype, *_ in con.execute(f"DESCRIBE SELECT * FROM {_q(parquet)}").fetchall():
        dtype = dtype.replace('"', "")  # DuckDB quotes some field names, e.g. "name"
        col = f'"{name}"'
        if dtype in FIXED_SIZE_TYPES:
            terms.append(f"8 * count({col})")
        elif dtype == "BOOLEAN":
            terms.append(f"count({col})")
        elif dtype == "VARCHAR":
            terms.append(f"sum(2 + strlen({col}))")
        elif dtype == "STRUCT(name VARCHAR, count BIGINT)[]":
            terms.append(
                f"sum(list_sum(list_transform({col}, lambda t: 2 + strlen(t.name) + 8)))"
            )
        else:
            raise ValueError(f"No BigQuery size rule for {name}: {dtype}")
    total = con.execute(
        f"SELECT {' + '.join(f'coalesce({t}, 0)' for t in terms)} FROM {_q(parquet)}"
    )
    return int(total.fetchone()[0])


def build(listens: Path, activity: Path, metadata: Path, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute(f"SET temp_directory = {_q(out_dir / 'duckdb_tmp')}")
    outputs = {
        name: out_dir / f"{name}.parquet"
        for name in ("artist_stats", "user_activity", "user_artist_sample", "artist_metadata")
    }
    queries = {
        "artist_stats": f"""
            SELECT artist_mbid,
                   count(*)::BIGINT AS listeners,
                   sum(plays)::BIGINT AS plays,
                   min(first_listen) AS first_listen,
                   max(last_listen) AS last_listen
            FROM read_parquet({_q(listens)})
            GROUP BY artist_mbid
            ORDER BY listeners DESC, artist_mbid""",
        "user_activity": f"SELECT * FROM read_parquet({_q(activity)}) ORDER BY user_id",
        "user_artist_sample": f"""
            SELECT * FROM read_parquet({_q(listens)})
            WHERE hash(user_id) % 100 < {SAMPLE_PERCENT}
            ORDER BY user_id, artist_mbid""",
        "artist_metadata": f"""
            SELECT m.* FROM read_parquet({_q(metadata)}) AS m
            SEMI JOIN (SELECT DISTINCT artist_mbid FROM read_parquet({_q(listens)})) AS a
                 USING (artist_mbid)
            ORDER BY m.artist_mbid""",
    }
    manifest: dict[str, dict] = {}
    for name, query in queries.items():
        con.execute(f"COPY ({query}) TO {_q(outputs[name])} (FORMAT parquet, COMPRESSION zstd)")
        rows = con.execute(f"SELECT count(*) FROM {_q(outputs[name])}").fetchone()[0]
        manifest[name] = {
            "file": outputs[name].name,
            "rows": rows,
            "parquet_bytes": outputs[name].stat().st_size,
            "bigquery_logical_bytes": bigquery_logical_bytes(con, outputs[name]),
        }
        log.info("%s: %s", name, manifest[name])
    listens_artists = con.execute(
        f"SELECT count(DISTINCT artist_mbid) FROM read_parquet({_q(listens)})"
    ).fetchone()[0]
    result = {
        "sources": {"listens": str(listens), "activity": str(activity), "metadata": str(metadata)},
        "sample_percent": SAMPLE_PERCENT,
        "artists_with_metadata_share": round(
            manifest["artist_metadata"]["rows"] / max(listens_artists, 1), 4
        ),
        "tables": manifest,
        "total_bigquery_logical_bytes": sum(t["bigquery_logical_bytes"] for t in manifest.values()),
    }
    (out_dir / "manifest.json").write_text(json.dumps(result, indent=2))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Build derived EDA tables for BigQuery")
    parser.add_argument("--listens", type=Path, required=True)
    parser.add_argument("--activity", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, default=Path("data/eda"))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    result = build(args.listens, args.activity, args.metadata, args.out_dir)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
