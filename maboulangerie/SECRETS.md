# Secrets à mettre dans Vault

Les secrets sont lus par le Vault Secrets Operator (objets `VaultStaticSecret` de `extraObjects` dans
[values-common.yaml](values-common.yaml)), à la manière de Muffin. Chaque path Vault donne un Secret
Kubernetes `maboulangerie-<nom>`.

- **Mount** (KV v2) : `global.projectName` (`maboulangerie` par défaut dans `values-common.yaml`).
- **Path** : `<ENVIRONMENT>/maboulangerie/<nom>`, où `ENVIRONMENT` est `global.env.ENVIRONMENT`
  (`dev` par défaut). Le chemin est calculé par le helper `helper.vaultSecretPath`.
- **`vaultAuthRef`** : `vault-auth`, à adapter au `VaultAuth` du namespace.

## Secrets

Path complet = `<projectName>/<ENVIRONMENT>/maboulangerie/<nom>` (ex. `maboulangerie/dev/maboulangerie/redis`).

| Nom (path) | Clé dans Vault | Valeur / génération | Secret K8s | Utilisé par |
|---|---|---|---|---|
| `redis` | `REDIS_PASSWORD` | `openssl rand -hex 24` | `maboulangerie-redis` | Redis, backend, workers |
| `s3` | `AWS_ACCESS_KEY_ID` | identifiant au choix (ex. `maboulangerie`) | `maboulangerie-s3` | RustFS, job du bucket, workers S3 |
| `s3` | `AWS_SECRET_ACCESS_KEY` | `openssl rand -hex 24` | `maboulangerie-s3` | idem |
| `backend` | `ENCRYPTION_KEYS` | `k1:$(openssl rand -base64 32)` | `maboulangerie-backend` | backend, job de migration |
| `backend` | `EMAIL_INDEX_KEY` | `openssl rand -base64 32` | `maboulangerie-backend` | backend, job de migration |
| `keycloak` | `KEYCLOAK_CLIENT_SECRET` | secret du client `maboulangerie-backend` dans Keycloak | `maboulangerie-keycloak` | backend |
| `worker` | `MABOULANGERIE_API_KEY` | clé `mbk_…` (Administration > Clés de worker) | `maboulangerie-worker` | les 11 workers |
| `worker` | `OPENAI_API_KEY` | seulement si le worker `vlm` est activé | `maboulangerie-worker` | worker vlm |
| `db-superuser` | `username`, `password` | superuser Postgres (ex. `postgres` + `openssl rand -hex 24`) | `maboulangerie-db-superuser` | CNPG |
| `db-appuser` | `username`, `password` | propriétaire de la base (ex. `maboulangerie` + `openssl rand -hex 24`) | `maboulangerie-db-appuser` | CNPG |
| `db-infos` | `username`, `password` | **mêmes valeurs que `db-appuser`** | `maboulangerie-db-infos` | construit `DATABASE_URL` |
| `db-backups` | `ACCESS_KEY_ID`, `ACCESS_SECRET_KEY` | accès au S3 des sauvegardes (RustFS : les valeurs de `s3`) | `maboulangerie-db-backups` | sauvegardes CNPG |

Le Secret `maboulangerie-tls` (Ingress) vient plutôt de cert-manager que de Vault.

## URLs construites automatiquement

Elles ne sont pas stockées dans Vault : l'opérateur les calcule avec un template, à partir du mot de passe.

| Variable | Valeur calculée | Dans le Secret |
|---|---|---|
| `DATABASE_URL` | `postgresql+asyncpg://<username>:<password>@maboulangerie-pg-cluster-rw:5432/maboulangerie` | `maboulangerie-db-infos` |
| `REDIS_URL` | `redis://:<REDIS_PASSWORD>@maboulangerie-redis:6379/0` | `maboulangerie-redis` |
| `CELERY_BROKER_URL` | `redis://:<REDIS_PASSWORD>@maboulangerie-redis:6379/0` | `maboulangerie-redis` |
| `CELERY_RESULT_BACKEND` | `redis://:<REDIS_PASSWORD>@maboulangerie-redis:6379/1` | `maboulangerie-redis` |

## Points d'attention

- **Mots de passe** : les templates ne font pas d'encodage d'URL. Utiliser des mots de passe sans
  caractère spécial (`openssl rand -hex 24`).
- **`db-infos`** : doit rester identique à `db-appuser` (même utilisateur et mot de passe), sinon le
  backend ne se connecte pas.
- **Clé de worker** : elle ne peut être créée qu'une fois le backend déployé. Mettre une valeur
  provisoire au premier déploiement, puis la remplacer.
- **`ENCRYPTION_KEYS`** : à sauvegarder. Sans elle, les e-mails chiffrés en base sont illisibles.
- **`projectName`** : il préfixe aussi les images. `global.imageProject: mitchou10` évite que les
  repositories `mitchou10/maboulangerie/...` soient préfixés une seconde fois.
