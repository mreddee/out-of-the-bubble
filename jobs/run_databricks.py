"""Run a PySpark script from ``pipelines/`` as a one-off serverless job on Databricks.

Uploads the script to the workspace (``/Workspace/Users/<me>/out_of_the_bubble/pipelines/``),
submits a one-time run on serverless compute, waits for it and prints the result. Handy for
running one step by hand; the data refresh uses the ``oob-refresh`` job
(``jobs/databricks_job.py``).

Usage::

    uv run --env-file .env --extra pipeline python -m jobs.run_databricks pipelines/bronze.py \\
        -- --snapshot 20261115_24m
"""

from __future__ import annotations

import argparse
import contextlib
import io
import time
from datetime import timedelta
from pathlib import Path

ENVIRONMENT_VERSION = "4"  # serverless environment (Python and library versions)


def workspace_dir(user_name: str) -> str:
    return f"/Workspace/Users/{user_name}/out_of_the_bubble/pipelines"


def run(script: Path, params: list[str], timeout_minutes: int) -> None:
    from databricks.sdk import WorkspaceClient
    from databricks.sdk.errors import OperationFailed
    from databricks.sdk.service import compute, jobs, workspace

    w = WorkspaceClient()
    target_dir = workspace_dir(w.current_user.me().user_name)
    target = f"{target_dir}/{script.name}"
    w.workspace.mkdirs(target_dir)
    # Upload the script and its sibling modules, so scripts can share code (e.g. common.py).
    for source in sorted({script, *script.parent.glob("*.py")}):
        w.workspace.upload(
            f"{target_dir}/{source.name}",
            io.BytesIO(source.read_bytes()),
            format=workspace.ImportFormat.AUTO,
            overwrite=True,
        )
    started = time.monotonic()
    waiter = w.jobs.submit(
        run_name=f"oob-{script.stem}",
        tasks=[
            jobs.SubmitTask(
                task_key=script.stem,
                spark_python_task=jobs.SparkPythonTask(python_file=target, parameters=params),
                environment_key="default",
            )
        ],
        environments=[
            jobs.JobEnvironment(
                environment_key="default",
                spec=compute.Environment(environment_version=ENVIRONMENT_VERSION),
            )
        ],
    )
    print(f"Submitted run {waiter.run_id}; waiting (up to {timeout_minutes} min)...", flush=True)
    with contextlib.suppress(OperationFailed):  # failed runs are reported below, with the error
        waiter.result(timeout=timedelta(minutes=timeout_minutes))
    report(w, waiter.run_id, started)


def report(w, run_id: int, started: float | None = None) -> None:
    """Print the state, the filtered logs and any error of a run; exit 1 unless it succeeded."""
    result = w.jobs.get_run(run_id)
    state = result.state
    elapsed = f" in {time.monotonic() - started:.0f} s" if started else ""
    print(
        f"Run {result.run_id}: {state.life_cycle_state.value} / "
        f"{state.result_state.value if state.result_state else '-'}{elapsed}"
    )
    for task in result.tasks or []:
        output = w.jobs.get_run_output(task.run_id)
        if output.logs:
            # keep only our own prints: drop Spark Connect JSON log lines and blank lines
            lines = [
                line
                for line in output.logs.splitlines()
                if line.strip() and not line.startswith('{"ts"') and "warnings.warn" not in line
            ]
            print("\n".join(lines[-80:]))
        if output.error:
            print("ERROR:", output.error)
            print(output.error_trace or "")
    if not state.result_state or state.result_state.value != "SUCCESS":
        raise SystemExit(1)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a pipelines/ script on Databricks")
    parser.add_argument("script", type=Path)
    parser.add_argument("params", nargs="*", help="arguments for the script (after --)")
    parser.add_argument("--timeout-minutes", type=int, default=60)
    args = parser.parse_args()
    run(args.script, args.params, args.timeout_minutes)


if __name__ == "__main__":
    main()
