# maboulangerie-sdk

À installer dans un worker Maboulangerie : il enregistre l'instance auprès du backend, puis
envoie un heartbeat toutes les 30 s. Le backend en déduit si le service est en bonne santé.

## Utilisation

1. Dans l'administration, créer une **clé de worker** (affichée une seule fois). Elle peut être
   limitée à un nom de service (ex. `OCR`), ou valoir pour n'importe lequel.
2. Dans l'environnement du worker :

   ```
   MABOULANGERIE_URL=https://maboulangerie.example.com
   MABOULANGERIE_API_KEY=mbk_...
   MABOULANGERIE_SERVICE=OCR       # ou service="OCR" dans le code
   MABOULANGERIE_QUEUE=ocr         # ou queue="ocr" ; avec Celery, par défaut la queue par défaut du worker
   ```

3. Avec Celery (`pip install "maboulangerie-sdk[celery]"`) :

   ```python
   from celery import Celery
   from maboulangerie_sdk.celery import attach_from_env

   app = Celery("worker_ocr", ...)
   attach_from_env(
       app,
       service="OCR",
       queue="ocr",
       description="Extraction de texte à partir de documents scannés.",
       version="1.0.0",
   )
   ```

   L'agent démarre quand le worker est prêt et se désinscrit à l'arrêt. Sans `MABOULANGERIE_URL` ni
   `MABOULANGERIE_API_KEY`, il ne fait rien : le worker tourne seul (développement, tests).

Hors Celery :

```python
from maboulangerie_sdk import ServiceAgent

agent = ServiceAgent(service="OCR", queue="ocr", version="1.0.0")  # URL et clé via l'environnement
agent.start()  # enregistre l'instance et lance le heartbeat (thread)
print(agent.instance_id)
...
agent.stop()  # arrête le heartbeat et retire l'instance
```

## Déclarer et exécuter des tâches

Un service exécute une ou plusieurs **tâches**, que le worker déclare (nom, description, contrat en
JSON Schema) : c'est ce que l'appelant désigne (`POST /api/services/{id}/tasks/{nom}`). Le backend
met l'**id** de la tâche dans la queue du service ; le worker en demande les données au backend,
appelle le handler du bon nom, puis rend compte. Avec Celery :

```python
from maboulangerie_sdk import TaskContext
from maboulangerie_sdk.celery import task_handler


@task_handler(
    app,
    "ocr",  # le nom de la tâche (par défaut : celui de la fonction)
    description="Lit un document.",
    input_schema={
        "type": "object",
        "properties": {"s3_key": {"type": "string"}},
        "required": ["s3_key"],
    },
    params_schema={"type": "object", "properties": {"threshold": {"type": "number"}}},
    output_schema={"type": "object", "properties": {"pages": {"type": "array"}}},
)
def ocr(task: TaskContext) -> dict:
    task.info(f"Lecture de {task.input['s3_key']}")  # log
    task.progress(1, 3, "page 1/3")  # 33 %
    return {"pages": [...]}  # la sortie (validée contre output_schema)
```

- Une fonction par tâche : un worker peut en exécuter plusieurs, chacune avec son contrat.
- Les tâches sont envoyées au backend à l'enregistrement (aussi celles déclarées après
  `attach_from_env`). Le premier worker qui déclare une tâche en fixe le contrat ; un contrat
  différent est refusé (409), un admin peut le retirer pour en déclarer un nouveau.
- `task.name`, `task.input` et `task.params` : la tâche demandée et ses données (validées par le
  backend contre le contrat).
- `task.log(message, level)` (ou `debug` / `info` / `warning` / `error`) et `task.progress(courant, total)`
  (ou un pourcentage) : **au mieux**, un souci réseau ne fait jamais échouer le travail.
- La valeur retournée est la sortie : si elle ne respecte pas `output_schema`, la tâche échoue.
- Une exception fait échouer la tâche avec son message, et sa trace va dans les logs de la tâche.
- Le worker doit consommer la queue qu'il déclare (`queue=`).
- Hors Celery : `ServiceAgent(..., tasks=[{"name": "ocr", "input_schema": {...}}])`.

## Services « simples » (sans Celery)

Un service a un **type** : `celery` (par défaut) ou `simple`. Le principe est le même (le backend met
l'**id** de la tâche dans la queue du service, le worker demande les données au backend, exécute le
handler du nom de la tâche et rend compte) et le SDK aussi ; seul le transport change. Pour un
service simple, le message est du JSON, `{"task_id": "..."}`, sur une queue RabbitMQ. Un autre
broker pourra s'ajouter plus tard sans changer l'écriture d'un worker.

```
pip install "maboulangerie-sdk[simple]"
MABOULANGERIE_BROKER_URL=amqp://guest:guest@rabbitmq:5672//
```

```python
from maboulangerie_sdk.simple import SimpleWorker

# Le reste vient de l'environnement.
worker = SimpleWorker(service="Mail", queue="mail", version="1.0.0")


@worker.task("send", input_schema={"type": "object", "properties": {"to": {"type": "string"}}})
def send(task):
    task.info(f"Envoi à {task.input['to']}")
    task.progress(1, 2)
    return {"sent": True}


worker.run()  # s'enregistre, consomme la queue, bloque jusqu'à `worker.stop()` ou SIGTERM
```

- Même contrat, mêmes `TaskContext`, `log` et `progress` qu'avec Celery.
- Le message n'est acquitté qu'une fois la tâche terminée ; une tâche que le backend refuse
  (inconnue, déjà prise) est abandonnée, et si le backend est injoignable le message retourne dans la
  queue pour être retenté. Un worker traite une tâche à la fois (`prefetch_count=1`).
- Un service garde le type avec lequel il s'est enregistré (409 sinon).

## Utiliser un service

Une application qui **utilise** Maboulangerie (et non un worker) lance une tâche et lit son résultat
avec `MaboulangerieClient`, ou `AsyncMaboulangerieClient` (mêmes méthodes, à `await`). Elle s'identifie
avec une **clé d'API** `mbc_...` (la même que pour le serveur MCP ; à ne pas confondre avec la clé de
worker `mbk_...`) :

```
MABOULANGERIE_URL=https://maboulangerie.example.com
MABOULANGERIE_CLIENT_API_KEY=mbc_...   # ou MaboulangerieClient(url=..., api_key=..., timeout=...)
```

```python
from maboulangerie_sdk.client import MaboulangerieClient

with MaboulangerieClient() as client:
    result = client.run("OCR", "ocr", {"s3_key": "pages/1.jpg"}, {"threshold": 0.5})
    print(result["bboxes"])
```

| Méthode | Rôle |
| --- | --- |
| `list_services()`, `get_service(nom ou id)` | Les services accessibles avec la clé, et le contrat de leurs tâches. Un nom est résolu en id (mis en cache le temps du client). |
| `run_task(service, task, input, params=None)` | Crée la tâche et la rend sans attendre (`Task`, avec son `id`). |
| `get_task(id)`, `get_logs(id)`, `list_tasks(service=, task_name=, status=)` | État, journaux et liste des tâches de l'appelant (celles de son groupe pour une clé de groupe). |
| `wait(task, timeout, poll_interval)` | Interroge (intervalle croissant, 0,5 s à 5 s) jusqu'à la fin de la tâche. |
| `run(service, task, input, params=None, timeout=...)` | `run_task` puis `wait` : la sortie, ou une exception. |

Les erreurs se distinguent par leur type (toutes héritent de `MaboulangerieError`), sans lire le
message :

| Exception | Cas |
| --- | --- |
| `AuthenticationError` (401), `PermissionDeniedError` (403), `RateLimitedError` (429) | Clé refusée, droits, limites du groupe |
| `ServiceNotFoundError`, `TaskNotFoundError` (404) | Service, tâche ou id inconnus (ou qui ne sont pas à l'appelant) |
| `InvalidInputError` (422) | Entrée ou paramètres hors contrat ; `.detail` dit où |
| `ServiceWithoutQueueError` (409), `QueueUnavailableError` (503) | Aucun worker enregistré ; file indisponible |
| `TaskFailedError` | La tâche a échoué : `str(erreur)` est son message, `.task` son état |
| `TaskTimeoutError` | Délai dépassé ; la tâche continue : `client.get_task(erreur.task.id)` |
| `BackendUnreachableError` | Réseau, une fois les réessais épuisés |

Les **lectures** sont retentées (3 essais) sur les erreurs réseau et les 502/503/504 ; la **création
d'une tâche ne l'est jamais** (elle ne serait pas idempotente) : en cas d'échec, c'est à l'appelant de
décider.

## Comportement

- **Un service possède sa queue.** Le worker déclare la queue qu'il consomme ; une queue n'appartient
  qu'à un seul service (le backend répond 409 si un autre service la déclare), et un service garde
  la queue qu'il a déclarée la première fois. Tous les workers d'un même service partagent donc la
  même queue, et deux services ne se volent jamais leurs tâches.
- **Le service se crée à l'enregistrement.** Si le backend ne le connaît pas, il le crée avec le nom
  (et la description) fournis ; personne n'a à le déclarer avant. Il ne réécrit jamais une
  description déjà renseignée.
- **L'identifiant de l'instance est choisi par l'agent** (`agent.instance_id`, un UUID, ou celui
  qu'on passe à `ServiceAgent(instance_id=...)`) : il existe dès la création, ce qui permet de le
  dire au backend au début de chaque tâche, même dans un processus Celery fils. Si le backend
  l'a oubliée (404 au heartbeat), l'agent se réenregistre avec le même identifiant.
- **Le matériel est annoncé à l'enregistrement** (`info["hardware"]`) : modèle du processeur, cœurs,
  mémoire, GPU NVIDIA, et surtout ce que le conteneur a le droit d'utiliser (quotas cgroup v1/v2,
  cœurs du cpuset) plutôt que la taille du nœud. Rien qui identifie la machine (ni nom d'hôte, ni
  adresse). Une valeur illisible est omise ; `info["hardware"]` passé à la main remplace la
  détection. Le nombre de tâches simultanées est dans `info["concurrency"]` (`-c` pour Celery, 1 pour
  un worker simple).
- **Le nombre d'instances n'est défini nulle part** : c'est celui des instances enregistrées. Une
  instance est vivante tant que son dernier heartbeat a moins de 90 s ; muette au-delà, puis
  oubliée au bout de 15 min. Le service est `healthy` si toutes les instances connues répondent,
  `degraded` si certaines sont muettes, `down` si aucune ne répond.
- L'agent **ne lève jamais d'exception** dans le worker : backend injoignable, clé refusée ou 5xx
  sont journalisés (logger `maboulangerie_sdk`) et retentés au battement suivant.
- Le SDK **ne crée pas d'instances** : c'est à docker compose, Kubernetes ou un autoscaler.

## Énergie et CO2 de chaque tâche

Avec l'extra `carbon` (`pip install "maboulangerie-sdk[carbon]"`, CodeCarbon et psutil), le SDK mesure
chaque tâche, du début à la fin du handler, et envoie le résultat au backend avec `complete` ou
`fail` (une tâche qui échoue a consommé aussi). Sans l'extra, ou avec `MABOULANGERIE_CARBON=false`,
rien n'est mesuré. Mesurer ne gêne jamais : si CodeCarbon est absent ou casse, la tâche s'exécute
normalement et n'a simplement pas de mesure.

| Variable | Rôle |
| --- | --- |
| `MABOULANGERIE_CARBON` | `false` / `0` / `no` / `off` pour couper la mesure (active par défaut). |
| `MABOULANGERIE_CARBON_COUNTRY` | Pays dont l'intensité carbone convertit l'énergie en CO2 (ISO 3166-1 alpha-3, `FRA` par défaut). |

Rien ne sort de la plateforme : le tracker est le mode *offline* de CodeCarbon, sans aucune sortie
(ni géolocalisation, ni API CodeCarbon, ni `emissions.csv`), quoi que disent un `.codecarbon.config`
ou des variables `CODECARBON_*`.

Ce qui est mesuré, et ce qui ne l'est pas :

- l'énergie **du processus de la tâche** (mode `process` : deux workers sur une machine ne se comptent
  pas l'un l'autre), pas celle du worker au repos, ni Redis, S3, le réseau ;
- en conteneur, la puissance du processeur est souvent **estimée** (TDP × charge) faute de compteur
  RAPL lisible, et la mémoire est toujours modélisée : la mesure le dit (`estimated`). Ce sont des
  ordres de grandeur, bons pour comparer des tâches et suivre un changement, pas une comptabilité
  carbone certifiée ;
- un worker qui appelle un service distant (le worker `vlm` et son API) ne compte pas ce qui se
  passe de l'autre côté ;
- une seule tâche à la fois par processus : une deuxième tâche simultanée dans le même processus
  (threads) n'est pas mesurée. Les processus de Celery (par défaut) mesurent chacun la leur ;
- le matériel est repéré au démarrage du processus (environ 3 s), pas à la première tâche.

Le pic de mémoire est celui du processus (modèle chargé compris), c'est ce que doit tenir une limite.

## Développement

```bash
uv sync --group dev
uv run pytest
```
