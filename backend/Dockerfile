# syntax=docker/dockerfile:1

FROM python:3.15-slim AS builder
WORKDIR /app
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock* README.md ./
RUN uv sync --no-dev --no-install-project
COPY app ./app
RUN uv sync --no-dev

FROM python:3.15-slim AS runtime
# pip is a build tool: the runtime image never installs anything, and the pip bundled with the
# base image carries known CVEs. Removed rather than upgraded, so there is nothing left to patch.
RUN python -m pip uninstall -y pip
RUN useradd --create-home --uid 1000 maboulangerie
WORKDIR /app
COPY --from=builder --chown=maboulangerie:maboulangerie /app/.venv /app/.venv
COPY --from=builder --chown=maboulangerie:maboulangerie /app/app /app/app
# Needed at runtime, not just build time: `alembic upgrade head` runs against the deployed image
# (the `migrate` one-shot service in docker-compose), so the migration scripts travel with it.
COPY --chown=maboulangerie:maboulangerie migrations ./migrations
COPY --chown=maboulangerie:maboulangerie alembic.ini ./
USER maboulangerie
ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health',timeout=5).status==200 else 1)" || exit 1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
