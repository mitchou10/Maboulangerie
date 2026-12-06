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

## Registre des services

Quatre tables : `services` (ce qui est enregistré), `worker_keys` (les clés avec lesquelles un
worker s'enregistre, seul leur hash SHA-256 est stocké), `service_instances` (les copies qui
tournent, chacune avec son dernier heartbeat) et `group_services` (voir plus bas).

**Un worker s'enregistre, personne ne déclare rien avant.** `POST /api/registry/register` reçoit le
nom du service : le backend **crée le service s'il n'existe pas** (nom comparé sans tenir compte de
la casse ; la description fournie ne remplace jamais une description déjà renseignée) et **donne son
identifiant à l'instance**. Le nombre d'instances n'est réglé nulle part : c'est celui des
instances enregistrées.

**Clés.** Une clé de worker est créée par l'admin et affichée une seule fois. Elle peut être
**limitée à un nom de service** (`service_name`) : elle ne permet alors d'enregistrer, de signaler
ou de retirer que les instances de ce service. Sans limite, elle vaut pour tous.

**Santé.** Une instance est vivante si son dernier heartbeat a moins de 90 s (3 battements de 30 s) ;
muette ensuite, puis oubliée après 15 min. Rien ne la « marque » morte, c'est calculé à la lecture.

| Statut | Signification |
| --- | --- |
| `healthy` | des instances répondent, et aucune instance connue n'est muette |
| `degraded` | des instances répondent, mais d'autres, enregistrées, sont muettes |
| `down` | enregistré un jour, plus aucune instance ne répond |
| `pending` | aucun worker ne s'est encore enregistré (service créé à la main) |

Le backend ne démarre aucune instance : c'est à docker compose, Kubernetes ou à un autoscaler de le
faire. Les instances muettes sont purgées à l'enregistrement suivant du même service.

| Méthode | Route | Accès |
| --- | --- | --- |
| GET | `/api/services` | Public : le catalogue de la page d'accueil (nom, description) |
| POST / GET | `/api/admin/services` | Admin Keycloak : créer à la main (nom, description) / lister (paginé, avec statut) |
| GET / PATCH / DELETE | `/api/admin/services/{id}` | Admin Keycloak (PATCH : description) |
| GET | `/api/admin/services/{id}/instances` | Admin Keycloak : les instances connues et si elles sont vivantes |
| POST / GET | `/api/admin/worker-keys` | Admin Keycloak : créer (clé affichée **une seule fois**, `service_name` facultatif) / lister |
| DELETE | `/api/admin/worker-keys/{key}` | Admin Keycloak : révoquer |
| POST | `/api/registry/register` | Worker, en-tête `X-API-Key` : `{service, description?, version?, info?}` → `instance_id` |
| POST | `/api/registry/heartbeat` | Worker : `{instance_id}` ; 404 si l'instance est inconnue (le SDK se réenregistre) |
| DELETE | `/api/registry/instances/{instance_id}` | Worker : arrêt propre |

Un worker déclare aussi la **queue** qu'il consomme (`queue`, obligatoire à l'enregistrement). Une queue n'appartient qu'à **un seul service** : 409 si un autre service la déclare déjà, et un service garde la queue déclarée la première fois (409 s'il en annonce une autre). Ainsi tous les workers d'un service partagent sa queue et deux services ne se volent pas leurs tâches.

Un service déclare les **tâches** qu'il exécute (`tasks` à l'enregistrement) : chacune a un nom, une description et son contrat en JSON Schema (`input_schema`, `params_schema`, `output_schema`, facultatifs). Le backend vérifie que ce sont de vrais JSON Schema (422 sinon). Le premier worker qui déclare une tâche fixe son contrat ; un worker qui en déclare un différent reçoit 409, mais peut compléter ce qui manque et ajouter d'autres tâches. `PATCH /api/admin/services/{id}/tasks/{nom}` modifie une tâche (`null` retire un schéma, pour en déclarer un nouveau) et `DELETE` l'oublie.

Une clé expire par défaut au bout d'**1 h** (`expires_in_seconds` à la création : `3600` par défaut, `null` pour une clé sans expiration). L'expiration ne bloque que les **nouveaux enregistrements** (401 « This worker key has expired ») : les instances déjà enregistrées continuent leurs heartbeats. Seule la révocation coupe tout.

### Tâches

Une tâche est une demande faite à l'une des tâches déclarées d'un service (`POST /api/services/{id}/tasks/{nom}`, 202), exécutée en
arrière-plan par ses workers. Ouvert à qui peut utiliser le service (session, clé personnelle ou clé
de groupe) ; chacun ne voit que ses tâches, un admin plateforme peut ouvrir n'importe laquelle par id.

| Méthode | Route | Rôle |
| --- | --- | --- |
| POST | `/api/services/{id}/tasks/{nom}` | `{input, params}`, validés contre `input_schema` / `params_schema` de cette tâche (422 sinon) ; 404 si le service n'a pas de tâche de ce nom |
| GET | `/api/tasks` | Mes tâches, récentes d'abord (filtres `service_id`, `task_name`, `status`; `scope=all` réservé à l'admin : les tâches de tous), sans les données |
| GET | `/api/tasks/stats` | Tableau de bord (`days` 1-90, `scope=mine\|all`, `all` réservé à l'admin) : tâches par état, taux de réussite, durées moyenne / p95, activité par jour, usage par service **et par tâche** (utilisations, erreurs, taux d'erreur, durée moyenne / p95 / max), **consommation** (voir plus bas) et derniers échecs |
| GET | `/api/tasks/{id}` | État, progression (0-100), `created_at` / `started_at` / `finished_at`, entrée, paramètres, sortie, erreur, mesure de consommation (`emissions`) et worker qui l'a exécutée (`worker_instance`) |
| GET | `/api/tasks/{id}/logs` | Les logs du worker, dans l'ordre, paginés |
| GET | `/api/queues` | La file de chaque service que je peux utiliser (l'admin les voit tous ; filtre `service_id`) : en attente, en cours, attente de la plus ancienne, workers vivants, tâches simultanées, `stalled` |

États : `pending` (créée) → `running` (un worker l'a prise) → `succeeded` ou `failed`.

Côté worker (clé de worker, limitée au service de la tâche) : `POST /api/registry/tasks/{id}/` +
`start` (donne le nom de la tâche, l'entrée et les paramètres ; corps facultatif `{"instance_id": "..."}`, gardé sur la
tâche dans `worker_instance` si c'est une instance enregistrée du service), `progress`, `logs`, `complete` (la sortie est
validée contre `output_schema` de la tâche : sinon la tâche échoue, 422) et `fail`. Une tâche terminée est fermée (409),
sauf pour d'ultimes logs.

**Consommation d'une tâche.** `complete` et `fail` acceptent un champ `emissions` **facultatif** : ce que le worker a mesuré
(avec CodeCarbon, voir le SDK). Un worker qui ne l'envoie pas fonctionne comme avant. Une tâche qui échoue a consommé de
l'énergie : `fail` l'accepte aussi, et une sortie hors contrat (422) garde sa mesure.

```json
{"output": {...}, "emissions": {
  "energy_kwh": 0.0004, "emissions_kg": 0.00002, "duration_seconds": 3.5,
  "cpu_energy_kwh": 0.0003, "ram_energy_kwh": 0.00005, "gpu_energy_kwh": 0.00005,
  "cpu_power_watts": 28.5, "ram_power_watts": 4.0, "gpu_power_watts": 12.0,
  "cpu_utilisation_percent": 85.5, "ram_peak_bytes": 512000000,
  "estimated": true, "country_iso_code": "FRA", "codecarbon_version": "3.0.0"}}
```

- Seuls `energy_kwh` et `emissions_kg` (kg de CO₂ équivalent) sont obligatoires ; les nombres sont finis et positifs ; les
  champs inconnus sont ignorés.
- `estimated: true` : l'énergie est **estimée** (TDP du processeur × charge), pas lue sur un compteur matériel. C'est le cas
  courant en conteneur.
- **Une mesure invalide ne fait jamais échouer la tâche** : elle est ignorée (un avertissement dans les logs du backend, avec
  les champs en cause) et la sortie ou l'erreur passe quand même. C'est pour ça que le champ n'est pas typé dans le corps de
  la requête.
- C'est l'énergie **de la tâche seule** : pas celle du worker au repos, ni de Redis, de S3 ou du réseau.
- Stockage : colonnes **lisibles** de `tasks` (pas chiffrées, comme les dates : elles ne disent rien du contenu et le tableau de
  bord les additionne en SQL) ; le reste (puissances, durée, pays, version) dans `emissions_details`. Une tâche sans mesure
  garde `NULL` partout : elle n'est **pas comptée comme zéro** dans les moyennes.
- `GET /api/tasks` et `/api/tasks/{id}` donnent `energy_kwh`, `emissions_kg` et `emissions_estimated` (`null` sans mesure) ;
  le détail d'une tâche ajoute l'objet `emissions` complet.
- `GET /api/tasks/stats` ajoute un objet `emissions` au total, à chaque service et à chaque tâche : `measured` (combien de
  tâches ont une mesure, pour dire « 80 % mesurées »), `estimated`, les totaux d'énergie et de CO₂ (et par CPU / RAM / GPU), les
  **moyennes par tâche mesurée**, la charge CPU moyenne et le pic de mémoire (p95 et max). La `timeline` donne l'énergie et le
  CO₂ de chaque jour. Mêmes règles d'accès que le reste des stats.

### Attente, exécution, place dans la file et temps restant

Tout est calculé depuis la table `tasks` (la base fait foi, quel que soit le broker : Celery ou simple) et ne dit rien du contenu
d'une tâche, seulement des états et des dates.

- **Attente** (`wait_seconds`) : de la création de la tâche (`created_at`, juste avant l'envoi au broker) au **vrai démarrage**
  (`started_at`, quand le worker appelle `start`). **Exécution** (`run_seconds`) : de `started_at` à `finished_at`. Chacune vaut
  `null` tant que la tâche n'a pas démarré (ou fini), y compris pour une tâche en échec sans avoir démarré. Dans les listes et le détail.
- **Stats** (`/api/tasks/stats`) : par service et par tâche, `average_wait_seconds`, `p95_wait_seconds`, `max_wait_seconds`, sur
  **toutes les tâches qui ont démarré**, à côté des durées d'exécution, qui restent celles des tâches **réussies**
  (`average_duration_seconds`, `p95_duration_seconds`, `max_duration_seconds` : ce sont des temps d'exécution).
- **File** (`/api/queues`) : `pending`, `running`, `oldest_pending_age_seconds`, `workers` (instances au heartbeat récent),
  `concurrency` (somme des `info.concurrency` annoncées par les workers vivants, 1 par défaut) et `stalled`. Les nombres sont ceux
  **du service**, pas seulement les miens : une file est partagée, et ce ne sont que des états.
- **Place dans la file** (`queue.queue_position` et `queue.queue_length`, dans le détail d'une tâche en attente) : 1 + les tâches en
  attente **du même service** créées avant. C'est **approximatif** : un worker Celery prend des messages d'avance, plusieurs tâches
  tournent en parallèle, et une tâche relancée ou prioritaire ne suit pas l'ordre de création. Lire « environ la n-ième ».
- **Temps restant** (`queue.eta_low_seconds` / `eta_high_seconds`, détail d'une tâche en attente ou en cours) : une **fourchette**,
  calculée avec l'historique **du type de tâche** (service + nom) : médiane et p95 des 100 dernières exécutions réussies (au
  moins 5, sinon `null`). Une tâche en cours : sa progression quand le worker la donne (entre 0 et 100 exclus), sinon la médiane
  moins le temps écoulé ; plus longue que le p95 de son type, elle n'a pas d'estimation mais `longer_than_usual`. Une tâche en
  attente : ce qui reste aux tâches en cours, plus la médiane **de chaque tâche devant elle selon son propre type**, divisé par les
  places disponibles (workers vivants × concurrence), plus sa propre durée. Le bas de la fourchette utilise les médianes, le haut
  les p95 (la somme de p95 est pessimiste). `null` sans worker vivant ou si un type devant elle n'a pas assez d'historique.
  La durée dépend souvent de la taille de l'entrée (pages, minutes d'audio) : c'est un ordre de grandeur.
- **Tâches bloquées** (`stalled`, `stalled_running`) : des tâches attendent depuis plus de 15 minutes sans aucun worker vivant, ou
  certaines tournent depuis plus de 3 fois le p95 de leur type. Le backend le signale et ne modifie rien.

Le backend ne met que **l'id de la tâche** dans la queue du service : les données ne transitent
jamais par le broker, le worker les demande au backend. Si le broker est injoignable, la tâche est
marquée `failed` et la réponse est 503.

**Type de service** (`type`, fixé par le premier worker qui s'enregistre, 409 ensuite) : `celery`
(par défaut) envoie un message Celery sur `CELERY_BROKER_URL` ; `simple` publie `{"task_id": "..."}`
sur la queue du service du broker `SIMPLE_BROKER_URL` (`amqp://…` : RabbitMQ ; le schéma choisit le
broker, d'autres pourront s'ajouter dans `app/core/task_dispatch.py`). Même route, même contrat,
même SDK (`maboulangerie_sdk.simple`). Sans `SIMPLE_BROKER_URL`, une tâche d'un service simple
échoue (503).

**Chiffrement :** entrée, paramètres, sortie, message de progression, erreur et chaque ligne de log
sont chiffrés en base (AES-256-GCM, comme les e-mails). Seuls l'état et les dates restent lisibles.

### Clés d'API des personnes et des groupes

Pour appeler l'API sans session de navigateur (script, CI), en-tête `X-API-Key: mbc_…` :

| Méthode | Route | Qui |
| --- | --- | --- |
| POST / GET | `/api/me/api-keys` | Chacun gère ses clés personnelles |
| DELETE | `/api/me/api-keys/{id}` | Révoquer l'une des siennes |
| POST / GET | `/api/groups/{id}/api-keys` | Admin du groupe (ou admin plateforme) : clés du compte de service du groupe |
| DELETE | `/api/groups/{id}/api-keys/{key_id}` | Révoquer |

- Une clé **personnelle** agit comme son propriétaire (services de ses groupes, ses quotas) mais jamais comme admin plateforme.
- Une clé **de groupe** n'a pas d'identité : elle atteint les services du groupe et consomme son quota.
- La clé complète n'est renvoyée qu'à la création ; seul son hash SHA-256 est stocké, elle n'est donc pas récupérable. Elle expire par défaut après 30 jours (`expires_in_seconds`, `null` = jamais) ; contrairement aux clés de worker, une clé expirée est refusée partout.
- Une clé ne peut pas créer ni révoquer de clés (403) : la gestion passe par la session.

Côté worker, voir le [SDK](../sdk/README.md).

### Accès aux services par les groupes

Table `group_services` : **les membres d'un groupe peuvent utiliser les services liés à ce groupe**
(quel que soit leur rôle dans le groupe). Le lien est géré par l'admin Keycloak uniquement, pas par
un admin de groupe.

| Méthode | Route | Accès |
| --- | --- | --- |
| PUT / DELETE | `/api/groups/{id}/services/{service_id}` | Admin Keycloak : lier (idempotent) / délier |
| GET | `/api/groups/{id}/services` | Admin Keycloak ou membre du groupe |
| GET | `/api/services/mine` | Tout utilisateur connecté : ses services, avec les groupes qui y donnent accès |
| GET | `/api/admin/services/{id}/groups` | Admin Keycloak : les groupes ayant accès |

Un membre voit si un service fonctionne (`status`), pas son dimensionnement. Un endpoint qui
exécute un service pour un utilisateur appelle `can_use_service` (`app/core/service_access.py`) :
vrai pour un admin Keycloak ou un membre d'un groupe lié.

Une clé ne permet d'agir que sur son propre service. Les instances muettes depuis plus d'un jour
sont purgées à l'enregistrement suivant. Côté worker, voir le [SDK](../sdk/README.md).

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
