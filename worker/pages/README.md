# Maboulangerie – Worker Pages

Worker Celery qui rend les pages d'un
document en images JPEG avec [LiteParse](https://developers.llamaindex.ai/liteparse/).

**Tâche `pages`** : prend `{"s3_key": "dossier/doc.pdf"}` (paramètre optionnel `dpi`, 150 par défaut).
Si la clé n'est pas un document (PDF ou format Office), la tâche échoue. Sinon, chaque page est
écrite à côté du document, dans `dossier/pages/doc.pdf/<n>.jpg` (un sous-dossier par document, pour
que deux documents du même dossier ne s'écrasent pas), et la sortie est :

```json
{"pages": [{"page": 1, "hash": "<sha256 du jpeg>", "s3_key": "dossier/pages/doc.pdf/1.jpg"}]}
```

Les formats Office (docx, xlsx, pptx…) demandent LibreOffice, inclus dans l'image Docker.

## Configuration

| Variable | |
| --- | --- |
| `S3_BUCKET` | bucket du document et des pages (obligatoire) |
| `S3_ENDPOINT_URL` | endpoint S3 (RustFS, MinIO…) ; ne pas le définir pour AWS |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION` | accès S3 |
| `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Redis (broker et résultats) |
| `MABOULANGERIE_URL`, `MABOULANGERIE_API_KEY` | SDK (clé de worker) |

## Développement

```bash
uv sync --group dev
uv run celery -A app.worker worker --loglevel=info
```

## Tests

```bash
uv run pytest
```
