# syntax=docker/dockerfile:1

# Built from the repository root (not worker/spreadsheet): the worker depends on ../../sdk. The same layout
# as the repository (/src/worker/spreadsheet next to /src/sdk) is kept in both stages, so that uv finds the
# SDK and the venv's absolute paths stay valid once copied to the runtime image.
FROM python:3.15-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
COPY sdk /src/sdk
WORKDIR /src/worker/spreadsheet
COPY worker/spreadsheet/pyproject.toml worker/spreadsheet/uv.lock* worker/spreadsheet/README.md ./
RUN uv sync --no-dev --no-install-project
COPY worker/spreadsheet/app ./app
RUN uv sync --no-dev

FROM python:3.15-slim AS runtime
RUN python -m pip uninstall -y pip
RUN useradd --create-home --uid 1000 maboulangerie
WORKDIR /src/worker/spreadsheet
COPY --from=builder --chown=maboulangerie:maboulangerie /src/worker/spreadsheet/.venv ./.venv
COPY --from=builder --chown=maboulangerie:maboulangerie /src/worker/spreadsheet/app ./app
USER maboulangerie
ENV PATH="/src/worker/spreadsheet/.venv/bin:$PATH"
CMD ["celery", "-A", "app.worker", "worker", "--loglevel=info"]
