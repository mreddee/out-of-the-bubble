"""The refresh job on Databricks: bronze -> dbt build -> NPMI neighbors -> export -> quality.

``deploy`` uploads ``pipelines/*.py`` and the dbt project to the workspace and creates (or
updates) the job ``oob-refresh``. The job has no schedule and no trigger: it runs only when
``run`` (or the manual GitHub workflow) starts it, with the snapshot as its only parameter.

* Tasks run one after another on serverless compute (Free Edition: max 5 concurrent tasks).
* dbt runs as a dbt task on the account's SQL warehouse (Free Edition has exactly one), from
  the project copied to the workspace, so no Git credential is needed.
* ``run --from <task>`` restarts a failed run from that task (``run_now(only=...)``).

Usage::

    uv run --env-file .env --extra pipeline python -m jobs.databricks_job deploy
    uv run --env-file .env --extra pipeline python -m jobs.databricks_job run \\
        --snapshot 20261201_24m
"""

from __future__ import annotations

import argparse
import contextlib
import io
import time
from datetime import timedelta
from pathlib import Path

from jobs.run_databricks import ENVIRONMENT_VERSION, report

JOB_NAME = "oob-refresh"
DBT_VERSION = "dbt-databricks==1.13.1"  # same as pyproject.toml
# (task key, script, extra arguments); the snapshot is passed to the scripts that need it
TASKS = (
    ("bronze", "pipelines/bronze.py", ["--snapshot", "{{job.parameters.snapshot}}"]),
    ("dbt_build", None, []),
    ("neighbors", "pipelines/neighbors_pmi.py", ["--full"]),
    ("export", "pipelines/export_serving.py", ["--snapshot", "{{job.parameters.snapshot}}"]),
    ("quality", "pipelines/quality.py", ["--snapshot", "{{job.parameters.snapshot}}"]),
)
DBT_SKIP = {"target", "logs", "dbt_packages", "profiles.yml", ".user.yml"}


def root_dir(user_name: str) -> str:
    return f"/Workspace/Users/{user_name}/out_of_the_bubble"


def dbt_files(project: Path) -> list[Path]:
    """Files of the dbt project to copy (no build output, no local profile)."""
    return sorted(
        p
        for p in project.rglob("*")
        if p.is_file() and not ({*p.relative_to(project).parts} & DBT_SKIP)
    )


def job_settings(root: str, warehouse_id: str):
    from databricks.sdk.service import compute, jobs

    tasks, previous = [], None
    for key, script, params in TASKS:
        depends = [jobs.TaskDependency(task_key=previous)] if previous else None
        if script is None:
            task = jobs.Task(
                task_key=key,
                depends_on=depends,
                dbt_task=jobs.DbtTask(
                    commands=["dbt build"],
                    project_directory=f"{root}/dbt",
                    source=jobs.Source.WORKSPACE,
                    warehouse_id=warehouse_id,
                    catalog="workspace",
                    schema="out_of_the_bubble",
                ),
                environment_key="dbt",
            )
        else:
            task = jobs.Task(
                task_key=key,
                depends_on=depends,
                spark_python_task=jobs.SparkPythonTask(
                    python_file=f"{root}/pipelines/{Path(script).name}", parameters=params
                ),
                environment_key="default",
            )
        task.max_retries = 1  # one retry for transient failures
        task.min_retry_interval_millis = 60_000
        tasks.append(task)
        previous = key
    return dict(
        name=JOB_NAME,
        tasks=tasks,
        environments=[
            jobs.JobEnvironment(
                environment_key="default",
                spec=compute.Environment(environment_version=ENVIRONMENT_VERSION),
            ),
            jobs.JobEnvironment(
                environment_key="dbt",
                spec=compute.Environment(
                    environment_version=ENVIRONMENT_VERSION, dependencies=[DBT_VERSION]
                ),
            ),
        ],
        parameters=[jobs.JobParameterDefinition(name="snapshot", default="")],
        max_concurrent_runs=1,
        timeout_seconds=4 * 3600,
        tags={"project": "out-of-the-bubble"},
    )


def deploy() -> int:
    from databricks.sdk import WorkspaceClient
    from databricks.sdk.service import jobs, workspace

    w = WorkspaceClient()
    root = root_dir(w.current_user.me().user_name)
    uploads = [(p, f"{root}/pipelines/{p.name}") for p in sorted(Path("pipelines").glob("*.py"))]
    uploads += [(p, f"{root}/dbt/{p.relative_to('dbt')}") for p in dbt_files(Path("dbt"))]
    for source, target in uploads:
        w.workspace.mkdirs(target.rsplit("/", 1)[0])
        w.workspace.upload(
            target,
            io.BytesIO(source.read_bytes()),
            format=workspace.ImportFormat.AUTO,
            overwrite=True,
        )
    print(f"Uploaded {len(uploads)} files to {root}")
    warehouses = list(w.warehouses.list())
    if len(warehouses) != 1:
        raise SystemExit(f"Expected exactly one SQL warehouse, found {len(warehouses)}")
    settings = job_settings(root, warehouses[0].id)
    existing = [j for j in w.jobs.list(name=JOB_NAME)]
    if existing:
        job_id = existing[0].job_id
        w.jobs.reset(job_id, new_settings=jobs.JobSettings(**settings))
        print(f"Updated job {JOB_NAME} ({job_id})")
    else:
        job_id = w.jobs.create(**settings).job_id
        print(f"Created job {JOB_NAME} ({job_id})")
    return job_id


def run(snapshot: str, start_from: str | None, timeout_minutes: int) -> None:
    from databricks.sdk import WorkspaceClient
    from databricks.sdk.errors import OperationFailed

    w = WorkspaceClient()
    existing = list(w.jobs.list(name=JOB_NAME))
    if not existing:
        raise SystemExit(f"Job {JOB_NAME} not found: run `deploy` first")
    keys = [key for key, _, _ in TASKS]
    only = keys[keys.index(start_from) :] if start_from else None
    started = time.monotonic()
    waiter = w.jobs.run_now(existing[0].job_id, job_parameters={"snapshot": snapshot}, only=only)
    print(f"Started run {waiter.run_id} of {JOB_NAME} ({snapshot}, tasks: {only or 'all'})")
    with contextlib.suppress(OperationFailed):
        waiter.result(timeout=timedelta(minutes=timeout_minutes))
    report(w, waiter.run_id, started)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("deploy")
    r = sub.add_parser("run")
    r.add_argument("--snapshot", required=True)
    r.add_argument("--from", dest="start_from", choices=[key for key, _, _ in TASKS])
    r.add_argument("--timeout-minutes", type=int, default=240)
    args = parser.parse_args()
    if args.command == "deploy":
        deploy()
    else:
        run(args.snapshot, args.start_from, args.timeout_minutes)


if __name__ == "__main__":
    main()
