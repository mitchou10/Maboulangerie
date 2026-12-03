"""Maboulangerie STT worker entry point.

A Celery application with one task, `transcribe`: it takes the S3 key of an audio file and returns
its text (and, on request, the time of every word), written by Whistle, a 16.9 MB speech model that
runs in the worker (cactus-compute). Its logs and its progress go to the backend through the SDK.

Environment: S3_BUCKET (required), S3_ENDPOINT_URL (for RustFS, MinIO and the like) and the usual
AWS credentials, CELERY_BROKER_URL and CELERY_RESULT_BACKEND, plus the SDK's own
MABOULANGERIE_URL and MABOULANGERIE_API_KEY. STT_* variables limit the audio and set the threads,
see the README.
"""

import os

import boto3
from celery import Celery
from maboulangerie_sdk import TaskContext
from maboulangerie_sdk.celery import attach_from_env, task_handler

from app.stt import INPUT_SCHEMA, OUTPUT_SCHEMA, PARAMS_SCHEMA, transcribe

QUEUE = "stt"

app = Celery(
    "worker_stt",
    broker=os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0"),
    backend=os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/1"),
)
# The service owns its queue, and the worker consumes it by default (`celery worker` needs no -Q).
app.conf.task_default_queue = QUEUE

# Registers this instance with the Maboulangerie backend (which creates the Stt service the first
# time) and sends heartbeats once the worker is ready. Needs MABOULANGERIE_URL and
# MABOULANGERIE_API_KEY (a worker key); without them the worker simply runs on its own.
attach_from_env(
    app,
    service="Stt",
    queue=QUEUE,
    description="Transcription de fichiers audio en texte avec Whistle, un modèle de 16,9 Mo.",
    version=os.environ.get("WORKER_VERSION", ""),
)


def s3_client():
    return boto3.client("s3", endpoint_url=os.environ.get("S3_ENDPOINT_URL") or None)


@task_handler(
    app,
    "transcribe",
    description="Transcribes an audio file stored on S3 with Whistle (English, German, French, "
    "Spanish, Italian, Dutch, Polish): the text and, on request, the time of every word.",
    input_schema=INPUT_SCHEMA,
    params_schema=PARAMS_SCHEMA,
    output_schema=OUTPUT_SCHEMA,
)
def transcribe_task(context: TaskContext) -> dict:
    s3_key = context.input["s3_key"]
    context.info(f"Transcribing {s3_key}")
    result = transcribe(
        s3_client(), os.environ["S3_BUCKET"], s3_key, context.params, progress=context.progress
    )
    context.info(
        f"Done: {result['duration']:.0f} s of audio, language {result['language'] or 'none'}, "
        f"{len(result['text'].split())} word(s)"
    )
    return result


@app.task(name="worker_stt.ping")
def ping() -> str:
    return "pong"
