# Maboulangerie – Worker OCR

Worker Celery de Maboulangerie dédié à l'OCR : les modèles [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR)
(PP-OCR, détection puis reconnaissance) exécutés avec [ONNX Runtime](https://onnxruntime.ai/) grâce à
[RapidOCR](https://github.com/RapidAI/RapidOCR). Les modèles sont livrés avec la roue `rapidocr` : rien n'est
téléchargé au démarrage, et le framework Paddle n'est pas nécessaire. Ils lisent le français (accents, `€`, `N°`).

**Tâche `ocr`** : prend `{"s3_key": "dossier/page.jpg"}` (une **image** : JPEG, PNG… par exemple une page rendue par
le worker pages), paramètre optionnel `threshold` (confiance minimale d'une boîte, 0,5 par défaut). Une clé qui n'est
pas une image lisible fait échouer la tâche. La sortie est la clé de l'image et les résultats de l'OCR :

```json
{"s3_key": "dossier/page.jpg", "bboxes": [
  {"x": 0.035, "y": 0.18, "width": 0.345, "height": 0.14, "score": 0.9998, "text": "Facture 2026-0042"}
]}
```

Les boîtes sont relatives à l'image (0 à 1), en ordre de lecture (de haut en bas, puis de gauche à droite). PaddleOCR rend des quadrilatères, ramenés à leur rectangle englobant.

## Configuration

| Variable | |
| --- | --- |
| `S3_BUCKET` | bucket de l'image (obligatoire) |
| `S3_ENDPOINT_URL` | endpoint S3 (RustFS, MinIO…) ; ne pas le définir pour AWS |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION` | accès S3 |
| `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Redis (broker et résultats) |
| `MABOULANGERIE_URL`, `MABOULANGERIE_API_KEY` | SDK (clé de worker) |

L'image Docker utilise Python 3.14 : `onnxruntime` n'a pas encore de roue pour 3.15.

## Développement

```bash
uv sync --group dev
uv run celery -A app.worker worker --loglevel=info
```

## Tests

```bash
uv run pytest
```

Les tests font tourner les vrais modèles sur une image générée (une dizaine de secondes).
