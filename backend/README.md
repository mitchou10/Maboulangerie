# Maboulangerie – Backend

BFF (Backend For Frontend) FastAPI : le navigateur ne parle jamais directement à Keycloak, voir
[app/routers/auth.py](app/routers/auth.py) et le [README principal](../README.md).

## `GET /health`

Renvoie un schéma Pydantic [`Health`](app/schemas/health.py) : version du backend (lue depuis les
métadonnées du package, donc depuis `pyproject.toml`) et l'état de chaque dépendance (Redis,
Keycloak), chacune vérifiée par une fonction injectée via `Depends` (voir
[app/routers/health.py](app/routers/health.py)) :

```json
{
  "status": "ok",
  "version": "0.1.0",
  "dependencies": [
    { "name": "redis", "status": "healthy", "extras": {} },
    { "name": "keycloak", "status": "healthy", "extras": {} }
  ]
}
```

`status` passe à `"degraded"` dès qu'une dépendance est `"unhealthy"` (le détail de l'erreur vit
dans `extras`).

## Variables d'environnement

### Redis (`RedisSettings`)

| Variable    | Défaut                     | Description                          |
| ----------- | -------------------------- | ------------------------------------- |
| `REDIS_URL` | `redis://localhost:6379/0` | Sessions, états d'auth en attente, rate-limit. |

### Base de données (`DatabaseSettings`)

| Variable       | Défaut                                                                       | Description                    |
| -------------- | ----------------------------------------------------------------------------- | ------------------------------ |
| `DATABASE_URL` | `postgresql+asyncpg://maboulangerie:maboulangerie@localhost:5432/maboulangerie` | URL Postgres (driver asyncpg). |

### Chiffrement (`EncryptionSettings`)

Les données personnelles (e-mails des membres de groupe, voir [app/models/group.py](app/models/group.py))
sont chiffrées en base (AES-256-GCM, [app/core/crypto.py](app/core/crypto.py)) : la clé ne passe
jamais dans les requêtes SQL. Aucune valeur par défaut : une clé connue de tous ne protégerait rien.

| Variable          | Description                                                                           |
| ----------------- | -------------------------------------------------------------------------------------- |
| `ENCRYPTION_KEYS`  | `identifiant:clé,identifiant:clé` ; chaque clé fait 32 octets en base64 (`openssl rand -base64 32`). La **première** chiffre ; les suivantes ne servent qu'à relire, le temps d'une rotation. |
| `EMAIL_INDEX_KEY` | Clé de l'empreinte des e-mails (même format de 32 octets, sans identifiant), distincte des précédentes. Permet de retrouver une adhésion à un groupe par e-mail sans déchiffrer toutes les lignes. |

### TLS des appels sortants (`TlsSettings`)

| Variable        | Défaut | Description                                                                |
| --------------- | ------ | --------------------------------------------------------------------------- |
| `SSL_VERIFY`    | `true` | Vérifie les certificats. `false` pour du dépannage uniquement, jamais en production. |
| `SSL_CA_BUNDLE` | _(vide)_ | Chemin d'un fichier PEM d'autorités à utiliser à la place du magasin système. |

### Keycloak / sessions (`KeycloakSettings`)

| Variable                  | Défaut                   | Description                                                          |
| ------------------------- | ------------------------ | ---------------------------------------------------------------------- |
| `KEYCLOAK_URL`            | `http://localhost:8080`  | URL backend → Keycloak (nom de service Docker en dev).                |
| `KEYCLOAK_PUBLIC_URL`     | _(vide, retombe sur `KEYCLOAK_URL`)_ | URL Keycloak côté navigateur si différente (reverse proxy). |
| `KEYCLOAK_REALM`          | `maboulangerie`          |                                                                        |
| `KEYCLOAK_CLIENT_ID`      | `maboulangerie-backend`  |                                                                        |
| `KEYCLOAK_CLIENT_SECRET`  | _(vide)_                 | À définir en prod.                                                     |
| `KEYCLOAK_PROXY_URL`      | _(vide)_                 | Proxy réservé aux appels backend → Keycloak (prioritaire sur `HTTPS_PROXY`/`NO_PROXY`). |
| `BACKEND_PUBLIC_URL`      | `http://localhost:8000`  | Sert à construire le `redirect_uri` OAuth2 enregistré côté Keycloak.   |
| `FRONTEND_URL`            | `http://localhost:5173`  | Où rediriger après login/logout ; aussi utilisé pour CORS.             |
| `SESSION_COOKIE_NAME`     | `maboulangerie_session`  |                                                                        |
| `SESSION_COOKIE_SECURE`   | `true`                   | À `false` en dev HTTP local (sinon le navigateur ignore le cookie).    |
| `SESSION_COOKIE_SAMESITE` | `lax`                    |                                                                        |
| `SESSION_TTL_SECONDS`     | `604800` (7 jours)       |                                                                        |

Les sessions sont stockées côté Redis, jamais exposées au navigateur au-delà d'un identifiant
opaque (le cookie HttpOnly). `VERIFY_TOKEN_MODEL=full-access` bascule sur une identité fixe sans
Keycloak ni Redis (tests).

## Modèle de données

Deux tables pour l'instant (voir [app/models/group.py](app/models/group.py)) :

- **`groups`** : les groupes de l'application (`name`, `description`).
- **`user_groups`** : l'appartenance d'une personne à un groupe. La personne est identifiée par
  son e-mail (chiffré en base) : pas de table `users` séparée, l'identité vit dans Keycloak.
  `email_index` est l'empreinte de l'e-mail, utilisée pour retrouver une adhésion sans déchiffrer
  (et pour empêcher qu'une même adresse rejoigne deux fois le même groupe). `role` (`admin` ou
  `member`) donne les droits de la personne **au sein de ce groupe précis**.

Routes (voir [app/routers/groups.py](app/routers/groups.py)) :

| Méthode | Route                              | Qui peut y accéder                                  |
| ------- | ----------------------------------- | ---------------------------------------------------- |
| POST    | `/api/groups`                       | Admin Keycloak uniquement (`admin`/`realm-admin`)     |
| GET     | `/api/groups`                       | Admin Keycloak uniquement                             |
| GET     | `/api/groups/{id}/members`          | Admin Keycloak, ou un membre `role=admin` du groupe   |
| POST    | `/api/groups/{id}/members`          | Admin Keycloak, ou un membre `role=admin` du groupe   |
| DELETE  | `/api/groups/{id}/members/{id}`     | Admin Keycloak, ou un membre `role=admin` du groupe   |
| PATCH   | `/api/groups/{id}/rate-limit`       | Admin Keycloak uniquement                             |
| PATCH   | `/api/groups/{id}/members/{id}/rate-limit` | Admin Keycloak, ou un membre `role=admin` du groupe |

Un admin de groupe (`role=admin`) peut donc ajouter quelqu'un dans son groupe avec le rôle de son
choix, sans avoir besoin du rôle `admin` Keycloak global. Seule la création d'un groupe reste
réservée à l'admin Keycloak.

## Rate limiting

Basé sur le SDK Redis officiel ([`fastapi-redis-sdk`](https://github.com/redis/fastapi-redis-sdk),
module `redis_fastapi`, pool async initialisé via `REDIS_URL`). Son `rate_limit()` impose une limite
fixe par route ; comme les limites vivent ici en base et changent à chaud, on utilise son API
impérative `RateLimitBackend.hit` (voir `app/core/rate_limit.py`).

- Chaque **groupe** a une limite (`rate_limit`, requêtes/minute, `null` = illimité) partagée par
  tous ses membres. Seul un admin Keycloak la modifie.
- Chaque **membre** peut avoir sa propre limite, fixée par l'admin de son groupe (ou un admin
  Keycloak).
- Une requête compte sur le compteur du membre puis sur celui du groupe, pour chacun de ses
  groupes : le membre est donc toujours plafonné par la limite du groupe, même si la sienne est
  plus haute. Au-delà : `429` avec `Retry-After`.
- Appliqué aujourd'hui au routeur `/api/groups` ; pour protéger un futur endpoint, ajouter
  `dependencies=[Depends(enforce_group_rate_limits)]`.

## Migrations

```bash
uv run alembic upgrade head                        # applique les migrations
uv run alembic revision --autogenerate -m "..."    # en génère une nouvelle à partir des modèles
```

En local via `docker compose up`, le service `migrate` applique les migrations avant que le
backend ne démarre (voir `docker-compose.yaml` à la racine).

## Développement

```bash
uv sync --group dev
uv run uvicorn app.main:app --reload
```

Pour tester le flux d'authentification en local, lancer la stack complète depuis la racine du
dépôt : `docker compose up` (voir le [README principal](../README.md)).

## Tests

```bash
uv run pytest
```

Les tests de `/api/auth/login` passent par un vrai Redis (rate-limiting), et ceux de
`app/models/` par un vrai Postgres (migré). Lancez-les en local avant `uv run pytest` :

```bash
docker run --rm -p 6379:6379 redis:7-alpine
docker run --rm -e POSTGRES_USER=maboulangerie -e POSTGRES_PASSWORD=maboulangerie \
  -e POSTGRES_DB=maboulangerie -p 5432:5432 postgres:16-alpine
uv run alembic upgrade head
```

ou laissez la CI s'en charger (services `redis`/`postgres` du job `unit-tests-backend`).
