# syntax=docker/dockerfile:1

# Built from the repository root (not worker/anonymiser): the worker depends on ../../sdk. The same layout
# as the repository (/src/worker/anonymiser next to /src/sdk) is kept in both stages, so that uv finds the
# SDK and the venv's absolute paths stay valid once copied to the runtime image.
FROM python:3.15-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
COPY sdk /src/sdk
WORKDIR /src/worker/anonymiser
COPY worker/anonymiser/pyproject.toml worker/anonymiser/uv.lock* worker/anonymiser/README.md ./
RUN uv sync --no-dev --no-install-project
COPY worker/anonymiser/app ./app
RUN uv sync --no-dev

FROM python:3.15-slim AS runtime
# A TrueType font to write the replacement texts (accents included); ANONYMISER_FONT can point elsewhere.
RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
RUN python -m pip uninstall -y pip
RUN useradd --create-home --uid 1000 maboulangerie
WORKDIR /src/worker/anonymiser
COPY --from=builder --chown=maboulangerie:maboulangerie /src/worker/anonymiser/.venv ./.venv
COPY --from=builder --chown=maboulangerie:maboulangerie /src/worker/anonymiser/app ./app
USER maboulangerie
ENV PATH="/src/worker/anonymiser/.venv/bin:$PATH"
CMD ["celery", "-A", "app.worker", "worker", "--loglevel=info"]
