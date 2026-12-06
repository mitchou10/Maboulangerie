# syntax=docker/dockerfile:1

# Built from the repository root (not worker/prompt-guard): the worker depends on ../../sdk. The
# same layout as the repository (/src/worker/prompt-guard next to /src/sdk) is kept in both stages,
# so that uv finds the SDK and the venv's absolute paths stay valid once copied to the runtime image.
# Python 3.14, not 3.15: onnxruntime has no wheel for 3.15 yet.
FROM python:3.14-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
COPY sdk /src/sdk
WORKDIR /src/worker/prompt-guard
COPY worker/prompt-guard/pyproject.toml worker/prompt-guard/uv.lock* worker/prompt-guard/README.md ./
RUN uv sync --no-dev --no-install-project
COPY worker/prompt-guard/app ./app
RUN uv sync --no-dev
# The model (563 MB) and its tokenizer are downloaded here, once, from a pinned revision and checked
# against their SHA-256 (see app/model.py), so that a container needs no network access to start.
ENV PROMPT_GUARD_MODEL_DIR=/models
RUN .venv/bin/python -c "from app.model import model_files; model_files()" \
 && chmod -R a+rX /models

FROM python:3.14-slim AS runtime
RUN python -m pip uninstall -y pip
RUN useradd --create-home --uid 1000 maboulangerie
WORKDIR /src/worker/prompt-guard
COPY --from=builder --chown=maboulangerie:maboulangerie /src/worker/prompt-guard/.venv ./.venv
COPY --from=builder --chown=maboulangerie:maboulangerie /src/worker/prompt-guard/app ./app
COPY --from=builder --chown=maboulangerie:maboulangerie /models /models
USER maboulangerie
ENV PATH="/src/worker/prompt-guard/.venv/bin:$PATH" \
    PROMPT_GUARD_MODEL_DIR=/models
CMD ["celery", "-A", "app.worker", "worker", "--loglevel=info"]
