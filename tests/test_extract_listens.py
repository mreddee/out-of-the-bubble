"""Offline tests for jobs.extract_listens (no network)."""

import io
import tarfile
from datetime import datetime, timedelta
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from jobs.extract_listens import (
    OrderingError,
    aggregate_member,
    dump_end_from_url,
    find_first_member,
    iter_tar_members,
    load_or_build_index,
    merge_activity,
    merge_partials,
    parquet_members,
    subtract_months,
)

A = "b10bbbfc-cf9e-42e0-be17-e2c3e1d2600d"
B = "9e57e406-4fb1-40d0-bcd2-2aa1d6390c1d"
T0 = datetime(2024, 11, 15)


# --------------------------------------------------------------------------- tar index


def make_tar(files: dict[str, bytes], fmt: int = tarfile.GNU_FORMAT) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=fmt) as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def fetcher(blob: bytes):
    return lambda first, last: blob[first : last + 1]


@pytest.mark.parametrize("fmt", [tarfile.GNU_FORMAT, tarfile.PAX_FORMAT])
def test_tar_index_points_at_member_content(fmt: int) -> None:
    files = {
        "dump/COPYING": b"cc0",
        "dump/0.parquet": b"x" * 700,
        "dump/" + "n" * 120 + ".parquet": b"y" * 3,
    }
    blob = make_tar(files, fmt)
    members = [m for m, _ in iter_tar_members(fetcher(blob))]
    assert [m.name for m in members] == list(files)
    for m in members:
        assert blob[m.data_offset : m.data_offset + m.size] == files[m.name]


def test_index_cache_resumes_and_completes(tmp_path: Path) -> None:
    blob = make_tar({f"d/{i}.parquet": bytes([i]) * (i + 1) for i in range(5)})
    calls = []

    def counting_fetch(first: int, last: int) -> bytes:
        calls.append(first)
        return blob[first : last + 1]

    cache = tmp_path / "index.tsv"
    full = load_or_build_index(counting_fetch, cache)
    # Simulate an interruption after 2 members, then resume.
    lines = cache.read_text().splitlines()
    cache.write_text("\n".join(lines[:4]) + "\n")
    calls.clear()
    resumed = load_or_build_index(counting_fetch, cache)
    assert resumed == full
    assert min(calls) > 0  # did not restart from the beginning
    calls.clear()
    assert load_or_build_index(counting_fetch, cache) == full
    assert calls == []  # complete cache: no network at all


def test_parquet_members_sorted_numerically() -> None:
    blob = make_tar(
        {"d/10.parquet": b"a", "d/2.parquet": b"b", "d/TIMESTAMP": b"t", "d/1.parquet": b"c"}
    )
    names = [m.basename for m in parquet_members([m for m, _ in iter_tar_members(fetcher(blob))])]
    assert names == ["1.parquet", "2.parquet", "10.parquet"]


# --------------------------------------------------------------------------- selection


def test_subtract_months() -> None:
    assert subtract_months(datetime(2026, 11, 15), 24) == datetime(2024, 11, 15)
    assert subtract_months(datetime(2026, 11, 15), 12) == datetime(2025, 11, 15)
    assert subtract_months(datetime(2026, 3, 31), 1) == datetime(2026, 2, 28)
    assert subtract_months(datetime(2024, 3, 31), 1) == datetime(2024, 2, 29)
    assert subtract_months(datetime(2026, 1, 10), 1) == datetime(2025, 12, 10)


def test_dump_end_from_url() -> None:
    url = (
        ".../listenbrainz-dump-2789-20261115-000003-full/"
        "listenbrainz-spark-dump-2789-20261115-000003-full.tar"
    )
    assert dump_end_from_url(url) == datetime(2026, 11, 15, 0, 0, 3)
    with pytest.raises(ValueError):
        dump_end_from_url("https://example.org/other.tar")


def test_find_first_member() -> None:
    lasts = [T0 + timedelta(days=d) for d in (-10, -5, -1, 0, 3, 9)]
    assert find_first_member(len(lasts), lasts.__getitem__, T0) == 3  # last == cutoff is included
    assert find_first_member(len(lasts), lasts.__getitem__, T0 - timedelta(days=2)) == 2
    assert find_first_member(len(lasts), lasts.__getitem__, T0 - timedelta(days=99)) == 0
    with pytest.raises(ValueError):
        find_first_member(len(lasts), lasts.__getitem__, T0 + timedelta(days=99))


# --------------------------------------------------------------------------- aggregation

SCHEMA = pa.schema(
    [
        ("listened_at", pa.timestamp("ms")),
        ("user_id", pa.int64()),
        ("artist_credit_id", pa.int64()),
        ("artist_credit_mbids", pa.list_(pa.string())),
    ]
)


def write_listens(path: Path, rows: list[tuple]) -> Path:
    columns = list(zip(*rows, strict=True))
    pq.write_table(pa.Table.from_arrays([pa.array(c) for c in columns], schema=SCHEMA), path)
    return path


def test_aggregate_member_counts_and_filters(tmp_path: Path) -> None:
    raw = write_listens(
        tmp_path / "0.parquet",
        [
            (T0 - timedelta(hours=1), 1, 10, [A]),  # before the window: dropped
            (T0, 1, 10, [A]),  # window start is inclusive
            (T0 + timedelta(hours=1), 1, None, [A.upper()]),  # user-submitted MBID, upper case
            (T0 + timedelta(hours=2), 1, 11, [A, B, A]),  # "A feat. B": one play each, A once
            (T0 + timedelta(hours=3), 2, None, ["not-an-mbid"]),  # invalid: dropped
            (T0 + timedelta(hours=4), 2, None, []),  # no MBID: dropped
        ],
    )
    con = duckdb.connect()
    stats = aggregate_member(
        con, raw, tmp_path / "p.parquet", tmp_path / "a.parquet", T0, T0 + timedelta(days=1), None
    )
    assert (stats.rows_in_file, stats.listens_in_window) == (6, 5)
    assert (stats.listens_with_mbid, stats.listens_mapped) == (3, 2)
    got = con.execute(
        "SELECT user_id, artist_mbid, plays, first_listen, last_listen "
        "FROM read_parquet($p) ORDER BY ALL",
        {"p": str(tmp_path / "p.parquet")},
    ).fetchall()
    assert got == [  # ordered by user_id, then artist_mbid ("9e57…" < "b10b…")
        (1, B, 1, T0 + timedelta(hours=2), T0 + timedelta(hours=2)),
        (1, A, 3, T0, T0 + timedelta(hours=2)),
    ]


def test_aggregate_member_rejects_unordered_file(tmp_path: Path) -> None:
    raw = write_listens(
        tmp_path / "0.parquet", [(T0 + timedelta(hours=1), 1, 1, [A]), (T0, 1, 1, [A])]
    )
    with pytest.raises(OrderingError, match="back in time"):
        aggregate_member(
            duckdb.connect(),
            raw,
            tmp_path / "p.parquet",
            tmp_path / "a.parquet",
            T0,
            T0 + timedelta(days=1),
            None,
        )


def test_aggregate_member_rejects_overlap_with_previous_file(tmp_path: Path) -> None:
    raw = write_listens(tmp_path / "1.parquet", [(T0, 1, 1, [A])])
    with pytest.raises(OrderingError, match="before the previous"):
        aggregate_member(
            duckdb.connect(),
            raw,
            tmp_path / "p.parquet",
            tmp_path / "a.parquet",
            T0,
            T0 + timedelta(days=1),
            T0 + timedelta(seconds=1),
        )


def test_merge_partials_sums_across_files(tmp_path: Path) -> None:
    con = duckdb.connect()
    end = T0 + timedelta(days=30)
    a = write_listens(
        tmp_path / "0.parquet", [(T0, 1, 1, [A]), (T0 + timedelta(days=1), 1, 1, [A])]
    )
    b = write_listens(
        tmp_path / "1.parquet",
        [(T0 + timedelta(days=1), 1, 1, [A]), (T0 + timedelta(days=5), 2, 1, [B])],
    )
    aggregate_member(con, a, tmp_path / "pa.parquet", tmp_path / "aa.parquet", T0, end, None)
    aggregate_member(
        con, b, tmp_path / "pb.parquet", tmp_path / "ab.parquet", T0, end, T0 + timedelta(days=1)
    )
    out = tmp_path / "out" / "agg.parquet"
    table = merge_partials(con, [tmp_path / "pa.parquet", tmp_path / "pb.parquet"], out)
    assert table["rows"] == 2 and table["plays"] == 4
    assert table["distinct_users"] == 2 and table["distinct_artists"] == 2
    assert table["bigquery_logical_bytes_estimate"] == 2 * 70
    row = con.execute(
        "SELECT plays, first_listen, last_listen FROM read_parquet($p) WHERE user_id = 1",
        {"p": str(out)},
    ).fetchone()
    assert row == (3, T0, T0 + timedelta(days=1))


def test_user_activity_sums_a_day_split_across_files(tmp_path: Path) -> None:
    """Day D is split between two files: max_listens_per_day must count it as one day."""
    con = duckdb.connect()
    end = T0 + timedelta(days=30)
    day = T0 + timedelta(days=2)
    first = write_listens(
        tmp_path / "0.parquet",
        [
            (T0, 1, 1, [A]),  # day 0: 1 listen
            (day + timedelta(hours=10), 1, 1, [A]),  # day D morning: 2 listens, 10 s apart
            (day + timedelta(hours=10, seconds=10), 1, 1, []),  # no MBID: still counted here
        ],
    )
    second = write_listens(
        tmp_path / "1.parquet",
        [
            (day + timedelta(hours=18), 1, 1, [A]),  # day D evening: 2 more listens
            (day + timedelta(hours=18, minutes=5), 1, 1, [A]),
            (day + timedelta(hours=19), 2, 1, [B]),  # another user
        ],
    )
    aggregate_member(con, first, tmp_path / "p0.parquet", tmp_path / "a0.parquet", T0, end, None)
    aggregate_member(
        con,
        second,
        tmp_path / "p1.parquet",
        tmp_path / "a1.parquet",
        T0,
        end,
        day + timedelta(hours=10),
    )
    out = tmp_path / "out" / "activity.parquet"
    table = merge_activity(con, [tmp_path / "a0.parquet", tmp_path / "a1.parquet"], out)
    assert table["rows"] == 2
    assert table["bigquery_logical_bytes_estimate"] == 2 * 64
    row = con.execute(
        "SELECT listens, active_days, max_listens_per_day, rapid_listens, first_day, last_day "
        "FROM read_parquet($p) WHERE user_id = 1",
        {"p": str(out)},
    ).fetchone()
    # 5 listens on 2 days; day D has 4 (2 + 2, summed across files); 1 rapid (the 10 s gap).
    assert row == (5, 2, 4, 1, T0.date(), day.date())


def test_user_activity_counts_duplicate_timestamps_as_rapid(tmp_path: Path) -> None:
    con = duckdb.connect()
    raw = write_listens(
        tmp_path / "0.parquet", [(T0, 7, 1, [A])] * 3 + [(T0 + timedelta(minutes=1), 7, 1, [A])]
    )
    aggregate_member(
        con, raw, tmp_path / "p.parquet", tmp_path / "a.parquet", T0, T0 + timedelta(days=1), None
    )
    merge_activity(con, [tmp_path / "a.parquet"], tmp_path / "act.parquet")
    listens, rapid, share = con.execute(
        "SELECT listens, rapid_listens, share_rapid FROM read_parquet($p)",
        {"p": str(tmp_path / "act.parquet")},
    ).fetchone()
    assert (listens, rapid) == (4, 2) and share == 0.5  # same-second repeats are rapid; 60 s is not
