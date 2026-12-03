"""Maboulangerie layout worker entry point.

A Celery application that analyses the layout of an image stored on S3 with the PP-DocLayout model
of PaddleOCR's PP-StructureV3 (ONNX Runtime): a task takes the S3 key of an image and a threshold
and returns the key and the regions found (title, text, table, figure...), reporting its logs to
the backend through the SDK.

Environment: S3_BUCKET (required), S3_ENDPOINT_URL (for RustFS, MinIO and the like) and the usual
AWS credentials (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION), CELERY_BROKER_URL and
CELERY_RESULT_BACKEND, plus the SDK's own MABOULANGERIE_URL and MABOULANGERIE_API_KEY.
"""

import os

import boto3
from celery import Celery
from maboulangerie_sdk import TaskContext
from maboulangerie_sdk.celery import attach_from_env, task_handler

from app.layout import INPUT_SCHEMA, OUTPUT_SCHEMA, PARAMS_SCHEMA, run_layout

QUEUE = "layout"

app = Celery(
    "worker_layout",
    broker=os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0"),
    backend=os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/1"),
)
# The service owns its queue, and the worker consumes it by default (`celery worker` needs no -Q).
app.conf.task_default_queue = QUEUE

# Registers this instance with the Maboulangerie backend (which creates the Layout service the first
# time) and sends heartbeats once the worker is ready. Needs MABOULANGERIE_URL and
# MABOULANGERIE_API_KEY (a worker key); without them the worker simply runs on its own.
attach_from_env(
    app,
    service="Layout",
    queue=QUEUE,
    description="Analyse de la mise en page d'une image (titres, textes, tableaux, figures...).",
    version=os.environ.get("WORKER_VERSION", ""),
)


def s3_client():
    return boto3.client("s3", endpoint_url=os.environ.get("S3_ENDPOINT_URL") or None)


@task_handler(
    app,
    "layout",
    description="Analyses the layout of an image and returns its S3 key and its labelled regions.",
    input_schema=INPUT_SCHEMA,
    params_schema=PARAMS_SCHEMA,
    output_schema=OUTPUT_SCHEMA,
)
def layout(task: TaskContext) -> dict:
    s3_key = task.input["s3_key"]
    threshold = task.params.get("threshold", 0.5)
    task.info(f"Analysing {s3_key} (threshold {threshold})")
    result = run_layout(s3_client(), os.environ["S3_BUCKET"], s3_key, threshold)
    task.info(f"Done: {len(result['bboxes'])} region(s) kept")
    return result


@app.task(name="worker_layout.ping")
def ping() -> str:
    return "pong"
