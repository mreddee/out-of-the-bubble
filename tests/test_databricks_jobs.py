"""Offline tests for the Databricks helpers (no network, no Databricks SDK needed)."""

from pathlib import Path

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
    }


def test_volume_path_is_versioned_by_snapshot() -> None:
    assert (
        volume_path("20261115_24m", "user_activity")
        == "/Volumes/workspace/out_of_the_bubble/landing/20261115_24m/user_activity.parquet"
    )


def test_workspace_dir_is_per_user() -> None:
    assert workspace_dir("someone") == "/Workspace/Users/someone/out_of_the_bubble/pipelines"
