"""Query Databricks SQL from the notebooks (SQL warehouse, Statement Execution API).

Credentials and warehouse come from ``DATABRICKS_HOST`` / ``DATABRICKS_TOKEN`` /
``DATABRICKS_HTTP_PATH`` (see ``.env.example``). Results are returned as pandas DataFrames; meant
for small result sets (metrics, a few thousand neighbor rows), not for bulk export.
"""

from __future__ import annotations

import os


def _warehouse_id() -> str:
    path = os.environ.get("DATABRICKS_HTTP_PATH", "")
    if not path:
        raise SystemExit("Set DATABRICKS_HTTP_PATH (see .env.example)")
    return path.rstrip("/").rsplit("/", 1)[-1]


def query(sql: str):
    """Run ``sql`` on the SQL warehouse and return a pandas DataFrame with typed columns."""
    import pandas as pd
    from databricks.sdk import WorkspaceClient
    from databricks.sdk.service.sql import Disposition, Format

    w = WorkspaceClient()
    response = w.statement_execution.execute_statement(
        statement=sql,
        warehouse_id=_warehouse_id(),
        wait_timeout="50s",
        disposition=Disposition.INLINE,
        format=Format.JSON_ARRAY,
    )
    while response.status.state.value in ("PENDING", "RUNNING"):
        response = w.statement_execution.get_statement(response.statement_id)
    if response.status.state.value != "SUCCEEDED":
        raise RuntimeError(f"{response.status.state.value}: {response.status.error}")
    columns = response.manifest.schema.columns
    rows = list(response.result.data_array or [])
    chunk = response.result
    while chunk.next_chunk_index is not None:
        chunk = w.statement_execution.get_statement_result_chunk_n(
            response.statement_id, chunk.next_chunk_index
        )
        rows += chunk.data_array or []
    frame = pd.DataFrame(rows, columns=[c.name for c in columns])
    for column in columns:
        kind = column.type_name.value
        if kind in ("INT", "LONG", "SHORT", "BYTE"):
            frame[column.name] = pd.to_numeric(frame[column.name]).astype("Int64")
        elif kind in ("DOUBLE", "FLOAT", "DECIMAL"):
            frame[column.name] = pd.to_numeric(frame[column.name])
        elif kind == "BOOLEAN":
            frame[column.name] = frame[column.name].map({"true": True, "false": False})
        elif kind in ("TIMESTAMP", "DATE"):
            frame[column.name] = pd.to_datetime(frame[column.name])
    return frame
