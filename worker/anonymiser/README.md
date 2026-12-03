# Maboulangerie – Worker Anonymiser

Worker Celery de Maboulangerie qui **anonymise une image** : des zones sont floutées, masquées par une couleur ou
remplacées par un texte. Il lit l'image sur S3 et range le résultat à côté, dans un dossier `anonymised`.

**Tâche `anonymise`** : prend la clé S3 d'une image (JPEG, PNG ou WebP) et les zones à traiter, relatives à l'image
(de 0 à 1, comme les boîtes des workers OCR, layout et entities : on peut leur passer directement leurs `bboxes`) ;
paramètre optionnel `padding` (pixels ajoutés autour de chaque zone, 0 par défaut : les boîtes d'un OCR sont serrées).

```json
{"s3_key": "scans/2026/facture.jpg",
 "bboxes": [
   {"x": 0.10, "y": 0.20, "width": 0.30, "height": 0.03, "type": "blur", "strength": 0.9},
   {"x": 0.10, "y": 0.30, "width": 0.30, "height": 0.03, "type": "fill", "color": "#000000"},
   {"x": 0.10, "y": 0.40, "width": 0.30, "height": 0.03, "type": "text", "text": "[NOM]",
    "color": "#000000", "background": "#ffffff"}]}
```

La sortie est la clé de l'image anonymisée, au même endroit mais dans un dossier `anonymised` :

```json
{"s3_key": "scans/2026/anonymised/facture.jpg"}
```

(même nom, même format : `a/b/pages/doc.pdf/1.jpg` donne `a/b/pages/doc.pdf/anonymised/1.jpg`).

## Les trois types de zone

| `type` | Paramètres | |
| --- | --- | --- |
| `blur` | `strength` (de 0 exclu à 1, 0,8 par défaut) | Flou gaussien. Le rayon suit le petit côté de la zone : à 1, la moitié. |
| `fill` | `color` (`#rrggbb`, noir par défaut) | Zone remplie d'une couleur. |
| `text` | `text` (obligatoire), `color` (noir), `background` (blanc) | Fond, puis le texte, centré et le plus grand possible. Un texte trop long pour la zone est coupé à ses bords. |

Les zones sont traitées dans l'ordre où elles sont données. Seuls les pixels d'une zone sont touchés : ce qui l'entoure
reste exactement tel quel, et le flou est calculé sur la zone seule, sans rien mélanger de ce qu'il y a autour.

## À savoir

- **Le flou n'est pas une garantie.** Un flou léger se lit encore, et un flou peut parfois être en partie défait. Pour
  cacher une donnée personnelle de façon certaine, il vaut mieux `fill` ou `text`, ou un `blur` à `strength` 1.
- **Les métadonnées de l'original ne sont pas copiées** (EXIF avec une position GPS ou la miniature de l'original, blocs
  texte d'un PNG…). Seuls l'orientation et le profil de couleur sont conservés.
- **Les accents** demandent une police qui les a : DejaVu (installée dans l'image Docker), ou la police du fichier
  indiqué par `ANONYMISER_FONT`.

## Configuration

| Variable | |
| --- | --- |
| `S3_BUCKET` | bucket de l'image (obligatoire) |
| `S3_ENDPOINT_URL` | endpoint S3 (RustFS, MinIO…) ; ne pas le définir pour AWS |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION` | accès S3 |
| `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Redis (broker et résultats) |
| `MABOULANGERIE_URL`, `MABOULANGERIE_API_KEY` | SDK (clé de worker) |
| `ANONYMISER_FONT` | chemin d'une police TrueType, pour le texte (DejaVu par défaut) |

## Développement

```bash
uv sync --group dev
uv run celery -A app.worker worker --loglevel=info
```

## Tests

```bash
uv run pytest
```
