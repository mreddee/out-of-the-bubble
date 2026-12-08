"""Refresh the data from a new ListenBrainz full dump, in steps a CI runner can take one by one.

Started by hand only (``.github/workflows/refresh.yml``, ``workflow_dispatch``): nothing here is
scheduled. The steps:

1. ``discover``: the newest *complete* full dump on data.metabrainz.org (its Spark ``.tar`` and
   ``.tar.sha256`` are both listed; the checksum is written last) and whether it is newer than
   the snapshot published on Hugging Face.
2. ``plan``: index the remote .tar (the server answers about one request per second, so this
   takes ~1 hour) and pick the files of the window, as ``extract_listens`` does. The plan is
   saved next to the partials.
3. ``work --shard i --shards n``: aggregate one contiguous slice of the planned files. Each
   partial is stored as soon as it is ready, its ``.json`` last: a re-run skips finished files.
4. ``merge``: combine all partials into the aggregated Parquet (the source of truth), the
   activity table and the coverage report.
5. ``mb``: download the latest MusicBrainz JSON artist dump (checksum verified) and extract
   artist metadata, relations and aliases.

Partials are user-level data: they live in the private Unity Catalog Volume
(``/Volumes/workspace/out_of_the_bubble/landing/<snapshot>/partials``), never in public CI
artifacts. Partials cannot be reused across dumps: the same file name holds different rows in
two dumps (late imports, deletions), as checked on the 1 and 15 Nov 2026 dumps.

Usage::

    uv run --env-file .env --extra pipeline python -m jobs.refresh discover
    uv run --env-file .env --extra pipeline python -m jobs.refresh plan --dump-url <url>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
import shutil
import time
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

import duckdb

from jobs.extract_listens import (
    DEFAULT_USER_AGENT,
    MemberStats,
    RangeClient,
    TarMember,
    _sql_path,
    aggregate_member,
    dump_end_from_url,
    find_first_member,
    listen_bounds,
    load_or_build_index,
    merge_activity,
    merge_partials,
    parquet_members,
    subtract_months,
)

log = logging.getLogger("refresh")

FULLEXPORT = "https://data.metabrainz.org/pub/musicbrainz/listenbrainz/fullexport/"
MB_JSON = "https://data.metabrainz.org/pub/musicbrainz/data/json-dumps/"
LANDING = "/Volumes/workspace/out_of_the_bubble/landing"
DUMP_DIR = re.compile(r'href="(listenbrainz-dump-(\d+)-(\d{8})-(\d{6})-full)/"')


def _user_agent() -> str:
    return os.environ.get("MUSICBRAINZ_USER_AGENT") or DEFAULT_USER_AGENT


def http_text(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": _user_agent()})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read().decode()


# --------------------------------------------------------------------------- 1. discover


@dataclass(frozen=True)
class Dump:
    name: str  # listenbrainz-spark-dump-2789-20261115-000003-full
    url: str  # of the Spark .tar
    date: str  # YYYYMMDD

    def snapshot(self, months: int) -> str:
        return f"{self.date}_{months}m"


def latest_dump(fetch: Callable[[str], str] = http_text) -> Dump | None:
    """The newest full dump whose Spark .tar and its .sha256 are both published."""
    listing = fetch(FULLEXPORT)
    dirs = sorted(set(DUMP_DIR.findall(listing)), key=lambda d: (d[2], d[3]), reverse=True)
    for directory, dump_id, day, hhmmss in dirs:
        tar = f"listenbrainz-spark-dump-{dump_id}-{day}-{hhmmss}-full.tar"
        files = fetch(f"{FULLEXPORT}{directory}/")
        if f'href="{tar}"' in files and f'href="{tar}.sha256"' in files:
            return Dump(tar.removesuffix(".tar"), f"{FULLEXPORT}{directory}/{tar}", day)
        log.info("%s is not complete yet (no %s.sha256)", directory, tar)
    return None


CARD_SNAPSHOT = re.compile(
    r"full dump of (\d{4})-(\d{2})-(\d{2}), last\s+(\d+)\s+months", re.MULTILINE
)


def snapshot_from_card(card: str) -> str | None:
    """Snapshot named in a dataset card ("full dump of 2026-11-15, last 24 months")."""
    match = CARD_SNAPSHOT.search(card)
    return f"{''.join(match.groups()[:3])}_{match.group(4)}m" if match else None


def published_snapshot(repo: str) -> str | None:
    """Snapshot of the data currently on Hugging Face: ``snapshot.json``, written by every
    publication, or the dataset card for versions published before it existed."""
    from huggingface_hub import hf_hub_download
    from huggingface_hub.errors import EntryNotFoundError

    try:
        path = hf_hub_download(repo, "snapshot.json", repo_type="dataset")
        return json.loads(Path(path).read_text()).get("snapshot")
    except EntryNotFoundError:
        card = hf_hub_download(repo, "README.md", repo_type="dataset")
        return snapshot_from_card(Path(card).read_text())


def latest_mb_dump(fetch: Callable[[str], str] = http_text) -> str:
    """Directory name of the latest MusicBrainz JSON dump, e.g. ``20261205-001001``."""
    return fetch(f"{MB_JSON}LATEST").strip()


# --------------------------------------------------------------------------- partial stores


class Store(Protocol):
    def has(self, name: str) -> bool: ...
    def put(self, local: Path, name: str) -> None: ...
    def get(self, name: str, local: Path) -> None: ...


class LocalStore:
    """A plain folder (local runs and tests)."""

    def __init__(self, root: Path) -> None:
        self.root = root
        root.mkdir(parents=True, exist_ok=True)

    def has(self, name: str) -> bool:
        return (self.root / name).exists()

    def put(self, local: Path, name: str) -> None:
        shutil.copyfile(local, self.root / name)

    def get(self, name: str, local: Path) -> None:
        shutil.copyfile(self.root / name, local)


class VolumeStore:
    """A folder in a Unity Catalog Volume (private), through the Databricks Files API."""

    def __init__(self, root: str) -> None:
        from databricks.sdk import WorkspaceClient

        self.w, self.root = WorkspaceClient(), root.rstrip("/")

    def has(self, name: str) -> bool:
        from databricks.sdk.errors import NotFound

        try:
            self.w.files.get_metadata(f"{self.root}/{name}")
            return True
        except NotFound:
            return False

    def put(self, local: Path, name: str) -> None:
        with local.open("rb") as contents:
            self.w.files.upload(f"{self.root}/{name}", contents, overwrite=True)

    def get(self, name: str, local: Path) -> None:
        with self.w.files.download(f"{self.root}/{name}").contents as src, local.open("wb") as dst:
            while chunk := src.read(8 << 20):
                dst.write(chunk)


def store_for(snapshot: str, local_root: Path | None) -> Store:
    if local_root is not None:
        return LocalStore(local_root / snapshot)
    return VolumeStore(f"{LANDING}/{snapshot}/partials")


# --------------------------------------------------------------------------- 2. plan


def make_plan(dump_url: str, months: int, work_dir: Path, max_files: int | None = None) -> dict:
    """Files of the window (contiguous, chronological) and the window bounds."""
    client = RangeClient(dump_url, _user_agent())
    dump_name = dump_url.rstrip("/").rsplit("/", 1)[-1].removesuffix(".tar")
    window_end = dump_end_from_url(dump_url).replace(hour=0, minute=0, second=0, microsecond=0)
    window_start = subtract_months(window_end, months)
    files = parquet_members(load_or_build_index(client.fetch, work_dir / f"{dump_name}.index.tsv"))
    bounds: dict[int, tuple[datetime, datetime]] = {}

    def last_listen_of(i: int) -> datetime:
        if i not in bounds:
            bounds[i] = listen_bounds(client, files[i])
        return bounds[i][1]

    first = find_first_member(len(files), last_listen_of, window_start)
    selected = files[first:] if max_files is None else files[first : first + max_files]
    previous = last_listen_of(first - 1) if first > 0 else None
    log.info(
        "Plan: %d files from %s, %.1f GB",
        len(selected),
        selected[0].basename,
        sum(m.size for m in selected) / 1e9,
    )
    return {
        "dump_url": dump_url,
        "dump": dump_name,
        "months": months,
        "window_start": window_start.isoformat(),
        "window_end": window_end.isoformat(),
        "files_selected_total": len(files) - first,
        "previous_last": previous.isoformat() if previous else None,
        "members": [asdict(m) for m in selected],
    }


def shard_range(count: int, shard: int, shards: int) -> range:
    """Contiguous slice ``shard`` of ``shards`` (sizes differ by at most one)."""
    if not 0 <= shard < shards:
        raise ValueError(f"shard must be in [0, {shards})")
    base, extra = divmod(count, shards)
    start = shard * base + min(shard, extra)
    return range(start, start + base + (1 if shard < extra else 0))


# --------------------------------------------------------------------------- 3. work


def stem(member: TarMember) -> str:
    return member.basename.removesuffix(".parquet")


def work(plan: dict, shard: int, shards: int, store: Store, work_dir: Path) -> list[MemberStats]:
    """Aggregate this shard's files; skip those whose partials are already stored."""
    client = RangeClient(plan["dump_url"], _user_agent())
    members = [TarMember(**m) for m in plan["members"]]
    indices = shard_range(len(members), shard, shards)
    window_start = datetime.fromisoformat(plan["window_start"])
    window_end = datetime.fromisoformat(plan["window_end"])
    if indices.start == 0:
        prev = plan["previous_last"]
        previous_last = datetime.fromisoformat(prev) if prev else None
    else:  # the ordering check needs the last listen of the file before this slice
        previous_last = listen_bounds(client, members[indices.start - 1])[1]
    scratch = work_dir / plan["dump"] / f"shard{shard}"
    scratch.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute(f"SET temp_directory = '{_sql_path(work_dir / 'duckdb_tmp')}'")
    done: list[MemberStats] = []
    for n, i in enumerate(indices, 1):
        member, name = members[i], stem(members[i])
        if store.has(f"{name}.json"):
            stats_path = scratch / f"{name}.json"
            store.get(f"{name}.json", stats_path)
            stats = MemberStats(**json.loads(stats_path.read_text()))
        else:
            raw = scratch / f"raw_{member.basename}"  # not the partial's name
            partial, activity = scratch / f"{name}.parquet", scratch / f"{name}.activity.parquet"
            t0 = time.monotonic()
            client.download(member, raw)
            stats = aggregate_member(
                con, raw, partial, activity, window_start, window_end, previous_last
            )
            stats_path = scratch / f"{name}.json"
            stats_path.write_text(json.dumps(asdict(stats)))
            store.put(partial, f"{name}.parquet")
            store.put(activity, f"{name}.activity.parquet")
            store.put(stats_path, f"{name}.json")  # last: marks the file as done
            for path in (raw, partial, activity):
                path.unlink()
            log.info(
                "[shard %d %d/%d] %s: %.0f MB in %.0fs",
                shard,
                n,
                len(indices),
                member.basename,
                member.size / 1e6,
                time.monotonic() - t0,
            )
        previous_last = datetime.fromisoformat(stats.last_listen)
        done.append(stats)
    return done


# --------------------------------------------------------------------------- 4. merge


def merge(plan: dict, store: Store, out_dir: Path, work_dir: Path, snapshot: str) -> dict:
    """All partials -> aggregated Parquet + activity + coverage report (as extract_listens)."""
    members = [TarMember(**m) for m in plan["members"]]
    scratch = work_dir / plan["dump"] / "merge"
    scratch.mkdir(parents=True, exist_ok=True)
    missing = [stem(m) for m in members if not store.has(f"{stem(m)}.json")]
    if missing:
        raise SystemExit(f"{len(missing)} files are not aggregated yet, e.g. {missing[:5]}")
    stats, partials, activities = [], [], []
    for m in members:
        name = stem(m)
        for suffix in (".json", ".parquet", ".activity.parquet"):
            store.get(f"{name}{suffix}", scratch / f"{name}{suffix}")
        stats.append(MemberStats(**json.loads((scratch / f"{name}.json").read_text())))
        partials.append(scratch / f"{name}.parquet")
        activities.append(scratch / f"{name}.activity.parquet")
    for before, after in zip(stats, stats[1:], strict=False):  # chronological across shards
        if after.first_listen < before.last_listen:
            raise SystemExit(f"Ordering broken between {before.member} and {after.member}")
    con = duckdb.connect()
    con.execute(f"SET temp_directory = '{_sql_path(work_dir / 'duckdb_tmp')}'")
    out_dir.mkdir(parents=True, exist_ok=True)
    output = out_dir / f"user_artist_listens_{snapshot}.parquet"
    activity_output = out_dir / f"user_activity_{snapshot}.parquet"
    table = merge_partials(con, partials, output)
    activity_table = merge_activity(con, activities, activity_output)
    in_window = sum(s.listens_in_window for s in stats)
    with_mbid = sum(s.listens_with_mbid for s in stats)
    report = {
        "dump": plan["dump"],
        "window_start": plan["window_start"],
        "window_end": plan["window_end"],
        "files_selected_total": plan["files_selected_total"],
        "files_processed": len(stats),
        "bytes_downloaded": sum(m.size for m in members),
        "listens_in_window": in_window,
        "listens_with_artist_mbid": with_mbid,
        "listens_mapped_by_server": sum(s.listens_mapped for s in stats),
        "share_with_artist_mbid": round(with_mbid / max(in_window, 1), 4),
        "output": str(output),
        "table": table,
        "activity_output": str(activity_output),
        "activity_table": activity_table,
        "files": [asdict(s) for s in stats],
    }
    output.with_suffix(".report.json").write_text(json.dumps(report, indent=2))
    shutil.rmtree(scratch)
    return report


# --------------------------------------------------------------------------- 5. MusicBrainz


def fetch_mb_artist_dump(dump_dir: str, target_dir: Path) -> Path:
    """Download ``artist.tar.xz`` of a MusicBrainz JSON dump and verify it with SHA256SUMS."""
    base = f"{MB_JSON}{dump_dir}/"
    sums = dict(
        (line.split()[1].lstrip("*"), line.split()[0])
        for line in http_text(base + "SHA256SUMS").splitlines()
        if line.strip()
    )
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / "artist.tar.xz"
    request = urllib.request.Request(base + "artist.tar.xz", headers={"User-Agent": _user_agent()})
    digest = hashlib.sha256()
    with urllib.request.urlopen(request, timeout=120) as response, target.open("wb") as out:
        while block := response.read(8 << 20):
            digest.update(block)
            out.write(block)
    if digest.hexdigest() != sums.get("artist.tar.xz"):
        target.unlink()
        raise SystemExit(f"Checksum mismatch for {base}artist.tar.xz")
    log.info("Downloaded %s (%.1f GB), checksum OK", target, target.stat().st_size / 1e9)
    return target


# --------------------------------------------------------------------------- CLI


def _github_output(values: dict[str, str]) -> None:
    """Expose values to later workflow steps when running in GitHub Actions."""
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a") as out:
            for key, value in values.items():
                out.write(f"{key}={value}\n")


def _load_plan(snapshot: str, local_root: Path | None, work_dir: Path) -> dict:
    store = store_for(snapshot, local_root)
    path = work_dir / f"plan_{snapshot}.json"
    store.get("plan.json", path)
    return json.loads(path.read_text())


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--work-dir", type=Path, default=Path("data/work"))
    parser.add_argument("--local-store", type=Path, help="keep partials in this folder (tests)")
    sub = parser.add_subparsers(dest="step", required=True)
    d = sub.add_parser("discover")
    d.add_argument("--months", type=int, default=24)
    d.add_argument("--repo", default=os.environ.get("HF_DATASET_REPO"))
    p = sub.add_parser("plan")
    p.add_argument("--dump-url", required=True)
    p.add_argument("--snapshot", required=True)
    p.add_argument("--months", type=int, default=24)
    p.add_argument("--max-files", type=int, help="test: only the first N files of the window")
    w = sub.add_parser("work")
    w.add_argument("--snapshot", required=True)
    w.add_argument("--shard", type=int, required=True)
    w.add_argument("--shards", type=int, required=True)
    m = sub.add_parser("merge")
    m.add_argument("--snapshot", required=True)
    m.add_argument("--out-dir", type=Path, default=Path("data/listens"))
    b = sub.add_parser("mb")
    b.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    b.add_argument("--meta-dir", type=Path, default=Path("data/meta"))
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args.work_dir.mkdir(parents=True, exist_ok=True)  # CI runners start empty

    if args.step == "discover":
        dump = latest_dump()
        if dump is None:
            raise SystemExit("No complete full dump found")
        snapshot = dump.snapshot(args.months)
        published = published_snapshot(args.repo) if args.repo else None
        result = {
            "dump_url": dump.url,
            "snapshot": snapshot,
            "published": published or "",
            "new": str(published != snapshot).lower(),
            "mb_dump": latest_mb_dump(),
        }
        print(json.dumps(result, indent=2))
        _github_output(result)
    elif args.step == "plan":
        store = store_for(args.snapshot, args.local_store)
        path = args.work_dir / f"plan_{args.snapshot}.json"
        if store.has("plan.json"):  # a re-run: indexing takes over an hour, reuse the plan
            store.get("plan.json", path)
            plan = json.loads(path.read_text())
            log.info("Reusing the stored plan of %s: %d files", args.snapshot, len(plan["members"]))
        else:
            plan = make_plan(args.dump_url, args.months, args.work_dir, args.max_files)
            path.write_text(json.dumps(plan, indent=2))
            store.put(path, "plan.json")
        _github_output({"files": str(len(plan["members"]))})
    elif args.step == "work":
        plan = _load_plan(args.snapshot, args.local_store, args.work_dir)
        store = store_for(args.snapshot, args.local_store)
        stats = work(plan, args.shard, args.shards, store, args.work_dir)
        log.info("Shard %d/%d done: %d files", args.shard, args.shards, len(stats))
    elif args.step == "merge":
        plan = _load_plan(args.snapshot, args.local_store, args.work_dir)
        store = store_for(args.snapshot, args.local_store)
        report = merge(plan, store, args.out_dir, args.work_dir, args.snapshot)
        print(json.dumps({k: v for k, v in report.items() if k != "files"}, indent=2))
    elif args.step == "mb":
        from jobs.extract_artist_metadata import extract

        dump_dir = latest_mb_dump()
        archive = fetch_mb_artist_dump(dump_dir, args.raw_dir / f"mb_json_{dump_dir}")
        rows = extract(
            archive,
            args.meta_dir / "artist_metadata.parquet",
            args.meta_dir / "artist_relations.parquet",
            args.meta_dir / "artist_aliases.parquet",
        )
        log.info("MusicBrainz %s: %d artists", dump_dir, rows)
        archive.unlink()


if __name__ == "__main__":
    main()
