# Maboulangerie

Application de gestion de boulangerie, découpée en trois services indépendants :

- **`frontend/`** — interface web en [Vue 3](https://vuejs.org) + [DSFR](https://www.systeme-de-design.gouv.fr/) (`@gouvfr/dsfr` / `@gouvminint/vue-dsfr`), servie en production par Nginx.
- **`backend/`** — API en [FastAPI](https://fastapi.tiangolo.com) (Python, géré avec [uv](https://docs.astral.sh/uv/)).
- **`sdk/`** — SDK Python à installer dans un worker : il l'enregistre auprès du backend et envoie son heartbeat. Il contient aussi `maboulangerie_sdk.client`, un client pour les applications qui lancent une tâche et lisent son résultat avec une clé d'API `mbc_…` (voir [sdk/README.md](sdk/README.md)).
- **`worker/ocr/`** — worker asynchrone [Celery](https://docs.celeryq.dev) (Python/uv) : OCR avec les modèles PaddleOCR exécutés par ONNX Runtime.
- **`worker/pages/`** — worker Celery qui rend les pages d'un document S3 en JPEG avec [LiteParse](https://developers.llamaindex.ai/liteparse/).
- **`worker/vlm/`** — worker Celery qui fait lire des formules (LaTeX), des tableaux (HTML), des graphiques et des images (descriptions) par un modèle de vision, via l'API OpenAI (OpenAI, vLLM, Ollama…).
- **`worker/stt/`** — worker Celery qui transcrit des fichiers audio en texte avec [Whistle](https://huggingface.co/Cactus-Compute/whistle) (16,9 Mo, 7 langues) exécuté dans le worker, sur CPU : l'audio ne quitte pas la plateforme.
- **`worker/tts/`** — worker Celery qui lit un texte français à voix haute avec [Kitten TTS](https://huggingface.co/KittenML/kitten-tts-2-nano) (17 Mo) exécuté dans le worker, sur CPU, et écrit l'audio dans le dossier du S3 indiqué par la tâche : le texte ne quitte pas la plateforme.
- **`worker/corners/`** — worker Celery qui trouve les 4 coins d'un document dans une photo ou un scan, avec une confiance (comme le scanner d'iOS), pour le redresser : un petit modèle ONNX de 14 Mo exécuté dans le worker, sur CPU.
- **`worker/classify/`** — worker Celery qui classe un texte parmi des classes données avec leur définition (français compris), en entier ou par fenêtres pour un long texte, avec la preuve de l'endroit du texte : GLiClass (`gliclass-multilang-mini`, environ 288 M de paramètres), exécuté dans le worker, sur CPU.
- **`worker/tables/`** — worker Celery qui transforme les tableaux trouvés par le worker layout en cellules, grille de textes et HTML avec SLANet+ et PP-OCR de PaddleOCR exécutés par ONNX Runtime.
- **`worker/spreadsheet/`** — worker Celery pour les fichiers tabulaires (csv, xlsx, xls, ods) : profil (feuilles, colonnes typées, statistiques), requêtes SQL (DuckDB, en lecture seule) et graphiques PNG.
- **`worker/anonymiser/`** — worker Celery qui anonymise une image : zones floutées, masquées par une couleur ou remplacées par un texte, résultat enregistré dans un dossier `anonymised` à côté de l'original.
- **`worker/layout/`** — worker Celery qui analyse la mise en page d'une image (titres, textes, tableaux, figures…) avec le modèle PP-StructureV3 de PaddleOCR exécuté par ONNX Runtime.
- **`worker/entities/`** — worker Celery qui extrait des entités (numéro de facture, montant, date…) de l'OCR d'un document avec GLiNER2, et rend les boîtes OCR concernées.

D'autres workers pourront être ajoutés sous `worker/<nom>/` en suivant le même modèle.

Chaque service a son propre `Dockerfile`, ses propres dépendances et son propre cycle de vie (lint, tests, build, versionnage).

## Authentification (BFF)

Le backend est un **BFF (Backend For Frontend)** : le navigateur ne parle jamais directement à
[Keycloak](https://www.keycloak.org/), uniquement au backend via un cookie de session HttpOnly
(flow OAuth2 Authorization Code + PKCE). Voir [backend/README.md](backend/README.md) et
[backend/app/routers/auth.py](backend/app/routers/auth.py).

### Lancer la stack en local

```bash
cp .env.example .env
docker compose up --build
```

- Frontend : http://localhost:8081
- Backend : http://localhost:8000 (`/health`, `/api/auth/*`)
- Keycloak : http://localhost:8080 (admin console : `admin`/`admin`), realm `maboulangerie`
  importé automatiquement depuis [docker/keycloak/maboulangerie-realm.json](docker/keycloak/maboulangerie-realm.json),
  avec deux comptes de dev : `admin`/`admin` (rôle `admin`) et `boulanger`/`boulanger` (rôle `employe`).
- Redis : sessions, état d'auth en attente (PKCE), rate-limiting du login.

## Serveur MCP

Le backend expose un serveur [MCP](https://modelcontextprotocol.io) (transport HTTP streamable) sur
`/mcp` : un agent (Claude, un IDE…) y cherche les services disponibles et lance des tâches. Il ne
fait que relayer l'API : mêmes droits (groupes), mêmes limites de débit, mêmes validations.

Il faut une **clé d'API** (`mbc_…`, créée dans `/api/me/api-keys` ou pour un groupe), en
`Authorization: Bearer mbc_…` ou `X-API-Key: mbc_…`. Sans clé valide : 401. Ni session ni jeton
Keycloak n'ouvrent le serveur.

```bash
claude mcp add --transport http maboulangerie http://localhost:8000/mcp \
  --header "Authorization: Bearer mbc_..."
```

| Outil | Rôle |
| --- | --- |
| `list_services` | liste paginée (`limit` ≤ 100, `offset`) des services accessibles |
| `search_services` | recherche (nom, description du service ou de ses tâches), paginée |
| `get_service` | un service (id ou nom) avec le contrat de chaque tâche (schémas d'entrée, de paramètres, de sortie) |
| `run_task` | lance une tâche ; `wait_seconds` attend le résultat (plafonné par `MCP_MAX_WAIT_SECONDS`, 60 par défaut) |
| `get_task`, `list_tasks`, `get_task_logs` | suivre ses tâches (état, sortie, journaux) |

Les fichiers ne transitent pas : une tâche lit la clé S3 d'un fichier déjà stocké. `MCP_ENABLED=false`
désactive le serveur.

## CI/CD

Le pipeline s'appuie sur les workflows réutilisables de [dnum-mi/fabnum-cicd](https://github.com/dnum-mi/fabnum-cicd) :

- **CI** (`.github/workflows/ci.yml`, sur chaque pull request) : détection des dossiers modifiés (`frontend`, `backend`, `worker/ocr`, `worker/pages`, `worker/layout`, `worker/entities`, `worker/anonymiser`, `worker/spreadsheet`, `worker/tables`, `worker/vlm`), lint des commits, lint et tests de chaque service impacté, scans de sécurité (Gitleaks, Trivy), build des images Docker modifiées et scan de ces images.
- **CD** (`.github/workflows/cd.yml`, sur push vers `dev`/`main`) : release automatisée par service via [release-please](https://github.com/googleapis/release-please), build et publication des images sur GHCR, synchronisation de `dev` avec `main` après une release.
- **Nettoyage** (`.github/workflows/clean-cache.yml`, quotidien) : purge des caches GitHub Actions et des images GHCR des pull requests fermées.

## Releases par service

Chaque service est versionné indépendamment (comme dans [CeleryPilot](https://github.com/mitchou10/CeleryPilot)) :

- une release globale `vX.Y.Z` (`CHANGELOG.md`) ;
- une release par service : `backend-vX.Y.Z` (`backend/CHANGELOG.md`), `frontend-vX.Y.Z` (`frontend/CHANGELOG.md`), `worker-ocr-vX.Y.Z` (`worker/ocr/CHANGELOG.md`), `worker-pages-vX.Y.Z` (`worker/pages/CHANGELOG.md`), `worker-layout-vX.Y.Z` (`worker/layout/CHANGELOG.md`), `worker-entities-vX.Y.Z` (`worker/entities/CHANGELOG.md`), `worker-anonymiser-vX.Y.Z` (`worker/anonymiser/CHANGELOG.md`), `worker-spreadsheet-vX.Y.Z` (`worker/spreadsheet/CHANGELOG.md`), `worker-tables-vX.Y.Z` (`worker/tables/CHANGELOG.md`), `worker-vlm-vX.Y.Z` (`worker/vlm/CHANGELOG.md`).

Seuls les services réellement modifiés depuis leur dernière release sont bumpés ; les images Docker sont en revanche toujours reconstruites ensemble et taguées avec la version globale, pour qu'un déploiement référence toujours un ensemble cohérent.

- la branche `dev` produit des pré-releases (`-rc.N`) ;
- la branche `main` produit les releases stables.

La configuration de release-please vit dans [.github/releases/](.github/releases).

## Commits

Les messages de commit suivent la convention [Conventional Commits](https://www.conventionalcommits.org/), vérifiée en CI (job `lint-commits`).