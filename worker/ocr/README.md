# Maboulangerie – Worker OCR

Worker Celery de Maboulangerie dédié à l'OCR.

## Développement

```bash
uv sync --group dev
uv run celery -A app.worker worker --loglevel=info
```

## Tests

```bash
uv run pytest
```
