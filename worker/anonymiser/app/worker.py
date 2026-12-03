"""Maboulangerie anonymiser worker entry point.

A Celery application that anonymises an image stored on S3: a task takes the S3 key of an image and
the areas to hide (each blurred, filled with a colour or replaced by a text), and returns the S3 key
of the anonymised image, stored next to the original in an `anonymised` folder. Its logs and its
progress go to the backend through the SDK.

Environment: S3_BUCKET (required), S3_ENDPOINT_URL (for RustFS, MinIO and the like) and the usual
AWS credentials (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION), CELERY_BROKER_URL and
CELERY_RESULT_BACKEND, plus the SDK's own MABOULANGERIE_URL and MABOULANGERIE_API_KEY. A font with
the accents is looked for at ANONYMISER_FONT, then where DejaVu usually is.
"""

import os
from collections import Counter

import boto3
from celery import Celery
from maboulangerie_sdk import TaskContext
from maboulangerie_sdk.celery import attach_from_env, task_handler

from app.anonymise import INPUT_SCHEMA, OUTPUT_SCHEMA, PARAMS_SCHEMA, anonymise

QUEUE = "anonymiser"

app = Celery(
    "worker_anonymiser",
    broker=os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0"),
    backend=os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/1"),
)
# The service owns its queue, and the worker consumes it by default (`celery worker` needs no -Q).
app.conf.task_default_queue = QUEUE

# Registers this instance with the Maboulangerie backend (which creates the Anonymiser service the
# first time) and sends heartbeats once the worker is ready. Needs MABOULANGERIE_URL and
# MABOULANGERIE_API_KEY (a worker key); without them the worker simply runs on its own.
attach_from_env(
    app,
    service="Anonymiser",
    queue=QUEUE,
    description="Anonymisation d'images : zones floutées, masquées ou remplacées par un texte.",
    version=os.environ.get("WORKER_VERSION", ""),
)


def s3_client():
    return boto3.client("s3", endpoint_url=os.environ.get("S3_ENDPOINT_URL") or None)


@task_handler(
    app,
    "anonymise",
    description="Blurs, fills or replaces by a text areas of an image, and stores the result in an "
    "`anonymised` folder next to it.",
    input_schema=INPUT_SCHEMA,
    params_schema=PARAMS_SCHEMA,
    output_schema=OUTPUT_SCHEMA,
)
def anonymise_task(task: TaskContext) -> dict:
    s3_key = task.input["s3_key"]
    bboxes = task.input["bboxes"]
    kinds = ", ".join(
        f"{count} {kind}" for kind, count in Counter(b["type"] for b in bboxes).items()
    )
    task.info(f"Anonymising {s3_key}: {kinds}")
    result = anonymise(
        s3_client(), os.environ["S3_BUCKET"], s3_key, bboxes, task.params.get("padding", 0)
    )
    task.info(f"Done: {result['s3_key']}")
    return result


@app.task(name="worker_anonymiser.ping")
def ping() -> str:
    return "pong"
