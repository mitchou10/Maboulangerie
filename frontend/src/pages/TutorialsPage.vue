<script setup lang="ts">
// Tutoriels : ajouter un worker (avec le SDK, ou sans lui en parlant directement à l'API du
// backend) et utiliser les tâches d'un service. Tout ce qui est écrit ici vient du SDK
// (sdk/README.md) et de l'API du backend ; à tenir à jour avec eux.
import CodeBlock from "@/components/CodeBlock.vue";

const sections = [
  { id: "principe", label: "Comment ça marche" },
  { id: "worker-sdk", label: "Ajouter un worker avec le SDK" },
  { id: "worker-http", label: "Ajouter un worker sans le SDK" },
  { id: "utiliser-taches", label: "Utiliser les tâches" },
];

const workerEnv = `MABOULANGERIE_URL=https://maboulangerie.example.com
MABOULANGERIE_API_KEY=mbk_...     # la clé de worker
MABOULANGERIE_SERVICE=OCR         # ou service="OCR" dans le code
MABOULANGERIE_QUEUE=ocr           # ou queue="ocr" dans le code`;

const celeryWorker = `from celery import Celery
from maboulangerie_sdk import TaskContext
from maboulangerie_sdk.celery import attach_from_env, task_handler

app = Celery("worker_ocr", broker="redis://redis:6379/0", backend="redis://redis:6379/1")
app.conf.task_default_queue = "ocr"

# Enregistre l'instance auprès du backend et envoie un heartbeat toutes les 30 s.
attach_from_env(app, service="OCR", queue="ocr", description="Lit un document.", version="1.0.0")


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
    task.info(f"Lecture de {task.input['s3_key']}")  # un log
    task.progress(1, 3, "page 1/3")  # une progression
    return {"pages": []}  # la sortie, validée contre output_schema`;

const celeryRun = `pip install "maboulangerie-sdk[celery]"
celery -A app.worker worker --loglevel=info`;

const simpleWorker = `from maboulangerie_sdk.simple import SimpleWorker

# L'URL et la clé viennent de l'environnement ; MABOULANGERIE_BROKER_URL pointe sur RabbitMQ.
worker = SimpleWorker(service="Mail", queue="mail", version="1.0.0")


@worker.task("send", input_schema={"type": "object", "properties": {"to": {"type": "string"}}})
def send(task):
    task.info(f"Envoi à {task.input['to']}")
    task.progress(1, 2)
    return {"sent": True}


worker.run()  # s'enregistre, consomme la queue, bloque jusqu'à SIGTERM`;

const simpleInstall = `pip install "maboulangerie-sdk[simple]"
MABOULANGERIE_BROKER_URL=amqp://guest:guest@rabbitmq:5672//`;

const httpRegister = `export MABOULANGERIE_URL=https://maboulangerie.example.com
export KEY=mbk_...

curl -sX POST "$MABOULANGERIE_URL/api/registry/register" \\
  -H "X-API-Key: $KEY" -H "Content-Type: application/json" \\
  -d '{
    "service": "Mail",
    "queue": "mail",
    "type": "simple",
    "description": "Envoi de courriels",
    "version": "1.0.0",
    "tasks": [{
      "name": "send",
      "description": "Envoie un courriel",
      "input_schema": {"type": "object", "properties": {"to": {"type": "string"}}, "required": ["to"]}
    }]
  }'
# -> {"service": "Mail", "instance_id": "...", "heartbeat_interval_seconds": 30, ...}`;

const httpHeartbeat = `curl -sX POST "$MABOULANGERIE_URL/api/registry/heartbeat" \\
  -H "X-API-Key: $KEY" -H "Content-Type: application/json" \\
  -d '{"instance_id": "<instance_id>"}'
# 204 : c'est bon. 404 : le backend a oublié l'instance, il faut s'enregistrer à nouveau.`;

const httpMessage = `# type "simple" : un message JSON sur la queue RabbitMQ du service (durable, clé de routage = la queue)
{"task_id": "3f6c1f0e-..."}

# type "celery" : une tâche Celery nommée "maboulangerie.run", avec l'id en seul argument,
# sur la queue du service
app.send_task("maboulangerie.run", args=["3f6c1f0e-..."], queue="mail")`;

const httpTask = `TASK=3f6c1f0e-...
call() {  # call <chemin> <corps JSON>
  curl -sX POST "$MABOULANGERIE_URL/api/registry/tasks/$TASK/$1" \\
    -H "X-API-Key: $KEY" -H "Content-Type: application/json" -d "$2"
}

# 1. Prendre la tâche : elle passe à "running", et on reçoit ses données
call start '{"instance_id": "<instance_id>"}'
# -> {"id": "...", "name": "send", "input": {...}, "params": {...}}

# 2. Rendre compte (facultatif)
call progress '{"progress": 50, "message": "à moitié"}'
call logs '{"entries": [{"level": "info", "message": "Envoi en cours"}]}'

# 3. Terminer : la sortie, ou l'erreur
call complete '{"output": {"sent": true}}'
call fail '{"error": "SMTP injoignable"}'`;

const httpStop = `curl -sX DELETE "$MABOULANGERIE_URL/api/registry/instances/<instance_id>" -H "X-API-Key: $KEY"`;

const usageList = `export MABOULANGERIE_URL=https://maboulangerie.example.com
export MBC=mbc_...   # une clé d'API (page « Clés d'API »)

# Les services que vous pouvez utiliser, avec le contrat de leurs tâches
curl -s "$MABOULANGERIE_URL/api/services/mine" -H "X-API-Key: $MBC"`;

const usageRun = `# Lancer la tâche "ocr" du service d'id $SERVICE_ID
curl -sX POST "$MABOULANGERIE_URL/api/services/$SERVICE_ID/tasks/ocr" \\
  -H "X-API-Key: $MBC" -H "Content-Type: application/json" \\
  -d '{"input": {"s3_key": "pages/1.jpg"}, "params": {"threshold": 0.5}}'
# 202 -> {"id": "3f6c1f0e-...", "status": "pending", ...}

# Suivre la tâche, jusqu'à "succeeded" ou "failed"
curl -s "$MABOULANGERIE_URL/api/tasks/3f6c1f0e-..." -H "X-API-Key: $MBC"
# -> {"status": "succeeded", "progress": 100, "output": {...}, "error": null, ...}

# Ses journaux
curl -s "$MABOULANGERIE_URL/api/tasks/3f6c1f0e-.../logs" -H "X-API-Key: $MBC"`;

const usageSdk = `# MABOULANGERIE_URL=...  MABOULANGERIE_CLIENT_API_KEY=mbc_...
from maboulangerie_sdk.client import MaboulangerieClient

with MaboulangerieClient() as client:
    result = client.run("OCR", "ocr", {"s3_key": "pages/1.jpg"}, {"threshold": 0.5})
    print(result["pages"])`;

const usageMcp = `claude mcp add --transport http maboulangerie https://maboulangerie.example.com/mcp \\
  --header "Authorization: Bearer mbc_..."`;
</script>

<template>
  <div class="fr-container fr-my-4w tutorials">
    <h1>Tutoriels</h1>
    <p class="fr-text--lead">
      Ajouter un worker à Maboulangerie, et utiliser les tâches des services.
    </p>

    <nav class="fr-summary" role="navigation" aria-labelledby="tutorials-summary-title">
      <h2 id="tutorials-summary-title" class="fr-summary__title">Sommaire</h2>
      <ol class="fr-summary__list">
        <li v-for="section in sections" :key="section.id">
          <a class="fr-summary__link" :href="`#${section.id}`">{{ section.label }}</a>
        </li>
      </ol>
    </nav>

    <section id="principe" class="fr-mt-6w">
      <h2>Comment ça marche</h2>
      <ul>
        <li>
          Un <strong>service</strong> (OCR, Mail...) exécute une ou plusieurs <strong>tâches</strong>,
          chacune avec son contrat : un JSON Schema pour l'entrée (<code>input</code>), les
          paramètres (<code>params</code>) et la sortie (<code>output</code>).
        </li>
        <li>
          Un <strong>worker</strong> est une instance d'un service. Il s'enregistre auprès du
          backend, qui crée le service la première fois, puis envoie un <em>heartbeat</em> toutes
          les 30 secondes. Une instance est vivante tant que son dernier heartbeat a moins de
          90 secondes.
        </li>
        <li>
          Un service <strong>possède sa queue</strong> : tous ses workers consomment la même, et
          deux services ne partagent jamais la leur.
        </li>
        <li>
          Quand on lance une tâche, le backend met son <strong>id</strong> dans la queue. Le
          worker demande les données au backend, exécute, puis rend compte. Les données ne
          passent jamais par le broker.
        </li>
      </ul>
      <p>
        Deux clés à ne pas confondre : la <strong>clé de worker</strong> <code>mbk_…</code> (pour
        qu'un worker s'enregistre) et la <strong>clé d'API</strong> <code>mbc_…</code> (pour
        utiliser les services).
      </p>
    </section>

    <section id="worker-sdk" class="fr-mt-6w">
      <h2>Ajouter un worker avec le SDK</h2>
      <p>
        Le SDK (<code>maboulangerie-sdk</code>) fait l'enregistrement, le heartbeat et le dialogue
        avec le backend. Il ne lève jamais d'exception dans le worker : un backend injoignable ou
        une clé refusée sont journalisés et retentés.
      </p>

      <h3 class="fr-h5">1. Créer une clé de worker</h3>
      <p>
        Dans <strong>Administration &gt; Clés de worker</strong> (réservé aux administrateurs).
        La clé n'est affichée qu'une fois. Elle peut être limitée à un nom de service, ou valoir
        pour n'importe lequel.
      </p>

      <h3 class="fr-h5">2. Configurer le worker</h3>
      <CodeBlock label="Variables d'environnement" :code="workerEnv" />

      <h3 class="fr-h5">3. Écrire le worker</h3>
      <p>Avec <strong>Celery</strong> :</p>
      <CodeBlock label="Python" :code="celeryWorker" />
      <CodeBlock label="Shell" :code="celeryRun" />
      <p>
        Sans Celery, avec un service de type <strong>simple</strong> (une queue RabbitMQ, même
        principe) :
      </p>
      <CodeBlock label="Shell" :code="simpleInstall" />
      <CodeBlock label="Python" :code="simpleWorker" />

      <h3 class="fr-h5">4. Les règles à connaître</h3>
      <ul>
        <li>
          Le <strong>premier</strong> worker qui déclare une tâche fixe son contrat : un contrat
          différent est refusé (409). Un administrateur peut retirer le contrat d'une tâche pour
          en déclarer un nouveau.
        </li>
        <li>
          La valeur retournée est la sortie. Si elle ne respecte pas <code>output_schema</code>,
          la tâche échoue. Une exception fait aussi échouer la tâche, avec son message.
        </li>
        <li>
          Le worker doit consommer la queue qu'il déclare (<code>queue=</code>), et un service
          garde le type (<code>celery</code> ou <code>simple</code>) avec lequel il s'est
          enregistré.
        </li>
        <li>
          Les logs et la progression sont envoyés « au mieux » : un souci réseau ne fait jamais
          échouer le travail.
        </li>
      </ul>

      <h3 class="fr-h5">5. Vérifier</h3>
      <p>
        Dans les logs du worker : <code>Registered as instance … of service OCR</code>. Dans
        <strong>Administration &gt; Services</strong> : le service apparaît avec une instance
        vivante. Si les logs disent <code>Backend refused the registration (HTTP 401)</code>, la
        clé de worker est absente, inconnue ou révoquée.
      </p>
    </section>

    <section id="worker-http" class="fr-mt-6w">
      <h2>Ajouter un worker sans le SDK</h2>
      <p>
        Le SDK n'est qu'un client de l'API du backend : n'importe quel langage peut faire pareil.
        Chaque appel porte la clé de worker dans l'en-tête <code>X-API-Key</code>.
      </p>

      <h3 class="fr-h5">1. S'enregistrer</h3>
      <p>
        <code>POST /api/registry/register</code> déclare le service, sa queue, son type et ses
        tâches avec leur contrat. Le backend répond avec l'<code>instance_id</code> de ce worker.
      </p>
      <CodeBlock label="Shell" :code="httpRegister" />

      <h3 class="fr-h5">2. Envoyer un heartbeat</h3>
      <p>
        Toutes les <code>heartbeat_interval_seconds</code> (30 s). Sans nouvelle pendant 90 s,
        l'instance est « muette » ; au bout de 15 minutes, elle est oubliée.
      </p>
      <CodeBlock label="Shell" :code="httpHeartbeat" />

      <h3 class="fr-h5">3. Recevoir les tâches</h3>
      <p>
        Le worker consomme la queue du service. Le message ne contient que l'id de la tâche :
      </p>
      <CodeBlock label="Messages" :code="httpMessage" />

      <h3 class="fr-h5">4. Exécuter la tâche</h3>
      <p>
        Le worker prend la tâche, rend compte, puis la termine. La sortie envoyée à
        <code>complete</code> doit respecter <code>output_schema</code> : sinon la tâche échoue et
        le backend répond 422. Une tâche déjà terminée répond 409.
      </p>
      <CodeBlock label="Shell" :code="httpTask" />

      <h3 class="fr-h5">5. S'arrêter proprement</h3>
      <CodeBlock label="Shell" :code="httpStop" />
    </section>

    <section id="utiliser-taches" class="fr-mt-6w">
      <h2>Utiliser les tâches</h2>
      <p>
        Pour lancer une tâche, il faut une <strong>clé d'API</strong> <code>mbc_…</code>, créée
        dans la page <strong>Clés d'API</strong> (la vôtre) ou dans la fenêtre d'un groupe (celle
        du groupe). Vous ne voyez que les services que vos groupes ont le droit d'utiliser.
      </p>

      <h3 class="fr-h5">1. Trouver le service et le contrat de ses tâches</h3>
      <CodeBlock label="Shell" :code="usageList" />

      <h3 class="fr-h5">2. Lancer une tâche et suivre son résultat</h3>
      <p>
        La tâche est créée et rendue tout de suite (202), puis exécutée en arrière-plan. Son
        statut passe de <code>pending</code> à <code>running</code>, puis à
        <code>succeeded</code> ou <code>failed</code>.
      </p>
      <CodeBlock label="Shell" :code="usageRun" />

      <h3 class="fr-h5">3. Avec le SDK Python</h3>
      <p>
        <code>run</code> crée la tâche puis attend son résultat. Les erreurs se distinguent par
        leur type (<code>TaskFailedError</code>, <code>TaskTimeoutError</code>,
        <code>InvalidInputError</code>...).
      </p>
      <CodeBlock label="Python" :code="usageSdk" />

      <h3 class="fr-h5">4. Depuis un agent (MCP)</h3>
      <p>
        Le backend expose un serveur MCP sur <code>/mcp</code> : un agent y cherche les services
        et lance des tâches, avec les mêmes droits et les mêmes limites que vous.
      </p>
      <CodeBlock label="Shell" :code="usageMcp" />

      <h3 class="fr-h5">5. Si ça ne marche pas</h3>
      <table class="tutorials__table">
        <thead>
          <tr>
            <th scope="col">Code</th>
            <th scope="col">Cause</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>401</td>
            <td>Clé absente, inconnue ou révoquée.</td>
          </tr>
          <tr>
            <td>404</td>
            <td>Service, tâche ou id inconnu, ou que vous n'avez pas le droit d'utiliser.</td>
          </tr>
          <tr>
            <td>409</td>
            <td>Aucun worker n'est enregistré pour ce service.</td>
          </tr>
          <tr>
            <td>422</td>
            <td>L'entrée ou les paramètres ne respectent pas le contrat de la tâche.</td>
          </tr>
          <tr>
            <td>429</td>
            <td>Limite de débit du groupe ou de votre compte atteinte.</td>
          </tr>
          <tr>
            <td>503</td>
            <td>La queue est indisponible : la tâche est marquée en échec.</td>
          </tr>
        </tbody>
      </table>
      <p class="fr-text--sm fr-text-mention--grey fr-mt-2w">
        Une tâche déjà créée n'est jamais relancée automatiquement : en cas d'échec, c'est à
        l'appelant de décider.
      </p>
    </section>
  </div>
</template>

<style scoped>
.tutorials__table {
  border-collapse: collapse;
  width: 100%;
  max-width: 48rem;
}

.tutorials__table th,
.tutorials__table td {
  text-align: left;
  padding: 0.5rem 0.75rem;
  border-bottom: 1px solid var(--border-default-grey);
}

.tutorials__table th {
  font-weight: 600;
}
</style>
