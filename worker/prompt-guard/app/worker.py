"""Maboulangerie prompt-guard worker entry point.

A Celery application that tells whether a text contains a prompt injection (an order given to the
model that will read it), with Galvanize 3, a multilingual classifier (French included) run with
ONNX Runtime on the CPU. Two tasks: `injection` gives the verdict on a text, `scan` also tells
where in a long text it comes from (a document, a page, a chunk of RAG). The text is read in the
worker and never leaves the platform; it needs no S3 and no network at run time.

Environment: CELERY_BROKER_URL and CELERY_RESULT_BACKEND, plus the SDK's own MABOULANGERIE_URL and
MABOULANGERIE_API_KEY, and PROMPT_GUARD_MODEL_DIR (where the model is, set by the Docker image).
"""

import os

from celery import Celery
from maboulangerie_sdk import TaskContext
from maboulangerie_sdk.celery import attach_from_env, task_handler

from app import guard

QUEUE = "prompt-guard"

app = Celery(
    "worker_prompt_guard",
    broker=os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0"),
    backend=os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/1"),
)
# The service owns its queue, and the worker consumes it by default (`celery worker` needs no -Q).
app.conf.task_default_queue = QUEUE

# Registers this instance with the Maboulangerie backend (which creates the Prompt guard service the
# first time) and sends heartbeats once the worker is ready. Needs MABOULANGERIE_URL and
# MABOULANGERIE_API_KEY (a worker key); without them the worker simply runs on its own.
attach_from_env(
    app,
    service="Prompt guard",
    queue=QUEUE,
    description="Détection des injections de prompt dans un texte (français compris).",
    version=os.environ.get("WORKER_VERSION", ""),
)


def _run(task: TaskContext, function) -> dict:
    text = task.input["text"]
    task.info(f"Reading {len(text)} characters")
    result = function(text, task.params.get("threshold"))
    task.info(f"Done: {result['label']} (score {result['score']}, {result['windows']} window(s))")
    return result


@task_handler(
    app,
    "injection",
    description=(
        "Tells whether a text contains a prompt injection (or a jailbreak): a label, the "
        "probability of the most suspicious part, and the threshold that was used."
    ),
    input_schema=guard.INPUT_SCHEMA,
    params_schema=guard.PARAMS_SCHEMA,
    output_schema=guard.INJECTION_OUTPUT_SCHEMA,
)
def injection(task: TaskContext) -> dict:
    return _run(task, guard.injection)


@task_handler(
    app,
    "scan",
    description=(
        "Reads a long text (a document, a page, a chunk of RAG) in windows and tells, besides the "
        "verdict, the passages that were flagged, with their position in the text."
    ),
    input_schema=guard.INPUT_SCHEMA,
    params_schema=guard.PARAMS_SCHEMA,
    output_schema=guard.SCAN_OUTPUT_SCHEMA,
)
def scan(task: TaskContext) -> dict:
    return _run(task, guard.scan)


@app.task(name="worker_prompt_guard.ping")
def ping() -> str:
    return "pong"
