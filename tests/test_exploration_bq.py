"""The EDA query guard: dry run first, refuse expensive queries, cap billed bytes."""

from pathlib import Path

import pyarrow as pa
import pytest

pytest.importorskip("google.cloud.bigquery")  # optional extra: uv sync --extra exploration

from exploration.bq import SQL_DIR, GuardedClient, QueryTooExpensive, load_sql  # noqa: E402


class FakeJob:
    def __init__(self, bytes_processed: int) -> None:
        self.total_bytes_processed = bytes_processed

    def result(self) -> "FakeJob":
        return self

    def to_arrow(self, **_: object) -> pa.Table:
        return pa.table({"ok": [1]})


class FakeClient:
    def __init__(self, estimate: int) -> None:
        self.estimate = estimate
        self.configs: list = []

    def query(self, sql: str, job_config) -> FakeJob:
        self.configs.append(job_config)
        return FakeJob(self.estimate)


def test_runs_cheap_query_with_byte_cap() -> None:
    client = FakeClient(estimate=1_000)
    guarded = GuardedClient(client, "p.d", max_bytes=10_000)
    assert guarded.query("SELECT 1\n").to_dict("list") == {"ok": [1]}
    dry, real = client.configs
    assert dry.dry_run and not real.dry_run
    assert real.maximum_bytes_billed == 10_000
    assert guarded.bytes_processed == 1_000


def test_refuses_expensive_query_without_running_it() -> None:
    client = FakeClient(estimate=10**12)
    with pytest.raises(QueryTooExpensive):
        GuardedClient(client, "p.d", max_bytes=10_000).query("SELECT 1\n")
    assert len(client.configs) == 1  # only the dry run


def test_sql_files_exist_and_load() -> None:
    names = sorted(p.stem for p in Path(SQL_DIR).glob("*.sql"))
    assert names[0] == "01_listener_thresholds"
    assert all("SELECT" in load_sql(name) for name in names)
