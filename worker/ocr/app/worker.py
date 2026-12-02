"""Maboulangerie OCR worker entry point.

A Celery application that simulates an OCR: a task takes an S3 key and a threshold and returns the
boxes of each page, reporting its progress and its logs to the backend through the SDK.
"""

import os

from celery import Celery
from maboulangerie_sdk import TaskContext
from maboulangerie_sdk.celery import attach_from_env, task_handler

from app.ocr import INPUT_SCHEMA, OUTPUT_SCHEMA, PARAMS_SCHEMA, run_ocr

app = Celery(
    "worker_ocr",
    broker=os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0"),
    backend=os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/1"),
)

# Registers this instance with the Maboulangerie backend (which creates the OCR service the first
# time, and gives the instance its id) and sends heartbeats once the worker is ready. Needs
# MABOULANGERIE_URL and MABOULANGERIE_API_KEY (a worker key); without them the worker simply runs
# on its own.
attach_from_env(
    app,
    service="OCR",
    queue="celery",
    description="Extraction de texte à partir de documents scannés ou de photos "
    "(factures, bons de livraison).",
    version=os.environ.get("WORKER_VERSION", ""),
)


# The tasks of the OCR service are declared with their contract (JSON Schema) where they are
# defined: the worker sends them to the backend when it registers.
@task_handler(
    app,
    "ocr",
    description="Reads a document and returns the boxes of each page.",
    input_schema=INPUT_SCHEMA,
    params_schema=PARAMS_SCHEMA,
    output_schema=OUTPUT_SCHEMA,
)
def ocr(task: TaskContext) -> dict:
    s3_key = task.input["s3_key"]
    threshold = task.params.get("threshold", 0.5)
    task.info(f"Reading {s3_key} (threshold {threshold})")

    def on_page(page: int, pages: int, kept: int) -> None:
        task.info(f"Page {page}/{pages}: {kept} box(es) kept")
        task.progress(page, pages, f"Page {page}/{pages}")

    result = run_ocr(s3_key, threshold, on_page=on_page)
    task.info(f"Done: {len(result['pages'])} page(s)")
    return result


@app.task(name="worker_ocr.ping")
def ping() -> str:
    return "pong"
