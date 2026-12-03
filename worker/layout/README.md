# Maboulangerie – Worker Layout

Worker Celery de Maboulangerie qui analyse la **mise en page** d'une image : titres, textes, tableaux, figures,
formules, en-têtes, pieds de page… Il utilise le détecteur de mise en page de
[PP-StructureV3](https://github.com/PaddlePaddle/PaddleOCR) (PP-DocLayout) de PaddleOCR, converti en ONNX et exécuté avec
[ONNX Runtime](https://onnxruntime.ai/) grâce à [RapidLayout](https://github.com/RapidAI/RapidLayout). Le framework
Paddle n'est pas nécessaire.

**Tâche `layout`** : prend `{"s3_key": "dossier/page.jpg"}` (une **image** : JPEG, PNG… par exemple une page rendue par
le worker pages), paramètre optionnel `threshold` (confiance minimale d'une région, de 0,05 à 1, 0,5 par défaut ; en dessous de 0,05 le
post-traitement du modèle ne renvoie que du bruit). Une clé qui n'est
pas une image lisible fait échouer la tâche. La sortie est la clé de l'image et ses régions :

```json
{"s3_key": "dossier/page.jpg", "bboxes": [
  {"x": 0.238, "y": 0.058, "width": 0.531, "height": 0.033, "score": 0.8547, "label": "doc_title"},
  {"x": 0.08, "y": 0.41, "width": 0.84, "height": 0.21, "score": 0.9699, "label": "table"}
]}
```

Les boîtes sont relatives à l'image (de 0 à 1), de haut en bas puis de gauche à droite. Les `label` possibles :
`abstract`, `algorithm`, `aside_text`, `chart`, `content`, `display_formula`, `doc_title`, `figure_title`, `footer`,
`footer_image`, `footnote`, `formula_number`, `header`, `header_image`, `image`, `inline_formula`, `number`,
`paragraph_title`, `reference`, `reference_content`, `seal`, `table`, `text`, `vertical_text`, `vision_footnote`.

## Le modèle

Le modèle (`pp_doc_layoutv3.onnx`, 124 Mo) n'est pas dans la roue Python : RapidLayout le télécharge au premier usage,
depuis ModelScope, et vérifie son SHA-256. Le `Dockerfile` le télécharge **pendant le build** : le conteneur n'a besoin
d'aucun accès réseau pour démarrer.

En développement, le premier lancement (ou le premier test) le télécharge dans le venv.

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

Les tests font tourner le vrai modèle sur un document généré (une dizaine de secondes, plus le téléchargement du modèle
la première fois).
