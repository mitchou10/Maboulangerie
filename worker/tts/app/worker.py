"""Maboulangerie TTS worker entry point.

A Celery application with one task, `synthesize`: it takes a text and a folder, and writes the
speech, as an audio file, in that folder of the S3 bucket; the result gives the key. The voice is
Kitten TTS (a 17 MB model that runs in the worker, on the CPU). Its logs and its progress go to the
backend through the SDK.

Environment: S3_BUCKET (required), S3_ENDPOINT_URL (for RustFS, MinIO and the like) and the usual
AWS credentials, CELERY_BROKER_URL and CELERY_RESULT_BACKEND, plus the SDK's own
MABOULANGERIE_URL and MABOULANGERIE_API_KEY. TTS_MAX_CHARACTERS limits the size of the texts, see
the README.
"""

import os

import boto3
from celery import Celery
from maboulangerie_sdk import TaskContext
from maboulangerie_sdk.celery import attach_from_env, task_handler

from app.tts import INPUT_SCHEMA, OUTPUT_SCHEMA, PARAMS_SCHEMA, output_key, synthesize

QUEUE = "tts"

app = Celery(
    "worker_tts",
    broker=os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0"),
    backend=os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/1"),
)
# The service owns its queue, and the worker consumes it by default (`celery worker` needs no -Q).
app.conf.task_default_queue = QUEUE

# Registers this instance with the Maboulangerie backend (which creates the Tts service the first
# time) and sends heartbeats once the worker is ready. Needs MABOULANGERIE_URL and
# MABOULANGERIE_API_KEY (a worker key); without them the worker simply runs on its own.
attach_from_env(
    app,
    service="Tts",
    queue=QUEUE,
    description="Synthèse vocale en français : un texte lu à voix haute avec Kitten TTS, 17 Mo.",
    version=os.environ.get("WORKER_VERSION", ""),
)


def s3_client():
    return boto3.client("s3", endpoint_url=os.environ.get("S3_ENDPOINT_URL") or None)


@task_handler(
    app,
    "synthesize",
    description="Speaks a French text with Kitten TTS and writes the audio in a folder of the S3 "
    "bucket: the result gives its key.",
    input_schema=INPUT_SCHEMA,
    params_schema=PARAMS_SCHEMA,
    output_schema=OUTPUT_SCHEMA,
)
def synthesize_task(context: TaskContext) -> dict:
    audio_format = context.params.get("format") or "wav"
    # Checked before the model is asked for anything: a bad folder fails at once.
    s3_key = output_key(context.input["folder"], context.id, audio_format)
    context.info(f"Speaking {len(context.input['text'])} characters")
    result = synthesize(
        s3_client(),
        os.environ["S3_BUCKET"],
        s3_key,
        context.input["text"],
        context.params,
        progress=context.progress,
    )
    context.info(f"Done: {result['duration']:.1f} s of audio written to {s3_key}")
    return result


@app.task(name="worker_tts.ping")
def ping() -> str:
    return "pong"
