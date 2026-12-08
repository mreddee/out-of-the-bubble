"""Extract and aggregate recent ListenBrainz listens from the full Spark dump.

The full Spark dump is one uncompressed ~245 GiB .tar of ~1,570 Parquet files. Observed (Nov 2026,
not documented upstream): the files are consecutive chronological tranches, each sorted by
``listened_at``. So we only download the files covering the requested period:

1. Index the remote .tar by walking its 512-byte headers with HTTP Range requests
   (cached, resumable).
2. Binary-search the first Parquet member whose last ``listened_at`` >= cutoff, reading only each
   probed file's footer and its ``listened_at`` column chunks.
3. For each selected member: download it, verify the ordering assumption, aggregate it with DuckDB
   into a partial Parquet, delete the raw file. Partials make the run resumable.
4. Merge the partials into the aggregated Parquet (the source of truth) plus a JSON coverage report.

Outputs:

- ``user_artist_listens_*.parquet``: ``user_id, artist_mbid, plays, first_listen, last_listen``.
  A listen credited to several artists (e.g. "A feat. B") counts as one play for each of them.
- ``user_activity_*.parquet``: one row per user, for bot detection (listens, active days, max
  listens in one day, listens less than 30 s after the user's previous one). Built from all
  listens in the window, with or without an MBID: it needs per-day detail the first table drops.

Usage (test on a few files first)::

    uv run python -m jobs.extract_listens --dump-url <spark-dump .tar URL> --months 24 --max-files 3
"""

from __future__ import annotations

import argparse
import http.client
import json
import logging
import os
import re
import struct
import tempfile
import time
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterator, Sequence
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

import duckdb
import pyarrow.parquet as pq

log = logging.getLogger("extract_listens")

BLOCK = 512
DEFAULT_USER_AGENT = "out-of-the-bubble/0.1 (non-commercial research)"
MBID_REGEX = "^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
# BigQuery logical bytes per output row: INT64 user_id (8) + STRING artist_mbid (2 + 36)
# + INT64 plays (8) + 2 x TIMESTAMP (8 + 8). Source: BigQuery "Data type sizes".
BQ_LOGICAL_BYTES_PER_ROW = 70
# user_activity: 5 x INT64 + FLOAT64 + 2 x DATE, 8 logical bytes each.
BQ_ACTIVITY_BYTES_PER_ROW = 64
RAPID_GAP_SECONDS = 30  # a listen this soon after the user's previous one counts as "rapid"


class OrderingError(RuntimeError):
    """The dump no longer matches the 'consecutive chronological tranches' assumption."""


# --------------------------------------------------------------------------- tar index


@dataclass(frozen=True)
class TarMember:
    name: str
    data_offset: int  # first byte of the member's content inside the .tar
    size: int

    @property
    def basename(self) -> str:
        return self.name.rsplit("/", 1)[-1]


def _round_up(size: int) -> int:
    return (size + BLOCK - 1) // BLOCK * BLOCK


def _parse_size(field: bytes) -> int:
    if field[0] & 0x80:  # GNU base-256 encoding, used for members > 8 GiB
        return int.from_bytes(field[1:], "big")
    text = field.rstrip(b"\0 ").decode("ascii")
    return int(text, 8) if text else 0


def parse_header(block: bytes) -> tuple[str, int, bytes] | None:
    """Parse one tar header block into (name, size, typeflag); None at end of archive."""
    if len(block) < BLOCK or block == b"\0" * BLOCK:
        return None
    stored = int(block[148:156].rstrip(b"\0 ").decode("ascii") or "0", 8)
    computed = sum(block[:148]) + 8 * 32 + sum(block[156:BLOCK])
    if stored != computed:
        raise ValueError("Invalid tar header checksum: wrong offset or corrupted archive")
    name = block[0:100].rstrip(b"\0").decode("utf-8")
    prefix = block[345:500].rstrip(b"\0").decode("utf-8")
    if block[257:262] == b"ustar" and prefix:
        name = f"{prefix}/{name}"
    return name, _parse_size(block[124:136]), block[156:157]


def _pax_path(data: bytes) -> str | None:
    for record in data.decode("utf-8").splitlines():
        _, _, keyval = record.partition(" ")
        key, _, value = keyval.partition("=")
        if key == "path":
            return value
    return None


Fetch = Callable[[int, int], bytes]  # (first_byte, last_byte_inclusive) -> bytes


def iter_tar_members(fetch: Fetch, start: int = 0) -> Iterator[tuple[TarMember, int]]:
    """Walk tar headers from ``start``; yield (member, offset of the next header)."""
    offset, pending_name = start, None
    while True:
        header = parse_header(fetch(offset, offset + BLOCK - 1))
        if header is None:
            return
        name, size, typeflag = header
        data_offset = offset + BLOCK
        next_offset = data_offset + _round_up(size)
        if typeflag == b"L":  # GNU long name: the content is the next member's name
            pending_name = fetch(data_offset, data_offset + size - 1).rstrip(b"\0").decode()
        elif typeflag == b"x":  # pax extended header for the next member
            pending_name = _pax_path(fetch(data_offset, data_offset + size - 1)) or pending_name
        elif typeflag != b"g":
            yield TarMember(pending_name or name, data_offset, size), next_offset
            pending_name = None
        offset = next_offset


def load_or_build_index(fetch: Fetch, cache: Path) -> list[TarMember]:
    """Index the tar, appending to a TSV cache so an interrupted run resumes where it stopped."""
    members: list[TarMember] = []
    start, complete = 0, False
    if cache.exists():
        for line in cache.read_text().splitlines():
            if line == "#complete":
                complete = True
            elif line.startswith("#next\t"):
                start = int(line.split("\t")[1])
            elif line:
                offset, size, name = line.split("\t")
                members.append(TarMember(name, int(offset), int(size)))
    if complete:
        return members
    cache.parent.mkdir(parents=True, exist_ok=True)
    with cache.open("a") as out:
        for member, next_offset in iter_tar_members(fetch, start):
            members.append(member)
            out.write(f"{member.data_offset}\t{member.size}\t{member.name}\n#next\t{next_offset}\n")
            out.flush()
            if len(members) % 100 == 0:
                log.info("Indexed %d members", len(members))
        out.write("#complete\n")
    return members


def parquet_members(members: Sequence[TarMember]) -> list[TarMember]:
    """Parquet members sorted by their numeric name (0.parquet, 1.parquet, ...)."""
    files = [m for m in members if m.basename.endswith(".parquet") and m.size > 0]
    return sorted(files, key=lambda m: int(m.basename.split(".")[0]))


# --------------------------------------------------------------------------- selection


def subtract_months(moment: datetime, months: int) -> datetime:
    """Same day ``months`` earlier, clamped to the end of shorter months."""
    total = moment.year * 12 + (moment.month - 1) - months
    year, month = divmod(total, 12)
    month += 1
    days_in_month = [31, 29 if _is_leap(year) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    return moment.replace(year=year, month=month, day=min(moment.day, days_in_month[month - 1]))


def _is_leap(year: int) -> bool:
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def dump_end_from_url(url: str) -> datetime:
    """Dump cut-off time from a name like ``listenbrainz-spark-dump-2789-20261115-000003-full``."""
    match = re.search(r"-(\d{8})-(\d{6})-full", url)
    if not match:
        raise ValueError(f"Cannot read the dump date from {url!r}")
    return datetime.strptime("".join(match.groups()), "%Y%m%d%H%M%S")


def find_first_member(
    count: int, last_listen_of: Callable[[int], datetime], cutoff: datetime
) -> int:
    """Index of the first file whose last listen is >= cutoff (files are chronological)."""
    lo, hi = 0, count
    while lo < hi:
        mid = (lo + hi) // 2
        if last_listen_of(mid) >= cutoff:
            hi = mid
        else:
            lo = mid + 1
    if lo == count:
        raise ValueError(f"No file has listens after {cutoff}")
    return lo


# --------------------------------------------------------------------------- HTTP


class RangeClient:
    """Byte-range reads of one remote file, with retries (the dump server is far and shared).

    One HTTPS connection is kept open and reused (HTTP keep-alive): indexing a dump walks
    ~3,100 tar headers, and opening a new connection for each read made it take hours.
    """

    def __init__(self, url: str, user_agent: str, retries: int = 10) -> None:
        self.url, self.user_agent, self.retries = url, user_agent, retries
        parts = urllib.parse.urlsplit(url)
        self._host, self._https = parts.netloc, parts.scheme == "https"
        self._path = parts.path + (f"?{parts.query}" if parts.query else "")
        self._conn: http.client.HTTPConnection | None = None

    def _connection(self) -> http.client.HTTPConnection:
        if self._conn is None:
            cls = http.client.HTTPSConnection if self._https else http.client.HTTPConnection
            self._conn = cls(self._host, timeout=60)
        return self._conn

    def _reset(self) -> None:
        if self._conn is not None:
            self._conn.close()
        self._conn = None

    def _open(self, first: int, last: int | None):
        byte_range = f"bytes={first}-{'' if last is None else last}"
        headers = {"User-Agent": self.user_agent, "Range": byte_range}
        conn = self._connection()
        try:
            conn.request("GET", self._path, headers=headers)
            response = conn.getresponse()
        except Exception:
            self._reset()  # the server closed an idle connection: reconnect on the retry
            raise
        if response.status != 206:
            response.read()
            self._reset()
            raise RuntimeError(f"Expected 206 Partial Content, got {response.status}")
        return response

    def _retrying(self, action: Callable[[], bytes | None], what: str):
        for attempt in range(1, self.retries + 1):
            try:
                return action()
            except Exception as error:  # network errors, timeouts, DNS hiccups
                if attempt == self.retries:
                    raise
                wait = min(10 * attempt, 60)
                log.warning("%s failed (%s), retry %d in %ds", what, error, attempt, wait)
                time.sleep(wait)
        return None

    def fetch(self, first: int, last: int) -> bytes:
        def action() -> bytes:
            response = self._open(first, last)
            try:
                return response.read()
            except Exception:
                self._reset()
                raise

        return self._retrying(action, f"Range {first}-{last}")

    def download(self, member: TarMember, path: Path, chunk: int = 1 << 20) -> None:
        """Stream a member to ``path``, resuming from the bytes already written after an error."""

        def action() -> None:
            done = path.stat().st_size if path.exists() else 0
            if done < member.size:
                last = member.data_offset + member.size - 1
                response = self._open(member.data_offset + done, last)
                try:
                    with path.open("ab") as out:
                        while block := response.read(chunk):
                            out.write(block)
                except Exception:
                    self._reset()
                    raise
            if path.stat().st_size != member.size:
                raise OSError(
                    f"{member.basename}: got {path.stat().st_size} of {member.size} bytes"
                )

        self._retrying(action, f"Download {member.basename}")


def listen_bounds(client: RangeClient, member: TarMember) -> tuple[datetime, datetime]:
    """First and last listened_at of a remote member, from its footer + 1–2 column chunks only.

    Writes the fetched bytes at their real offsets into a sparse temp file, so pyarrow can read
    them as if the whole file were there.
    """
    end = member.data_offset + member.size
    footer_len = struct.unpack("<I", client.fetch(end - 8, end - 5))[0]
    footer = client.fetch(end - 8 - footer_len, end - 1)
    fd, tmp = tempfile.mkstemp(suffix=".parquet")
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(b"PAR1")
            out.seek(member.size - len(footer))
            out.write(footer)
        meta = pq.read_metadata(tmp)
        column = meta.schema.names.index("listened_at")
        groups = sorted({0, meta.num_row_groups - 1})
        with open(tmp, "r+b") as out:
            for group in groups:
                chunk = meta.row_group(group).column(column)
                start = chunk.dictionary_page_offset or chunk.data_page_offset
                out.seek(start)
                data = client.fetch(
                    member.data_offset + start,
                    member.data_offset + start + chunk.total_compressed_size - 1,
                )
                out.write(data)
        parquet = pq.ParquetFile(tmp)
        first = parquet.read_row_group(groups[0], columns=["listened_at"]).column(0)[0].as_py()
        last = parquet.read_row_group(groups[-1], columns=["listened_at"]).column(0)[-1].as_py()
        return first, last
    finally:
        os.unlink(tmp)


# --------------------------------------------------------------------------- aggregation


@dataclass
class MemberStats:
    member: str
    rows_in_file: int
    first_listen: str
    last_listen: str
    listens_in_window: int
    listens_with_mbid: int  # in window, with >= 1 valid artist MBID (kept)
    listens_mapped: int  # in window, matched to MusicBrainz by the ListenBrainz server
    partial_rows: int
    activity_rows: int  # (user, day) rows in the activity partial


def aggregate_member(
    con: duckdb.DuckDBPyConnection,
    parquet_path: Path,
    partial_path: Path,
    activity_path: Path,
    window_start: datetime,
    window_end: datetime,
    previous_last: datetime | None,
) -> MemberStats:
    """Verify ordering and aggregate one raw dump file into two partial Parquets.

    - ``partial_path``: (user, artist) plays, first and last listen.
    - ``activity_path``: (user, day) listens and rapid listens. Per-day counts, not per-user
      totals, so that a day split across two files is still summed correctly when merging.
      The gap to the previous listen is computed within the file: a user's first listen in each
      file has no known predecessor and counts as not rapid (negligible at ~2M rows per file).
    """
    src = str(parquet_path)
    order = con.execute(
        """
        WITH t AS (
            SELECT listened_at,
                   listened_at < lag(listened_at) OVER (ORDER BY file_row_number) AS back
            FROM read_parquet($src, file_row_number = true)
        )
        SELECT count(*), count(*) FILTER (WHERE back), min(listened_at), max(listened_at) FROM t
        """,
        {"src": src},
    ).fetchone()
    rows, backward_steps, first, last = order
    if backward_steps:
        raise OrderingError(f"{parquet_path.name}: {backward_steps} rows go back in time")
    if previous_last is not None and first < previous_last:
        raise OrderingError(
            f"{parquet_path.name} starts at {first}, before the previous file's end {previous_last}"
        )

    con.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE listens AS
        SELECT user_id, listened_at, artist_credit_id IS NOT NULL AS mapped,
               list_filter(list_distinct(list_transform(artist_credit_mbids, lambda x: lower(x))),
                           lambda x: regexp_full_match(x, '{MBID_REGEX}')) AS mbids
        FROM read_parquet($src)
        WHERE listened_at >= $start AND listened_at <= $end
        """,
        {"src": src, "start": window_start, "end": window_end},
    )
    in_window, with_mbid, mapped = con.execute(
        "SELECT count(*), count(*) FILTER (WHERE len(mbids) > 0), "
        "count(*) FILTER (WHERE mapped) FROM listens"
    ).fetchone()
    con.execute(
        """
        CREATE OR REPLACE TEMP TABLE partial AS
        SELECT user_id, artist_mbid, count(*)::BIGINT AS plays,
               min(listened_at) AS first_listen, max(listened_at) AS last_listen
        FROM (SELECT user_id, listened_at, unnest(mbids) AS artist_mbid FROM listens)
        GROUP BY user_id, artist_mbid
        """
    )
    partial_rows = con.execute("SELECT count(*) FROM partial").fetchone()[0]
    con.execute(f"COPY partial TO '{_sql_path(partial_path)}' (FORMAT parquet, COMPRESSION zstd)")
    con.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE activity AS
        SELECT user_id, CAST(listened_at AS DATE) AS day, count(*)::BIGINT AS listens,
               count(*) FILTER (WHERE gap_seconds < {RAPID_GAP_SECONDS})::BIGINT AS rapid_listens
        FROM (
            SELECT user_id, listened_at,
                   date_diff('second',
                             lag(listened_at) OVER (PARTITION BY user_id ORDER BY listened_at),
                             listened_at) AS gap_seconds
            FROM listens
        )
        GROUP BY user_id, day
        """
    )
    activity_rows = con.execute("SELECT count(*) FROM activity").fetchone()[0]
    con.execute(f"COPY activity TO '{_sql_path(activity_path)}' (FORMAT parquet, COMPRESSION zstd)")
    return MemberStats(
        member=parquet_path.name,
        rows_in_file=rows,
        first_listen=first.isoformat(),
        last_listen=last.isoformat(),
        listens_in_window=in_window,
        listens_with_mbid=with_mbid,
        listens_mapped=mapped,
        partial_rows=partial_rows,
        activity_rows=activity_rows,
    )


def merge_partials(con: duckdb.DuckDBPyConnection, partials: Sequence[Path], output: Path) -> dict:
    """Combine partial aggregates into the final table; return its size figures."""
    files = [str(p) for p in partials]
    con.execute(
        """
        CREATE OR REPLACE TEMP TABLE agg AS
        SELECT user_id, artist_mbid, sum(plays)::BIGINT AS plays,
               min(first_listen) AS first_listen, max(last_listen) AS last_listen
        FROM read_parquet($files)
        GROUP BY user_id, artist_mbid
        """,
        {"files": files},
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    con.execute(
        f"COPY (SELECT * FROM agg ORDER BY artist_mbid, user_id) TO '{_sql_path(output)}' "
        "(FORMAT parquet, COMPRESSION zstd)"
    )
    rows, users, artists, plays = con.execute(
        "SELECT count(*), count(DISTINCT user_id), count(DISTINCT artist_mbid), sum(plays) FROM agg"
    ).fetchone()
    return {
        "rows": rows,
        "distinct_users": users,
        "distinct_artists": artists,
        "plays": int(plays or 0),
        "parquet_bytes": output.stat().st_size,
        "bigquery_logical_bytes_estimate": rows * BQ_LOGICAL_BYTES_PER_ROW,
    }


def merge_activity(con: duckdb.DuckDBPyConnection, partials: Sequence[Path], output: Path) -> dict:
    """Combine (user, day) activity partials into one row per user."""
    con.execute(
        """
        CREATE OR REPLACE TEMP TABLE activity_agg AS
        SELECT user_id,
               sum(daily)::BIGINT AS listens,
               count(*)::BIGINT AS active_days,
               max(daily)::BIGINT AS max_listens_per_day,
               sum(rapid)::BIGINT AS rapid_listens,
               sum(rapid) / sum(daily) AS share_rapid,
               min(day) AS first_day,
               max(day) AS last_day
        FROM (
            SELECT user_id, day, sum(listens) AS daily, sum(rapid_listens) AS rapid
            FROM read_parquet($files)
            GROUP BY user_id, day
        )
        GROUP BY user_id
        """,
        {"files": [str(p) for p in partials]},
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    con.execute(
        f"COPY (SELECT * FROM activity_agg ORDER BY user_id) TO '{_sql_path(output)}' "
        "(FORMAT parquet, COMPRESSION zstd)"
    )
    rows = con.execute("SELECT count(*) FROM activity_agg").fetchone()[0]
    return {
        "rows": rows,
        "parquet_bytes": output.stat().st_size,
        "bigquery_logical_bytes_estimate": rows * BQ_ACTIVITY_BYTES_PER_ROW,
    }


def _sql_path(path: Path) -> str:
    return str(path).replace("'", "''")


# --------------------------------------------------------------------------- orchestration


def run(dump_url: str, months: int, out_dir: Path, work_dir: Path, max_files: int | None) -> dict:
    user_agent = os.environ.get("MUSICBRAINZ_USER_AGENT") or DEFAULT_USER_AGENT
    client = RangeClient(dump_url, user_agent)
    dump_name = dump_url.rstrip("/").rsplit("/", 1)[-1].removesuffix(".tar")
    # Whole days: the dump name carries its generation time (e.g. 00:00:03), its data ends at 00:00.
    window_end = dump_end_from_url(dump_url).replace(hour=0, minute=0, second=0, microsecond=0)
    window_start = subtract_months(window_end, months)
    log.info("Dump %s, window %s -> %s", dump_name, window_start, window_end)

    files = parquet_members(load_or_build_index(client.fetch, work_dir / f"{dump_name}.index.tsv"))
    log.info("%d Parquet files in the dump", len(files))

    bounds: dict[int, tuple[datetime, datetime]] = {}

    def last_listen_of(i: int) -> datetime:
        if i not in bounds:
            bounds[i] = listen_bounds(client, files[i])
        return bounds[i][1]

    first_index = find_first_member(len(files), last_listen_of, window_start)
    selected = files[first_index:]
    log.info(
        "First file %s (probed %d files): %d files, %.1f GB to download",
        selected[0].basename,
        len(bounds),
        len(selected),
        sum(m.size for m in selected) / 1e9,
    )
    if max_files is not None:
        selected = selected[:max_files]
        log.info("Test run: processing only the first %d files", len(selected))

    # One folder per window, so a resumed run never mixes partials built with another cutoff.
    partial_dir = work_dir / dump_name / f"partials_{window_start:%Y%m%d}_{window_end:%Y%m%d}"
    partial_dir.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute(f"SET temp_directory = '{_sql_path(work_dir / 'duckdb_tmp')}'")
    stats: list[MemberStats] = []
    previous_last = bounds[first_index - 1][1] if first_index - 1 in bounds else None
    started = time.monotonic()
    for n, member in enumerate(selected, 1):
        stem = member.basename.removesuffix(".parquet")
        partial, stats_file = partial_dir / f"{stem}.parquet", partial_dir / f"{stem}.json"
        activity = partial_dir / f"{stem}.activity.parquet"
        if partial.exists() and activity.exists() and stats_file.exists():  # done before
            member_stats = MemberStats(**json.loads(stats_file.read_text()))
        else:
            raw = work_dir / dump_name / member.basename
            t0 = time.monotonic()
            client.download(member, raw)
            seconds = time.monotonic() - t0
            member_stats = aggregate_member(
                con, raw, partial, activity, window_start, window_end, previous_last
            )
            stats_file.write_text(json.dumps(asdict(member_stats)))
            raw.unlink()
            log.info(
                "[%d/%d] %s: %.0f MB in %.0fs (%.1f MB/s), %s -> %s, %d listens kept",
                n,
                len(selected),
                member.basename,
                member.size / 1e6,
                seconds,
                member.size / 1e6 / max(seconds, 1e-9),
                member_stats.first_listen,
                member_stats.last_listen,
                member_stats.listens_with_mbid,
            )
        previous_last = datetime.fromisoformat(member_stats.last_listen)
        stats.append(member_stats)

    suffix = "" if max_files is None else f"_test{len(selected)}"
    output = out_dir / f"user_artist_listens_{window_end:%Y%m%d}_{months}m{suffix}.parquet"
    table = merge_partials(
        con, [partial_dir / f"{s.member.removesuffix('.parquet')}.parquet" for s in stats], output
    )
    activity_output = out_dir / f"user_activity_{window_end:%Y%m%d}_{months}m{suffix}.parquet"
    activity_table = merge_activity(
        con,
        [partial_dir / f"{s.member.removesuffix('.parquet')}.activity.parquet" for s in stats],
        activity_output,
    )
    in_window = sum(s.listens_in_window for s in stats)
    report = {
        "dump": dump_name,
        "window_start": window_start.isoformat(),
        "window_end": window_end.isoformat(),
        "files_selected_total": len(files) - first_index,
        "files_processed": len(stats),
        "bytes_downloaded": sum(m.size for m in selected),
        "elapsed_seconds": round(time.monotonic() - started),
        "listens_in_window": in_window,
        "listens_with_artist_mbid": sum(s.listens_with_mbid for s in stats),
        "listens_mapped_by_server": sum(s.listens_mapped for s in stats),
        "share_with_artist_mbid": round(
            sum(s.listens_with_mbid for s in stats) / max(in_window, 1), 4
        ),
        "share_mapped_by_server": round(
            sum(s.listens_mapped for s in stats) / max(in_window, 1), 4
        ),
        "output": str(output),
        "table": table,
        "activity_output": str(activity_output),
        "activity_table": activity_table,
        "files": [asdict(s) for s in stats],
    }
    output.with_suffix(".report.json").write_text(json.dumps(report, indent=2))
    return report


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--dump-url", required=True, help="URL of listenbrainz-spark-dump-*-full.tar"
    )
    parser.add_argument("--months", type=int, default=24)
    parser.add_argument("--out-dir", type=Path, default=Path("data/listens"))
    parser.add_argument("--work-dir", type=Path, default=Path("data/work"))
    parser.add_argument(
        "--max-files", type=int, help="process only the first N selected files (test)"
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    report = run(args.dump_url, args.months, args.out_dir, args.work_dir, args.max_files)
    summary = {k: v for k, v in report.items() if k != "files"}
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
