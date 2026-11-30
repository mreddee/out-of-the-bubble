"""Guarded BigQuery access for the EDA notebooks.

Every query is dry-run first: if it would scan more than ``max_bytes`` it is not executed, and
the real job also carries ``maximum_bytes_billed`` so BigQuery itself refuses to go over the cap.
The sandbox gives 1 TiB of queries per month; our derived tables are ~0.3 GiB in total, so a
whole notebook costs a few hundred MB.

Queries live in ``exploration/sql/*.sql`` and use unqualified table names, resolved against the
default dataset (``GCP_PROJECT_ID`` + ``out_of_the_bubble``).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SQL_DIR = Path(__file__).parent / "sql"
DEFAULT_DATASET = "out_of_the_bubble"
DEFAULT_MAX_BYTES = 2 * 1024**3


class QueryTooExpensive(RuntimeError):
    """The dry run says the query would scan more than the allowed bytes."""


def load_sql(name: str, sql_dir: Path = SQL_DIR) -> str:
    """Read ``sql/<name>.sql`` (the extension is optional)."""
    path = sql_dir / (name if name.endswith(".sql") else f"{name}.sql")
    return path.read_text()


@dataclass
class GuardedClient:
    """Wraps a ``google.cloud.bigquery.Client``: dry run, byte cap, running total."""

    client: Any
    dataset: str
    max_bytes: int = DEFAULT_MAX_BYTES
    bytes_processed: int = field(default=0, init=False)

    def dry_run(self, sql: str) -> int:
        from google.cloud import bigquery

        config = bigquery.QueryJobConfig(
            dry_run=True, use_query_cache=False, default_dataset=self.dataset
        )
        return int(self.client.query(sql, job_config=config).total_bytes_processed)

    def query(self, sql: str, max_bytes: int | None = None):
        """Run ``sql`` (or the name of a file in ``sql/``) and return a pandas DataFrame."""
        from google.cloud import bigquery

        if "\n" not in sql and (SQL_DIR / f"{sql.removesuffix('.sql')}.sql").exists():
            sql = load_sql(sql)
        cap = max_bytes or self.max_bytes
        estimate = self.dry_run(sql)
        if estimate > cap:
            raise QueryTooExpensive(f"dry run: {estimate:,} bytes > cap {cap:,}")
        config = bigquery.QueryJobConfig(default_dataset=self.dataset, maximum_bytes_billed=cap)
        job = self.client.query(sql, job_config=config)
        # pyarrow -> pandas (no db-dtypes needed); results are small, so the REST API is enough
        table = job.result().to_arrow(create_bqstorage_client=False)
        self.bytes_processed += int(job.total_bytes_processed or 0)
        return table.to_pandas()


def connect(
    project: str | None = None, dataset: str = DEFAULT_DATASET, location: str = "EU"
) -> GuardedClient:
    from google.cloud import bigquery

    project = project or os.environ.get("GCP_PROJECT_ID")
    if not project:
        raise SystemExit("Set GCP_PROJECT_ID (see .env.example)")
    client = bigquery.Client(project=project, location=location)
    return GuardedClient(client, f"{project}.{dataset}")
