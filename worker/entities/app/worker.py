"""Maboulangerie entities worker entry point.

A Celery application that extracts entities from the OCR of a document with GLiNER2: a task takes
the OCR of each page and the entities to look for (a label and a description each), and returns each
occurrence found with the OCR boxes it covers, reporting its progress and logs to the backend
through the SDK.

Environment: CELERY_BROKER_URL and CELERY_RESULT_BACKEND, plus the SDK's own MABOULANGERIE_URL and
MABOULANGERIE_API_KEY. The model is in the image: no network access is needed.
"""

import os

from celery import Celery
from maboulangerie_sdk import TaskContext
from maboulangerie_sdk.celery import attach_from_env, task_handler

from app.entities import INPUT_SCHEMA, OUTPUT_SCHEMA, PARAMS_SCHEMA, extract

QUEUE = "entities"

app = Celery(
    "worker_entities",
    broker=os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0"),
    backend=os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/1"),
)
# The service owns its queue, and the worker consumes it by default (`celery worker` needs no -Q).
app.conf.task_default_queue = QUEUE

# Registers this instance with the Maboulangerie backend (which creates the Entities service the
# first time) and sends heartbeats once the worker is ready. Needs MABOULANGERIE_URL and
# MABOULANGERIE_API_KEY (a worker key); without them the worker simply runs on its own.
attach_from_env(
    app,
    service="Entities",
    queue=QUEUE,
    description="Extraction d'entités (numéro de facture, montants, dates...) dans l'OCR d'un "
    "document.",
    version=os.environ.get("WORKER_VERSION", ""),
)


@task_handler(
    app,
    "entities",
    description="Extracts entities from the OCR of a document, with the OCR boxes they cover.",
    input_schema=INPUT_SCHEMA,
    params_schema=PARAMS_SCHEMA,
    output_schema=OUTPUT_SCHEMA,
)
def entities(task: TaskContext) -> dict:
    pages = task.input["pages"]
    labels = [entity["label"] for entity in task.input["entities"]]
    threshold = task.params.get("threshold", 0.5)
    task.info(f"Looking for {len(labels)} label(s) in {len(pages)} page(s): {', '.join(labels)}")

    def on_page(done: int, total: int) -> None:
        task.progress(done, total, f"Page {done}/{total}")

    result = extract(pages, task.input["entities"], threshold, on_page=on_page)
    task.info(f"Done: {len(result['entities'])} entity occurrence(s)")
    return result


@app.task(name="worker_entities.ping")
def ping() -> str:
    return "pong"
