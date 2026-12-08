"""Offline tests for the Databricks helpers (no network, no Databricks SDK needed)."""

from pathlib import Path

import pytest

from jobs.run_databricks import workspace_dir
from jobs.upload_to_volume import local_files, volume_path


def test_local_files_map_each_bronze_table() -> None:
    files = local_files("20261115_24m", Path("data"))
    assert files == {
        "user_artist_listens": Path("data/listens/user_artist_listens_20261115_24m.parquet"),
        "user_activity": Path("data/listens/user_activity_20261115_24m.parquet"),
        "artist_metadata": Path("data/meta/artist_metadata.parquet"),
        "artist_relations": Path("data/meta/artist_relations.parquet"),
        "artist_aliases": Path("data/meta/artist_aliases.parquet"),
        "listens_report": Path("data/listens/user_artist_listens_20261115_24m.report.json"),
    }


def test_volume_path_is_versioned_by_snapshot() -> None:
    assert (
        volume_path("20261115_24m", "user_activity")
        == "/Volumes/workspace/out_of_the_bubble/landing/20261115_24m/user_activity.parquet"
    )


def test_workspace_dir_is_per_user() -> None:
    assert workspace_dir("someone") == "/Workspace/Users/someone/out_of_the_bubble/pipelines"


def test_report_goes_to_the_volume_as_json() -> None:
    assert volume_path("s", "listens_report").endswith("/s/listens_report.json")


def test_refresh_job_chains_the_five_tasks_without_a_schedule() -> None:
    pytest.importorskip("databricks.sdk")
    from jobs.databricks_job import TASKS, dbt_files, job_settings

    settings = job_settings("/Workspace/Users/me/out_of_the_bubble", "wh123")
    tasks = settings["tasks"]
    assert [t.task_key for t in tasks] == [k for k, _, _ in TASKS]
    assert [t.task_key for t in tasks] == ["bronze", "dbt_build", "neighbors", "export", "quality"]
    assert all(
        t.depends_on[0].task_key == p.task_key for p, t in zip(tasks, tasks[1:], strict=False)
    )
    assert tasks[1].dbt_task.warehouse_id == "wh123" and tasks[1].dbt_task.commands == ["dbt build"]
    assert "schedule" not in settings and "trigger" not in settings  # started by hand only
    names = {p.name for p in dbt_files(Path("dbt"))}
    assert "dbt_project.yml" in names and "profiles.yml" not in names
