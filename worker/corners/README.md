# Maboulangerie – Worker Corners

Worker Celery de Maboulangerie qui trouve les **4 coins d'un document** dans une photo ou un scan, avec un **degré de
confiance**, comme le scanner de documents d'iOS. Avec ces coins, l'appelant peut redresser la page (transformation de
perspective : `getPerspectiveTransform` d'OpenCV, `Image.transform` de Pillow…) et la recadrer. Le modèle est un
MobileNetV3 de 14 Mo (licence MIT, [KennethTM/document_corner_detector](https://huggingface.co/spaces/KennethTM/document_corner_detector))
exécuté avec [ONNX Runtime](https://onnxruntime.ai/) sur le CPU.

**Tâche `corners`** : prend `{"s3_key": "dossier/photo.jpg"}` (une **image** : JPEG, PNG…), pas de paramètre. Une clé qui
n'est pas une image lisible fait échouer la tâche. La sortie :

```json
{
  "s3_key": "dossier/photo.jpg",
  "image": {"width": 1200, "height": 900},
  "corners": [
    {"x": 0.2738, "y": 0.228,  "score": 0.9357},
    {"x": 0.6108, "y": 0.1372, "score": 0.9095},
    {"x": 0.7218, "y": 0.7851, "score": 0.8616},
    {"x": 0.3768, "y": 0.8926, "score": 0.884}
  ],
  "confidence": 0.8616
}
```

- `corners` : toujours 4 points, dans l'ordre **haut gauche, haut droit, bas droit, bas gauche** tels que la caméra les
  voit (un coin ne « tourne » pas avec le texte : sur une page à l'envers, le coin « haut gauche » est celui qui est en haut
  à gauche de la photo). `x` et `y` sont **relatifs à l'image** (de 0 à 1) : multipliez par `width - 1` et `height - 1`
  pour avoir des pixels.
- `score` : la fiabilité de **ce coin** (de 0 à 1, la hauteur du pic de sa carte de chaleur). Un coin caché, coupé par le
  bord de la photo ou confondu avec le fond a un score bas.
- `confidence` : celle de **tout le document**. C'est le score du coin le plus faible, ou **0** si les 4 points ne forment
  pas un quadrilatère convexe dans le bon ordre, ou s'il est minuscule (moins de 1 % de l'image) : le résultat n'est alors
  pas utilisable tel quel.
- `image` : la taille en pixels de l'image analysée (inutile de relire le fichier S3).

Les coins restent toujours **dans l'image** : si le document dépasse du cadre, le coin est collé au bord, et son score est
en général bas. Un seuil de `confidence` autour de 0,5 est un bon point de départ ; en dessous, mieux vaut demander une
nouvelle photo ou garder l'image entière.

Le modèle a été entraîné surtout sur des tickets de caisse et des documents posés sur une table : il suppose **un seul
document** dans l'image, et il n'est pas fait pour redresser une page qui se courbe (livre ouvert).

## Le modèle

Le modèle (`timm-mobilenetv3_small_100.onnx`, 14 Mo) n'est pas dans la roue Python. `app/model.py` le télécharge depuis
une **révision figée** du Space Hugging Face et vérifie son **SHA-256** : le `Dockerfile` le fait **pendant le build**,
dans `/models` (`CORNERS_MODEL_DIR`), donc le conteneur n'a besoin d'aucun accès réseau pour démarrer.

En développement, le premier lancement (ou le premier test) le télécharge dans `~/.cache/maboulangerie`.

Pour changer de modèle : modifier `REVISION` et `SHA256` dans `app/model.py`.

## Configuration

| Variable | |
| --- | --- |
| `S3_BUCKET` | bucket de l'image (obligatoire) |
| `S3_ENDPOINT_URL` | endpoint S3 (RustFS, MinIO…) ; ne pas le définir pour AWS |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION` | accès S3 |
| `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Redis (broker et résultats) |
| `MABOULANGERIE_URL`, `MABOULANGERIE_API_KEY` | SDK (clé de worker) |
| `CORNERS_MODEL_DIR` | dossier du modèle (`/models` dans l'image) |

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

Les tests font tourner le vrai modèle sur une photo générée (une page de 420 × 600 tournée de 12° sur une table bruitée,
dont les coins sont connus), plus des tests sur le post-traitement et sur les schémas.
