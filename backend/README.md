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

Les tests de `/api/auth/login` passent par un vrai Redis (rate-limiting) : lancez-en un en local
(`docker run --rm -p 6379:6379 redis:7-alpine`) avant `uv run pytest`, ou laissez la CI s'en
charger (service `redis` du job `unit-tests-backend`).
