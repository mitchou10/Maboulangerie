"""Maboulangerie pages worker entry point.

A Celery application: a task takes the S3 key of a document and renders each page as a JPEG next to
it, with LiteParse, reporting its progress and its logs to the backend through the SDK.

Environment: S3_BUCKET (required), S3_ENDPOINT_URL (for RustFS, MinIO and the like) and the usual
AWS credentials (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION), CELERY_BROKER_URL and
CELERY_RESULT_BACKEND, plus the SDK's own MABOULANGERIE_URL and MABOULANGERIE_API_KEY.
"""

import os

import boto3
from celery import Celery
from maboulangerie_sdk import TaskContext
from maboulangerie_sdk.celery import attach_from_env, task_handler

from app.pages import INPUT_SCHEMA, OUTPUT_SCHEMA, PARAMS_SCHEMA, render_pages

QUEUE = "pages"

app = Celery(
    "worker_pages",
    broker=os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0"),
    backend=os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/1"),
)
# The service owns its queue, and the worker consumes it by default (`celery worker` needs no -Q).
app.conf.task_default_queue = QUEUE

# Registers this instance with the Maboulangerie backend (which creates the Pages service the first
# time) and sends heartbeats once the worker is ready. Needs MABOULANGERIE_URL and
# MABOULANGERIE_API_KEY (a worker key); without them the worker simply runs on its own.
attach_from_env(
    app,
    service="Pages",
    queue=QUEUE,
    description="Rend les pages d'un document en images JPEG.",
    version=os.environ.get("WORKER_VERSION", ""),
)


def s3_client():
    return boto3.client("s3", endpoint_url=os.environ.get("S3_ENDPOINT_URL") or None)


@task_handler(
    app,
    "pages",
    description="Renders each page of a document as a JPEG, in a `pages` folder next to it.",
    input_schema=INPUT_SCHEMA,
    params_schema=PARAMS_SCHEMA,
    output_schema=OUTPUT_SCHEMA,
)
def pages(task: TaskContext) -> dict:
    bucket = os.environ["S3_BUCKET"]
    s3_key = task.input["s3_key"]
    dpi = task.params.get("dpi", 150)
    task.info(f"Rendering {s3_key} ({dpi} dpi)")

    def on_page(page: int, total: int) -> None:
        task.progress(page, total, f"Page {page}/{total}")

    result = render_pages(s3_client(), bucket, s3_key, dpi=dpi, on_page=on_page)
    task.info(f"Done: {len(result['pages'])} page(s)")
    return result


@app.task(name="worker_pages.ping")
def ping() -> str:
    return "pong"
