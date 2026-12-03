# Maboulangerie – Worker Entities

Worker Celery de Maboulangerie qui extrait des **entités** (numéro de facture, montant, date, nom…) de l'OCR d'un
document, avec [GLiNER2](https://github.com/fastino-ai/GLiNER2) (le paquet officiel `gliner2`, modèle
[`fastino/gliner2.5-multi-v1`](https://huggingface.co/fastino/gliner2.5-multi-v1), multilingue, Apache 2.0, exécuté avec
PyTorch sur CPU).

**Tâche `entities`** : prend l'OCR de chaque page (la sortie du worker OCR) et les entités à chercher, chacune avec un
label et une description (GLiNER2 s'en sert pour savoir ce qu'on veut) ; paramètre optionnel `threshold` (confiance
minimale d'une entité, 0,5 par défaut).

```json
{"pages": [{"page": 1, "bboxes": [
   {"x": 0.1, "y": 0.05, "width": 0.6, "height": 0.02, "text": "Facture n° 2026-0042 du 12 mars 2026"},
   {"x": 0.1, "y": 0.4, "width": 0.3, "height": 0.02, "text": "Total TTC : 128,50 €"}]}],
 "entities": [{"label": "numero_facture", "description": "Numéro unique d'une facture, par ex. 2026-0042"},
              {"label": "montant_ttc", "description": "Montant total à payer, taxes comprises"}]}
```

La sortie liste **chaque occurrence trouvée** (toutes, pas la meilleure) avec les boîtes OCR concernées :

```json
{"entities": [
  {"label": "numero_facture", "text": "2026-0042", "score": 0.79, "page": 1,
   "bboxes": [{"box": 0, "x": 0.1, "y": 0.05, "width": 0.6, "height": 0.02,
               "span": {"start": 11, "end": 20, "text": "2026-0042"}}]}
]}
```

- Les boîtes sont les **boîtes OCR complètes**, telles quelles : rien n'est calculé à l'intérieur d'une boîte. `box` est
  l'index de la boîte dans les `bboxes` de sa page.
- `span` dit quelle partie du texte **de la boîte** fait partie de l'entité (positions dans `text` de la boîte).
- Une entité sur plusieurs boîtes (une adresse sur trois lignes) donne plusieurs `bboxes`, dans l'ordre de lecture.
- Les entités sont dans l'ordre du document : page par page, puis dans l'ordre du texte.

## Comment ça marche

Pour chaque page, le texte est reconstruit depuis les boîtes dans l'ordre de lecture (les lignes de haut en bas, les
boîtes d'une ligne de gauche à droite : un espace entre deux boîtes, un retour à la ligne entre deux lignes). GLiNER2
renvoie chaque entité avec sa position dans ce texte (les pages longues sont découpées en morceaux qui se recouvrent), et
on retrouve les boîtes qui recouvrent cette position. Une page est traitée seule : une entité à cheval sur deux pages
n'est pas trouvée.

## Le modèle

Le `Dockerfile` télécharge le modèle (une révision précise) **pendant le build** et vérifie qu'il fonctionne : le
conteneur n'a besoin d'aucun accès réseau pour démarrer (`HF_HUB_OFFLINE=1`). L'image utilise Python 3.12, la version
testée par GLiNER2, et la build CPU de PyTorch.

## Configuration

| Variable | |
| --- | --- |
| `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Redis (broker et résultats) |
| `MABOULANGERIE_URL`, `MABOULANGERIE_API_KEY` | SDK (clé de worker) |

Pas de S3 : l'entrée est l'OCR, pas une image.

## Développement

```bash
uv sync --group dev
uv run celery -A app.worker worker --loglevel=info
```

## Tests

```bash
uv run pytest                       # la logique, avec un faux moteur
RUN_MODEL_TESTS=1 uv run pytest     # + le vrai modèle (environ 1 Go, téléchargé la première fois)
```
