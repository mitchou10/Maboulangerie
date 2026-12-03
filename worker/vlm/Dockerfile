# syntax=docker/dockerfile:1

# Built from the repository root (not worker/vlm): the worker depends on ../../sdk. The same layout
# as the repository (/src/worker/vlm next to /src/sdk) is kept in both stages, so that uv finds the
# SDK and the venv's absolute paths stay valid once copied to the runtime image.
FROM python:3.15-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
COPY sdk /src/sdk
WORKDIR /src/worker/vlm
COPY worker/vlm/pyproject.toml worker/vlm/uv.lock* worker/vlm/README.md ./
RUN uv sync --no-dev --no-install-project
COPY worker/vlm/app ./app
RUN uv sync --no-dev

FROM python:3.15-slim AS runtime
RUN python -m pip uninstall -y pip
RUN useradd --create-home --uid 1000 maboulangerie
WORKDIR /src/worker/vlm
COPY --from=builder --chown=maboulangerie:maboulangerie /src/worker/vlm/.venv ./.venv
COPY --from=builder --chown=maboulangerie:maboulangerie /src/worker/vlm/app ./app
USER maboulangerie
ENV PATH="/src/worker/vlm/.venv/bin:$PATH"
CMD ["celery", "-A", "app.worker", "worker", "--loglevel=info"]
