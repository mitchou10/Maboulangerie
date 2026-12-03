# Worker vlm

Worker [Celery](https://docs.celeryq.dev) (Python/uv) qui fait lire des images par un **modèle de vision** (VLM) :
formules, tableaux, graphiques et images. Service `Vlm`, queue Celery `vlm`. Il ne fait tourner aucun modèle : il
appelle une API compatible **OpenAI** avec le client officiel `openai`, donc OpenAI, mais aussi vLLM, Ollama,
LM Studio ou tout serveur qui parle la même API (un Qwen-VL, un PaddleOCR-VL servi ailleurs…). Le modèle se change par
une variable, l'image reste légère (ni GPU ni ONNX).

## Les tâches

Quatre tâches, qui prennent la même entrée et rendent la même forme de sortie.

| Tâche | Ce qu'elle demande au modèle | Champ de chaque résultat |
|---|---|---|
| `formula` | le LaTeX d'une formule (sans `$$`, `\[ \]` ni bloc de code) | `latex` |
| `table` | le HTML d'un tableau, avec `rowspan` et `colspan` | `html` |
| `chart` | une description du graphique : type, axes et unités, séries, tendances, valeurs lisibles | `description` |
| `image` | une description de l'image pour quelqu'un qui ne la voit pas, texte écrit compris | `description` |

- **Entrée** : `{"s3_key": "scans/a.png", "bboxes": [...]}`. `bboxes` est le résultat du worker layout, tel quel (boîtes
  relatives, 0 à 1). Chaque zone est découpée puis envoyée au modèle. Ne sont lues que les zones dont le `label` est
  celui de la tâche (`display_formula` et `inline_formula` pour `formula`, `table`, `chart`, `image`) et celles qui n'en
  ont pas, ce qui permet de donner ses propres zones. **Sans `bboxes`, l'image entière est envoyée** (une capture de
  formule, un graphique seul…). Avec `bboxes: []`, rien n'est lu.
- **Paramètres** (tous facultatifs) : `labels` (les labels lus, pour lire autre chose que le défaut), `padding` (10
  pixels autour de chaque zone), `max_tokens` (1024, 4096 pour un tableau), et pour `chart` et `image` `language` (la
  langue de la description, en anglais : `French` par défaut, `English`…).
- **Sortie** :

```json
{
  "s3_key": "scans/a.png",
  "model": "qwen2.5-vl-7b-instruct",
  "results": [
    {"index": 2, "bbox": {"x": 0.1, "y": 0.5, "width": 0.5, "height": 0.1}, "latex": "a^2 + b^2 = c^2"}
  ],
  "failed": [{"index": 4, "error": "BadAnswer: The answer has no <table>"}]
}
```

`index` est la position de la zone dans les `bboxes` de l'entrée (0 pour l'image entière), `results` suit leur ordre.

## Ce que fait le worker de la réponse

Le modèle est interrogé à température 0, une fois par zone, jusqu'à `VLM_CONCURRENCY` zones à la fois. Sa réponse est
nettoyée : un bloc de code ou des délimiteurs LaTeX autour d'une formule sont retirés, seul le `<table>…</table>` d'un
tableau est gardé. Une zone dont la réponse est vide, coupée par `max_tokens` ou sans `<table>` n'arrête pas les autres :
elle est dans `failed`, avec la raison. En revanche une clé refusée (401, 403) ou un modèle inconnu (404) font échouer
toute la tâche, inutile d'interroger les autres zones. Les erreurs temporaires (réseau, 429, 5xx) sont réessayées
`VLM_MAX_RETRIES` fois par le client.

## Limites

- **Le texte vient du modèle** : un VLM peut se tromper, ou inventer ce qu'il ne lit pas. Pour un tableau ou une formule
  qui comptent, comparer au worker `tables` (SLANet+ et PP-OCR, qui ne font que lire) ou relire.
- L'image est découpée et réduite à `VLM_MAX_IMAGE_SIDE` pixels sur son grand côté avant l'envoi : un très grand tableau
  perd en netteté.
- **Les images partent chez le fournisseur de l'API** : avec OpenAI, c'est un service externe. Pour des documents
  sensibles, pointer `OPENAI_BASE_URL` vers un serveur auto-hébergé.
- Les formules en ligne sont souvent trop petites : un `padding` plus grand aide.

## Configuration

| Variable | Rôle |
|---|---|
| `VLM_MODEL` (obligatoire) | Le modèle qui lit (`gpt-4o`, `qwen2.5-vl-7b-instruct`…) ; sans lui, la tâche échoue avec ce message |
| `OPENAI_API_KEY` | La clé de l'API (un serveur local qui n'en demande pas accepte n'importe laquelle, et le worker en met une par défaut) |
| `OPENAI_BASE_URL` | L'URL de l'API, avec `/v1` (celle d'OpenAI par défaut) |
| `VLM_TIMEOUT_SECONDS` | Durée maximale d'une réponse (120) |
| `VLM_MAX_RETRIES` | Essais en plus sur une erreur temporaire (2) |
| `VLM_MAX_IMAGE_SIDE` | Grand côté maximal d'une image envoyée (2048 pixels) |
| `VLM_CONCURRENCY` | Zones lues en même temps par une tâche (4) |
| `S3_BUCKET` (obligatoire), `S3_ENDPOINT_URL` | Le S3 qui contient les images (RustFS, MinIO…) |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION` | Identifiants S3 |
| `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Redis |
| `MABOULANGERIE_URL`, `MABOULANGERIE_API_KEY` | Backend et clé de worker (`mbk_…`) ; sans eux le worker tourne seul |

## Développement

```bash
cd worker/vlm
uv sync --group dev
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

Les tests simulent le client OpenAI, et un test utilise le vrai client contre un petit serveur HTTP local (vérifie
`OPENAI_BASE_URL`, la clé et le format de la requête). L'image se construit depuis la racine du dépôt, car le worker
dépend de `sdk/` :

```bash
docker build -f worker/vlm/Dockerfile -t worker-vlm .
```
