"""Maboulangerie backend entry point.

Minimal FastAPI application kept intentionally small: it only exists so the
CI/CD pipeline (lint, tests, Docker build) has a real target to run against.
"""

from fastapi import FastAPI

app = FastAPI(title="Maboulangerie API")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
