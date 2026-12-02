# maboulangerie

Chart Helm de Maboulangerie : le **frontend**, le **backend** et le **worker OCR** (désactivé par défaut), avec Redis (broker des
workers) en dépendance. Même structure que le chart `millefeuille` de dig-dig-doc : un bloc de values par composant
(`frontend`, `backend`, `worker_ocr`), `jobs` pour la migration Alembic (hook `pre-install` / `pre-upgrade`), `global` pour ce qui
est commun.

```bash
helm dependency update maboulangerie
helm template maboulangerie ./maboulangerie -f <values de l'environnement>.yaml
```

## À fournir par l'environnement

| Quoi | Où |
|---|---|
| `DATABASE_URL`, `ENCRYPTION_KEYS`, `EMAIL_INDEX_KEY`, `KEYCLOAK_CLIENT_SECRET` | `backend.envSecret` **et** `jobs.migration.envSecret` (la migration a besoin de la base et des clés) |
| `KEYCLOAK_URL`, `KEYCLOAK_PUBLIC_URL`, `KEYCLOAK_REALM`, `KEYCLOAK_CLIENT_ID`, `BACKEND_PUBLIC_URL`, `FRONTEND_URL` | `backend.envCm` |
| Hôtes exposés | `frontend.ingress` / `backend.ingress` (ou `httpRoute`) |
| `MABOULANGERIE_URL` (URL du backend dans le cluster), `MABOULANGERIE_API_KEY` (clé de worker `mbk_…`) | `worker_ocr.envCm` / `worker_ocr.envSecret`, puis `worker_ocr.enabled: true` |

Postgres n'est pas fourni par défaut : pointer `DATABASE_URL` vers une base existante, ou activer `cnpg` (CloudNativePG).
Redis est activé (`redis.enabled`) et joignable à `maboulangerie-redis:6379`, adresse déjà utilisée par défaut pour
`REDIS_URL` et `CELERY_BROKER_URL`.

## Publication

La CI (`lint-helm`) lint le chart avec chart-testing (`ct.yaml`). À chaque release, le CD (`bump-chart`) monte `version` et
`appVersion` de `Chart.yaml`, puis `release-chart` pousse le chart dans GHCR (OCI).
