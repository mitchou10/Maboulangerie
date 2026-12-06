# syntax=docker/dockerfile:1

# Built from the repository root (not worker/layout): the worker depends on ../../sdk. The same layout
# as the repository (/src/worker/layout next to /src/sdk) is kept in both stages, so that uv finds the
# SDK and the venv's absolute paths stay valid once copied to the runtime image.
# Python 3.14, not 3.15: onnxruntime has no wheel for 3.15 yet.
FROM python:3.15-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
COPY sdk /src/sdk
WORKDIR /src/worker/layout
COPY worker/layout/pyproject.toml worker/layout/uv.lock* worker/layout/README.md ./
RUN uv sync --no-dev --no-install-project
COPY worker/layout/app ./app
RUN uv sync --no-dev
# The layout model (124 MB) is not in the wheel: RapidLayout downloads it on first use and checks its
# SHA-256. Done here, once, so that a container needs no network access to start.
RUN .venv/bin/python -c "from app.layout import get_engine; get_engine()"

FROM python:3.15-slim AS runtime
RUN python -m pip uninstall -y pip
RUN useradd --create-home --uid 1000 maboulangerie
WORKDIR /src/worker/layout
COPY --from=builder --chown=maboulangerie:maboulangerie /src/worker/layout/.venv ./.venv
COPY --from=builder --chown=maboulangerie:maboulangerie /src/worker/layout/app ./app
USER maboulangerie
ENV PATH="/src/worker/layout/.venv/bin:$PATH"
CMD ["celery", "-A", "app.worker", "worker", "--loglevel=info"]
