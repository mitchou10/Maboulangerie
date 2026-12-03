"""Maboulangerie OCR worker entry point.

A Celery application that reads an image stored on S3 with PaddleOCR models (ONNX Runtime): a task
takes an S3 key and a threshold and returns the boxes and the text of the page, reporting its
logs to the backend through the SDK.

Environment: S3_BUCKET (required), S3_ENDPOINT_URL (for RustFS, MinIO and the like) and the usual
AWS credentials (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION), CELERY_BROKER_URL and
CELERY_RESULT_BACKEND, plus the SDK's own MABOULANGERIE_URL and MABOULANGERIE_API_KEY.
"""

import os

import boto3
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
    "(factures, bons de livraison), avec PaddleOCR.",
    version=os.environ.get("WORKER_VERSION", ""),
)


def s3_client():
    return boto3.client("s3", endpoint_url=os.environ.get("S3_ENDPOINT_URL") or None)


# The tasks of the OCR service are declared with their contract (JSON Schema) where they are
# defined: the worker sends them to the backend when it registers.
@task_handler(
    app,
    "ocr",
    description="Reads an image and returns the boxes and the text of the page.",
    input_schema=INPUT_SCHEMA,
    params_schema=PARAMS_SCHEMA,
    output_schema=OUTPUT_SCHEMA,
)
def ocr(task: TaskContext) -> dict:
    s3_key = task.input["s3_key"]
    threshold = task.params.get("threshold", 0.5)
    task.info(f"Reading {s3_key} (threshold {threshold})")
    result = run_ocr(s3_client(), os.environ["S3_BUCKET"], s3_key, threshold)
    boxes = len(result["pages"][0]["bboxes"])
    task.info(f"Done: {boxes} box(es) kept")
    return result


@app.task(name="worker_ocr.ping")
def ping() -> str:
    return "pong"
