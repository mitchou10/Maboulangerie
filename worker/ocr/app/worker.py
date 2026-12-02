"""Maboulangerie OCR worker entry point.

Minimal Celery application kept intentionally small: it only exists so the
CI/CD pipeline (lint, tests, Docker build) has a real target to run against.
"""

import os

from celery import Celery

app = Celery(
    "worker_ocr",
    broker=os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0"),
    backend=os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/1"),
)


@app.task(name="worker_ocr.ping")
def ping() -> str:
    return "pong"
