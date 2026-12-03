# syntax=docker/dockerfile:1

# Built from the repository root (not worker/stt): the worker depends on ../../sdk. The same layout
# as the repository (/src/worker/stt next to /src/sdk) is kept in both stages, so that uv finds the
# SDK and the venv's absolute paths stay valid once copied to the runtime image.
FROM python:3.14-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
COPY sdk /src/sdk
WORKDIR /src/worker/stt
COPY worker/stt/pyproject.toml worker/stt/uv.lock* worker/stt/README.md ./
RUN uv sync --no-dev --no-install-project
COPY worker/stt/app ./app
RUN uv sync --no-dev
# The engine and the weights of Whistle (about 19 MB) are baked into the image: the first task does not
# download anything and the worker needs no access to the internet. Decoding a second of silence makes
# the package fetch both into XDG_CACHE_HOME.
ENV XDG_CACHE_HOME=/cache CACTUS_TELEMETRY=0
RUN .venv/bin/python -c "import numpy, cactus; cactus.transcribe(numpy.zeros(16000, dtype='float32'))" \
 && chmod -R a+rX /cache

FROM python:3.14-slim AS runtime
RUN python -m pip uninstall -y pip
RUN useradd --create-home --uid 1000 maboulangerie
WORKDIR /src/worker/stt
COPY --from=builder --chown=maboulangerie:maboulangerie /src/worker/stt/.venv ./.venv
COPY --from=builder --chown=maboulangerie:maboulangerie /src/worker/stt/app ./app
COPY --from=builder --chown=maboulangerie:maboulangerie /cache /cache
USER maboulangerie
# CACTUS_TELEMETRY=0: the package otherwise sends anonymous usage counts. Nothing leaves the worker.
ENV PATH="/src/worker/stt/.venv/bin:$PATH" \
    XDG_CACHE_HOME=/cache \
    CACTUS_TELEMETRY=0
CMD ["celery", "-A", "app.worker", "worker", "--loglevel=info"]
