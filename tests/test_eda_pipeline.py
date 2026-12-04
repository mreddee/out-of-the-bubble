"""Offline tests for artist metadata extraction, EDA tables and the BigQuery load plan."""

import io
import json
import tarfile
from datetime import date, datetime
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from jobs.build_eda_tables import bigquery_logical_bytes, build
from jobs.extract_artist_metadata import (
    artist_aliases,
    artist_record,
    artist_relations,
    extract,
)
from jobs.load_bigquery import plan

A = "b10bbbfc-cf9e-42e0-be17-e2c3e1d2600d"
B = "9e57e406-4fb1-40d0-bcd2-2aa1d6390c1d"
C = "1f754716-eeb1-4958-b8fe-8d38a30e8fb8"

DOC = {
    "id": A,
    "name": "The Beatles",
    "sort-name": "Beatles, The",
    "type": "Group",
    "gender": None,
    "country": "GB",
    "area": {"name": "United Kingdom"},
    "disambiguation": "",
    "life-span": {"begin": "1960-08", "ended": True},
    "tags": [
        {"name": "rock", "count": 5},
        {"name": "pop", "count": 9},
        {"name": "bad", "count": -1},
    ],
    "genres": [{"name": "rock", "count": 5, "id": "x"}],
    "relations": [
        {
            "target-type": "artist",
            "type": "member of band",
            "direction": "backward",
            "ended": True,
            "artist": {"id": B, "name": "John Lennon"},
        },
        {"target-type": "url", "type": "wikidata", "url": {"resource": "x"}},
    ],
    "aliases": [{"name": "Beatles", "type": "Search hint", "locale": None, "ended": False}],
}


# --------------------------------------------------------------------------- artist metadata


def test_artist_record_keeps_useful_fields() -> None:
    row = artist_record(DOC)
    assert row["artist_mbid"] == A and row["sort_name"] == "Beatles, The"
    assert (row["country"], row["area"], row["begin_year"], row["ended"]) == (
        "GB",
        "United Kingdom",
        1960,
        True,
    )
    assert row["disambiguation"] is None  # empty string -> NULL (0 bytes in BigQuery)
    assert row["tags"] == [
        {"name": "pop", "count": 9},
        {"name": "rock", "count": 5},
    ]  # sorted, no negatives
    assert row["genres"] == [{"name": "rock", "count": 5}]


def test_artist_record_handles_missing_data() -> None:
    row = artist_record({"id": B, "name": "X", "life-span": {"begin": None}})
    assert row["begin_year"] is None and row["tags"] == [] and row["area"] is None


def test_extract_streams_tar_xz(tmp_path: Path) -> None:
    lines = b"".join(json.dumps(d).encode() + b"\n" for d in (DOC, {"id": B, "name": "Y"}))
    dump = tmp_path / "artist.tar.xz"
    with tarfile.open(dump, "w:xz") as tar:
        for name, data in (("COPYING", b"CC0"), ("mbdump/artist", lines)):
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    out = tmp_path / "meta" / "artist_metadata.parquet"
    rel_out = tmp_path / "meta" / "artist_relations.parquet"
    alias_out = tmp_path / "meta" / "artist_aliases.parquet"
    assert extract(dump, out, rel_out, alias_out) == 2
    assert pq.read_table(alias_out).column("alias").to_pylist() == ["Beatles"]
    table = pq.read_table(out)
    assert table.column("artist_mbid").to_pylist() == [A, B]
    assert not out.with_suffix(".parquet.tmp").exists()
    assert pq.read_table(rel_out).to_pylist() == [
        {
            "artist_mbid": A,
            "related_mbid": B,
            "relation_type": "member of band",
            "direction": "backward",
            "ended": True,
        }
    ]


def test_artist_aliases_drops_empty_and_duplicate_names() -> None:
    doc = {
        "id": A,
        "name": "BTS",
        "aliases": [
            {"name": "방탄소년단", "type": "Artist name", "locale": "ko", "ended": False},
            {"name": "BTS", "type": "Search hint"},  # same as the main name
            {"name": " "},
            {"name": "방탄소년단", "locale": "ja"},  # duplicate
        ],
    }
    assert artist_aliases(doc) == [
        {
            "artist_mbid": A,
            "alias": "방탄소년단",
            "alias_type": "Artist name",
            "locale": "ko",
            "ended": False,
        }
    ]
    assert artist_aliases({"id": A, "name": "X"}) == []


def test_artist_relations_keeps_only_artist_targets() -> None:
    rels = artist_relations(DOC)
    assert [(r["related_mbid"], r["relation_type"]) for r in rels] == [(B, "member of band")]
    assert artist_relations({"id": A}) == []


# --------------------------------------------------------------------------- EDA tables


def write(path: Path, table: pa.Table) -> Path:
    pq.write_table(table, path)
    return path


@pytest.fixture
def inputs(tmp_path: Path) -> tuple[Path, Path, Path]:
    t = datetime(2025, 1, 1)
    listens = write(
        tmp_path / "listens.parquet",
        pa.table(
            {
                "user_id": pa.array(list(range(1, 201)) + [1], pa.int64()),
                "artist_mbid": [A] * 200 + [B],
                "plays": pa.array([2] * 200 + [7], pa.int64()),
                "first_listen": [t] * 201,
                "last_listen": [t] * 201,
            }
        ),
    )
    activity = write(
        tmp_path / "activity.parquet",
        pa.table(
            {
                "user_id": pa.array(range(1, 201), pa.int64()),
                "listens": pa.array([9] * 200, pa.int64()),
                "first_day": [date(2025, 1, 1)] * 200,
            }
        ),
    )
    meta_rows = [artist_record(DOC), artist_record({"id": C, "name": "Not in our data"})]
    from jobs.extract_artist_metadata import SCHEMA

    metadata = write(tmp_path / "meta.parquet", pa.Table.from_pylist(meta_rows, schema=SCHEMA))
    return listens, activity, metadata


def test_build_eda_tables(tmp_path: Path, inputs: tuple[Path, Path, Path]) -> None:
    result = build(*inputs, tmp_path / "eda")
    tables = result["tables"]
    con = duckdb.connect()
    stats = con.execute(
        f"SELECT artist_mbid, listeners, plays FROM '{tmp_path / 'eda' / 'artist_stats.parquet'}'"
    ).fetchall()
    assert stats == [(A, 200, 400), (B, 1, 7)]
    assert tables["user_activity"]["rows"] == 200
    assert tables["artist_metadata"]["rows"] == 1  # C is not in our listens: filtered out
    assert result["artists_with_metadata_share"] == 0.5  # B has no metadata
    sample = tables["user_artist_sample"]["rows"]
    assert 0 < sample < 40  # ~5% of 200 users, deterministic
    assert build(*inputs, tmp_path / "eda2")["tables"]["user_artist_sample"]["rows"] == sample
    assert result["total_bigquery_logical_bytes"] == sum(
        t["bigquery_logical_bytes"] for t in tables.values()
    )


def test_bigquery_logical_bytes_follows_type_sizes(tmp_path: Path) -> None:
    path = write(
        tmp_path / "t.parquet",
        pa.table(
            {
                "i": pa.array([1, None], pa.int64()),  # 8 + 0 (NULL)
                "s": ["abc", "è"],  # (2+3) + (2+2): UTF-8 bytes
                "b": [True, False],  # 1 + 1
                "d": [date(2025, 1, 1), date(2025, 1, 2)],  # 8 + 8
                "tags": pa.array(
                    [[{"name": "rock", "count": 1}], []],
                    pa.list_(pa.struct([("name", pa.string()), ("count", pa.int64())])),
                ),  # (2+4+8) + 0
            }
        ),
    )
    assert bigquery_logical_bytes(duckdb.connect(), path) == 8 + 9 + 2 + 16 + 14


# --------------------------------------------------------------------------- load plan


def test_plan_reports_quota_and_warns(tmp_path: Path) -> None:
    gib = 1024**3
    manifest = {
        "tables": {
            "a": {"rows": 10, "bigquery_logical_bytes": 2 * gib, "file": "a.parquet"},
            "b": {"rows": 5, "bigquery_logical_bytes": gib, "file": "b.parquet"},
        }
    }
    ledger = tmp_path / "loads.jsonl"
    names, summary = plan(manifest, ledger)
    assert names == ["a", "b"] and "3.000" in summary and "WARNING" not in summary
    ledger.write_text(json.dumps({"bigquery_logical_bytes": 8 * gib}) + "\n")
    _, summary = plan(manifest, ledger, ["a", "b"])
    assert "11.000" in summary and "WARNING" in summary
    with pytest.raises(ValueError):
        plan(manifest, ledger, ["nope"])
