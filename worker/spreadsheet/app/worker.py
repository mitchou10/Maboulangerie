"""Maboulangerie spreadsheet worker entry point.

A Celery application that works on tabular files (csv, xlsx, xls, ods) stored on S3, with three tasks:
`profile` (reads a file: sheets, typed columns, statistics, and a Parquet copy of each sheet next to it),
`query` (one SQL SELECT over the profiled files) and `chart` (draws the result of a query as a PNG). The
last two read what `profile` wrote. Its logs and its progress go to the backend through the SDK.

Environment: S3_BUCKET (required), S3_ENDPOINT_URL (for RustFS, MinIO and the like) and the usual AWS
credentials (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION), CELERY_BROKER_URL and
CELERY_RESULT_BACKEND, plus the SDK's own MABOULANGERIE_URL and MABOULANGERIE_API_KEY. The bounds of
the tasks (file size, rows, query time and memory, chart points...) are ANALYSIS_*, QUERY_* and CHART_*
variables, see the README.
"""

import os

from celery import Celery
from maboulangerie_sdk import TaskContext
from maboulangerie_sdk.celery import attach_from_env, task_handler

from app import jobs
from app.contracts import (
    CHART_INPUT_SCHEMA,
    CHART_OUTPUT_SCHEMA,
    CHART_PARAMS_SCHEMA,
    PROFILE_INPUT_SCHEMA,
    PROFILE_OUTPUT_SCHEMA,
    QUERY_INPUT_SCHEMA,
    QUERY_OUTPUT_SCHEMA,
    QUERY_PARAMS_SCHEMA,
)
from app.storage import Storage

QUEUE = "spreadsheet"

app = Celery(
    "worker_spreadsheet",
    broker=os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0"),
    backend=os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/1"),
)
# The service owns its queue, and the worker consumes it by default (`celery worker` needs no -Q).
app.conf.task_default_queue = QUEUE

# Registers this instance with the Maboulangerie backend (which creates the Spreadsheet service the
# first time) and sends heartbeats once the worker is ready. Needs MABOULANGERIE_URL and
# MABOULANGERIE_API_KEY (a worker key); without them the worker simply runs on its own.
attach_from_env(
    app,
    service="Spreadsheet",
    queue=QUEUE,
    description="Fichiers tabulaires : profil, requêtes SQL et graphiques.",
    version=os.environ.get("WORKER_VERSION", ""),
)


def storage() -> Storage:
    return Storage()


@task_handler(
    app,
    "profile",
    description="Reads a csv, xlsx, xls or ods file: sheets, typed columns, statistics. Writes a profile.json "
    "and a Parquet copy of each sheet in a `tables` folder next to the file, which `query` and `chart` read.",
    input_schema=PROFILE_INPUT_SCHEMA,
    output_schema=PROFILE_OUTPUT_SCHEMA,
)
def profile_task(task: TaskContext) -> dict:
    s3_key = task.input["s3_key"]
    task.info(f"Profiling {s3_key}")
    result = jobs.profile(storage(), s3_key, progress=task.progress)
    task.info(f"Done: {result['s3_key']} ({len(result['sheets'])} sheets)")
    return result


@task_handler(
    app,
    "query",
    description="Runs one SQL SELECT over profiled files (named f1, f2... in the order given, one table per "
    "sheet) and returns a bounded result.",
    input_schema=QUERY_INPUT_SCHEMA,
    params_schema=QUERY_PARAMS_SCHEMA,
    output_schema=QUERY_OUTPUT_SCHEMA,
)
def query_task(task: TaskContext) -> dict:
    keys = [table["s3_key"] for table in task.input["tables"]]
    task.info(f"Query over {len(keys)} file(s)")
    result = jobs.query(storage(), keys, task.input["sql"], task.params.get("max_rows"))
    task.info(f"{len(result['rows'])} row(s)" + (" (truncated)" if result["truncated"] else ""))
    return result


@task_handler(
    app,
    "chart",
    description="Runs one SQL SELECT over profiled files and draws its result as a PNG (bar, barh, line, "
    "area, pie, scatter or histogram), stored in a `charts` folder next to the files.",
    input_schema=CHART_INPUT_SCHEMA,
    params_schema=CHART_PARAMS_SCHEMA,
    output_schema=CHART_OUTPUT_SCHEMA,
)
def chart_task(task: TaskContext) -> dict:
    keys = [table["s3_key"] for table in task.input["tables"]]
    spec = task.input["spec"]
    task.info(f"Chart {spec['type']}: {spec['title']}")
    result = jobs.chart(
        storage(),
        keys,
        task.input["sql"],
        spec,
        task.input.get("s3_key"),
        task.params.get("max_points"),
    )
    task.info(f"Done: {result['s3_key']}")
    return result


@app.task(name="worker_spreadsheet.ping")
def ping() -> str:
    return "pong"
