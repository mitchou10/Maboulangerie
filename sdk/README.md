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
       input_schema={"type": "object", "properties": {"s3_key": {"type": "string"}}, "required": ["s3_key"]},
       params_schema={"type": "object", "properties": {"threshold": {"type": "number"}}},
       output_schema={"type": "object", "properties": {"text": {"type": "string"}}},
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

## Exécuter des tâches

Le backend met l'**id** d'une tâche dans la queue du service ; le worker en demande les données au
backend, puis rend compte. Avec Celery :

```python
from maboulangerie_sdk import TaskContext
from maboulangerie_sdk.celery import task_handler

@task_handler(app)
def ocr(task: TaskContext) -> dict:
    task.info(f"Lecture de {task.input['s3_key']}")      # log
    task.progress(1, 3, "page 1/3")                      # 33 %
    return {"pages": [...]}                              # la sortie (validée contre output_schema)
```

- `task.input` et `task.params` : les données de la tâche (validées par le backend contre
  `input_schema` / `params_schema`).
- `task.log(message, level)` (ou `debug` / `info` / `warning` / `error`) et `task.progress(courant, total)`
  (ou un pourcentage) : **au mieux**, un souci réseau ne fait jamais échouer le travail.
- La valeur retournée est la sortie : si elle ne respecte pas `output_schema`, la tâche échoue.
- Une exception fait échouer la tâche avec son message, et sa trace va dans les logs de la tâche.
- Le worker doit consommer la queue qu'il déclare (`queue=`).

## Comportement

- **Un service déclare son contrat en JSON Schema** (`input_schema`, `output_schema`, facultatifs). Le
  backend vérifie que ce sont de vrais JSON Schema (422 sinon). Le premier worker qui les déclare les
  fixe ; un worker qui en déclare un différent est refusé (409), pour que le contrat ne change pas par
  accident. Un admin peut le retirer (`PATCH` avec `null`) pour en déclarer un nouveau.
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
