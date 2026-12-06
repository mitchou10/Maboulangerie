# syntax=docker/dockerfile:1

# Built from the repository root (not worker/classify): the worker depends on ../../sdk. The same
# layout as the repository (/src/worker/classify next to /src/sdk) is kept in both stages, so that uv
# finds the SDK and the venv's absolute paths stay valid once copied to the runtime image.
# Python 3.12: the version the worker is tested on, and the one the CI runs.
FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
# Where the model is kept (Hugging Face cache): copied as it is to the runtime image.
ENV HF_HOME=/models/hf
COPY sdk /src/sdk
WORKDIR /src/worker/classify
COPY worker/classify/pyproject.toml worker/classify/uv.lock* worker/classify/README.md ./
# The CPU build of PyTorch comes from pyproject.toml (no CUDA libraries).
RUN uv sync --no-dev --no-install-project
COPY worker/classify/app ./app
RUN uv sync --no-dev
# The model (about 1 GB) is downloaded here, once, at a fixed revision, and tried on a sentence: the
# build fails if it does not work, and a container needs no network access to start.
RUN .venv/bin/python -c "\
from app.classify import classify; \
result = classify('Mon titre de séjour expire bientôt.', [\
{'label': 'séjour', 'description': 'Titre de séjour, visa.'}, \
{'label': 'élections', 'description': 'Listes électorales, vote.'}]); \
assert result['label'] == 'séjour', result"

FROM python:3.12-slim AS runtime
RUN python -m pip uninstall -y pip
RUN useradd --create-home --uid 1000 maboulangerie
WORKDIR /src/worker/classify
ENV HF_HOME=/models/hf \
    HF_HUB_OFFLINE=1
COPY --from=builder --chown=maboulangerie:maboulangerie /models /models
COPY --from=builder --chown=maboulangerie:maboulangerie /src/worker/classify/.venv ./.venv
COPY --from=builder --chown=maboulangerie:maboulangerie /src/worker/classify/app ./app
USER maboulangerie
ENV PATH="/src/worker/classify/.venv/bin:$PATH"
CMD ["celery", "-A", "app.worker", "worker", "--loglevel=info"]
