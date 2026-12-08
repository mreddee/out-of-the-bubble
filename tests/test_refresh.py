"""Offline tests for jobs.refresh: dump discovery, sharding, and work + merge with a local store."""

import json
import shutil
from datetime import datetime, timedelta
from pathlib import Path

import duckdb
import pytest

import jobs.refresh as refresh
from jobs.extract_listens import TarMember
from jobs.refresh import (
    Dump,
    LocalStore,
    latest_dump,
    merge,
    shard_range,
    snapshot_from_card,
    work,
)
from tests.test_extract_listens import T0, A, B, write_listens

LISTING = "".join(
    f'<a href="listenbrainz-dump-{d}-full/">listenbrainz-dump-{d}-full/</a>\n'
    for d in ("2759-20261101-000003", "2819-20261201-000003")
)
NOV = "listenbrainz-spark-dump-2759-20261101-000003-full.tar"
DEC = "listenbrainz-spark-dump-2819-20261201-000003-full.tar"


def fake_fetch(pages: dict[str, str]):
    def fetch(url: str) -> str:
        return pages[url]

    return fetch


def test_latest_dump_skips_a_dump_still_being_published() -> None:
    base = refresh.FULLEXPORT
    pages = {
        base: LISTING,
        f"{base}listenbrainz-dump-2819-20261201-000003-full/": f'<a href="{DEC}">',  # no .sha256
        f"{base}listenbrainz-dump-2759-20261101-000003-full/": (
            f'<a href="{NOV}">x</a> <a href="{NOV}.sha256">y</a>'
        ),
    }
    dump = latest_dump(fake_fetch(pages))
    assert dump == Dump(
        NOV.removesuffix(".tar"),
        f"{base}listenbrainz-dump-2759-20261101-000003-full/{NOV}",
        "20261101",
    )
    assert dump.snapshot(24) == "20261101_24m"
    pages[f"{base}listenbrainz-dump-2819-20261201-000003-full/"] += f'<a href="{DEC}.sha256">'
    assert latest_dump(fake_fetch(pages)).date == "20261201"


def test_shard_range_covers_every_file_once() -> None:
    for count in (0, 1, 7, 406):
        for shards in (1, 4, 6):
            seen = [i for s in range(shards) for i in shard_range(count, s, shards)]
            assert seen == list(range(count))
    assert shard_range(10, 0, 4) == range(0, 3) and shard_range(10, 3, 4) == range(8, 10)
    with pytest.raises(ValueError):
        shard_range(10, 4, 4)


class FakeClient:
    """Stands in for RangeClient: members are local files, 'downloads' are copies."""

    files: dict[str, Path] = {}

    def __init__(self, url: str, user_agent: str) -> None:
        pass

    def download(self, member: TarMember, path: Path) -> None:
        shutil.copyfile(self.files[member.basename], path)


def test_work_in_shards_then_merge_equals_one_pass(tmp_path: Path, monkeypatch) -> None:
    raw = tmp_path / "raw"
    raw.mkdir()
    rows = [  # three chronological files, user 1 listens to A in all of them
        [(T0 + timedelta(hours=1), 1, 10, [A]), (T0 + timedelta(hours=2), 2, 10, [B])],
        [(T0 + timedelta(hours=3), 1, 10, [A]), (T0 + timedelta(hours=4), 1, 10, [B])],
        [(T0 + timedelta(hours=5), 1, 10, [A])],
    ]
    members = []
    for i, r in enumerate(rows):
        path = write_listens(raw / f"{i}.parquet", r)
        FakeClient.files[f"{i}.parquet"] = path
        members.append(TarMember(f"dump/{i}.parquet", 0, path.stat().st_size))
    monkeypatch.setattr(refresh, "RangeClient", FakeClient)
    # the slice boundary needs the previous file's last listen: read it from the local file
    monkeypatch.setattr(
        refresh,
        "listen_bounds",
        lambda client, m: duckdb.sql(
            f"SELECT min(listened_at), max(listened_at) FROM '{raw / m.basename}'"
        ).fetchall()[0],
    )
    plan = {
        "dump_url": "https://example.org/x-20261115-000003-full.tar",
        "dump": "x",
        "months": 24,
        "window_start": T0.isoformat(),
        "window_end": (T0 + timedelta(days=1)).isoformat(),
        "files_selected_total": 3,
        "previous_last": None,
        "members": [m.__dict__ for m in members],
    }
    store = LocalStore(tmp_path / "store")
    work(plan, 1, 2, store, tmp_path / "work")  # second half first: order must not matter
    work(plan, 0, 2, store, tmp_path / "work")
    assert store.has("2.json") and store.has("0.activity.parquet")
    work(plan, 0, 2, store, tmp_path / "work")  # re-run: everything skipped
    report = merge(plan, store, tmp_path / "out", tmp_path / "work", "20261115_24m")
    plays = duckdb.sql(
        f"SELECT user_id, artist_mbid, plays FROM '{report['output']}' ORDER BY ALL"
    ).fetchall()
    assert plays == [(1, B, 1), (1, A, 3), (2, B, 1)]  # ordered by MBID string
    assert report["files_processed"] == 3 and report["listens_with_artist_mbid"] == 5
    assert (
        json.loads((tmp_path / "out" / "user_artist_listens_20261115_24m.report.json").read_text())[
            "dump"
        ]
        == "x"
    )


def test_merge_refuses_missing_partials(tmp_path: Path) -> None:
    plan = {"dump": "x", "members": [TarMember("d/0.parquet", 0, 1).__dict__]}
    with pytest.raises(SystemExit, match="not aggregated yet"):
        merge(plan, LocalStore(tmp_path / "s"), tmp_path / "o", tmp_path / "w", "s")


def test_plan_times_are_iso(tmp_path: Path) -> None:
    assert datetime.fromisoformat(T0.isoformat()) == T0


def test_snapshot_from_an_older_dataset_card() -> None:
    card = "**Snapshot:** ListenBrainz full dump of 2026-11-15, last\n24 months of listens."
    assert snapshot_from_card(card) == "20261115_24m"
    assert snapshot_from_card("no snapshot here") is None


def test_cli_creates_its_work_dir_and_reuses_a_stored_plan(tmp_path: Path, monkeypatch) -> None:
    # a fresh CI runner has no data/work: the steps must create it
    store_root = tmp_path / "store"
    plan = {"dump": "x", "members": [{"name": "d/0.parquet", "data_offset": 0, "size": 1}]}
    (store_root / "snap").mkdir(parents=True)
    (store_root / "snap" / "plan.json").write_text(json.dumps(plan))
    monkeypatch.setattr(refresh, "make_plan", lambda *a, **k: pytest.fail("must reuse the plan"))
    work_dir = tmp_path / "fresh" / "work"
    refresh.main(
        [
            "--work-dir",
            str(work_dir),
            "--local-store",
            str(store_root),
            "plan",
            "--dump-url",
            "u",
            "--snapshot",
            "snap",
        ]
    )
    assert json.loads((work_dir / "plan_snap.json").read_text()) == plan
