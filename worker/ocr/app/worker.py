"""Maboulangerie OCR worker entry point.

Minimal Celery application kept intentionally small: it only exists so the
CI/CD pipeline (lint, tests, Docker build) has a real target to run against.
"""

import os

from celery import Celery
from maboulangerie_sdk.celery import attach_from_env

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
    description="Extraction de texte à partir de documents scannés ou de photos "
    "(factures, bons de livraison).",
    version=os.environ.get("WORKER_VERSION", ""),
    info={"queues": ["celery"]},
)


@app.task(name="worker_ocr.ping")
def ping() -> str:
    return "pong"
