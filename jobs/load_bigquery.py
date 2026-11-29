"""Load the derived EDA tables (``data/eda/``) into BigQuery.

The BigQuery sandbox has a lifetime storage quota of 10 GiB that is not refunded when tables are
deleted or expire, so every load spends quota. This script therefore:

- by default only prints the plan (tables, rows, estimated logical bytes): nothing is uploaded;
- uploads only with ``--yes``, replacing each table (``WRITE_TRUNCATE``);
- keeps a local ledger (``data/eda/bigquery_loads.jsonl``) of the bytes loaded so far.

Authentication: ``gcloud auth application-default login``. Project: ``--project`` or the
``GCP_PROJECT_ID`` environment variable (see ``.env.example``).

Usage::

    uv run --extra exploration python -m jobs.load_bigquery            # plan only
    uv run --extra exploration python -m jobs.load_bigquery --yes      # load
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import UTC, datetime
from pathlib import Path

SANDBOX_LIFETIME_BYTES = 10 * 1024**3


def loaded_so_far(ledger: Path) -> int:
    if not ledger.exists():
        return 0
    return sum(
        json.loads(line)["bigquery_logical_bytes"]
        for line in ledger.read_text().splitlines()
        if line
    )


def plan(manifest: dict, ledger: Path, tables: list[str] | None = None) -> tuple[list[str], str]:
    """Tables to load and a human-readable summary of the quota they spend."""
    names = tables or list(manifest["tables"])
    unknown = set(names) - set(manifest["tables"])
    if unknown:
        raise ValueError(f"Unknown tables: {sorted(unknown)}")
    lines = [f"{'table':<20}{'rows':>14}{'BigQuery GiB':>15}"]
    total = 0
    for name in names:
        info = manifest["tables"][name]
        total += info["bigquery_logical_bytes"]
        lines.append(
            f"{name:<20}{info['rows']:>14,}{info['bigquery_logical_bytes'] / 1024**3:>15.3f}"
        )
    before = loaded_so_far(ledger)
    lines += [
        f"{'this load':<34}{total / 1024**3:>15.3f}",
        f"{'loaded before (ledger)':<34}{before / 1024**3:>15.3f}",
        f"{'after this load':<34}{(before + total) / 1024**3:>15.3f}  of 10 GiB lifetime",
    ]
    if before + total > SANDBOX_LIFETIME_BYTES:
        lines.append("WARNING: this load would exceed the sandbox lifetime quota.")
    return names, "\n".join(lines)


def load(
    manifest: dict,
    eda_dir: Path,
    names: list[str],
    project: str,
    dataset: str,
    location: str,
    ledger: Path,
) -> None:
    from google.cloud import bigquery  # optional dependency: uv run --extra exploration

    client = bigquery.Client(project=project, location=location)
    dataset_ref = bigquery.Dataset(f"{project}.{dataset}")
    dataset_ref.location = location
    client.create_dataset(dataset_ref, exists_ok=True)
    parquet_options = bigquery.ParquetOptions()
    parquet_options.enable_list_inference = True  # Parquet lists -> REPEATED columns
    for name in names:
        job_config = bigquery.LoadJobConfig(
            source_format=bigquery.SourceFormat.PARQUET,
            write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
            parquet_options=parquet_options,
        )
        with (eda_dir / manifest["tables"][name]["file"]).open("rb") as source:
            job = client.load_table_from_file(
                source, f"{project}.{dataset}.{name}", job_config=job_config
            )
        job.result()
        table = client.get_table(f"{project}.{dataset}.{name}")
        print(
            f"Loaded {name}: {table.num_rows:,} rows, {table.num_bytes / 1024**3:.3f} GiB logical"
        )
        with ledger.open("a") as out:
            out.write(
                json.dumps(
                    {
                        "at": datetime.now(UTC).isoformat(timespec="seconds"),
                        "table": f"{project}.{dataset}.{name}",
                        "rows": table.num_rows,
                        "bigquery_logical_bytes": table.num_bytes,
                    }
                )
                + "\n"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="Load derived EDA tables into BigQuery")
    parser.add_argument("--eda-dir", type=Path, default=Path("data/eda"))
    parser.add_argument("--project", default=os.environ.get("GCP_PROJECT_ID"))
    parser.add_argument("--dataset", default="out_of_the_bubble")
    parser.add_argument("--location", default="EU")
    parser.add_argument("--tables", nargs="*", help="subset of tables (default: all)")
    parser.add_argument("--yes", action="store_true", help="actually upload (spends quota)")
    args = parser.parse_args()
    manifest = json.loads((args.eda_dir / "manifest.json").read_text())
    ledger = args.eda_dir / "bigquery_loads.jsonl"
    names, summary = plan(manifest, ledger, args.tables)
    print(summary)
    if not args.yes:
        print("\nPlan only. Re-run with --yes to upload.")
        return
    if not args.project:
        raise SystemExit("Set --project or GCP_PROJECT_ID")
    load(manifest, args.eda_dir, names, args.project, args.dataset, args.location, ledger)


if __name__ == "__main__":
    main()
