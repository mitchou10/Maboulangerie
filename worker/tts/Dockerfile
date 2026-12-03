# syntax=docker/dockerfile:1

# Built from the repository root (not worker/tts): the worker depends on ../../sdk. The same layout
# as the repository (/src/worker/tts next to /src/sdk) is kept in both stages, so that uv finds the
# SDK and the venv's absolute paths stay valid once copied to the runtime image.
# Python 3.14, like the OCR and STT workers (onnxruntime has no wheel for 3.15 yet).
FROM python:3.14-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
COPY sdk /src/sdk
WORKDIR /src/worker/tts
COPY worker/tts/pyproject.toml worker/tts/uv.lock* worker/tts/README.md ./
RUN uv sync --no-dev --no-install-project
COPY worker/tts/app ./app
RUN uv sync --no-dev
# The model (17 MB) and the French voices are baked into the image: the first task does not download
# anything and the worker needs no access to the internet. Speaking a word makes the package fetch what
# it needs into HF_HOME.
ENV HF_HOME=/cache HF_HUB_DISABLE_TELEMETRY=1
RUN .venv/bin/python -c "\
from kittenml import KittenTTS; \
model = KittenTTS('KittenML/kitten-tts-2-nano', weights='int8'); \
model.generate('Test.', language='fr')" \
 && chmod -R a+rX /cache

FROM python:3.14-slim AS runtime
RUN python -m pip uninstall -y pip
RUN useradd --create-home --uid 1000 maboulangerie
WORKDIR /src/worker/tts
COPY --from=builder --chown=maboulangerie:maboulangerie /src/worker/tts/.venv ./.venv
COPY --from=builder --chown=maboulangerie:maboulangerie /src/worker/tts/app ./app
COPY --from=builder --chown=maboulangerie:maboulangerie /cache /cache
USER maboulangerie
# HF_HUB_OFFLINE=1: everything is in /cache, nothing is fetched (or sent) at run time.
ENV PATH="/src/worker/tts/.venv/bin:$PATH" \
    HF_HOME=/cache \
    HF_HUB_OFFLINE=1 \
    HF_HUB_DISABLE_TELEMETRY=1
CMD ["celery", "-A", "app.worker", "worker", "--loglevel=info"]
