# syntax=docker/dockerfile:1

# Built from the repository root (not worker/tables): the worker depends on ../../sdk. The same layout
# as the repository (/src/worker/tables next to /src/sdk) is kept in both stages, so that uv finds the
# SDK and the venv's absolute paths stay valid once copied to the runtime image.
# Python 3.14, not 3.15: onnxruntime has no wheel for 3.15 yet.
FROM python:3.14-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
COPY sdk /src/sdk
WORKDIR /src/worker/tables
COPY worker/tables/pyproject.toml worker/tables/uv.lock* worker/tables/README.md ./
RUN uv sync --no-dev --no-install-project
COPY worker/tables/app ./app
RUN uv sync --no-dev
# The table model (SLANet+, 7 MB) is not in the wheel: RapidTable downloads it on first use. Done here,
# once, so that a container needs no network access to start. The OCR models are in the wheel.
RUN .venv/bin/python -c "from app.tables import get_engine; get_engine()"

FROM python:3.14-slim AS runtime
RUN python -m pip uninstall -y pip
RUN useradd --create-home --uid 1000 maboulangerie
WORKDIR /src/worker/tables
COPY --from=builder --chown=maboulangerie:maboulangerie /src/worker/tables/.venv ./.venv
COPY --from=builder --chown=maboulangerie:maboulangerie /src/worker/tables/app ./app
USER maboulangerie
ENV PATH="/src/worker/tables/.venv/bin:$PATH"
CMD ["celery", "-A", "app.worker", "worker", "--loglevel=info"]
