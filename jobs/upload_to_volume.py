"""Upload the extractor's Parquet files to a Unity Catalog Volume on Databricks.

A Volume is a governed folder of files inside Unity Catalog. Each snapshot gets its own folder,
so bronze can be rebuilt from any uploaded snapshot::

    /Volumes/<catalog>/<schema>/<volume>/<snapshot>/user_artist_listens.parquet
                                                    user_activity.parquet
                                                    artist_metadata.parquet
                                                    artist_relations.parquet
                                                    artist_aliases.parquet

Creates the schema and the Volume if needed and skips files already uploaded with the same size.
Credentials come from ``DATABRICKS_HOST`` / ``DATABRICKS_TOKEN`` (see ``.env.example``).

Usage::

    uv run --env-file .env --extra pipeline python -m jobs.upload_to_volume --snapshot 20261115_24m
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

log = logging.getLogger("upload_to_volume")

CATALOG = "workspace"
SCHEMA = "out_of_the_bubble"
VOLUME = "landing"


def local_files(snapshot: str, data_dir: Path = Path("data")) -> dict[str, Path]:
    """Local source file of each bronze table for a snapshot such as ``20261115_24m``."""
    return {
        "user_artist_listens": data_dir / "listens" / f"user_artist_listens_{snapshot}.parquet",
        "user_activity": data_dir / "listens" / f"user_activity_{snapshot}.parquet",
        "artist_metadata": data_dir / "meta" / "artist_metadata.parquet",
        "artist_relations": data_dir / "meta" / "artist_relations.parquet",
        "artist_aliases": data_dir / "meta" / "artist_aliases.parquet",
        # coverage report of the extraction (read by the quality gate, not a bronze table)
        "listens_report": data_dir / "listens" / f"user_artist_listens_{snapshot}.report.json",
    }


def volume_path(snapshot: str, table: str, catalog=CATALOG, schema=SCHEMA, volume=VOLUME) -> str:
    extension = "json" if table.endswith("_report") else "parquet"
    return f"/Volumes/{catalog}/{schema}/{volume}/{snapshot}/{table}.{extension}"


def ensure_volume(w, catalog: str, schema: str, volume: str) -> None:
    from databricks.sdk.errors import NotFound
    from databricks.sdk.service.catalog import VolumeType

    try:
        w.schemas.get(f"{catalog}.{schema}")
    except NotFound:
        w.schemas.create(name=schema, catalog_name=catalog)
        log.info("Created schema %s.%s", catalog, schema)
    try:
        w.volumes.read(f"{catalog}.{schema}.{volume}")
    except NotFound:
        w.volumes.create(catalog, schema, volume, VolumeType.MANAGED)
        log.info("Created volume %s.%s.%s", catalog, schema, volume)


def remote_size(w, path: str) -> int | None:
    from databricks.sdk.errors import NotFound

    try:
        return w.files.get_metadata(path).content_length
    except NotFound:
        return None


def upload(
    snapshot: str,
    data_dir: Path,
    catalog: str,
    schema: str,
    volume: str,
    tables: list[str] | None = None,
) -> None:
    from databricks.sdk import WorkspaceClient

    files = local_files(snapshot, data_dir)
    if tables:  # e.g. only the metadata files, uploaded by their own CI job
        files = {t: files[t] for t in tables}
    missing = [str(p) for p in files.values() if not p.exists()]
    if missing:
        raise SystemExit(f"Missing local files: {missing}")
    w = WorkspaceClient()
    ensure_volume(w, catalog, schema, volume)
    for table, source in files.items():
        target = volume_path(snapshot, table, catalog, schema, volume)
        size = source.stat().st_size
        if remote_size(w, target) == size:
            log.info("%s already uploaded (%d bytes), skipping", target, size)
            continue
        log.info("Uploading %s (%.1f MB) -> %s", source, size / 1e6, target)
        with source.open("rb") as contents:
            w.files.upload(target, contents, overwrite=True)
        if remote_size(w, target) != size:
            raise RuntimeError(f"Size mismatch after upload: {target}")
    log.info("Snapshot %s uploaded", snapshot)


def main() -> None:
    parser = argparse.ArgumentParser(description="Upload extractor output to a UC Volume")
    parser.add_argument("--snapshot", required=True, help="e.g. 20261115_24m")
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--catalog", default=CATALOG)
    parser.add_argument("--schema", default=SCHEMA)
    parser.add_argument("--volume", default=VOLUME)
    parser.add_argument("--tables", nargs="+", choices=list(local_files("x")), help="subset")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    upload(args.snapshot, args.data_dir, args.catalog, args.schema, args.volume, args.tables)


if __name__ == "__main__":
    main()
