"""Maboulangerie VLM worker entry point.

A Celery application with four tasks that read an image (or regions of it, such as the ones the
layout worker finds) with a vision language model through the OpenAI API: `formula` (LaTeX),
`table` (HTML), `chart` (a description) and `image` (a description). Its logs and its progress go to
the backend through the SDK.

Environment: VLM_MODEL (required: the model that reads), OPENAI_API_KEY and OPENAI_BASE_URL (OpenAI
by default; any server with the same API works: vLLM, Ollama, LM Studio...), S3_BUCKET (required),
S3_ENDPOINT_URL (for RustFS, MinIO and the like) and the usual AWS credentials, CELERY_BROKER_URL
and CELERY_RESULT_BACKEND, plus the SDK's own MABOULANGERIE_URL and MABOULANGERIE_API_KEY. VLM_*
variables set the timeout, the retries, the size of the images and how many regions are read at
once, see the README.
"""

import os
from collections.abc import Callable

import boto3
from celery import Celery
from maboulangerie_sdk import TaskContext
from maboulangerie_sdk.celery import attach_from_env, task_handler

from app.vlm import INPUT_SCHEMA, TASKS, Task, output_schema, params_schema, read_regions

QUEUE = "vlm"

app = Celery(
    "worker_vlm",
    broker=os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0"),
    backend=os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/1"),
)
# The service owns its queue, and the worker consumes it by default (`celery worker` needs no -Q).
app.conf.task_default_queue = QUEUE

# Registers this instance with the Maboulangerie backend (which creates the Vlm service the first
# time) and sends heartbeats once the worker is ready. Needs MABOULANGERIE_URL and
# MABOULANGERIE_API_KEY (a worker key); without them the worker simply runs on its own.
attach_from_env(
    app,
    service="Vlm",
    queue=QUEUE,
    description="Lecture d'images par un modèle de vision : formules, tableaux, graphiques.",
    version=os.environ.get("WORKER_VERSION", ""),
)


def s3_client():
    return boto3.client("s3", endpoint_url=os.environ.get("S3_ENDPOINT_URL") or None)


def _handler(task: Task) -> Callable[[TaskContext], dict]:
    def run(context: TaskContext) -> dict:
        bboxes = context.input.get("bboxes")
        context.info(
            f"Reading {context.input['s3_key']} ({task.name}, "
            + ("whole image" if bboxes is None else f"{len(bboxes)} region(s) in the input")
            + ")"
        )
        result = read_regions(
            task.name,
            s3_client(),
            os.environ["S3_BUCKET"],
            context.input["s3_key"],
            bboxes,
            context.params,
            progress=context.progress,
        )
        for failure in result["failed"]:
            context.warning(f"Region {failure['index']}: {failure['error']}")
        context.info(f"Done: {len(result['results'])} read, {len(result['failed'])} failed")
        return result

    run.__name__ = f"{task.name}_task"
    return run


for _task in TASKS.values():
    task_handler(
        app,
        _task.name,
        description=f"Reads regions of an image with a vision language model: {_task.description}.",
        input_schema=INPUT_SCHEMA,
        params_schema=params_schema(_task),
        output_schema=output_schema(_task),
    )(_handler(_task))


@app.task(name="worker_vlm.ping")
def ping() -> str:
    return "pong"
