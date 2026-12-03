# syntax=docker/dockerfile:1

# Built from the repository root (not worker/entities): the worker depends on ../../sdk. The same
# layout as the repository (/src/worker/entities next to /src/sdk) is kept in both stages, so that uv
# finds the SDK and the venv's absolute paths stay valid once copied to the runtime image.
# Python 3.12: the version GLiNER2 is tested on, and the one the CI runs.
FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
# Where the model is kept (Hugging Face cache): copied as it is to the runtime image.
ENV HF_HOME=/models/hf
COPY sdk /src/sdk
WORKDIR /src/worker/entities
COPY worker/entities/pyproject.toml worker/entities/uv.lock* worker/entities/README.md ./
# The CPU build of PyTorch comes from pyproject.toml (no CUDA libraries).
RUN uv sync --no-dev --no-install-project
COPY worker/entities/app ./app
RUN uv sync --no-dev
# The model (about 1 GB) is downloaded here, once, at a fixed revision, and tried on a sentence: the
# build fails if it does not work, and a container needs no network access to start.
RUN .venv/bin/python -c "\
from app.entities import get_engine; \
result = get_engine().extract_entities('Facture du 12 mars 2026.', {'date': 'Une date'}); \
assert result['entities']['date'] == ['12 mars 2026'], result"

FROM python:3.12-slim AS runtime
RUN python -m pip uninstall -y pip
RUN useradd --create-home --uid 1000 maboulangerie
WORKDIR /src/worker/entities
ENV HF_HOME=/models/hf \
    HF_HUB_OFFLINE=1
COPY --from=builder --chown=maboulangerie:maboulangerie /models /models
COPY --from=builder --chown=maboulangerie:maboulangerie /src/worker/entities/.venv ./.venv
COPY --from=builder --chown=maboulangerie:maboulangerie /src/worker/entities/app ./app
USER maboulangerie
ENV PATH="/src/worker/entities/.venv/bin:$PATH"
CMD ["celery", "-A", "app.worker", "worker", "--loglevel=info"]
