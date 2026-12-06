"""Maboulangerie corners worker entry point.

A Celery application that finds the four corners of a document in an image stored on S3 (a photo
taken on a table, a scan...) with a corner-detection model run with ONNX Runtime: a task takes the
S3 key of an image and returns the key, the size of the image, the four corners (top left, top
right, bottom right, bottom left, relative to the image) and a confidence, reporting its logs to
the backend through the SDK.

Environment: S3_BUCKET (required), S3_ENDPOINT_URL (for RustFS, MinIO and the like) and the usual
AWS credentials (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION), CELERY_BROKER_URL and
CELERY_RESULT_BACKEND, plus the SDK's own MABOULANGERIE_URL and MABOULANGERIE_API_KEY, and
CORNERS_MODEL_DIR (where the model is, set by the Docker image).
"""

import os

import boto3
from celery import Celery
from maboulangerie_sdk import TaskContext
from maboulangerie_sdk.celery import attach_from_env, task_handler

from app.corners import INPUT_SCHEMA, OUTPUT_SCHEMA, run_corners

QUEUE = "corners"

app = Celery(
    "worker_corners",
    broker=os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0"),
    backend=os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/1"),
)
# The service owns its queue, and the worker consumes it by default (`celery worker` needs no -Q).
app.conf.task_default_queue = QUEUE

# Registers this instance with the Maboulangerie backend (which creates the Corners service the
# first time) and sends heartbeats once the worker is ready. Needs MABOULANGERIE_URL and
# MABOULANGERIE_API_KEY (a worker key); without them the worker simply runs on its own.
attach_from_env(
    app,
    service="Corners",
    queue=QUEUE,
    description="Détection des 4 coins d'un document dans une photo ou un scan (avec confiance).",
    version=os.environ.get("WORKER_VERSION", ""),
)


def s3_client():
    return boto3.client("s3", endpoint_url=os.environ.get("S3_ENDPOINT_URL") or None)


@task_handler(
    app,
    "corners",
    description=(
        "Finds the four corners of the document in an image (top left, top right, bottom right, "
        "bottom left, relative to the image) with a score for each and a confidence for the whole."
    ),
    input_schema=INPUT_SCHEMA,
    output_schema=OUTPUT_SCHEMA,
)
def corners(task: TaskContext) -> dict:
    s3_key = task.input["s3_key"]
    task.info(f"Looking for the corners of {s3_key}")
    result = run_corners(s3_client(), os.environ["S3_BUCKET"], s3_key)
    task.info(f"Done: confidence {result['confidence']}")
    return result


@app.task(name="worker_corners.ping")
def ping() -> str:
    return "pong"
