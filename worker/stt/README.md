# Worker stt

Worker [Celery](https://docs.celeryq.dev) (Python/uv) qui **transcrit un fichier audio en texte** avec
[Whistle](https://huggingface.co/Cactus-Compute/whistle), un modèle de parole de **16,9 Mo** (Apache 2.0) de Cactus
Compute. Il s'exécute dans le worker, sur CPU, avec le moteur natif du paquet
[`cactus-compute`](https://github.com/cactus-compute/cactus) : aucun appel à un service externe, **l'audio ne quitte pas
la plateforme**, et aucun GPU. Service `Stt`, queue Celery `stt`.

Le moteur (~19 Mo) et les poids sont **dans l'image** : le worker n'a pas besoin d'internet, même au premier appel. La
télémétrie du paquet est coupée (`CACTUS_TELEMETRY=0`).

## La tâche

`transcribe` :

- **Entrée** : `{"s3_key": "audio/a.mp3"}`. Le moteur ne lit que du WAV 16 kHz : le worker décode d'abord le fichier avec
  PyAV (qui embarque ffmpeg : mp3, wav, m4a, ogg, flac, la piste audio d'une vidéo…), le passe en mono et le
  rééchantillonne à 16 kHz.
- **Paramètres** (tous facultatifs) :
  - `language` : `en`, `de`, `fr`, `es`, `it`, `nl` ou `pl`. **Détectée** si absent ; une langue fausse donne un mauvais
    texte. Toute autre valeur est refusée par le contrat (422).
  - `word_timestamps` : début et fin de chaque mot (faux par défaut ; résolution de 80 ms).
  - `keywords` : noms, termes ou expressions à favoriser (personnes, produits, jargon), jusqu'à 1000. Annoncé par Cactus
    comme réduisant nettement les erreurs sur ces mots.
- **Sortie** :

```json
{
  "s3_key": "audio/a.mp3",
  "model": "whistle",
  "language": "fr",
  "duration": 12.4,
  "text": "Bonjour à tous. Merci d'être venus.",
  "words": [{"word": "Bonjour", "start": 0.08, "end": 0.64, "probability": 0.997}]
}
```

`words` n'est présent qu'avec `word_timestamps`. Un audio de silence ou de bruit donne `text` et `language` vides.
Une tâche échoue, avec un message clair, si le fichier est vide, n'est pas un audio lisible, ou dure plus de
`STT_MAX_DURATION_SECONDS`.

## Limites

- **Sept langues seulement** (anglais, allemand, français, espagnol, italien, néerlandais, polonais). Pour le reste, ce
  worker ne convient pas.
- **Pas de segments, ni de reconnaissance des locuteurs** : la sortie est un texte continu (les mots sont horodatés si on
  le demande). Un audio long est découpé en fenêtres de 30 s par le moteur lui-même, sans intervention du worker.
- **Pas d'avancement fin** : le moteur n'en donne pas pendant qu'il travaille ; la tâche passe de 0 % (audio décodé) à
  terminée.
- **Un petit modèle se trompe** : noms propres, mots rares, chevauchements de voix, bruit (`keywords` aide). Vérifié sur
  des extraits anglais seulement ; à évaluer sur vos enregistrements français avant de s'y fier.
- Le moteur n'est annoncé que pour le CPU ; sa vitesse (annoncée très supérieure à Whisper base) n'est pas mesurée ici.
- L'audio est décodé en mémoire (4 octets par échantillon, soit ~230 Mo pour une heure) : d'où la durée maximale.

## Configuration

| Variable | Rôle |
|---|---|
| `STT_MAX_DURATION_SECONDS` | Durée maximale d'un audio (3600) |
| `STT_CPU_THREADS` | Threads de calcul du moteur (automatique si absent) |
| `CACTUS_TELEMETRY` | `0` dans l'image : le paquet n'envoie aucune statistique d'usage |
| `XDG_CACHE_HOME` | Où sont le moteur et les poids (`/cache` dans l'image) |
| `S3_BUCKET` (obligatoire), `S3_ENDPOINT_URL` | Le S3 qui contient les fichiers (RustFS, MinIO…) |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION` | Identifiants S3 |
| `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Redis |
| `MABOULANGERIE_URL`, `MABOULANGERIE_API_KEY` | Backend et clé de worker (`mbk_…`) ; sans eux le worker tourne seul |

## Développement

```bash
cd worker/stt
uv sync --group dev
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

Les tests simulent le moteur (aucun téléchargement) et décodent de vrais WAV. Lancé à la main, `cactus.transcribe` télécharge
le moteur et les poids dans `~/.cache/cactus` au premier appel. L'image se construit depuis la racine du dépôt, car le worker
dépend de `sdk/` :

```bash
docker build -f worker/stt/Dockerfile -t worker-stt .
```
