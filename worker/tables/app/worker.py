"""Maboulangerie tables worker entry point.

A Celery application that turns the tables found by the layout worker into data: a task takes the
result of the layout analysis (the S3 key of an image and its regions) and returns, for each region
labelled `table`, its cells (text, place in the grid, spans, rectangle), a grid of texts and
HTML. The tables are recognised with SLANet+ and read with PP-OCR, both of PaddleOCR, run with
ONNX Runtime. Its logs go to the backend through the SDK.

Environment: S3_BUCKET (required), S3_ENDPOINT_URL (for RustFS, MinIO and the like) and the usual
AWS credentials (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION), CELERY_BROKER_URL and
CELERY_RESULT_BACKEND, plus the SDK's own MABOULANGERIE_URL and MABOULANGERIE_API_KEY.
"""

import os

import boto3
from celery import Celery
from maboulangerie_sdk import TaskContext
from maboulangerie_sdk.celery import attach_from_env, task_handler

from app.tables import (
    DEFAULT_PADDING,
    INPUT_SCHEMA,
    OUTPUT_SCHEMA,
    PARAMS_SCHEMA,
    TABLE_LABEL,
    recognise_tables,
)

QUEUE = "tables"

app = Celery(
    "worker_tables",
    broker=os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0"),
    backend=os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/1"),
)
# The service owns its queue, and the worker consumes it by default (`celery worker` needs no -Q).
app.conf.task_default_queue = QUEUE

# Registers this instance with the Maboulangerie backend (which creates the Tables service the
# first time) and sends heartbeats once the worker is ready. Needs MABOULANGERIE_URL and
# MABOULANGERIE_API_KEY (a worker key); without them the worker simply runs on its own.
attach_from_env(
    app,
    service="Tables",
    queue=QUEUE,
    description="Reconnaissance de tableaux : cellules, grille et HTML, depuis la mise en page.",
    version=os.environ.get("WORKER_VERSION", ""),
)


def s3_client():
    return boto3.client("s3", endpoint_url=os.environ.get("S3_ENDPOINT_URL") or None)


@task_handler(
    app,
    "recognise",
    description="Recognises the tables of a layout analysis (regions labelled `table`) and "
    "returns, for each, its cells, a grid of texts and HTML.",
    input_schema=INPUT_SCHEMA,
    params_schema=PARAMS_SCHEMA,
    output_schema=OUTPUT_SCHEMA,
)
def recognise_task(task: TaskContext) -> dict:
    s3_key = task.input["s3_key"]
    bboxes = task.input["bboxes"]
    count = sum(1 for area in bboxes if area["label"] == TABLE_LABEL)
    task.info(f"Reading {count} table(s) of {s3_key}")
    result = recognise_tables(
        s3_client(),
        os.environ["S3_BUCKET"],
        s3_key,
        bboxes,
        task.params.get("padding", DEFAULT_PADDING),
    )
    if result["failed"]:
        task.warning(f"No table could be read in the regions {result['failed']}")
    task.info(f"Done: {len(result['tables'])} table(s)")
    return result


@app.task(name="worker_tables.ping")
def ping() -> str:
    return "pong"
