# syntax=docker/dockerfile:1

# Built from the repository root (not worker/ocr): the worker depends on ../../sdk. The same layout
# as the repository (/src/worker/ocr next to /src/sdk) is kept in both stages, so that uv finds the
# SDK and the venv's absolute paths stay valid once copied to the runtime image.
# Python 3.14, not 3.15: onnxruntime has no wheel for 3.15 yet.
FROM python:3.14-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
COPY sdk /src/sdk
WORKDIR /src/worker/ocr
COPY worker/ocr/pyproject.toml worker/ocr/uv.lock* worker/ocr/README.md ./
RUN uv sync --no-dev --no-install-project
COPY worker/ocr/app ./app
RUN uv sync --no-dev

FROM python:3.14-slim AS runtime
RUN python -m pip uninstall -y pip
RUN useradd --create-home --uid 1000 maboulangerie
WORKDIR /src/worker/ocr
COPY --from=builder --chown=maboulangerie:maboulangerie /src/worker/ocr/.venv ./.venv
COPY --from=builder --chown=maboulangerie:maboulangerie /src/worker/ocr/app ./app
USER maboulangerie
ENV PATH="/src/worker/ocr/.venv/bin:$PATH"
CMD ["celery", "-A", "app.worker", "worker", "--loglevel=info"]
