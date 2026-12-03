# Worker tables

Worker [Celery](https://docs.celeryq.dev) (Python/uv) qui transforme les **tableaux** trouvés par le worker layout en
données exploitables : leurs cellules, une grille de textes et du HTML. Service `Tables`, queue Celery `tables`.

Il utilise deux modèles de PaddleOCR (PP-StructureV3) exécutés par ONNX Runtime, sans PaddlePaddle :

- **SLANet+** reconnaît la structure du tableau (lignes, colonnes, cellules fusionnées), via
  [RapidTable](https://github.com/RapidAI/RapidTable) ;
- **PP-OCR** lit le texte de chaque cellule, via [RapidOCR](https://github.com/RapidAI/RapidOCR).

Les modèles ne sont pas téléchargés au démarrage : SLANet+ (7 Mo) l'est au moment de construire l'image Docker, PP-OCR
est dans la roue de RapidOCR. Un conteneur n'a besoin d'aucun accès réseau pour démarrer.

## La tâche `recognise`

- **Entrée** : le résultat du worker layout, tel quel : `{"s3_key": "scans/a.png", "bboxes": [...]}`. Seules les zones
  dont le `label` est `table` sont lues, les autres sont ignorées. Les boîtes sont relatives à l'image (0 à 1).
- **Paramètre** : `padding` (10 pixels par défaut, 0 à 100) : marge ajoutée autour de chaque tableau avant de le lire,
  pour qu'une zone trop serrée ne coupe pas ses bordures.
- **Sortie** :

```json
{
  "s3_key": "scans/a.png",
  "tables": [
    {
      "index": 1,
      "bbox": {"x": 0.1, "y": 0.2, "width": 0.5, "height": 0.25},
      "row_count": 3,
      "column_count": 2,
      "cells": [
        {"row": 0, "column": 0, "rowspan": 1, "colspan": 2, "text": "Total",
         "bbox": {"x": 0.11, "y": 0.21, "width": 0.48, "height": 0.07}}
      ],
      "grid": [["Total", ""], ["Baguette", "120"], ["Croissant", "80"]],
      "html": "<table><tr><td colspan=\"2\">Total</td></tr>...</table>"
    }
  ],
  "failed": []
}
```

- `index` : la position de la zone dans les `bboxes` de l'entrée, pour retrouver sa légende ou ses voisines.
- `cells` : les cellules dans l'ordre de lecture, avec leur place dans la grille (`row`, `column`, `rowspan`, `colspan`),
  leur `text` et leur rectangle `bbox` **sur l'image entière** (relatif, 0 à 1). `bbox` est absent quand le modèle n'a
  pas pu localiser les cellules une à une.
- `grid` : les textes par ligne et par colonne. Une cellule fusionnée est à sa première position, les autres cases
  qu'elle couvre sont vides.
- `html` : un `<table>` propre (texte échappé, `rowspan` et `colspan` seulement quand ils valent plus de 1).
- `failed` : les positions des zones `table` où aucun tableau n'a pu être lu (zone vide, rien reconnu).

Rien n'est écrit sur S3 : le résultat est la réponse de la tâche. L'image est lue telle que le worker layout l'a lue
(sans rotation EXIF), pour que ses zones tombent au bon endroit. Sans zone `table`, l'image n'est même pas téléchargée.

## Limites

- SLANet+ ne distingue pas les cellules d'en-tête (`<th>`) : toutes les cellules sont des `<td>`.
- Le texte des cellules est celui de PP-OCR : un texte difficile à lire (scan flou, petite police) donne un texte faux
  qu'aucune étape ne corrige.
- Il arrive que le modèle ajoute une colonne vide en trop à droite d'un tableau : `column_count` et `grid` la
  contiennent alors, le worker ne retouche pas ce que le modèle reconnaît.
- Un tableau sans bordures, très grand ou tourné est moins bien reconnu qu'un tableau net et droit.

## Configuration

| Variable | Rôle |
|---|---|
| `S3_BUCKET` (obligatoire), `S3_ENDPOINT_URL` | Le S3 qui contient les images (RustFS, MinIO…) |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION` | Identifiants S3 |
| `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Redis |
| `MABOULANGERIE_URL`, `MABOULANGERIE_API_KEY` | Backend et clé de worker (`mbk_…`) ; sans eux le worker tourne seul |

## Développement

```bash
cd worker/tables
uv sync --group dev
uv run pytest                       # le moteur est simulé
RUN_MODEL_TESTS=1 uv run pytest     # avec les vrais modèles (télécharge SLANet+)
uv run ruff check . && uv run ruff format --check .
```

L'image se construit depuis la racine du dépôt, car le worker dépend de `sdk/` :

```bash
docker build -f worker/tables/Dockerfile -t worker-tables .
```
