# Worker tts

Worker [Celery](https://docs.celeryq.dev) (Python/uv) qui **lit un texte français à voix haute** et dépose l'audio dans le
dossier du S3 que l'appelant indique, avec [Kitten TTS 2 nano](https://huggingface.co/KittenML/kitten-tts-2-nano)
(KittenML, Apache 2.0) : un modèle de **17 Mo**, au format ONNX, qui s'exécute dans le worker, sur CPU, sans GPU. Aucun
appel à un service externe : **le texte ne quitte pas la plateforme**. Service `Tts`, queue Celery `tts`.

Le modèle et les voix françaises sont **dans l'image** (`HF_HUB_OFFLINE=1`) : le worker n'a pas besoin d'internet, même au
premier appel.

## La tâche

`synthesize` :

- **Entrée** : `{"text": "Bonjour à tous.", "folder": "documents/12/audio"}`.
  - `text` : le texte à lire. Les nombres, dates, monnaies et abréviations sont lus par le modèle.
  - `folder` (obligatoire) : **le dossier du bucket où écrire l'audio**. Un chemin relatif au bucket, sans `/` au début, sans
    `.` ni `..`, sans partie vide (`a//b`) : sinon la tâche échoue avant toute synthèse. Le `/` final est accepté.
- **Paramètres** (tous facultatifs) :
  - `voice` : `juliette` (par défaut), `gabriel` ou `nicolas`, sans tenir compte de la casse. Une voix inconnue fait échouer la
    tâche en listant celles qui existent.
  - `speed` : de 0,5 à 2 (1 par défaut).
  - `format` : `wav` (défaut), `flac`, `ogg` ou `mp3`.
- **Sortie** : l'audio est écrit sous `<folder>/<id de la tâche>.<format>` :

```json
{
  "s3_key": "documents/12/audio/3f2c….mp3",
  "model": "KittenML/kitten-tts-2-nano",
  "voice": "gabriel",
  "format": "mp3",
  "duration": 12.38,
  "sample_rate": 24000,
  "characters": 195
}
```

`voice` est vide quand c'est la voix par défaut. Le nom du fichier est l'id de la tâche : deux tâches n'écrasent jamais le même
fichier, et l'appelant retrouve son audio sans deviner. Le fichier a son `ContentType` (`audio/mpeg`, `audio/wav`…). L'appelant le
relit sur S3 avec ses propres droits : **ce worker n'en donne pas l'accès**, et il doit pouvoir écrire dans le dossier demandé
(un worker écrit où l'appelant le lui dit : le bucket est le sien, `S3_BUCKET`, pas celui d'un autre).

Une tâche échoue, avec un message clair, si le texte est vide ou dépasse `TTS_MAX_CHARACTERS`, si le dossier n'est pas un chemin
valide, ou si la voix n'existe pas.

## Comment le texte est lu

Le modèle est fiable sur des textes courts et dérive sur un long : le worker coupe donc le texte en phrases (jusqu'à 300
caractères par morceau, à une fin de phrase, sinon à une virgule, sinon à un espace), fait lire chaque morceau, puis les
joint avec une pause de 0,2 s. L'avancement de la tâche suit les morceaux.

## Limites

- **Français seulement.** Le modèle parle d'autres langues (allemand, espagnol, italien, portugais, russe, hindi) et ce worker
  pourrait les offrir ; l'anglais demande en plus PyTorch, spaCy et un modèle téléchargé à l'exécution (plus d'un gigaoctet).
  Ce n'est pas exposé : le français suffit au besoin.
- **Une voix synthétique, sans émotion réglable** (le modèle sait en faire, ce worker ne l'expose pas), et pas de clonage de voix.
- Vérifié par un aller-retour : le texte synthétisé a été relu par le worker `stt` (Whistle), qui le retrouve presque mot pour
  mot. Juger la voix à l'oreille, sur vos textes, avant de s'y fier.
- Vitesse : environ 12 s d'audio en 4 à 8 s de calcul sur un CPU de bureau (non mesuré sur la cible).
- Un worker traite une tâche à la fois.

## Configuration

| Variable | Rôle |
|---|---|
| `TTS_MAX_CHARACTERS` | Taille maximale d'un texte (5000) |
| `TTS_MODEL`, `TTS_WEIGHTS` | Le modèle (`KittenML/kitten-tts-2-nano`) et sa quantification (`int8`, ou `int4` : plus petit) |
| `HF_HOME`, `HF_HUB_OFFLINE` | Où est le modèle (`/cache` dans l'image) ; `1` : rien n'est téléchargé |
| `S3_BUCKET` (obligatoire), `S3_ENDPOINT_URL` | Le bucket où l'audio est écrit (RustFS, MinIO…) ; le worker doit pouvoir y écrire |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION` | Identifiants S3 |
| `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Redis |
| `MABOULANGERIE_URL`, `MABOULANGERIE_API_KEY` | Backend et clé de worker (`mbk_…`) ; sans eux le worker tourne seul |

## Développement

```bash
cd worker/tts
uv sync --group dev
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

Les tests simulent le modèle (aucun téléchargement), vérifient la clé et le dossier, et les fichiers produits (wav, flac, ogg, mp3). Lancé à la main,
KittenTTS télécharge le modèle dans `~/.cache/huggingface` au premier appel. Le paquet `kittenml` déclare PyTorch et d'autres
dépendances lourdes pour ses gros modèles ; `exclude-dependencies` dans `pyproject.toml` les écarte, il ne reste que ce que le
nano ONNX utilise. L'image se construit depuis la racine du dépôt, car le worker dépend de `sdk/` :

```bash
docker build -f worker/tts/Dockerfile -t worker-tts .
```
