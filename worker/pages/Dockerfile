# syntax=docker/dockerfile:1

# Built from the repository root (not worker/pages): the worker depends on ../../sdk. The same layout
# as the repository (/src/worker/pages next to /src/sdk) is kept in both stages, so that uv finds the
# SDK and the venv's absolute paths stay valid once copied to the runtime image.
FROM python:3.15-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
COPY sdk /src/sdk
WORKDIR /src/worker/pages
COPY worker/pages/pyproject.toml worker/pages/uv.lock* worker/pages/README.md ./
RUN uv sync --no-dev --no-install-project
COPY worker/pages/app ./app
RUN uv sync --no-dev

FROM python:3.15-slim AS runtime
# LibreOffice converts Office documents to PDF before LiteParse renders them (PDFs need none of it).
RUN apt-get update \
    && apt-get install -y --no-install-recommends libreoffice-writer libreoffice-calc libreoffice-impress \
    && rm -rf /var/lib/apt/lists/*
RUN python -m pip uninstall -y pip
RUN useradd --create-home --uid 1000 maboulangerie
WORKDIR /src/worker/pages
COPY --from=builder --chown=maboulangerie:maboulangerie /src/worker/pages/.venv ./.venv
COPY --from=builder --chown=maboulangerie:maboulangerie /src/worker/pages/app ./app
USER maboulangerie
ENV PATH="/src/worker/pages/.venv/bin:$PATH"
CMD ["celery", "-A", "app.worker", "worker", "--loglevel=info"]
