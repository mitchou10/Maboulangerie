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

## Comportement

- **Un service possède sa queue.** Le worker déclare la queue qu'il consomme ; une queue n'appartient
  qu'à un seul service (le backend répond 409 si un autre service la déclare), et un service garde
  la queue qu'il a déclarée la première fois. Tous les workers d'un même service partagent donc la
  même queue, et deux services ne se volent jamais leurs tâches.
- **Le service se crée à l'enregistrement.** Si le backend ne le connaît pas, il le crée avec le nom
  (et la description) fournis ; personne n'a à le déclarer avant. Il ne réécrit jamais une
  description déjà renseignée.
- **Le backend donne l'identifiant de l'instance** (`agent.instance_id`). Si le backend l'a oubliée
  (404 au heartbeat), l'agent se réenregistre en redemandant le même identifiant.
- **Le nombre d'instances n'est défini nulle part** : c'est celui des instances enregistrées. Une
  instance est vivante tant que son dernier heartbeat a moins de 90 s ; muette au-delà, puis
  oubliée au bout de 15 min. Le service est `healthy` si toutes les instances connues répondent,
  `degraded` si certaines sont muettes, `down` si aucune ne répond.
- L'agent **ne lève jamais d'exception** dans le worker : backend injoignable, clé refusée ou 5xx
  sont journalisés (logger `maboulangerie_sdk`) et retentés au battement suivant.
- Le SDK **ne crée pas d'instances** : c'est à docker compose, Kubernetes ou un autoscaler.

## Développement

```bash
uv sync --group dev
uv run pytest
```
