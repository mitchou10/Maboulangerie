"""Maboulangerie classify worker entry point.

A Celery application that classifies a text with GLiClass: a task takes a text and the classes to
choose from (a name and a definition each), and returns how well each class fits, and where in the
text, reporting its progress and logs to the backend through the SDK.

Environment: CELERY_BROKER_URL and CELERY_RESULT_BACKEND, plus the SDK's own MABOULANGERIE_URL and
MABOULANGERIE_API_KEY. The model is in the image: no network access is needed.
"""

import os

from celery import Celery
from maboulangerie_sdk import TaskContext
from maboulangerie_sdk.celery import attach_from_env, task_handler

from app.classify import (
    DEFAULT_THRESHOLD,
    INPUT_SCHEMA,
    OUTPUT_SCHEMA,
    PARAMS_SCHEMA,
    EmptyText,
    InvalidClasses,
    classify,
)

QUEUE = "classify"

app = Celery(
    "worker_classify",
    broker=os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0"),
    backend=os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/1"),
)
# The service owns its queue, and the worker consumes it by default (`celery worker` needs no -Q).
app.conf.task_default_queue = QUEUE

# Registers this instance with the Maboulangerie backend (which creates the Classify service the
# first time) and sends heartbeats once the worker is ready. Needs MABOULANGERIE_URL and
# MABOULANGERIE_API_KEY (a worker key); without them the worker simply runs on its own.
attach_from_env(
    app,
    service="Classify",
    queue=QUEUE,
    description="Classification de texte : on donne les classes avec leur définition, il dit "
    "lesquelles conviennent (français compris, longs textes compris).",
    version=os.environ.get("WORKER_VERSION", ""),
)


@task_handler(
    app,
    "classify",
    description="Classifies a text among the classes it is given (a name and a definition each).",
    input_schema=INPUT_SCHEMA,
    params_schema=PARAMS_SCHEMA,
    output_schema=OUTPUT_SCHEMA,
)
def classify_text(task: TaskContext) -> dict:
    classes = task.input["classes"]
    multi_label = task.params.get("multi_label", False)
    task.info(
        f"Classifying {len(task.input['text'])} character(s) among {len(classes)} class(es), "
        f"{'several' if multi_label else 'one'} at most"
    )

    def on_window(done: int, total: int) -> None:
        if total > 1:
            task.progress(done, total, f"Window {done}/{total}")

    try:
        result = classify(
            task.input["text"],
            classes,
            multi_label=multi_label,
            threshold=task.params.get("threshold", DEFAULT_THRESHOLD),
            top_k=task.params.get("top_k"),
            prompt=task.params.get("prompt"),
            on_window=on_window,
        )
    except (InvalidClasses, EmptyText) as error:
        # The caller's mistake, said as it is: the task fails with this message.
        raise ValueError(str(error)) from error
    task.info(f"Done: {result['label']!r} over {result['windows']} window(s)")
    return result


@app.task(name="worker_classify.ping")
def ping() -> str:
    return "pong"
