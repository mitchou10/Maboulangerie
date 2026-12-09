# maboulangerie

![Version: 0.24.0](https://img.shields.io/badge/Version-0.24.0-informational?style=flat-square) ![Type: application](https://img.shields.io/badge/Type-application-informational?style=flat-square) ![AppVersion: 0.27.0](https://img.shields.io/badge/AppVersion-0.27.0-informational?style=flat-square)

A Helm chart to deploy maboulangerie (frontend, backend and the OCR, pages, layout, entities, anonymiser, spreadsheet, tables, vlm, stt, tts, corners and prompt-guard workers).

## Requirements

Kubernetes: `>=1.25.0-0`

| Repository | Name | Version |
|------------|------|---------|
| https://cloudnative-pg.github.io/charts | cnpg(cluster) | 0.9.0 |
| oci://registry-1.docker.io/cloudpirates | redis(redis) | 0.42.1 |
Chart Helm de Maboulangerie : le **frontend**, le **backend**, le **worker OCR**, le **worker pages**, le **worker layout**, le **worker entities**, le **worker anonymiser**, le **worker spreadsheet**, le **worker tables**, le **worker vlm**, le **worker stt**, le **worker tts** le **worker corners** et le **worker prompt guard** (désactivés par défaut), avec Redis (broker des
workers) en dépendance. Même structure que le chart `millefeuille` de dig-dig-doc : un bloc de values par composant
(`frontend`, `backend`, `worker_ocr`, `worker_pages`, `worker_layout`, `worker_entities`, `worker_anonymiser`, `worker_spreadsheet`, `worker_tables`, `worker_vlm`, `worker_stt`, `worker_tts`, `worker_corners`, `worker_prompt_guard`), `jobs` pour la migration Alembic (hook `pre-install` / `pre-upgrade`), `global` pour ce qui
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
| Worker pages : `MABOULANGERIE_API_KEY`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | `worker_pages.envSecret` ; `S3_BUCKET` et `S3_ENDPOINT_URL` dans `worker_pages.envCm`, puis `worker_pages.enabled: true` |
| Worker layout : `MABOULANGERIE_API_KEY`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | `worker_layout.envSecret` ; `S3_BUCKET` et `S3_ENDPOINT_URL` dans `worker_layout.envCm`, puis `worker_layout.enabled: true` |
| Worker entities : `MABOULANGERIE_API_KEY` | `worker_entities.envSecret`, puis `worker_entities.enabled: true` |
| Worker anonymiser : `MABOULANGERIE_API_KEY`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | `worker_anonymiser.envSecret` ; `S3_BUCKET` et `S3_ENDPOINT_URL` dans `worker_anonymiser.envCm`, puis `worker_anonymiser.enabled: true` |
| Worker spreadsheet : `MABOULANGERIE_API_KEY`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | `worker_spreadsheet.envSecret` ; `S3_BUCKET` et `S3_ENDPOINT_URL` dans `worker_spreadsheet.envCm`, puis `worker_spreadsheet.enabled: true` |
| Worker tables : `MABOULANGERIE_API_KEY`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | `worker_tables.envSecret` ; `S3_BUCKET` et `S3_ENDPOINT_URL` dans `worker_tables.envCm`, puis `worker_tables.enabled: true` |
| Worker vlm : `MABOULANGERIE_API_KEY`, `OPENAI_API_KEY`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | `worker_vlm.envSecret` ; `VLM_MODEL`, `OPENAI_BASE_URL`, `S3_BUCKET` et `S3_ENDPOINT_URL` dans `worker_vlm.envCm`, puis `worker_vlm.enabled: true` |
| Worker stt : `MABOULANGERIE_API_KEY`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | `worker_stt.envSecret` ; `S3_BUCKET` et `S3_ENDPOINT_URL` dans `worker_stt.envCm`, puis `worker_stt.enabled: true` |
| Worker tts : `MABOULANGERIE_API_KEY`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | `worker_tts.envSecret` ; `S3_BUCKET` et `S3_ENDPOINT_URL` dans `worker_tts.envCm` (le bucket où le worker écrit l'audio), puis `worker_tts.enabled: true` |
| Worker corners : `MABOULANGERIE_API_KEY`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | `worker_corners.envSecret` ; `S3_BUCKET` et `S3_ENDPOINT_URL` dans `worker_corners.envCm`, puis `worker_corners.enabled: true` |
| Worker prompt guard : `MABOULANGERIE_API_KEY` (pas de S3) | `worker_prompt_guard.envSecret`, puis `worker_prompt_guard.enabled: true` |
| Worker OCR : `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` ; `S3_BUCKET` et `S3_ENDPOINT_URL` (le S3 qui contient les images à lire) | `worker_ocr.envSecret` / `worker_ocr.envCm` |

Postgres n'est pas fourni par défaut : pointer `DATABASE_URL` vers une base existante, ou activer `cnpg` (CloudNativePG).
Redis est activé (`redis.enabled`) et joignable à `maboulangerie-redis:6379`, adresse déjà utilisée par défaut pour
`REDIS_URL` et `CELERY_BROKER_URL`.

## Publication

La CI (`lint-helm`) lint le chart avec chart-testing (`ct.yaml`). À chaque release, le CD (`bump-chart`) monte `version` et
`appVersion` de `Chart.yaml`, puis `release-chart` pousse le chart dans GHCR (OCI).

## Values

### General

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| commonLabels | object | `{}` | Add labels to all the deployed resources |
| cronjobs | object | `{}` | Map of CronJobs to create (e.g. periodic archiving, cleanup, reports...). Each key is used as the cronjob name and as its `app.kubernetes.io/component` label. Every entry accepts the same fields as a `jobs` entry (see above, minus `hook`) plus the scheduling fields documented in the commented example below. |
| enabled | bool | `true` | Master switch for the whole chart. When `false`, every template renders nothing - use this to keep a release/namespace registered with a deployment system (e.g. an ArgoCD Application that always gets generated for every app/env combination) without actually deploying any resource into it. Note this does NOT cover subchart dependencies added via `Chart.yaml` (e.g. a bundled database/cache) - those still need their own `enabled: false` alongside this one. |
| extraObjects | object | `{}` | Map of extra specs to dynamically add to this chart. Each key is a unique, arbitrary name for the object (only used so `-f` values files/overrides can add, override or remove a single entry by key instead of the whole list - lists don't merge across values files in Helm). |
| fullnameOverride | string | `""` | String to fully override the default application name. |
| jobs | object | `{"migration":{"activeDeadlineSeconds":null,"affinity":{},"args":["alembic","upgrade","head"],"backoffLimit":3,"command":[],"completions":null,"env":{},"envCm":{},"envFrom":[],"envSecret":{},"extraContainers":[],"extraVolumeMounts":[],"extraVolumes":[],"hook":{"deletePolicy":"before-hook-creation,hook-succeeded","enabled":true,"types":["pre-install","pre-upgrade"],"weight":0},"hostAliases":[],"image":{"digest":"","pullPolicy":"IfNotPresent","registry":"ghcr.io","repository":"mitchou10/maboulangerie/backend","tag":""},"imagePullSecrets":[],"initContainers":[],"nodeSelector":{},"parallelism":1,"podAnnotations":{},"podLabels":{},"podSecurityContext":{"fsGroup":1000,"fsGroupChangePolicy":"OnRootMismatch","runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000,"seccompProfile":{"type":"RuntimeDefault"}},"resources":{"limits":{"cpu":"500m","memory":"512Mi"},"requests":{"cpu":"100m","memory":"128Mi"}},"restartPolicy":"Never","securityContext":{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]},"privileged":false,"readOnlyRootFilesystem":true,"runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000},"serviceAccount":{"annotations":{},"automountServiceAccountToken":false,"create":false,"enabled":false,"name":""},"tolerations":[],"ttlSecondsAfterFinished":300,"volumeMounts":[{"mountPath":"/tmp","name":"tmp"}],"volumes":[{"emptyDir":{},"name":"tmp"}]}}` | Map of Jobs to create (e.g. one-off DB migrations, data seeding, archiving...). Each key is used as the job name and as its `app.kubernetes.io/component` label. Every entry accepts the fields documented in the commented example below. |
| keda | object | `{"enabled":true}` | KEDA support. Set `enabled: false` on platforms where the KEDA CRDs (keda.sh/v1alpha1) are not installed: no ScaledObject/TriggerAuthentication is rendered and the workers use their `replicaCount` instead. |
| nameOverride | string | `""` | Provide a name in place of the default application name. |

### Global

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| global.env | object | `{}` | Map or array of environment variables to inject into all containers (`valueFrom` supported). |
| global.envCm | object | `{}` | Map of environment variables to inject into a configmap loaded by all containers (`valueFrom` not supported). |
| global.envFrom | list | `[]` | List or map of `configMapRef`/`secretRef` entries to load into every container's `envFrom` (merged with each component's own `envFrom`, global entries first). |
| global.envSecret | object | `{}` | Map of environment variables to inject into a secret loaded by all containers (`valueFrom` not supported). |
| global.httpRoute.annotations | object | `{}` | Additional HTTPRoute annotations. |
| global.httpRoute.enabled | bool | `false` | Whether or not the chart-level HTTPRoute should be enabled. |
| global.httpRoute.hostnames | list | `[]` | Hostnames for the HTTPRoute to match. |
| global.httpRoute.labels | object | `{}` | Additional HTTPRoute labels. |
| global.httpRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the HTTPRoute to. |
| global.httpRoute.rules | list | `[]` | Routing rules for the HTTPRoute. Required when `enabled` is true, and every `backendRefs` entry must carry a `name`. |
| global.imageProject | string | `""` | Registry project prepended to every image `repository` (same behaviour as `projectName`, which it overrides for images only). Lets the image project differ from `projectName` (Vault mount, paths...). Empty: `projectName` is used. |
| global.imagePullSecrets | list | `[]` | Image credentials applied to every component in addition to any component-specific `imagePullSecrets`. |
| global.imageRegistry | string | `""` | Global Docker image registry |
| global.ingress.annotations | object | `{}` | Additional ingress annotations. |
| global.ingress.className | string | `""` | Defines which ingress controller will implement the resource. |
| global.ingress.enabled | bool | `false` | Whether or not the chart-level ingress should be enabled. |
| global.ingress.hosts | list | `[]` | Hosts and paths served by the chart-level ingress. Each path's `backend.serviceName` is required (see above); `backend.portNumber` defaults to 80. |
| global.ingress.labels | object | `{}` | Additional ingress labels. |
| global.ingress.tls | list | `[]` | TLS configuration for the chart-level ingress. |
| global.openshift.enabled | bool | `false` | OpenShift / restricted SCC compatibility. When `true`, `runAsUser`, `runAsGroup`, `fsGroup` and `fsGroupChangePolicy` are removed from every pod/container/init container security context so the platform assigns the UID/GID from the namespace range (`restricted-v2` rejects fixed values such as 1000). `runAsNonRoot`, dropped capabilities and seccomp stay. Images must run under an arbitrary UID (group 0 owning the writable paths). Does not touch the bundled subcharts (redis, cnpg). |
| global.projectName | string | `""` | Project (e.g. a Harbor project) prepended to the `repository` of every image: set it once here and write `repository: "maboulangerie-backend"` instead of `"<project>/maboulangerie-backend"` in each component. Empty (default): repositories are used as written. A repository that already starts with `<projectName>/` is not prefixed twice. |

### Backend

#### General

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| backend.affinity | object | `{}` | Affinity used for app pod. |
| backend.args | list | `[]` | Backend container command args. |
| backend.automountServiceAccountToken | bool | `false` | Mount the ServiceAccount token into the app pods. Defaults to false so a compromised container holds no API credentials; the API server does not need the token unless the app actually talks to the Kubernetes API. Applied at pod level so it holds even when `serviceAccount.name` points at an SA that automounts. |
| backend.command | list | `[]` | Backend container command. |
| backend.containerPort | int | `8000` | Backend container port number. Set to `null`/`0` (and disable `service`/probes) for components that don't listen on any port (e.g. a queue consumer). |
| backend.containerPortName | string | `"http"` | Backend container port name. |
| backend.deploymentType | string | `"Deployment"` | Workload kind to deploy the app as. One of "Deployment", "StatefulSet" or "DaemonSet" (validated at render time - an unknown value fails instead of producing a release with no workload). Use the top-level `jobs` / `cronjobs` maps for one-off or scheduled workloads. Some values only apply to certain kinds: `replicaCount`/`autoscaling` and `strategy` are Deployment-only (`autoscaling` also works on a StatefulSet), `volumeClaims`/`extraVolumeClaims` are StatefulSet-only, and `updateStrategy` covers StatefulSet and DaemonSet. |
| backend.dnsConfig | object | `{}` | Pod DNS configuration, merged with `dnsPolicy` by the kubelet. |
| backend.dnsPolicy | string | `""` (`ClusterFirstWithHostNet` when `hostNetwork` is true) | Pod DNS policy. Left empty, it defaults to `ClusterFirstWithHostNet` when `hostNetwork` is true (otherwise a hostNetwork pod silently stops resolving cluster DNS) and to the Kubernetes default `ClusterFirst` when it isn't. |
| backend.enableServiceLinks | bool | `false` | Inject the legacy `{SVC}_SERVICE_HOST`/`_PORT` environment variables for every Service in the namespace. Defaults to false: the variables are rarely used, leak the namespace's topology into every container, and can collide with the app's own configuration. Set to true only for an app that genuinely reads them. |
| backend.env | object | `{}` | Map or array of environment variables to inject into the app container (`valueFrom` supported). |
| backend.envCm | object | `{"CELERY_BROKER_URL":"redis://maboulangerie-redis:6379/0","REDIS_URL":"redis://maboulangerie-redis:6379/0","SESSION_COOKIE_SECURE":"true"}` | Map of environment variables to inject into a configmap loaded by the app container (`valueFrom` not supported). |
| backend.envFrom | list | `[]` | Backend container env variables loaded from configmap or secret reference. List or map (merged with `global.envFrom` above, global entries first); see `global.envFrom` for both forms. |
| backend.envSecret | object | `{}` | Map of environment variables to inject into a secret loaded by the app container (`valueFrom` not supported). Values placed here are stored in plain text in the values file AND in the Helm release secret, so use it for non-sensitive-but-secret-shaped config only. For real credentials prefer referencing a Secret you manage elsewhere via `envFrom`, or have an operator materialise it (see the `VaultStaticSecret` example under `extraObjects`). |
| backend.extraContainers | list | `[]` | Extra containers to add to the app pod as sidecars. |
| backend.extraPorts | list | `[]` | Backend extra container ports. |
| backend.extraVolumeClaims | list | `[]` | Additional volumeClaims to add, concatenated with `volumeClaims` above at render time. |
| backend.extraVolumeMounts | list | `[]` | Additional volumeMounts to add, concatenated with `volumeMounts` above at render time. |
| backend.extraVolumes | list | `[]` | Additional volumes to add, concatenated with `volumes` above at render time (e.g. to mount a cert or config from a values override without repeating the chart's own volumes). |
| backend.hostAliases | list | `[]` | Host aliases that will be injected at pod-level into /etc/hosts. |
| backend.hostNetwork | bool | `false` | Share the host network namespace. Container ports then bind directly on the node, so they must not collide with anything else running there. |
| backend.hostPID | bool | `false` | Share the host PID namespace (lets the container see and signal host processes). |
| backend.imagePullSecrets | list | `[]` | Image credentials configuration. |
| backend.initContainers | list | `[]` | Init containers to add to the app pod. |
| backend.nodeSelector | object | `{}` | Default node selector for app. |
| backend.podAnnotations | object | `{}` | Annotations for the app deployed pods. |
| backend.podLabels | object | `{}` | Labels for the app deployed pods. |
| backend.podSecurityContext | object | `{"fsGroup":1000,"fsGroupChangePolicy":"OnRootMismatch","runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000,"seccompProfile":{"type":"RuntimeDefault"}}` | Pod-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard. Rendered via `toYaml`, so any `PodSecurityContext` field is accepted. Adjust the UID/GID to whatever your image actually ships with - `runAsNonRoot` makes the kubelet refuse to start a container that would run as root, which is the intended failure mode rather than something to switch off. Set to `null` to omit the block entirely. |
| backend.priorityClassName | string | `""` | PriorityClass to schedule the pods with (e.g. `system-node-critical` for a node agent that must not be evicted under pressure). |
| backend.replicaCount | int | `1` | The number of application controller pods to run. Ignored when `deploymentType` is "DaemonSet" (one pod per node) or when `autoscaling.enabled` is true. |
| backend.revisionHistoryLimit | int | `10` | Revision history limit for the app. |
| backend.securityContext | object | `{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]},"privileged":false,"readOnlyRootFilesystem":true,"runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000}` | Container-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard: no privilege escalation, no capabilities, immutable root filesystem. Rendered via `toYaml`, so any `SecurityContext` field is accepted. Note `readOnlyRootFilesystem` requires the app to write only to mounted volumes - the default `volumes`/`volumeMounts` below provide an `emptyDir` on /tmp for that reason. Set to `null` to omit the block entirely. |
| backend.terminationGracePeriodSeconds | int | `null` (Kubernetes default of 30) | Grace period, in seconds, given to the pod to shut down cleanly before it is killed. |
| backend.tolerations | list | `[]` | Default tolerations for app. |
| backend.topologySpreadConstraints | list | `[]` | Topology spread constraints used to spread the pods across failure domains. |
| backend.updateStrategy | object | `{}` | Update strategy applied when `deploymentType` is "StatefulSet" or "DaemonSet" (ignored for a Deployment, which uses `strategy` above). Rendered verbatim via `toYaml`, so it takes the native `StatefulSetUpdateStrategy`/`DaemonSetUpdateStrategy` shape of the selected kind; left empty, Kubernetes applies its own default (`RollingUpdate` for both). |
| backend.volumeClaims | list | `[]` | List of volumeClaims to add, rendered as the StatefulSet's `volumeClaimTemplates`. Requires `deploymentType: "StatefulSet"` - setting it on a Deployment or DaemonSet fails at render time rather than being silently dropped (use `volumes`/`extraVolumes` there instead). |
| backend.volumeMounts | list | `[{"mountPath":"/tmp","name":"tmp"}]` | List of mounts to add (normally used with `volumes` or `volumeClaims`). Prefer this for mounts the chart itself always needs; use `extraVolumeMounts` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to the `/tmp` mount backing the hardened `readOnlyRootFilesystem` default (see `volumes` above). |
| backend.volumes | list | `[{"emptyDir":{},"name":"tmp"}]` | List of volumes to add. Prefer this for volumes the chart itself always needs (e.g. security-hardening `emptyDir`s); use `extraVolumes` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to a `/tmp` `emptyDir`, which is what makes the default `securityContext.readOnlyRootFilesystem: true` usable - drop it only if you also relax that. Helm replaces lists wholesale rather than merging them, so overriding this key means restating the entries you want to keep. |

#### Autoscaling

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| backend.autoscaling.enabled | bool | `false` | Enable Horizontal Pod Autoscaler for the app. |
| backend.autoscaling.maxReplicas | int | `3` | Maximum number of replicas for the app. |
| backend.autoscaling.minReplicas | int | `1` | Minimum number of replicas for the app. |
| backend.autoscaling.targetCPUUtilizationPercentage | int | `80` | Average CPU utilization percentage for the app. |
| backend.autoscaling.targetMemoryUtilizationPercentage | int | `80` | Average memory utilization percentage for the app. |

#### GrpcRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| backend.grpcRoute.annotations | object | `{}` | Additional GRPCRoute annotations. |
| backend.grpcRoute.enabled | bool | `false` | Enable a GRPCRoute resource for this service. |
| backend.grpcRoute.hostnames | list | `[]` | Hostnames for the GRPCRoute to match. |
| backend.grpcRoute.labels | object | `{}` | Additional GRPCRoute labels. |
| backend.grpcRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the GRPCRoute to. |
| backend.grpcRoute.rules | list | `[]` | Routing rules for the GRPCRoute. |

#### HttpRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| backend.httpRoute.annotations | object | `{}` | Additional HTTPRoute annotations. |
| backend.httpRoute.enabled | bool | `false` | Enable an HTTPRoute resource for this service. |
| backend.httpRoute.hostnames | list | `[]` | Hostnames for the HTTPRoute to match. |
| backend.httpRoute.labels | object | `{}` | Additional HTTPRoute labels. |
| backend.httpRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the HTTPRoute to. |
| backend.httpRoute.rules | list | `[]` | Routing rules for the HTTPRoute. |

#### Image

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| backend.image.digest | string | `""` | Image digest (`sha256:...`). When set it takes precedence over `tag`, pinning the exact image content so the same release can never resolve to a different build - preferred over a mutable tag for anything you deploy to production. |
| backend.image.pullPolicy | string | `"IfNotPresent"` | Image pull policy for the app. |
| backend.image.registry | string | `"ghcr.io"` | Registry to use for the app. |
| backend.image.repository | string | `"mitchou10/maboulangerie/backend"` | Repository to use for the app. |
| backend.image.tag | string | `""` | Tag to use for the app. Overrides the image tag whose default is the chart appVersion. |

#### Ingress

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| backend.ingress.annotations | object | `{}` | Additional ingress annotations. |
| backend.ingress.className | string | `""` | Defines which ingress controller will implement the resource. |
| backend.ingress.enabled | bool | `false` | Whether or not ingress should be enabled. |
| backend.ingress.hosts[0].name | string | `"domain.local"` | Name of the host record. |
| backend.ingress.hosts[0].paths | list | `[{"backend":{"portNumber":null,"serviceName":""},"path":"/health","pathType":"Prefix"}]` | Paths of the host record to manage routing (avoids repeating the same host for multiple paths/backends). |
| backend.ingress.hosts[0].paths[0].backend.portNumber | string | `nil` | Port used by the backend service linked to the path (leave null to use the app service port). |
| backend.ingress.hosts[0].paths[0].backend.serviceName | string | `""` | Name of the backend service linked to the path (leave empty to use the app service). |
| backend.ingress.hosts[0].paths[0].path | string | `"/health"` | Path of the host record to manage routing. |
| backend.ingress.hosts[0].paths[0].pathType | string | `"Prefix"` | Path type of the host record. |
| backend.ingress.labels | object | `{}` | Additional ingress labels. |
| backend.ingress.tls | list | `[]` | Enable TLS configuration. |

#### Metrics

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| backend.metrics.enabled | bool | `false` | Deploy metrics service. |
| backend.metrics.service.annotations | object | `{}` | Metrics service annotations. |
| backend.metrics.service.labels | object | `{}` | Metrics service labels. |
| backend.metrics.service.port | int | `9000` | Metrics service port. |
| backend.metrics.service.portName | string | `"metrics"` | Metrics service port name. |
| backend.metrics.service.targetPort | int | `9000` | Metrics service target port. |
| backend.metrics.service.type | string | `"ClusterIP"` | Type of metrics service to create. |
| backend.metrics.serviceMonitor.annotations | object | `{}` | Prometheus ServiceMonitor annotations. |
| backend.metrics.serviceMonitor.enabled | bool | `false` | Enable a prometheus ServiceMonitor. |
| backend.metrics.serviceMonitor.endpoints[0].basicAuth.password | string | `""` | The secret in the service monitor namespace that contains the password for authentication. |
| backend.metrics.serviceMonitor.endpoints[0].basicAuth.username | string | `""` | The secret in the service monitor namespace that contains the username for authentication. |
| backend.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.key | string | `""` | Secret key to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| backend.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.name | string | `""` | Secret name to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| backend.metrics.serviceMonitor.endpoints[0].honorLabels | bool | `false` | When true, honorLabels preserves the metric’s labels when they collide with the target’s labels. |
| backend.metrics.serviceMonitor.endpoints[0].interval | string | `"30s"` | Prometheus ServiceMonitor interval. |
| backend.metrics.serviceMonitor.endpoints[0].metricRelabelings | list | `[]` | Prometheus MetricRelabelConfigs to apply to samples before ingestion. |
| backend.metrics.serviceMonitor.endpoints[0].path | string | `"/metrics"` | Path used by the Prometheus ServiceMonitor to scrape metrics. |
| backend.metrics.serviceMonitor.endpoints[0].relabelings | list | `[]` | Prometheus RelabelConfigs to apply to samples before scraping. |
| backend.metrics.serviceMonitor.endpoints[0].scheme | string | `""` | Prometheus ServiceMonitor scheme. |
| backend.metrics.serviceMonitor.endpoints[0].scrapeTimeout | string | `"10s"` | Prometheus ServiceMonitor scrapeTimeout. If empty, Prometheus uses the global scrape timeout unless it is less than the target's scrape interval value in which the latter is used. |
| backend.metrics.serviceMonitor.endpoints[0].selector | object | `{}` | Prometheus ServiceMonitor selector. |
| backend.metrics.serviceMonitor.endpoints[0].tlsConfig | object | `{}` | Prometheus ServiceMonitor tlsConfig. |
| backend.metrics.serviceMonitor.labels | object | `{}` | Prometheus ServiceMonitor labels. |

#### NetworkPolicy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| backend.networkPolicy.annotations | object | `{}` | Annotations to be added to the app NetworkPolicy. |
| backend.networkPolicy.create | bool | `false` | Create NetworkPolicy object for the app. The policy always selects this component's pods only (via its selector labels), never the whole namespace. |
| backend.networkPolicy.egress | list | `[]` | Egress rules for the NetworkPolicy object. |
| backend.networkPolicy.ingress | list | `[]` | Ingress rules for the NetworkPolicy object. |
| backend.networkPolicy.labels | object | `{}` | Labels to be added to the app NetworkPolicy. |
| backend.networkPolicy.policyTypes | list | `["Ingress"]` | Policy types used in the NetworkPolicy object. |

#### Pdb

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| backend.pdb.annotations | object | `{}` | Annotations to be added to app pdb. |
| backend.pdb.enabled | bool | `false` | Deploy a PodDisruptionBudget for the app |
| backend.pdb.labels | object | `{}` | Labels to be added to app pdb. |
| backend.pdb.maxUnavailable | string | `""` | Number of pods that are unavailable after eviction as number or percentage (eg.: 50%). Has higher precedence over `backend.pdb.minAvailable`. |
| backend.pdb.minAvailable | string | `""` | Number of pods that are available after eviction as number or percentage (eg.: 50%). One of `minAvailable` / `maxUnavailable` must be set when `pdb.enabled` is true - a budget of 0 is the same as having no budget at all, so leaving both empty fails at render time. |

#### Probes

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| backend.probes.livenessProbe.failureThreshold | int | `3` | Minimum consecutive failures for the probe to be considered failed after having succeeded. |
| backend.probes.livenessProbe.initialDelaySeconds | int | `30` |  |
| backend.probes.livenessProbe.periodSeconds | int | `30` | How often (in seconds) to perform the probe. |
| backend.probes.livenessProbe.successThreshold | int | `1` | Minimum consecutive successes for the probe to be considered successful after having failed. |
| backend.probes.livenessProbe.tcpSocket.port | int | `8000` |  |
| backend.probes.livenessProbe.timeoutSeconds | int | `5` | Number of seconds after which the probe times out. |
| backend.probes.readinessProbe.failureThreshold | int | `2` | Minimum consecutive failures for the probe to be considered failed after having succeeded. |
| backend.probes.readinessProbe.httpGet.path | string | `"/health"` | Backend container healthcheck endpoint (readinessProbe is defined using `toYaml` so it is possible to override it completely). |
| backend.probes.readinessProbe.httpGet.port | int | `8000` | Port to use for healthcheck (defaults to container port). |
| backend.probes.readinessProbe.initialDelaySeconds | int | `10` | Number of seconds after the container has started before probe is initiated. |
| backend.probes.readinessProbe.periodSeconds | int | `10` | How often (in seconds) to perform the probe. |
| backend.probes.readinessProbe.successThreshold | int | `2` | Minimum consecutive successes for the probe to be considered successful after having failed. |
| backend.probes.readinessProbe.timeoutSeconds | int | `5` | Number of seconds after which the probe times out. |
| backend.probes.startupProbe.failureThreshold | int | `10` | Minimum consecutive failures for the probe to be considered failed after having succeeded. |
| backend.probes.startupProbe.httpGet.path | string | `"/health"` | Backend container healthcheck endpoint (startupProbe is defined using `toYaml` so it is possible to override it completely). |
| backend.probes.startupProbe.httpGet.port | int | `8000` | Port to use for healthcheck (defaults to container port). |
| backend.probes.startupProbe.initialDelaySeconds | int | `0` | Number of seconds after the container has started before probe is initiated. |
| backend.probes.startupProbe.periodSeconds | int | `10` | How often (in seconds) to perform the probe. |
| backend.probes.startupProbe.successThreshold | int | `1` | Minimum consecutive successes for the probe to be considered successful after having failed. |
| backend.probes.startupProbe.timeoutSeconds | int | `5` | Number of seconds after which the probe times out. |

#### Resources

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| backend.resources.limits.cpu | string | `"500m"` | CPU limit for the app. |
| backend.resources.limits.memory | string | `"2Gi"` | Memory limit for the app. |
| backend.resources.requests.cpu | string | `"100m"` | CPU request for the app. |
| backend.resources.requests.memory | string | `"256Mi"` | Memory request for the app. |

#### Service

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| backend.service.enabled | bool | `true` | Whether or not to create a Service for the app. Set to `false` for components that don't accept traffic (e.g. a queue consumer with no `containerPort`). |
| backend.service.extraPorts | list | `[]` | Extra service ports. |
| backend.service.nodePort | int | `null` (allocated by Kubernetes) | Port used when type is `NodePort` to expose the service on the given node port. Left empty, Kubernetes allocates one from the configured node-port range, which avoids two releases of this chart colliding on the same hardcoded port. |
| backend.service.port | int | `80` | Port used by the service. |
| backend.service.portName | string | `"http"` | Port name used by the service. |
| backend.service.protocol | string | `"TCP"` | Protocol used by the service. |
| backend.service.type | string | `"ClusterIP"` | Type of service to create for the app. |

#### ServiceAccount

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| backend.serviceAccount.annotations | object | `{}` | Annotations applied to created service account. |
| backend.serviceAccount.automountServiceAccountToken | bool | `false` | Should the service account access token be automount in the pod. |
| backend.serviceAccount.clusterRole.create | bool | `false` | Should the clusterRole be created. |
| backend.serviceAccount.clusterRole.rules | list | `[]` | ClusterRole rules associated with the service account. |
| backend.serviceAccount.create | bool | `false` | Create a service account. |
| backend.serviceAccount.enabled | bool | `false` | Enable the service account. |
| backend.serviceAccount.name | string | `""` | Service account name. |
| backend.serviceAccount.role.create | bool | `false` | Should the role be created. |
| backend.serviceAccount.role.rules | list | `[]` | Role rules associated with the service account. |

#### Strategy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| backend.strategy.rollingUpdate.maxSurge | int | `1` | The maximum number of pods that can be scheduled above the desired number of pods. |
| backend.strategy.rollingUpdate.maxUnavailable | int | `1` | The maximum number of pods that can be unavailable during the update process. |
| backend.strategy.type | string | `"RollingUpdate"` | Strategy type used to replace old Pods by new ones, can be `Recreate` or `RollingUpdate`. Only applied when `deploymentType` is "Deployment". |

### Cnpg

#### General

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| cnpg.enabled | bool | `false` |  |

### Frontend

#### General

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| frontend.affinity | object | `{}` | Affinity used for app pod. |
| frontend.args | list | `[]` | Frontend container command args. |
| frontend.automountServiceAccountToken | bool | `false` | Mount the ServiceAccount token into the app pods. Defaults to false so a compromised container holds no API credentials; the API server does not need the token unless the app actually talks to the Kubernetes API. Applied at pod level so it holds even when `serviceAccount.name` points at an SA that automounts. |
| frontend.command | list | `[]` | Frontend container command. |
| frontend.containerPort | int | `8080` | Frontend container port number. Set to `null`/`0` (and disable `service`/probes) for components that don't listen on any port (e.g. a queue consumer). |
| frontend.containerPortName | string | `"http"` | Frontend container port name. |
| frontend.deploymentType | string | `"Deployment"` | Workload kind to deploy the app as. One of "Deployment", "StatefulSet" or "DaemonSet" (validated at render time - an unknown value fails instead of producing a release with no workload). Use the top-level `jobs` / `cronjobs` maps for one-off or scheduled workloads. Some values only apply to certain kinds: `replicaCount`/`autoscaling` and `strategy` are Deployment-only (`autoscaling` also works on a StatefulSet), `volumeClaims`/`extraVolumeClaims` are StatefulSet-only, and `updateStrategy` covers StatefulSet and DaemonSet. |
| frontend.dnsConfig | object | `{}` | Pod DNS configuration, merged with `dnsPolicy` by the kubelet. |
| frontend.dnsPolicy | string | `""` (`ClusterFirstWithHostNet` when `hostNetwork` is true) | Pod DNS policy. Left empty, it defaults to `ClusterFirstWithHostNet` when `hostNetwork` is true (otherwise a hostNetwork pod silently stops resolving cluster DNS) and to the Kubernetes default `ClusterFirst` when it isn't. |
| frontend.enableServiceLinks | bool | `false` | Inject the legacy `{SVC}_SERVICE_HOST`/`_PORT` environment variables for every Service in the namespace. Defaults to false: the variables are rarely used, leak the namespace's topology into every container, and can collide with the app's own configuration. Set to true only for an app that genuinely reads them. |
| frontend.env | object | `{}` | Map or array of environment variables to inject into the app container (`valueFrom` supported). |
| frontend.envCm | object | `{}` | Map of environment variables to inject into a configmap loaded by the app container (`valueFrom` not supported). |
| frontend.envFrom | list | `[]` | Frontend container env variables loaded from configmap or secret reference. List or map (merged with `global.envFrom` above, global entries first); see `global.envFrom` for both forms. |
| frontend.envSecret | object | `{}` | Map of environment variables to inject into a secret loaded by the app container (`valueFrom` not supported). Values placed here are stored in plain text in the values file AND in the Helm release secret, so use it for non-sensitive-but-secret-shaped config only. For real credentials prefer referencing a Secret you manage elsewhere via `envFrom`, or have an operator materialise it (see the `VaultStaticSecret` example under `extraObjects`). |
| frontend.extraContainers | list | `[]` | Extra containers to add to the app pod as sidecars. |
| frontend.extraPorts | list | `[]` | Frontend extra container ports. |
| frontend.extraVolumeClaims | list | `[]` | Additional volumeClaims to add, concatenated with `volumeClaims` above at render time. |
| frontend.extraVolumeMounts | list | `[]` | Additional volumeMounts to add, concatenated with `volumeMounts` above at render time. |
| frontend.extraVolumes | list | `[]` | Additional volumes to add, concatenated with `volumes` above at render time (e.g. to mount a cert or config from a values override without repeating the chart's own volumes). |
| frontend.hostAliases | list | `[]` | Host aliases that will be injected at pod-level into /etc/hosts. |
| frontend.hostNetwork | bool | `false` | Share the host network namespace. Container ports then bind directly on the node, so they must not collide with anything else running there. |
| frontend.hostPID | bool | `false` | Share the host PID namespace (lets the container see and signal host processes). |
| frontend.imagePullSecrets | list | `[]` | Image credentials configuration. |
| frontend.initContainers | list | `[]` | Init containers to add to the app pod. |
| frontend.nodeSelector | object | `{}` | Default node selector for app. |
| frontend.podAnnotations | object | `{}` | Annotations for the app deployed pods. |
| frontend.podLabels | object | `{}` | Labels for the app deployed pods. |
| frontend.podSecurityContext | object | `{"fsGroup":1000,"fsGroupChangePolicy":"OnRootMismatch","runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000,"seccompProfile":{"type":"RuntimeDefault"}}` | Pod-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard. Rendered via `toYaml`, so any `PodSecurityContext` field is accepted. Adjust the UID/GID to whatever your image actually ships with - `runAsNonRoot` makes the kubelet refuse to start a container that would run as root, which is the intended failure mode rather than something to switch off. Set to `null` to omit the block entirely. |
| frontend.priorityClassName | string | `""` | PriorityClass to schedule the pods with (e.g. `system-node-critical` for a node agent that must not be evicted under pressure). |
| frontend.replicaCount | int | `1` | The number of application controller pods to run. Ignored when `deploymentType` is "DaemonSet" (one pod per node) or when `autoscaling.enabled` is true. |
| frontend.revisionHistoryLimit | int | `10` | Revision history limit for the app. |
| frontend.securityContext | object | `{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]},"privileged":false,"readOnlyRootFilesystem":true,"runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000}` | Container-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard: no privilege escalation, no capabilities, immutable root filesystem. Rendered via `toYaml`, so any `SecurityContext` field is accepted. Note `readOnlyRootFilesystem` requires the app to write only to mounted volumes - the default `volumes`/`volumeMounts` below provide an `emptyDir` on /tmp for that reason. Set to `null` to omit the block entirely. |
| frontend.terminationGracePeriodSeconds | int | `null` (Kubernetes default of 30) | Grace period, in seconds, given to the pod to shut down cleanly before it is killed. |
| frontend.tolerations | list | `[]` | Default tolerations for app. |
| frontend.topologySpreadConstraints | list | `[]` | Topology spread constraints used to spread the pods across failure domains. |
| frontend.updateStrategy | object | `{}` | Update strategy applied when `deploymentType` is "StatefulSet" or "DaemonSet" (ignored for a Deployment, which uses `strategy` above). Rendered verbatim via `toYaml`, so it takes the native `StatefulSetUpdateStrategy`/`DaemonSetUpdateStrategy` shape of the selected kind; left empty, Kubernetes applies its own default (`RollingUpdate` for both). |
| frontend.volumeClaims | list | `[]` | List of volumeClaims to add, rendered as the StatefulSet's `volumeClaimTemplates`. Requires `deploymentType: "StatefulSet"` - setting it on a Deployment or DaemonSet fails at render time rather than being silently dropped (use `volumes`/`extraVolumes` there instead). |
| frontend.volumeMounts | list | `[{"mountPath":"/tmp","name":"tmp"}]` | List of mounts to add (normally used with `volumes` or `volumeClaims`). Prefer this for mounts the chart itself always needs; use `extraVolumeMounts` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to the `/tmp` mount backing the hardened `readOnlyRootFilesystem` default (see `volumes` above). |
| frontend.volumes | list | `[{"emptyDir":{},"name":"tmp"}]` | List of volumes to add. Prefer this for volumes the chart itself always needs (e.g. security-hardening `emptyDir`s); use `extraVolumes` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to a `/tmp` `emptyDir`, which is what makes the default `securityContext.readOnlyRootFilesystem: true` usable - drop it only if you also relax that. Helm replaces lists wholesale rather than merging them, so overriding this key means restating the entries you want to keep. |

#### Autoscaling

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| frontend.autoscaling.enabled | bool | `false` | Enable Horizontal Pod Autoscaler for the app. |
| frontend.autoscaling.maxReplicas | int | `3` | Maximum number of replicas for the app. |
| frontend.autoscaling.minReplicas | int | `1` | Minimum number of replicas for the app. |
| frontend.autoscaling.targetCPUUtilizationPercentage | int | `80` | Average CPU utilization percentage for the app. |
| frontend.autoscaling.targetMemoryUtilizationPercentage | int | `80` | Average memory utilization percentage for the app. |

#### GrpcRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| frontend.grpcRoute.annotations | object | `{}` | Additional GRPCRoute annotations. |
| frontend.grpcRoute.enabled | bool | `false` | Enable a GRPCRoute resource for this service. |
| frontend.grpcRoute.hostnames | list | `[]` | Hostnames for the GRPCRoute to match. |
| frontend.grpcRoute.labels | object | `{}` | Additional GRPCRoute labels. |
| frontend.grpcRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the GRPCRoute to. |
| frontend.grpcRoute.rules | list | `[]` | Routing rules for the GRPCRoute. |

#### HttpRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| frontend.httpRoute.annotations | object | `{}` | Additional HTTPRoute annotations. |
| frontend.httpRoute.enabled | bool | `false` | Enable an HTTPRoute resource for this service. |
| frontend.httpRoute.hostnames | list | `[]` | Hostnames for the HTTPRoute to match. |
| frontend.httpRoute.labels | object | `{}` | Additional HTTPRoute labels. |
| frontend.httpRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the HTTPRoute to. |
| frontend.httpRoute.rules | list | `[]` | Routing rules for the HTTPRoute. |

#### Image

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| frontend.image.digest | string | `""` | Image digest (`sha256:...`). When set it takes precedence over `tag`, pinning the exact image content so the same release can never resolve to a different build - preferred over a mutable tag for anything you deploy to production. |
| frontend.image.pullPolicy | string | `"IfNotPresent"` | Image pull policy for the app. |
| frontend.image.registry | string | `"ghcr.io"` | Registry to use for the app. |
| frontend.image.repository | string | `"mitchou10/maboulangerie/frontend"` | Repository to use for the app. |
| frontend.image.tag | string | `""` | Tag to use for the app. Overrides the image tag whose default is the chart appVersion. |

#### Ingress

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| frontend.ingress.annotations | object | `{}` | Additional ingress annotations. |
| frontend.ingress.className | string | `""` | Defines which ingress controller will implement the resource. |
| frontend.ingress.enabled | bool | `false` | Whether or not ingress should be enabled. |
| frontend.ingress.hosts[0].name | string | `"domain.local"` | Name of the host record. |
| frontend.ingress.hosts[0].paths | list | `[{"backend":{"portNumber":null,"serviceName":""},"path":"/","pathType":"Prefix"}]` | Paths of the host record to manage routing (avoids repeating the same host for multiple paths/backends). |
| frontend.ingress.hosts[0].paths[0].backend.portNumber | string | `nil` | Port used by the backend service linked to the path (leave null to use the app service port). |
| frontend.ingress.hosts[0].paths[0].backend.serviceName | string | `""` | Name of the backend service linked to the path (leave empty to use the app service). |
| frontend.ingress.hosts[0].paths[0].path | string | `"/"` | Path of the host record to manage routing. |
| frontend.ingress.hosts[0].paths[0].pathType | string | `"Prefix"` | Path type of the host record. |
| frontend.ingress.labels | object | `{}` | Additional ingress labels. |
| frontend.ingress.tls | list | `[]` | Enable TLS configuration. |

#### Metrics

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| frontend.metrics.enabled | bool | `false` | Deploy metrics service. |
| frontend.metrics.service.annotations | object | `{}` | Metrics service annotations. |
| frontend.metrics.service.labels | object | `{}` | Metrics service labels. |
| frontend.metrics.service.port | int | `9000` | Metrics service port. |
| frontend.metrics.service.portName | string | `"metrics"` | Metrics service port name. |
| frontend.metrics.service.targetPort | int | `9000` | Metrics service target port. |
| frontend.metrics.service.type | string | `"ClusterIP"` | Type of metrics service to create. |
| frontend.metrics.serviceMonitor.annotations | object | `{}` | Prometheus ServiceMonitor annotations. |
| frontend.metrics.serviceMonitor.enabled | bool | `false` | Enable a prometheus ServiceMonitor. |
| frontend.metrics.serviceMonitor.endpoints[0].basicAuth.password | string | `""` | The secret in the service monitor namespace that contains the password for authentication. |
| frontend.metrics.serviceMonitor.endpoints[0].basicAuth.username | string | `""` | The secret in the service monitor namespace that contains the username for authentication. |
| frontend.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.key | string | `""` | Secret key to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| frontend.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.name | string | `""` | Secret name to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| frontend.metrics.serviceMonitor.endpoints[0].honorLabels | bool | `false` | When true, honorLabels preserves the metric’s labels when they collide with the target’s labels. |
| frontend.metrics.serviceMonitor.endpoints[0].interval | string | `"30s"` | Prometheus ServiceMonitor interval. |
| frontend.metrics.serviceMonitor.endpoints[0].metricRelabelings | list | `[]` | Prometheus MetricRelabelConfigs to apply to samples before ingestion. |
| frontend.metrics.serviceMonitor.endpoints[0].path | string | `"/metrics"` | Path used by the Prometheus ServiceMonitor to scrape metrics. |
| frontend.metrics.serviceMonitor.endpoints[0].relabelings | list | `[]` | Prometheus RelabelConfigs to apply to samples before scraping. |
| frontend.metrics.serviceMonitor.endpoints[0].scheme | string | `""` | Prometheus ServiceMonitor scheme. |
| frontend.metrics.serviceMonitor.endpoints[0].scrapeTimeout | string | `"10s"` | Prometheus ServiceMonitor scrapeTimeout. If empty, Prometheus uses the global scrape timeout unless it is less than the target's scrape interval value in which the latter is used. |
| frontend.metrics.serviceMonitor.endpoints[0].selector | object | `{}` | Prometheus ServiceMonitor selector. |
| frontend.metrics.serviceMonitor.endpoints[0].tlsConfig | object | `{}` | Prometheus ServiceMonitor tlsConfig. |
| frontend.metrics.serviceMonitor.labels | object | `{}` | Prometheus ServiceMonitor labels. |

#### NetworkPolicy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| frontend.networkPolicy.annotations | object | `{}` | Annotations to be added to the app NetworkPolicy. |
| frontend.networkPolicy.create | bool | `false` | Create NetworkPolicy object for the app. The policy always selects this component's pods only (via its selector labels), never the whole namespace. |
| frontend.networkPolicy.egress | list | `[]` | Egress rules for the NetworkPolicy object. |
| frontend.networkPolicy.ingress | list | `[]` | Ingress rules for the NetworkPolicy object. |
| frontend.networkPolicy.labels | object | `{}` | Labels to be added to the app NetworkPolicy. |
| frontend.networkPolicy.policyTypes | list | `["Ingress"]` | Policy types used in the NetworkPolicy object. |

#### Pdb

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| frontend.pdb.annotations | object | `{}` | Annotations to be added to app pdb. |
| frontend.pdb.enabled | bool | `false` | Deploy a PodDisruptionBudget for the app |
| frontend.pdb.labels | object | `{}` | Labels to be added to app pdb. |
| frontend.pdb.maxUnavailable | string | `""` | Number of pods that are unavailable after eviction as number or percentage (eg.: 50%). Has higher precedence over `frontend.pdb.minAvailable`. |
| frontend.pdb.minAvailable | string | `""` | Number of pods that are available after eviction as number or percentage (eg.: 50%). One of `minAvailable` / `maxUnavailable` must be set when `pdb.enabled` is true - a budget of 0 is the same as having no budget at all, so leaving both empty fails at render time. |

#### Probes

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| frontend.probes.livenessProbe.failureThreshold | int | `3` | Minimum consecutive failures for the probe to be considered failed after having succeeded. |
| frontend.probes.livenessProbe.httpGet.path | string | `"/"` | Frontend container healthcheck endpoint (livenessProbe is defined using `toYaml` so it is possible to override it completely). |
| frontend.probes.livenessProbe.httpGet.port | int | `8080` | Port to use for healthcheck (defaults to container port). |
| frontend.probes.livenessProbe.initialDelaySeconds | int | `30` | Number of seconds after the container has started before probe is initiated. |
| frontend.probes.livenessProbe.periodSeconds | int | `30` | How often (in seconds) to perform the probe. |
| frontend.probes.livenessProbe.successThreshold | int | `1` | Minimum consecutive successes for the probe to be considered successful after having failed. |
| frontend.probes.livenessProbe.timeoutSeconds | int | `5` | Number of seconds after which the probe times out. |
| frontend.probes.readinessProbe.failureThreshold | int | `2` | Minimum consecutive failures for the probe to be considered failed after having succeeded. |
| frontend.probes.readinessProbe.httpGet.path | string | `"/"` | Frontend container healthcheck endpoint (readinessProbe is defined using `toYaml` so it is possible to override it completely). |
| frontend.probes.readinessProbe.httpGet.port | int | `8080` | Port to use for healthcheck (defaults to container port). |
| frontend.probes.readinessProbe.initialDelaySeconds | int | `10` | Number of seconds after the container has started before probe is initiated. |
| frontend.probes.readinessProbe.periodSeconds | int | `10` | How often (in seconds) to perform the probe. |
| frontend.probes.readinessProbe.successThreshold | int | `2` | Minimum consecutive successes for the probe to be considered successful after having failed. |
| frontend.probes.readinessProbe.timeoutSeconds | int | `5` | Number of seconds after which the probe times out. |
| frontend.probes.startupProbe.failureThreshold | int | `10` | Minimum consecutive failures for the probe to be considered failed after having succeeded. |
| frontend.probes.startupProbe.httpGet.path | string | `"/"` | Frontend container healthcheck endpoint (startupProbe is defined using `toYaml` so it is possible to override it completely). |
| frontend.probes.startupProbe.httpGet.port | int | `8080` | Port to use for healthcheck (defaults to container port). |
| frontend.probes.startupProbe.initialDelaySeconds | int | `0` | Number of seconds after the container has started before probe is initiated. |
| frontend.probes.startupProbe.periodSeconds | int | `10` | How often (in seconds) to perform the probe. |
| frontend.probes.startupProbe.successThreshold | int | `1` | Minimum consecutive successes for the probe to be considered successful after having failed. |
| frontend.probes.startupProbe.timeoutSeconds | int | `5` | Number of seconds after which the probe times out. |

#### Resources

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| frontend.resources.limits.cpu | string | `"500m"` | CPU limit for the app. |
| frontend.resources.limits.memory | string | `"2Gi"` | Memory limit for the app. |
| frontend.resources.requests.cpu | string | `"100m"` | CPU request for the app. |
| frontend.resources.requests.memory | string | `"256Mi"` | Memory request for the app. |

#### Service

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| frontend.service.enabled | bool | `true` | Whether or not to create a Service for the app. Set to `false` for components that don't accept traffic (e.g. a queue consumer with no `containerPort`). |
| frontend.service.extraPorts | list | `[]` | Extra service ports. |
| frontend.service.nodePort | int | `null` (allocated by Kubernetes) | Port used when type is `NodePort` to expose the service on the given node port. Left empty, Kubernetes allocates one from the configured node-port range, which avoids two releases of this chart colliding on the same hardcoded port. |
| frontend.service.port | int | `80` | Port used by the service. |
| frontend.service.portName | string | `"http"` | Port name used by the service. |
| frontend.service.protocol | string | `"TCP"` | Protocol used by the service. |
| frontend.service.type | string | `"ClusterIP"` | Type of service to create for the app. |

#### ServiceAccount

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| frontend.serviceAccount.annotations | object | `{}` | Annotations applied to created service account. |
| frontend.serviceAccount.automountServiceAccountToken | bool | `false` | Should the service account access token be automount in the pod. |
| frontend.serviceAccount.clusterRole.create | bool | `false` | Should the clusterRole be created. |
| frontend.serviceAccount.clusterRole.rules | list | `[]` | ClusterRole rules associated with the service account. |
| frontend.serviceAccount.create | bool | `false` | Create a service account. |
| frontend.serviceAccount.enabled | bool | `false` | Enable the service account. |
| frontend.serviceAccount.name | string | `""` | Service account name. |
| frontend.serviceAccount.role.create | bool | `false` | Should the role be created. |
| frontend.serviceAccount.role.rules | list | `[]` | Role rules associated with the service account. |

#### Strategy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| frontend.strategy.rollingUpdate.maxSurge | int | `1` | The maximum number of pods that can be scheduled above the desired number of pods. |
| frontend.strategy.rollingUpdate.maxUnavailable | int | `1` | The maximum number of pods that can be unavailable during the update process. |
| frontend.strategy.type | string | `"RollingUpdate"` | Strategy type used to replace old Pods by new ones, can be `Recreate` or `RollingUpdate`. Only applied when `deploymentType` is "Deployment". |

### Gateway

#### General

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| gateway.addresses | list | `[]` | Gateway addresses configuration. |
| gateway.annotations | object | `{}` | Additional gateway annotations. |
| gateway.className | string | `""` | GatewayClass name. Required when creating a Gateway. |
| gateway.create | bool | `false` | Create a Gateway resource. Usually, you reference an existing Gateway managed by the infrastructure team. |
| gateway.labels | object | `{}` | Additional gateway labels. |
| gateway.listeners | list | `[]` | Gateway listeners configuration. |
| gateway.name | string | `""` | Name of the Gateway resource. If not set, uses the release fullname. |

### Jobs

#### Migration

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| jobs.migration.hook | object | `{"deletePolicy":"before-hook-creation,hook-succeeded","enabled":true,"types":["pre-install","pre-upgrade"],"weight":0}` | Run as a Helm hook so migrations execute before the new version serves traffic (pre-install + pre-upgrade). |

### Redis

#### General

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| redis.architecture | string | `"standalone"` |  |
| redis.enabled | bool | `true` |  |
| redis.fullnameOverride | string | `"maboulangerie-redis"` |  |

#### Auth

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| redis.auth.enabled | bool | `false` |  |

#### Resources

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| redis.resources.limits.cpu | string | `"250m"` |  |
| redis.resources.limits.memory | string | `"256Mi"` |  |
| redis.resources.requests.cpu | string | `"100m"` |  |
| redis.resources.requests.memory | string | `"128Mi"` |  |

### WorkerAnonymiser

#### General

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_anonymiser.affinity | object | `{}` | Affinity used for app pod. |
| worker_anonymiser.args | list | `[]` | Worker_anonymiser container command args. |
| worker_anonymiser.automountServiceAccountToken | bool | `false` | Mount the ServiceAccount token into the app pods. Defaults to false so a compromised container holds no API credentials; the API server does not need the token unless the app actually talks to the Kubernetes API. Applied at pod level so it holds even when `serviceAccount.name` points at an SA that automounts. |
| worker_anonymiser.command | list | `[]` | Worker_anonymiser container command. |
| worker_anonymiser.containerPort | string | `nil` | Worker_anonymiser container port number. Set to `null`/`0` (and disable `service`/probes) for components that don't listen on any port (e.g. a queue consumer). |
| worker_anonymiser.containerPortName | string | `"http"` | Worker_anonymiser container port name. |
| worker_anonymiser.deploymentType | string | `"Deployment"` | Workload kind to deploy the app as. One of "Deployment", "StatefulSet" or "DaemonSet" (validated at render time - an unknown value fails instead of producing a release with no workload). Use the top-level `jobs` / `cronjobs` maps for one-off or scheduled workloads. Some values only apply to certain kinds: `replicaCount`/`autoscaling` and `strategy` are Deployment-only (`autoscaling` also works on a StatefulSet), `volumeClaims`/`extraVolumeClaims` are StatefulSet-only, and `updateStrategy` covers StatefulSet and DaemonSet. |
| worker_anonymiser.dnsConfig | object | `{}` | Pod DNS configuration, merged with `dnsPolicy` by the kubelet. |
| worker_anonymiser.dnsPolicy | string | `""` (`ClusterFirstWithHostNet` when `hostNetwork` is true) | Pod DNS policy. Left empty, it defaults to `ClusterFirstWithHostNet` when `hostNetwork` is true (otherwise a hostNetwork pod silently stops resolving cluster DNS) and to the Kubernetes default `ClusterFirst` when it isn't. |
| worker_anonymiser.enableServiceLinks | bool | `false` | Inject the legacy `{SVC}_SERVICE_HOST`/`_PORT` environment variables for every Service in the namespace. Defaults to false: the variables are rarely used, leak the namespace's topology into every container, and can collide with the app's own configuration. Set to true only for an app that genuinely reads them. |
| worker_anonymiser.enabled | bool | `false` | Déploie le worker anonymiser (service `Anonymiser`, queue Celery `anonymiser`) : il floute, masque par une couleur ou remplace par un texte des zones d'une image d'un S3 et enregistre le résultat dans un dossier `anonymised` à côté de l'original. Désactivé par défaut : il demande un S3 et une clé de worker (voir `envSecret`). Voir worker/anonymiser/README.md. |
| worker_anonymiser.env | object | `{}` | Map or array of environment variables to inject into the app container (`valueFrom` supported). |
| worker_anonymiser.envCm | object | `{"AWS_REGION":"us-east-1","CELERY_BROKER_URL":"redis://maboulangerie-redis:6379/0","CELERY_RESULT_BACKEND":"redis://maboulangerie-redis:6379/1","MABOULANGERIE_URL":"http://maboulangerie-backend","S3_BUCKET":"maboulangerie","S3_ENDPOINT_URL":""}` | Map of environment variables to inject into a configmap loaded by the app container (`valueFrom` not supported). |
| worker_anonymiser.envFrom | list | `[]` | Worker_anonymiser container env variables loaded from configmap or secret reference. List or map (merged with `global.envFrom` above, global entries first); see `global.envFrom` for both forms. |
| worker_anonymiser.envSecret | object | `{}` | Map of environment variables to inject into a secret loaded by the app container (`valueFrom` not supported). Values placed here are stored in plain text in the values file AND in the Helm release secret, so use it for non-sensitive-but-secret-shaped config only. For real credentials prefer referencing a Secret you manage elsewhere via `envFrom`, or have an operator materialise it (see the `VaultStaticSecret` example under `extraObjects`). |
| worker_anonymiser.extraContainers | list | `[]` | Extra containers to add to the app pod as sidecars. |
| worker_anonymiser.extraPorts | list | `[]` | Worker_anonymiser extra container ports. |
| worker_anonymiser.extraVolumeClaims | list | `[]` | Additional volumeClaims to add, concatenated with `volumeClaims` above at render time. |
| worker_anonymiser.extraVolumeMounts | list | `[]` | Additional volumeMounts to add, concatenated with `volumeMounts` above at render time. |
| worker_anonymiser.extraVolumes | list | `[]` | Additional volumes to add, concatenated with `volumes` above at render time (e.g. to mount a cert or config from a values override without repeating the chart's own volumes). |
| worker_anonymiser.hostAliases | list | `[]` | Host aliases that will be injected at pod-level into /etc/hosts. |
| worker_anonymiser.hostNetwork | bool | `false` | Share the host network namespace. Container ports then bind directly on the node, so they must not collide with anything else running there. |
| worker_anonymiser.hostPID | bool | `false` | Share the host PID namespace (lets the container see and signal host processes). |
| worker_anonymiser.imagePullSecrets | list | `[]` | Image credentials configuration. |
| worker_anonymiser.initContainers | list | `[]` | Init containers to add to the app pod. |
| worker_anonymiser.nodeSelector | object | `{}` | Default node selector for app. |
| worker_anonymiser.podAnnotations | object | `{}` | Annotations for the app deployed pods. |
| worker_anonymiser.podLabels | object | `{}` | Labels for the app deployed pods. |
| worker_anonymiser.podSecurityContext | object | `{"fsGroup":1000,"fsGroupChangePolicy":"OnRootMismatch","runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000,"seccompProfile":{"type":"RuntimeDefault"}}` | Pod-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard. Rendered via `toYaml`, so any `PodSecurityContext` field is accepted. Adjust the UID/GID to whatever your image actually ships with - `runAsNonRoot` makes the kubelet refuse to start a container that would run as root, which is the intended failure mode rather than something to switch off. Set to `null` to omit the block entirely. |
| worker_anonymiser.priorityClassName | string | `""` | PriorityClass to schedule the pods with (e.g. `system-node-critical` for a node agent that must not be evicted under pressure). |
| worker_anonymiser.replicaCount | int | `1` | The number of application controller pods to run. Ignored when `deploymentType` is "DaemonSet" (one pod per node) or when `autoscaling.enabled` is true. |
| worker_anonymiser.revisionHistoryLimit | int | `10` | Revision history limit for the app. |
| worker_anonymiser.securityContext | object | `{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]},"privileged":false,"readOnlyRootFilesystem":true,"runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000}` | Container-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard: no privilege escalation, no capabilities, immutable root filesystem. Rendered via `toYaml`, so any `SecurityContext` field is accepted. Note `readOnlyRootFilesystem` requires the app to write only to mounted volumes - the default `volumes`/`volumeMounts` below provide an `emptyDir` on /tmp for that reason. Set to `null` to omit the block entirely. |
| worker_anonymiser.terminationGracePeriodSeconds | int | `null` (Kubernetes default of 30) | Grace period, in seconds, given to the pod to shut down cleanly before it is killed. |
| worker_anonymiser.tolerations | list | `[]` | Default tolerations for app. |
| worker_anonymiser.topologySpreadConstraints | list | `[]` | Topology spread constraints used to spread the pods across failure domains. |
| worker_anonymiser.updateStrategy | object | `{}` | Update strategy applied when `deploymentType` is "StatefulSet" or "DaemonSet" (ignored for a Deployment, which uses `strategy` above). Rendered verbatim via `toYaml`, so it takes the native `StatefulSetUpdateStrategy`/`DaemonSetUpdateStrategy` shape of the selected kind; left empty, Kubernetes applies its own default (`RollingUpdate` for both). |
| worker_anonymiser.volumeClaims | list | `[]` | List of volumeClaims to add, rendered as the StatefulSet's `volumeClaimTemplates`. Requires `deploymentType: "StatefulSet"` - setting it on a Deployment or DaemonSet fails at render time rather than being silently dropped (use `volumes`/`extraVolumes` there instead). |
| worker_anonymiser.volumeMounts | list | `[{"mountPath":"/tmp","name":"tmp"}]` | List of mounts to add (normally used with `volumes` or `volumeClaims`). Prefer this for mounts the chart itself always needs; use `extraVolumeMounts` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to the `/tmp` mount backing the hardened `readOnlyRootFilesystem` default (see `volumes` above). |
| worker_anonymiser.volumes | list | `[{"emptyDir":{},"name":"tmp"}]` | List of volumes to add. Prefer this for volumes the chart itself always needs (e.g. security-hardening `emptyDir`s); use `extraVolumes` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to a `/tmp` `emptyDir`, which is what makes the default `securityContext.readOnlyRootFilesystem: true` usable - drop it only if you also relax that. Helm replaces lists wholesale rather than merging them, so overriding this key means restating the entries you want to keep. |

#### Autoscaling

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_anonymiser.autoscaling.enabled | bool | `false` | Enable Horizontal Pod Autoscaler for the app. |
| worker_anonymiser.autoscaling.maxReplicas | int | `3` | Maximum number of replicas for the app. |
| worker_anonymiser.autoscaling.minReplicas | int | `1` | Minimum number of replicas for the app. |
| worker_anonymiser.autoscaling.targetCPUUtilizationPercentage | int | `80` | Average CPU utilization percentage for the app. |
| worker_anonymiser.autoscaling.targetMemoryUtilizationPercentage | int | `80` | Average memory utilization percentage for the app. |

#### GrpcRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_anonymiser.grpcRoute.annotations | object | `{}` | Additional GRPCRoute annotations. |
| worker_anonymiser.grpcRoute.enabled | bool | `false` | Enable a GRPCRoute resource for this service. |
| worker_anonymiser.grpcRoute.hostnames | list | `[]` | Hostnames for the GRPCRoute to match. |
| worker_anonymiser.grpcRoute.labels | object | `{}` | Additional GRPCRoute labels. |
| worker_anonymiser.grpcRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the GRPCRoute to. |
| worker_anonymiser.grpcRoute.rules | list | `[]` | Routing rules for the GRPCRoute. |

#### HttpRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_anonymiser.httpRoute.annotations | object | `{}` | Additional HTTPRoute annotations. |
| worker_anonymiser.httpRoute.enabled | bool | `false` | Enable an HTTPRoute resource for this service. |
| worker_anonymiser.httpRoute.hostnames | list | `[]` | Hostnames for the HTTPRoute to match. |
| worker_anonymiser.httpRoute.labels | object | `{}` | Additional HTTPRoute labels. |
| worker_anonymiser.httpRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the HTTPRoute to. |
| worker_anonymiser.httpRoute.rules | list | `[]` | Routing rules for the HTTPRoute. |

#### Image

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_anonymiser.image.digest | string | `""` | Image digest (`sha256:...`). When set it takes precedence over `tag`, pinning the exact image content so the same release can never resolve to a different build - preferred over a mutable tag for anything you deploy to production. |
| worker_anonymiser.image.pullPolicy | string | `"IfNotPresent"` | Image pull policy for the app. |
| worker_anonymiser.image.registry | string | `"ghcr.io"` | Registry to use for the app. |
| worker_anonymiser.image.repository | string | `"mitchou10/maboulangerie/worker-anonymiser"` | Repository to use for the app. |
| worker_anonymiser.image.tag | string | `""` | Tag to use for the app. Overrides the image tag whose default is the chart appVersion. |

#### Ingress

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_anonymiser.ingress.annotations | object | `{}` | Additional ingress annotations. |
| worker_anonymiser.ingress.className | string | `""` | Defines which ingress controller will implement the resource. |
| worker_anonymiser.ingress.enabled | bool | `false` | Whether or not ingress should be enabled. |
| worker_anonymiser.ingress.hosts[0].name | string | `"domain.local"` | Name of the host record. |
| worker_anonymiser.ingress.hosts[0].paths | list | `[{"backend":{"portNumber":null,"serviceName":""},"path":"/","pathType":"Prefix"}]` | Paths of the host record to manage routing (avoids repeating the same host for multiple paths/backends). |
| worker_anonymiser.ingress.hosts[0].paths[0].backend.portNumber | string | `nil` | Port used by the backend service linked to the path (leave null to use the app service port). |
| worker_anonymiser.ingress.hosts[0].paths[0].backend.serviceName | string | `""` | Name of the backend service linked to the path (leave empty to use the app service). |
| worker_anonymiser.ingress.hosts[0].paths[0].path | string | `"/"` | Path of the host record to manage routing. |
| worker_anonymiser.ingress.hosts[0].paths[0].pathType | string | `"Prefix"` | Path type of the host record. |
| worker_anonymiser.ingress.labels | object | `{}` | Additional ingress labels. |
| worker_anonymiser.ingress.tls | list | `[]` | Enable TLS configuration. |

#### Metrics

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_anonymiser.metrics.enabled | bool | `false` | Deploy metrics service. |
| worker_anonymiser.metrics.service.annotations | object | `{}` | Metrics service annotations. |
| worker_anonymiser.metrics.service.labels | object | `{}` | Metrics service labels. |
| worker_anonymiser.metrics.service.port | int | `9000` | Metrics service port. |
| worker_anonymiser.metrics.service.portName | string | `"metrics"` | Metrics service port name. |
| worker_anonymiser.metrics.service.targetPort | int | `9000` | Metrics service target port. |
| worker_anonymiser.metrics.service.type | string | `"ClusterIP"` | Type of metrics service to create. |
| worker_anonymiser.metrics.serviceMonitor.annotations | object | `{}` | Prometheus ServiceMonitor annotations. |
| worker_anonymiser.metrics.serviceMonitor.enabled | bool | `false` | Enable a prometheus ServiceMonitor. |
| worker_anonymiser.metrics.serviceMonitor.endpoints[0].basicAuth.password | string | `""` | The secret in the service monitor namespace that contains the password for authentication. |
| worker_anonymiser.metrics.serviceMonitor.endpoints[0].basicAuth.username | string | `""` | The secret in the service monitor namespace that contains the username for authentication. |
| worker_anonymiser.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.key | string | `""` | Secret key to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| worker_anonymiser.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.name | string | `""` | Secret name to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| worker_anonymiser.metrics.serviceMonitor.endpoints[0].honorLabels | bool | `false` | When true, honorLabels preserves the metric’s labels when they collide with the target’s labels. |
| worker_anonymiser.metrics.serviceMonitor.endpoints[0].interval | string | `"30s"` | Prometheus ServiceMonitor interval. |
| worker_anonymiser.metrics.serviceMonitor.endpoints[0].metricRelabelings | list | `[]` | Prometheus MetricRelabelConfigs to apply to samples before ingestion. |
| worker_anonymiser.metrics.serviceMonitor.endpoints[0].path | string | `"/metrics"` | Path used by the Prometheus ServiceMonitor to scrape metrics. |
| worker_anonymiser.metrics.serviceMonitor.endpoints[0].relabelings | list | `[]` | Prometheus RelabelConfigs to apply to samples before scraping. |
| worker_anonymiser.metrics.serviceMonitor.endpoints[0].scheme | string | `""` | Prometheus ServiceMonitor scheme. |
| worker_anonymiser.metrics.serviceMonitor.endpoints[0].scrapeTimeout | string | `"10s"` | Prometheus ServiceMonitor scrapeTimeout. If empty, Prometheus uses the global scrape timeout unless it is less than the target's scrape interval value in which the latter is used. |
| worker_anonymiser.metrics.serviceMonitor.endpoints[0].selector | object | `{}` | Prometheus ServiceMonitor selector. |
| worker_anonymiser.metrics.serviceMonitor.endpoints[0].tlsConfig | object | `{}` | Prometheus ServiceMonitor tlsConfig. |
| worker_anonymiser.metrics.serviceMonitor.labels | object | `{}` | Prometheus ServiceMonitor labels. |

#### NetworkPolicy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_anonymiser.networkPolicy.annotations | object | `{}` | Annotations to be added to the app NetworkPolicy. |
| worker_anonymiser.networkPolicy.create | bool | `false` | Create NetworkPolicy object for the app. The policy always selects this component's pods only (via its selector labels), never the whole namespace. |
| worker_anonymiser.networkPolicy.egress | list | `[]` | Egress rules for the NetworkPolicy object. |
| worker_anonymiser.networkPolicy.ingress | list | `[]` | Ingress rules for the NetworkPolicy object. |
| worker_anonymiser.networkPolicy.labels | object | `{}` | Labels to be added to the app NetworkPolicy. |
| worker_anonymiser.networkPolicy.policyTypes | list | `["Ingress"]` | Policy types used in the NetworkPolicy object. |

#### Pdb

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_anonymiser.pdb.annotations | object | `{}` | Annotations to be added to app pdb. |
| worker_anonymiser.pdb.enabled | bool | `false` | Deploy a PodDisruptionBudget for the app |
| worker_anonymiser.pdb.labels | object | `{}` | Labels to be added to app pdb. |
| worker_anonymiser.pdb.maxUnavailable | string | `""` | Number of pods that are unavailable after eviction as number or percentage (eg.: 50%). Has higher precedence over `worker_anonymiser.pdb.minAvailable`. |
| worker_anonymiser.pdb.minAvailable | string | `""` | Number of pods that are available after eviction as number or percentage (eg.: 50%). One of `minAvailable` / `maxUnavailable` must be set when `pdb.enabled` is true - a budget of 0 is the same as having no budget at all, so leaving both empty fails at render time. |

#### Probes

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_anonymiser.probes.livenessProbe | string | `nil` |  |
| worker_anonymiser.probes.readinessProbe | string | `nil` |  |
| worker_anonymiser.probes.startupProbe | string | `nil` |  |

#### Resources

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_anonymiser.resources.limits.memory | string | `"1Gi"` | Memory limit for the app. |
| worker_anonymiser.resources.requests.cpu | string | `"100m"` | CPU request for the app. Blurring a large area takes a second or two. |
| worker_anonymiser.resources.requests.memory | string | `"512Mi"` | Memory request for the app. A full A4 page scanned at 600 dpi (about 35 Mpixels) peaks around 600 MB (measured in a container). |

#### Service

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_anonymiser.service.enabled | bool | `false` | Whether or not to create a Service for the app. Set to `false` for components that don't accept traffic (e.g. a queue consumer with no `containerPort`). |
| worker_anonymiser.service.extraPorts | list | `[]` | Extra service ports. |
| worker_anonymiser.service.nodePort | int | `null` (allocated by Kubernetes) | Port used when type is `NodePort` to expose the service on the given node port. Left empty, Kubernetes allocates one from the configured node-port range, which avoids two releases of this chart colliding on the same hardcoded port. |
| worker_anonymiser.service.port | int | `80` | Port used by the service. |
| worker_anonymiser.service.portName | string | `"http"` | Port name used by the service. |
| worker_anonymiser.service.protocol | string | `"TCP"` | Protocol used by the service. |
| worker_anonymiser.service.type | string | `"ClusterIP"` | Type of service to create for the app. |

#### ServiceAccount

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_anonymiser.serviceAccount.annotations | object | `{}` | Annotations applied to created service account. |
| worker_anonymiser.serviceAccount.automountServiceAccountToken | bool | `false` | Should the service account access token be automount in the pod. |
| worker_anonymiser.serviceAccount.clusterRole.create | bool | `false` | Should the clusterRole be created. |
| worker_anonymiser.serviceAccount.clusterRole.rules | list | `[]` | ClusterRole rules associated with the service account. |
| worker_anonymiser.serviceAccount.create | bool | `false` | Create a service account. |
| worker_anonymiser.serviceAccount.enabled | bool | `false` | Enable the service account. |
| worker_anonymiser.serviceAccount.name | string | `""` | Service account name. |
| worker_anonymiser.serviceAccount.role.create | bool | `false` | Should the role be created. |
| worker_anonymiser.serviceAccount.role.rules | list | `[]` | Role rules associated with the service account. |

#### Strategy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_anonymiser.strategy.rollingUpdate.maxSurge | int | `1` | The maximum number of pods that can be scheduled above the desired number of pods. |
| worker_anonymiser.strategy.rollingUpdate.maxUnavailable | int | `1` | The maximum number of pods that can be unavailable during the update process. |
| worker_anonymiser.strategy.type | string | `"RollingUpdate"` | Strategy type used to replace old Pods by new ones, can be `Recreate` or `RollingUpdate`. Only applied when `deploymentType` is "Deployment". |

### WorkerCorners

#### General

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_corners.affinity | object | `{}` | Affinity used for app pod. |
| worker_corners.args | list | `[]` | Worker_corners container command args. |
| worker_corners.automountServiceAccountToken | bool | `false` | Mount the ServiceAccount token into the app pods. Defaults to false so a compromised container holds no API credentials; the API server does not need the token unless the app actually talks to the Kubernetes API. Applied at pod level so it holds even when `serviceAccount.name` points at an SA that automounts. |
| worker_corners.command | list | `[]` | Worker_corners container command. |
| worker_corners.containerPort | string | `nil` | Worker_corners container port number. Set to `null`/`0` (and disable `service`/probes) for components that don't listen on any port (e.g. a queue consumer). |
| worker_corners.containerPortName | string | `"http"` | Worker_corners container port name. |
| worker_corners.deploymentType | string | `"Deployment"` | Workload kind to deploy the app as. One of "Deployment", "StatefulSet" or "DaemonSet" (validated at render time - an unknown value fails instead of producing a release with no workload). Use the top-level `jobs` / `cronjobs` maps for one-off or scheduled workloads. Some values only apply to certain kinds: `replicaCount`/`autoscaling` and `strategy` are Deployment-only (`autoscaling` also works on a StatefulSet), `volumeClaims`/`extraVolumeClaims` are StatefulSet-only, and `updateStrategy` covers StatefulSet and DaemonSet. |
| worker_corners.dnsConfig | object | `{}` | Pod DNS configuration, merged with `dnsPolicy` by the kubelet. |
| worker_corners.dnsPolicy | string | `""` (`ClusterFirstWithHostNet` when `hostNetwork` is true) | Pod DNS policy. Left empty, it defaults to `ClusterFirstWithHostNet` when `hostNetwork` is true (otherwise a hostNetwork pod silently stops resolving cluster DNS) and to the Kubernetes default `ClusterFirst` when it isn't. |
| worker_corners.enableServiceLinks | bool | `false` | Inject the legacy `{SVC}_SERVICE_HOST`/`_PORT` environment variables for every Service in the namespace. Defaults to false: the variables are rarely used, leak the namespace's topology into every container, and can collide with the app's own configuration. Set to true only for an app that genuinely reads them. |
| worker_corners.enabled | bool | `false` | Déploie le worker corners (service `Corners`, queue Celery `corners`) : il trouve les 4 coins d'un document dans une photo ou un scan d'un S3, avec une confiance, pour le redresser (un modèle ONNX de 14 Mo exécuté dans le worker, sur CPU). Désactivé par défaut : il demande un S3 et une clé de worker (voir `envSecret`). Voir worker/corners/README.md. |
| worker_corners.env | object | `{}` | Map or array of environment variables to inject into the app container (`valueFrom` supported). |
| worker_corners.envCm | object | `{"AWS_REGION":"us-east-1","CELERY_BROKER_URL":"redis://maboulangerie-redis:6379/0","CELERY_RESULT_BACKEND":"redis://maboulangerie-redis:6379/1","MABOULANGERIE_URL":"http://maboulangerie-backend","S3_BUCKET":"maboulangerie","S3_ENDPOINT_URL":""}` | Map of environment variables to inject into a configmap loaded by the app container (`valueFrom` not supported). |
| worker_corners.envFrom | list | `[]` | Worker_corners container env variables loaded from configmap or secret reference. List or map (merged with `global.envFrom` above, global entries first); see `global.envFrom` for both forms. |
| worker_corners.envSecret | object | `{}` | Map of environment variables to inject into a secret loaded by the app container (`valueFrom` not supported). Values placed here are stored in plain text in the values file AND in the Helm release secret, so use it for non-sensitive-but-secret-shaped config only. For real credentials prefer referencing a Secret you manage elsewhere via `envFrom`, or have an operator materialise it (see the `VaultStaticSecret` example under `extraObjects`). |
| worker_corners.extraContainers | list | `[]` | Extra containers to add to the app pod as sidecars. |
| worker_corners.extraPorts | list | `[]` | Worker_corners extra container ports. |
| worker_corners.extraVolumeClaims | list | `[]` | Additional volumeClaims to add, concatenated with `volumeClaims` above at render time. |
| worker_corners.extraVolumeMounts | list | `[]` | Additional volumeMounts to add, concatenated with `volumeMounts` above at render time. |
| worker_corners.extraVolumes | list | `[]` | Additional volumes to add, concatenated with `volumes` above at render time (e.g. to mount a cert or config from a values override without repeating the chart's own volumes). |
| worker_corners.hostAliases | list | `[]` | Host aliases that will be injected at pod-level into /etc/hosts. |
| worker_corners.hostNetwork | bool | `false` | Share the host network namespace. Container ports then bind directly on the node, so they must not collide with anything else running there. |
| worker_corners.hostPID | bool | `false` | Share the host PID namespace (lets the container see and signal host processes). |
| worker_corners.imagePullSecrets | list | `[]` | Image credentials configuration. |
| worker_corners.initContainers | list | `[]` | Init containers to add to the app pod. |
| worker_corners.nodeSelector | object | `{}` | Default node selector for app. |
| worker_corners.podAnnotations | object | `{}` | Annotations for the app deployed pods. |
| worker_corners.podLabels | object | `{}` | Labels for the app deployed pods. |
| worker_corners.podSecurityContext | object | `{"fsGroup":1000,"fsGroupChangePolicy":"OnRootMismatch","runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000,"seccompProfile":{"type":"RuntimeDefault"}}` | Pod-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard. Rendered via `toYaml`, so any `PodSecurityContext` field is accepted. Adjust the UID/GID to whatever your image actually ships with - `runAsNonRoot` makes the kubelet refuse to start a container that would run as root, which is the intended failure mode rather than something to switch off. Set to `null` to omit the block entirely. |
| worker_corners.priorityClassName | string | `""` | PriorityClass to schedule the pods with (e.g. `system-node-critical` for a node agent that must not be evicted under pressure). |
| worker_corners.replicaCount | int | `1` | The number of application controller pods to run. Ignored when `deploymentType` is "DaemonSet" (one pod per node) or when `autoscaling.enabled` is true. |
| worker_corners.revisionHistoryLimit | int | `10` | Revision history limit for the app. |
| worker_corners.securityContext | object | `{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]},"privileged":false,"readOnlyRootFilesystem":true,"runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000}` | Container-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard: no privilege escalation, no capabilities, immutable root filesystem. Rendered via `toYaml`, so any `SecurityContext` field is accepted. Note `readOnlyRootFilesystem` requires the app to write only to mounted volumes - the default `volumes`/`volumeMounts` below provide an `emptyDir` on /tmp for that reason. Set to `null` to omit the block entirely. |
| worker_corners.terminationGracePeriodSeconds | int | `null` (Kubernetes default of 30) | Grace period, in seconds, given to the pod to shut down cleanly before it is killed. |
| worker_corners.tolerations | list | `[]` | Default tolerations for app. |
| worker_corners.topologySpreadConstraints | list | `[]` | Topology spread constraints used to spread the pods across failure domains. |
| worker_corners.updateStrategy | object | `{}` | Update strategy applied when `deploymentType` is "StatefulSet" or "DaemonSet" (ignored for a Deployment, which uses `strategy` above). Rendered verbatim via `toYaml`, so it takes the native `StatefulSetUpdateStrategy`/`DaemonSetUpdateStrategy` shape of the selected kind; left empty, Kubernetes applies its own default (`RollingUpdate` for both). |
| worker_corners.volumeClaims | list | `[]` | List of volumeClaims to add, rendered as the StatefulSet's `volumeClaimTemplates`. Requires `deploymentType: "StatefulSet"` - setting it on a Deployment or DaemonSet fails at render time rather than being silently dropped (use `volumes`/`extraVolumes` there instead). |
| worker_corners.volumeMounts | list | `[{"mountPath":"/tmp","name":"tmp"}]` | List of mounts to add (normally used with `volumes` or `volumeClaims`). Prefer this for mounts the chart itself always needs; use `extraVolumeMounts` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to the `/tmp` mount backing the hardened `readOnlyRootFilesystem` default (see `volumes` above). |
| worker_corners.volumes | list | `[{"emptyDir":{},"name":"tmp"}]` | List of volumes to add. Prefer this for volumes the chart itself always needs (e.g. security-hardening `emptyDir`s); use `extraVolumes` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to a `/tmp` `emptyDir`, which is what makes the default `securityContext.readOnlyRootFilesystem: true` usable - drop it only if you also relax that. Helm replaces lists wholesale rather than merging them, so overriding this key means restating the entries you want to keep. |

#### Autoscaling

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_corners.autoscaling.enabled | bool | `false` | Enable Horizontal Pod Autoscaler for the app. |
| worker_corners.autoscaling.maxReplicas | int | `3` | Maximum number of replicas for the app. |
| worker_corners.autoscaling.minReplicas | int | `1` | Minimum number of replicas for the app. |
| worker_corners.autoscaling.targetCPUUtilizationPercentage | int | `80` | Average CPU utilization percentage for the app. |
| worker_corners.autoscaling.targetMemoryUtilizationPercentage | int | `80` | Average memory utilization percentage for the app. |

#### GrpcRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_corners.grpcRoute.annotations | object | `{}` | Additional GRPCRoute annotations. |
| worker_corners.grpcRoute.enabled | bool | `false` | Enable a GRPCRoute resource for this service. |
| worker_corners.grpcRoute.hostnames | list | `[]` | Hostnames for the GRPCRoute to match. |
| worker_corners.grpcRoute.labels | object | `{}` | Additional GRPCRoute labels. |
| worker_corners.grpcRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the GRPCRoute to. |
| worker_corners.grpcRoute.rules | list | `[]` | Routing rules for the GRPCRoute. |

#### HttpRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_corners.httpRoute.annotations | object | `{}` | Additional HTTPRoute annotations. |
| worker_corners.httpRoute.enabled | bool | `false` | Enable an HTTPRoute resource for this service. |
| worker_corners.httpRoute.hostnames | list | `[]` | Hostnames for the HTTPRoute to match. |
| worker_corners.httpRoute.labels | object | `{}` | Additional HTTPRoute labels. |
| worker_corners.httpRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the HTTPRoute to. |
| worker_corners.httpRoute.rules | list | `[]` | Routing rules for the HTTPRoute. |

#### Image

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_corners.image.digest | string | `""` | Image digest (`sha256:...`). When set it takes precedence over `tag`, pinning the exact image content so the same release can never resolve to a different build - preferred over a mutable tag for anything you deploy to production. |
| worker_corners.image.pullPolicy | string | `"IfNotPresent"` | Image pull policy for the app. |
| worker_corners.image.registry | string | `"ghcr.io"` | Registry to use for the app. |
| worker_corners.image.repository | string | `"mitchou10/maboulangerie/worker-corners"` | Repository to use for the app. |
| worker_corners.image.tag | string | `""` | Tag to use for the app. Overrides the image tag whose default is the chart appVersion. |

#### Ingress

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_corners.ingress.annotations | object | `{}` | Additional ingress annotations. |
| worker_corners.ingress.className | string | `""` | Defines which ingress controller will implement the resource. |
| worker_corners.ingress.enabled | bool | `false` | Whether or not ingress should be enabled. |
| worker_corners.ingress.hosts[0].name | string | `"domain.local"` | Name of the host record. |
| worker_corners.ingress.hosts[0].paths | list | `[{"backend":{"portNumber":null,"serviceName":""},"path":"/","pathType":"Prefix"}]` | Paths of the host record to manage routing (avoids repeating the same host for multiple paths/backends). |
| worker_corners.ingress.hosts[0].paths[0].backend.portNumber | string | `nil` | Port used by the backend service linked to the path (leave null to use the app service port). |
| worker_corners.ingress.hosts[0].paths[0].backend.serviceName | string | `""` | Name of the backend service linked to the path (leave empty to use the app service). |
| worker_corners.ingress.hosts[0].paths[0].path | string | `"/"` | Path of the host record to manage routing. |
| worker_corners.ingress.hosts[0].paths[0].pathType | string | `"Prefix"` | Path type of the host record. |
| worker_corners.ingress.labels | object | `{}` | Additional ingress labels. |
| worker_corners.ingress.tls | list | `[]` | Enable TLS configuration. |

#### Metrics

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_corners.metrics.enabled | bool | `false` | Deploy metrics service. |
| worker_corners.metrics.service.annotations | object | `{}` | Metrics service annotations. |
| worker_corners.metrics.service.labels | object | `{}` | Metrics service labels. |
| worker_corners.metrics.service.port | int | `9000` | Metrics service port. |
| worker_corners.metrics.service.portName | string | `"metrics"` | Metrics service port name. |
| worker_corners.metrics.service.targetPort | int | `9000` | Metrics service target port. |
| worker_corners.metrics.service.type | string | `"ClusterIP"` | Type of metrics service to create. |
| worker_corners.metrics.serviceMonitor.annotations | object | `{}` | Prometheus ServiceMonitor annotations. |
| worker_corners.metrics.serviceMonitor.enabled | bool | `false` | Enable a prometheus ServiceMonitor. |
| worker_corners.metrics.serviceMonitor.endpoints[0].basicAuth.password | string | `""` | The secret in the service monitor namespace that contains the password for authentication. |
| worker_corners.metrics.serviceMonitor.endpoints[0].basicAuth.username | string | `""` | The secret in the service monitor namespace that contains the username for authentication. |
| worker_corners.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.key | string | `""` | Secret key to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| worker_corners.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.name | string | `""` | Secret name to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| worker_corners.metrics.serviceMonitor.endpoints[0].honorLabels | bool | `false` | When true, honorLabels preserves the metric’s labels when they collide with the target’s labels. |
| worker_corners.metrics.serviceMonitor.endpoints[0].interval | string | `"30s"` | Prometheus ServiceMonitor interval. |
| worker_corners.metrics.serviceMonitor.endpoints[0].metricRelabelings | list | `[]` | Prometheus MetricRelabelConfigs to apply to samples before ingestion. |
| worker_corners.metrics.serviceMonitor.endpoints[0].path | string | `"/metrics"` | Path used by the Prometheus ServiceMonitor to scrape metrics. |
| worker_corners.metrics.serviceMonitor.endpoints[0].relabelings | list | `[]` | Prometheus RelabelConfigs to apply to samples before scraping. |
| worker_corners.metrics.serviceMonitor.endpoints[0].scheme | string | `""` | Prometheus ServiceMonitor scheme. |
| worker_corners.metrics.serviceMonitor.endpoints[0].scrapeTimeout | string | `"10s"` | Prometheus ServiceMonitor scrapeTimeout. If empty, Prometheus uses the global scrape timeout unless it is less than the target's scrape interval value in which the latter is used. |
| worker_corners.metrics.serviceMonitor.endpoints[0].selector | object | `{}` | Prometheus ServiceMonitor selector. |
| worker_corners.metrics.serviceMonitor.endpoints[0].tlsConfig | object | `{}` | Prometheus ServiceMonitor tlsConfig. |
| worker_corners.metrics.serviceMonitor.labels | object | `{}` | Prometheus ServiceMonitor labels. |

#### NetworkPolicy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_corners.networkPolicy.annotations | object | `{}` | Annotations to be added to the app NetworkPolicy. |
| worker_corners.networkPolicy.create | bool | `false` | Create NetworkPolicy object for the app. The policy always selects this component's pods only (via its selector labels), never the whole namespace. |
| worker_corners.networkPolicy.egress | list | `[]` | Egress rules for the NetworkPolicy object. |
| worker_corners.networkPolicy.ingress | list | `[]` | Ingress rules for the NetworkPolicy object. |
| worker_corners.networkPolicy.labels | object | `{}` | Labels to be added to the app NetworkPolicy. |
| worker_corners.networkPolicy.policyTypes | list | `["Ingress"]` | Policy types used in the NetworkPolicy object. |

#### Pdb

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_corners.pdb.annotations | object | `{}` | Annotations to be added to app pdb. |
| worker_corners.pdb.enabled | bool | `false` | Deploy a PodDisruptionBudget for the app |
| worker_corners.pdb.labels | object | `{}` | Labels to be added to app pdb. |
| worker_corners.pdb.maxUnavailable | string | `""` | Number of pods that are unavailable after eviction as number or percentage (eg.: 50%). Has higher precedence over `worker_corners.pdb.minAvailable`. |
| worker_corners.pdb.minAvailable | string | `""` | Number of pods that are available after eviction as number or percentage (eg.: 50%). One of `minAvailable` / `maxUnavailable` must be set when `pdb.enabled` is true - a budget of 0 is the same as having no budget at all, so leaving both empty fails at render time. |

#### Probes

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_corners.probes.livenessProbe | string | `nil` |  |
| worker_corners.probes.readinessProbe | string | `nil` |  |
| worker_corners.probes.startupProbe | string | `nil` |  |

#### Resources

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_corners.resources.limits.memory | string | `"2Gi"` | Memory limit for the app. |
| worker_corners.resources.requests.cpu | string | `"500m"` | CPU request for the app. ONNX Runtime uses several threads and a page takes about a second. |
| worker_corners.resources.requests.memory | string | `"1Gi"` | Memory request for the app. The ONNX model (124 MB) and a full A4 page peak around 930 MB (measured outside a container). |

#### Service

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_corners.service.enabled | bool | `false` | Whether or not to create a Service for the app. Set to `false` for components that don't accept traffic (e.g. a queue consumer with no `containerPort`). |
| worker_corners.service.extraPorts | list | `[]` | Extra service ports. |
| worker_corners.service.nodePort | int | `null` (allocated by Kubernetes) | Port used when type is `NodePort` to expose the service on the given node port. Left empty, Kubernetes allocates one from the configured node-port range, which avoids two releases of this chart colliding on the same hardcoded port. |
| worker_corners.service.port | int | `80` | Port used by the service. |
| worker_corners.service.portName | string | `"http"` | Port name used by the service. |
| worker_corners.service.protocol | string | `"TCP"` | Protocol used by the service. |
| worker_corners.service.type | string | `"ClusterIP"` | Type of service to create for the app. |

#### ServiceAccount

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_corners.serviceAccount.annotations | object | `{}` | Annotations applied to created service account. |
| worker_corners.serviceAccount.automountServiceAccountToken | bool | `false` | Should the service account access token be automount in the pod. |
| worker_corners.serviceAccount.clusterRole.create | bool | `false` | Should the clusterRole be created. |
| worker_corners.serviceAccount.clusterRole.rules | list | `[]` | ClusterRole rules associated with the service account. |
| worker_corners.serviceAccount.create | bool | `false` | Create a service account. |
| worker_corners.serviceAccount.enabled | bool | `false` | Enable the service account. |
| worker_corners.serviceAccount.name | string | `""` | Service account name. |
| worker_corners.serviceAccount.role.create | bool | `false` | Should the role be created. |
| worker_corners.serviceAccount.role.rules | list | `[]` | Role rules associated with the service account. |

#### Strategy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_corners.strategy.rollingUpdate.maxSurge | int | `1` | The maximum number of pods that can be scheduled above the desired number of pods. |
| worker_corners.strategy.rollingUpdate.maxUnavailable | int | `1` | The maximum number of pods that can be unavailable during the update process. |
| worker_corners.strategy.type | string | `"RollingUpdate"` | Strategy type used to replace old Pods by new ones, can be `Recreate` or `RollingUpdate`. Only applied when `deploymentType` is "Deployment". |

### WorkerEntities

#### General

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_entities.affinity | object | `{}` | Affinity used for app pod. |
| worker_entities.args | list | `[]` | Worker_entities container command args. |
| worker_entities.automountServiceAccountToken | bool | `false` | Mount the ServiceAccount token into the app pods. Defaults to false so a compromised container holds no API credentials; the API server does not need the token unless the app actually talks to the Kubernetes API. Applied at pod level so it holds even when `serviceAccount.name` points at an SA that automounts. |
| worker_entities.command | list | `[]` | Worker_entities container command. |
| worker_entities.containerPort | string | `nil` | Worker_entities container port number. Set to `null`/`0` (and disable `service`/probes) for components that don't listen on any port (e.g. a queue consumer). |
| worker_entities.containerPortName | string | `"http"` | Worker_entities container port name. |
| worker_entities.deploymentType | string | `"Deployment"` | Workload kind to deploy the app as. One of "Deployment", "StatefulSet" or "DaemonSet" (validated at render time - an unknown value fails instead of producing a release with no workload). Use the top-level `jobs` / `cronjobs` maps for one-off or scheduled workloads. Some values only apply to certain kinds: `replicaCount`/`autoscaling` and `strategy` are Deployment-only (`autoscaling` also works on a StatefulSet), `volumeClaims`/`extraVolumeClaims` are StatefulSet-only, and `updateStrategy` covers StatefulSet and DaemonSet. |
| worker_entities.dnsConfig | object | `{}` | Pod DNS configuration, merged with `dnsPolicy` by the kubelet. |
| worker_entities.dnsPolicy | string | `""` (`ClusterFirstWithHostNet` when `hostNetwork` is true) | Pod DNS policy. Left empty, it defaults to `ClusterFirstWithHostNet` when `hostNetwork` is true (otherwise a hostNetwork pod silently stops resolving cluster DNS) and to the Kubernetes default `ClusterFirst` when it isn't. |
| worker_entities.enableServiceLinks | bool | `false` | Inject the legacy `{SVC}_SERVICE_HOST`/`_PORT` environment variables for every Service in the namespace. Defaults to false: the variables are rarely used, leak the namespace's topology into every container, and can collide with the app's own configuration. Set to true only for an app that genuinely reads them. |
| worker_entities.enabled | bool | `false` | Déploie le worker entities (service `Entities`, queue Celery `entities`) : il extrait des entités (numéro de facture, montant, date...) de l'OCR d'un document avec GLiNER2 et rend les boîtes OCR concernées. Désactivé par défaut : il demande une clé de worker (voir `envSecret`). Le modèle (environ 1 Go) est dans l'image. Voir worker/entities/README.md. |
| worker_entities.env | object | `{}` | Map or array of environment variables to inject into the app container (`valueFrom` supported). |
| worker_entities.envCm | object | `{"CELERY_BROKER_URL":"redis://maboulangerie-redis:6379/0","CELERY_RESULT_BACKEND":"redis://maboulangerie-redis:6379/1","MABOULANGERIE_URL":"http://maboulangerie-backend"}` | Map of environment variables to inject into a configmap loaded by the app container (`valueFrom` not supported). |
| worker_entities.envFrom | list | `[]` | Worker_entities container env variables loaded from configmap or secret reference. List or map (merged with `global.envFrom` above, global entries first); see `global.envFrom` for both forms. |
| worker_entities.envSecret | object | `{}` | Map of environment variables to inject into a secret loaded by the app container (`valueFrom` not supported). Values placed here are stored in plain text in the values file AND in the Helm release secret, so use it for non-sensitive-but-secret-shaped config only. For real credentials prefer referencing a Secret you manage elsewhere via `envFrom`, or have an operator materialise it (see the `VaultStaticSecret` example under `extraObjects`). |
| worker_entities.extraContainers | list | `[]` | Extra containers to add to the app pod as sidecars. |
| worker_entities.extraPorts | list | `[]` | Worker_entities extra container ports. |
| worker_entities.extraVolumeClaims | list | `[]` | Additional volumeClaims to add, concatenated with `volumeClaims` above at render time. |
| worker_entities.extraVolumeMounts | list | `[]` | Additional volumeMounts to add, concatenated with `volumeMounts` above at render time. |
| worker_entities.extraVolumes | list | `[]` | Additional volumes to add, concatenated with `volumes` above at render time (e.g. to mount a cert or config from a values override without repeating the chart's own volumes). |
| worker_entities.hostAliases | list | `[]` | Host aliases that will be injected at pod-level into /etc/hosts. |
| worker_entities.hostNetwork | bool | `false` | Share the host network namespace. Container ports then bind directly on the node, so they must not collide with anything else running there. |
| worker_entities.hostPID | bool | `false` | Share the host PID namespace (lets the container see and signal host processes). |
| worker_entities.imagePullSecrets | list | `[]` | Image credentials configuration. |
| worker_entities.initContainers | list | `[]` | Init containers to add to the app pod. |
| worker_entities.nodeSelector | object | `{}` | Default node selector for app. |
| worker_entities.podAnnotations | object | `{}` | Annotations for the app deployed pods. |
| worker_entities.podLabels | object | `{}` | Labels for the app deployed pods. |
| worker_entities.podSecurityContext | object | `{"fsGroup":1000,"fsGroupChangePolicy":"OnRootMismatch","runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000,"seccompProfile":{"type":"RuntimeDefault"}}` | Pod-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard. Rendered via `toYaml`, so any `PodSecurityContext` field is accepted. Adjust the UID/GID to whatever your image actually ships with - `runAsNonRoot` makes the kubelet refuse to start a container that would run as root, which is the intended failure mode rather than something to switch off. Set to `null` to omit the block entirely. |
| worker_entities.priorityClassName | string | `""` | PriorityClass to schedule the pods with (e.g. `system-node-critical` for a node agent that must not be evicted under pressure). |
| worker_entities.replicaCount | int | `1` | The number of application controller pods to run. Ignored when `deploymentType` is "DaemonSet" (one pod per node) or when `autoscaling.enabled` is true. |
| worker_entities.revisionHistoryLimit | int | `10` | Revision history limit for the app. |
| worker_entities.securityContext | object | `{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]},"privileged":false,"readOnlyRootFilesystem":true,"runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000}` | Container-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard: no privilege escalation, no capabilities, immutable root filesystem. Rendered via `toYaml`, so any `SecurityContext` field is accepted. Note `readOnlyRootFilesystem` requires the app to write only to mounted volumes - the default `volumes`/`volumeMounts` below provide an `emptyDir` on /tmp for that reason. Set to `null` to omit the block entirely. |
| worker_entities.terminationGracePeriodSeconds | int | `null` (Kubernetes default of 30) | Grace period, in seconds, given to the pod to shut down cleanly before it is killed. |
| worker_entities.tolerations | list | `[]` | Default tolerations for app. |
| worker_entities.topologySpreadConstraints | list | `[]` | Topology spread constraints used to spread the pods across failure domains. |
| worker_entities.updateStrategy | object | `{}` | Update strategy applied when `deploymentType` is "StatefulSet" or "DaemonSet" (ignored for a Deployment, which uses `strategy` above). Rendered verbatim via `toYaml`, so it takes the native `StatefulSetUpdateStrategy`/`DaemonSetUpdateStrategy` shape of the selected kind; left empty, Kubernetes applies its own default (`RollingUpdate` for both). |
| worker_entities.volumeClaims | list | `[]` | List of volumeClaims to add, rendered as the StatefulSet's `volumeClaimTemplates`. Requires `deploymentType: "StatefulSet"` - setting it on a Deployment or DaemonSet fails at render time rather than being silently dropped (use `volumes`/`extraVolumes` there instead). |
| worker_entities.volumeMounts | list | `[{"mountPath":"/tmp","name":"tmp"}]` | List of mounts to add (normally used with `volumes` or `volumeClaims`). Prefer this for mounts the chart itself always needs; use `extraVolumeMounts` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to the `/tmp` mount backing the hardened `readOnlyRootFilesystem` default (see `volumes` above). |
| worker_entities.volumes | list | `[{"emptyDir":{},"name":"tmp"}]` | List of volumes to add. Prefer this for volumes the chart itself always needs (e.g. security-hardening `emptyDir`s); use `extraVolumes` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to a `/tmp` `emptyDir`, which is what makes the default `securityContext.readOnlyRootFilesystem: true` usable - drop it only if you also relax that. Helm replaces lists wholesale rather than merging them, so overriding this key means restating the entries you want to keep. |

#### Autoscaling

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_entities.autoscaling.enabled | bool | `false` | Enable Horizontal Pod Autoscaler for the app. |
| worker_entities.autoscaling.maxReplicas | int | `3` | Maximum number of replicas for the app. |
| worker_entities.autoscaling.minReplicas | int | `1` | Minimum number of replicas for the app. |
| worker_entities.autoscaling.targetCPUUtilizationPercentage | int | `80` | Average CPU utilization percentage for the app. |
| worker_entities.autoscaling.targetMemoryUtilizationPercentage | int | `80` | Average memory utilization percentage for the app. |

#### GrpcRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_entities.grpcRoute.annotations | object | `{}` | Additional GRPCRoute annotations. |
| worker_entities.grpcRoute.enabled | bool | `false` | Enable a GRPCRoute resource for this service. |
| worker_entities.grpcRoute.hostnames | list | `[]` | Hostnames for the GRPCRoute to match. |
| worker_entities.grpcRoute.labels | object | `{}` | Additional GRPCRoute labels. |
| worker_entities.grpcRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the GRPCRoute to. |
| worker_entities.grpcRoute.rules | list | `[]` | Routing rules for the GRPCRoute. |

#### HttpRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_entities.httpRoute.annotations | object | `{}` | Additional HTTPRoute annotations. |
| worker_entities.httpRoute.enabled | bool | `false` | Enable an HTTPRoute resource for this service. |
| worker_entities.httpRoute.hostnames | list | `[]` | Hostnames for the HTTPRoute to match. |
| worker_entities.httpRoute.labels | object | `{}` | Additional HTTPRoute labels. |
| worker_entities.httpRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the HTTPRoute to. |
| worker_entities.httpRoute.rules | list | `[]` | Routing rules for the HTTPRoute. |

#### Image

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_entities.image.digest | string | `""` | Image digest (`sha256:...`). When set it takes precedence over `tag`, pinning the exact image content so the same release can never resolve to a different build - preferred over a mutable tag for anything you deploy to production. |
| worker_entities.image.pullPolicy | string | `"IfNotPresent"` | Image pull policy for the app. |
| worker_entities.image.registry | string | `"ghcr.io"` | Registry to use for the app. |
| worker_entities.image.repository | string | `"mitchou10/maboulangerie/worker-entities"` | Repository to use for the app. |
| worker_entities.image.tag | string | `""` | Tag to use for the app. Overrides the image tag whose default is the chart appVersion. |

#### Ingress

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_entities.ingress.annotations | object | `{}` | Additional ingress annotations. |
| worker_entities.ingress.className | string | `""` | Defines which ingress controller will implement the resource. |
| worker_entities.ingress.enabled | bool | `false` | Whether or not ingress should be enabled. |
| worker_entities.ingress.hosts[0].name | string | `"domain.local"` | Name of the host record. |
| worker_entities.ingress.hosts[0].paths | list | `[{"backend":{"portNumber":null,"serviceName":""},"path":"/","pathType":"Prefix"}]` | Paths of the host record to manage routing (avoids repeating the same host for multiple paths/backends). |
| worker_entities.ingress.hosts[0].paths[0].backend.portNumber | string | `nil` | Port used by the backend service linked to the path (leave null to use the app service port). |
| worker_entities.ingress.hosts[0].paths[0].backend.serviceName | string | `""` | Name of the backend service linked to the path (leave empty to use the app service). |
| worker_entities.ingress.hosts[0].paths[0].path | string | `"/"` | Path of the host record to manage routing. |
| worker_entities.ingress.hosts[0].paths[0].pathType | string | `"Prefix"` | Path type of the host record. |
| worker_entities.ingress.labels | object | `{}` | Additional ingress labels. |
| worker_entities.ingress.tls | list | `[]` | Enable TLS configuration. |

#### Metrics

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_entities.metrics.enabled | bool | `false` | Deploy metrics service. |
| worker_entities.metrics.service.annotations | object | `{}` | Metrics service annotations. |
| worker_entities.metrics.service.labels | object | `{}` | Metrics service labels. |
| worker_entities.metrics.service.port | int | `9000` | Metrics service port. |
| worker_entities.metrics.service.portName | string | `"metrics"` | Metrics service port name. |
| worker_entities.metrics.service.targetPort | int | `9000` | Metrics service target port. |
| worker_entities.metrics.service.type | string | `"ClusterIP"` | Type of metrics service to create. |
| worker_entities.metrics.serviceMonitor.annotations | object | `{}` | Prometheus ServiceMonitor annotations. |
| worker_entities.metrics.serviceMonitor.enabled | bool | `false` | Enable a prometheus ServiceMonitor. |
| worker_entities.metrics.serviceMonitor.endpoints[0].basicAuth.password | string | `""` | The secret in the service monitor namespace that contains the password for authentication. |
| worker_entities.metrics.serviceMonitor.endpoints[0].basicAuth.username | string | `""` | The secret in the service monitor namespace that contains the username for authentication. |
| worker_entities.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.key | string | `""` | Secret key to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| worker_entities.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.name | string | `""` | Secret name to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| worker_entities.metrics.serviceMonitor.endpoints[0].honorLabels | bool | `false` | When true, honorLabels preserves the metric’s labels when they collide with the target’s labels. |
| worker_entities.metrics.serviceMonitor.endpoints[0].interval | string | `"30s"` | Prometheus ServiceMonitor interval. |
| worker_entities.metrics.serviceMonitor.endpoints[0].metricRelabelings | list | `[]` | Prometheus MetricRelabelConfigs to apply to samples before ingestion. |
| worker_entities.metrics.serviceMonitor.endpoints[0].path | string | `"/metrics"` | Path used by the Prometheus ServiceMonitor to scrape metrics. |
| worker_entities.metrics.serviceMonitor.endpoints[0].relabelings | list | `[]` | Prometheus RelabelConfigs to apply to samples before scraping. |
| worker_entities.metrics.serviceMonitor.endpoints[0].scheme | string | `""` | Prometheus ServiceMonitor scheme. |
| worker_entities.metrics.serviceMonitor.endpoints[0].scrapeTimeout | string | `"10s"` | Prometheus ServiceMonitor scrapeTimeout. If empty, Prometheus uses the global scrape timeout unless it is less than the target's scrape interval value in which the latter is used. |
| worker_entities.metrics.serviceMonitor.endpoints[0].selector | object | `{}` | Prometheus ServiceMonitor selector. |
| worker_entities.metrics.serviceMonitor.endpoints[0].tlsConfig | object | `{}` | Prometheus ServiceMonitor tlsConfig. |
| worker_entities.metrics.serviceMonitor.labels | object | `{}` | Prometheus ServiceMonitor labels. |

#### NetworkPolicy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_entities.networkPolicy.annotations | object | `{}` | Annotations to be added to the app NetworkPolicy. |
| worker_entities.networkPolicy.create | bool | `false` | Create NetworkPolicy object for the app. The policy always selects this component's pods only (via its selector labels), never the whole namespace. |
| worker_entities.networkPolicy.egress | list | `[]` | Egress rules for the NetworkPolicy object. |
| worker_entities.networkPolicy.ingress | list | `[]` | Ingress rules for the NetworkPolicy object. |
| worker_entities.networkPolicy.labels | object | `{}` | Labels to be added to the app NetworkPolicy. |
| worker_entities.networkPolicy.policyTypes | list | `["Ingress"]` | Policy types used in the NetworkPolicy object. |

#### Pdb

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_entities.pdb.annotations | object | `{}` | Annotations to be added to app pdb. |
| worker_entities.pdb.enabled | bool | `false` | Deploy a PodDisruptionBudget for the app |
| worker_entities.pdb.labels | object | `{}` | Labels to be added to app pdb. |
| worker_entities.pdb.maxUnavailable | string | `""` | Number of pods that are unavailable after eviction as number or percentage (eg.: 50%). Has higher precedence over `worker_entities.pdb.minAvailable`. |
| worker_entities.pdb.minAvailable | string | `""` | Number of pods that are available after eviction as number or percentage (eg.: 50%). One of `minAvailable` / `maxUnavailable` must be set when `pdb.enabled` is true - a budget of 0 is the same as having no budget at all, so leaving both empty fails at render time. |

#### Probes

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_entities.probes.livenessProbe | string | `nil` |  |
| worker_entities.probes.readinessProbe | string | `nil` |  |
| worker_entities.probes.startupProbe | string | `nil` |  |

#### Resources

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_entities.resources.limits.memory | string | `"4Gi"` | Memory limit for the app. Loading the model peaks around 2.8 GB, before settling near 1.8 GB. |
| worker_entities.resources.requests.cpu | string | `"1"` | CPU request for the app. PyTorch uses several threads and a page takes a few seconds. |
| worker_entities.resources.requests.memory | string | `"2Gi"` | Memory request for the app. The model (about 1.8 GB once loaded) and a page of 60 lines (measured outside a container). |

#### Service

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_entities.service.enabled | bool | `false` | Whether or not to create a Service for the app. Set to `false` for components that don't accept traffic (e.g. a queue consumer with no `containerPort`). |
| worker_entities.service.extraPorts | list | `[]` | Extra service ports. |
| worker_entities.service.nodePort | int | `null` (allocated by Kubernetes) | Port used when type is `NodePort` to expose the service on the given node port. Left empty, Kubernetes allocates one from the configured node-port range, which avoids two releases of this chart colliding on the same hardcoded port. |
| worker_entities.service.port | int | `80` | Port used by the service. |
| worker_entities.service.portName | string | `"http"` | Port name used by the service. |
| worker_entities.service.protocol | string | `"TCP"` | Protocol used by the service. |
| worker_entities.service.type | string | `"ClusterIP"` | Type of service to create for the app. |

#### ServiceAccount

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_entities.serviceAccount.annotations | object | `{}` | Annotations applied to created service account. |
| worker_entities.serviceAccount.automountServiceAccountToken | bool | `false` | Should the service account access token be automount in the pod. |
| worker_entities.serviceAccount.clusterRole.create | bool | `false` | Should the clusterRole be created. |
| worker_entities.serviceAccount.clusterRole.rules | list | `[]` | ClusterRole rules associated with the service account. |
| worker_entities.serviceAccount.create | bool | `false` | Create a service account. |
| worker_entities.serviceAccount.enabled | bool | `false` | Enable the service account. |
| worker_entities.serviceAccount.name | string | `""` | Service account name. |
| worker_entities.serviceAccount.role.create | bool | `false` | Should the role be created. |
| worker_entities.serviceAccount.role.rules | list | `[]` | Role rules associated with the service account. |

#### Strategy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_entities.strategy.rollingUpdate.maxSurge | int | `1` | The maximum number of pods that can be scheduled above the desired number of pods. |
| worker_entities.strategy.rollingUpdate.maxUnavailable | int | `1` | The maximum number of pods that can be unavailable during the update process. |
| worker_entities.strategy.type | string | `"RollingUpdate"` | Strategy type used to replace old Pods by new ones, can be `Recreate` or `RollingUpdate`. Only applied when `deploymentType` is "Deployment". |

### WorkerLayout

#### General

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_layout.affinity | object | `{}` | Affinity used for app pod. |
| worker_layout.args | list | `[]` | Worker_layout container command args. |
| worker_layout.automountServiceAccountToken | bool | `false` | Mount the ServiceAccount token into the app pods. Defaults to false so a compromised container holds no API credentials; the API server does not need the token unless the app actually talks to the Kubernetes API. Applied at pod level so it holds even when `serviceAccount.name` points at an SA that automounts. |
| worker_layout.command | list | `[]` | Worker_layout container command. |
| worker_layout.containerPort | string | `nil` | Worker_layout container port number. Set to `null`/`0` (and disable `service`/probes) for components that don't listen on any port (e.g. a queue consumer). |
| worker_layout.containerPortName | string | `"http"` | Worker_layout container port name. |
| worker_layout.deploymentType | string | `"Deployment"` | Workload kind to deploy the app as. One of "Deployment", "StatefulSet" or "DaemonSet" (validated at render time - an unknown value fails instead of producing a release with no workload). Use the top-level `jobs` / `cronjobs` maps for one-off or scheduled workloads. Some values only apply to certain kinds: `replicaCount`/`autoscaling` and `strategy` are Deployment-only (`autoscaling` also works on a StatefulSet), `volumeClaims`/`extraVolumeClaims` are StatefulSet-only, and `updateStrategy` covers StatefulSet and DaemonSet. |
| worker_layout.dnsConfig | object | `{}` | Pod DNS configuration, merged with `dnsPolicy` by the kubelet. |
| worker_layout.dnsPolicy | string | `""` (`ClusterFirstWithHostNet` when `hostNetwork` is true) | Pod DNS policy. Left empty, it defaults to `ClusterFirstWithHostNet` when `hostNetwork` is true (otherwise a hostNetwork pod silently stops resolving cluster DNS) and to the Kubernetes default `ClusterFirst` when it isn't. |
| worker_layout.enableServiceLinks | bool | `false` | Inject the legacy `{SVC}_SERVICE_HOST`/`_PORT` environment variables for every Service in the namespace. Defaults to false: the variables are rarely used, leak the namespace's topology into every container, and can collide with the app's own configuration. Set to true only for an app that genuinely reads them. |
| worker_layout.enabled | bool | `false` | Déploie le worker layout (service `Layout`, queue Celery `layout`) : il analyse la mise en page d'une image d'un S3 (titres, textes, tableaux, figures...) avec le modèle PP-StructureV3 de PaddleOCR (ONNX Runtime). Désactivé par défaut : il demande un S3 et une clé de worker (voir `envSecret`). Voir worker/layout/README.md. |
| worker_layout.env | object | `{}` | Map or array of environment variables to inject into the app container (`valueFrom` supported). |
| worker_layout.envCm | object | `{"AWS_REGION":"us-east-1","CELERY_BROKER_URL":"redis://maboulangerie-redis:6379/0","CELERY_RESULT_BACKEND":"redis://maboulangerie-redis:6379/1","MABOULANGERIE_URL":"http://maboulangerie-backend","S3_BUCKET":"maboulangerie","S3_ENDPOINT_URL":""}` | Map of environment variables to inject into a configmap loaded by the app container (`valueFrom` not supported). |
| worker_layout.envFrom | list | `[]` | Worker_layout container env variables loaded from configmap or secret reference. List or map (merged with `global.envFrom` above, global entries first); see `global.envFrom` for both forms. |
| worker_layout.envSecret | object | `{}` | Map of environment variables to inject into a secret loaded by the app container (`valueFrom` not supported). Values placed here are stored in plain text in the values file AND in the Helm release secret, so use it for non-sensitive-but-secret-shaped config only. For real credentials prefer referencing a Secret you manage elsewhere via `envFrom`, or have an operator materialise it (see the `VaultStaticSecret` example under `extraObjects`). |
| worker_layout.extraContainers | list | `[]` | Extra containers to add to the app pod as sidecars. |
| worker_layout.extraPorts | list | `[]` | Worker_layout extra container ports. |
| worker_layout.extraVolumeClaims | list | `[]` | Additional volumeClaims to add, concatenated with `volumeClaims` above at render time. |
| worker_layout.extraVolumeMounts | list | `[]` | Additional volumeMounts to add, concatenated with `volumeMounts` above at render time. |
| worker_layout.extraVolumes | list | `[]` | Additional volumes to add, concatenated with `volumes` above at render time (e.g. to mount a cert or config from a values override without repeating the chart's own volumes). |
| worker_layout.hostAliases | list | `[]` | Host aliases that will be injected at pod-level into /etc/hosts. |
| worker_layout.hostNetwork | bool | `false` | Share the host network namespace. Container ports then bind directly on the node, so they must not collide with anything else running there. |
| worker_layout.hostPID | bool | `false` | Share the host PID namespace (lets the container see and signal host processes). |
| worker_layout.imagePullSecrets | list | `[]` | Image credentials configuration. |
| worker_layout.initContainers | list | `[]` | Init containers to add to the app pod. |
| worker_layout.nodeSelector | object | `{}` | Default node selector for app. |
| worker_layout.podAnnotations | object | `{}` | Annotations for the app deployed pods. |
| worker_layout.podLabels | object | `{}` | Labels for the app deployed pods. |
| worker_layout.podSecurityContext | object | `{"fsGroup":1000,"fsGroupChangePolicy":"OnRootMismatch","runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000,"seccompProfile":{"type":"RuntimeDefault"}}` | Pod-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard. Rendered via `toYaml`, so any `PodSecurityContext` field is accepted. Adjust the UID/GID to whatever your image actually ships with - `runAsNonRoot` makes the kubelet refuse to start a container that would run as root, which is the intended failure mode rather than something to switch off. Set to `null` to omit the block entirely. |
| worker_layout.priorityClassName | string | `""` | PriorityClass to schedule the pods with (e.g. `system-node-critical` for a node agent that must not be evicted under pressure). |
| worker_layout.replicaCount | int | `1` | The number of application controller pods to run. Ignored when `deploymentType` is "DaemonSet" (one pod per node) or when `autoscaling.enabled` is true. |
| worker_layout.revisionHistoryLimit | int | `10` | Revision history limit for the app. |
| worker_layout.securityContext | object | `{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]},"privileged":false,"readOnlyRootFilesystem":true,"runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000}` | Container-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard: no privilege escalation, no capabilities, immutable root filesystem. Rendered via `toYaml`, so any `SecurityContext` field is accepted. Note `readOnlyRootFilesystem` requires the app to write only to mounted volumes - the default `volumes`/`volumeMounts` below provide an `emptyDir` on /tmp for that reason. Set to `null` to omit the block entirely. |
| worker_layout.terminationGracePeriodSeconds | int | `null` (Kubernetes default of 30) | Grace period, in seconds, given to the pod to shut down cleanly before it is killed. |
| worker_layout.tolerations | list | `[]` | Default tolerations for app. |
| worker_layout.topologySpreadConstraints | list | `[]` | Topology spread constraints used to spread the pods across failure domains. |
| worker_layout.updateStrategy | object | `{}` | Update strategy applied when `deploymentType` is "StatefulSet" or "DaemonSet" (ignored for a Deployment, which uses `strategy` above). Rendered verbatim via `toYaml`, so it takes the native `StatefulSetUpdateStrategy`/`DaemonSetUpdateStrategy` shape of the selected kind; left empty, Kubernetes applies its own default (`RollingUpdate` for both). |
| worker_layout.volumeClaims | list | `[]` | List of volumeClaims to add, rendered as the StatefulSet's `volumeClaimTemplates`. Requires `deploymentType: "StatefulSet"` - setting it on a Deployment or DaemonSet fails at render time rather than being silently dropped (use `volumes`/`extraVolumes` there instead). |
| worker_layout.volumeMounts | list | `[{"mountPath":"/tmp","name":"tmp"}]` | List of mounts to add (normally used with `volumes` or `volumeClaims`). Prefer this for mounts the chart itself always needs; use `extraVolumeMounts` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to the `/tmp` mount backing the hardened `readOnlyRootFilesystem` default (see `volumes` above). |
| worker_layout.volumes | list | `[{"emptyDir":{},"name":"tmp"}]` | List of volumes to add. Prefer this for volumes the chart itself always needs (e.g. security-hardening `emptyDir`s); use `extraVolumes` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to a `/tmp` `emptyDir`, which is what makes the default `securityContext.readOnlyRootFilesystem: true` usable - drop it only if you also relax that. Helm replaces lists wholesale rather than merging them, so overriding this key means restating the entries you want to keep. |

#### Autoscaling

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_layout.autoscaling.enabled | bool | `false` | Enable Horizontal Pod Autoscaler for the app. |
| worker_layout.autoscaling.maxReplicas | int | `3` | Maximum number of replicas for the app. |
| worker_layout.autoscaling.minReplicas | int | `1` | Minimum number of replicas for the app. |
| worker_layout.autoscaling.targetCPUUtilizationPercentage | int | `80` | Average CPU utilization percentage for the app. |
| worker_layout.autoscaling.targetMemoryUtilizationPercentage | int | `80` | Average memory utilization percentage for the app. |

#### GrpcRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_layout.grpcRoute.annotations | object | `{}` | Additional GRPCRoute annotations. |
| worker_layout.grpcRoute.enabled | bool | `false` | Enable a GRPCRoute resource for this service. |
| worker_layout.grpcRoute.hostnames | list | `[]` | Hostnames for the GRPCRoute to match. |
| worker_layout.grpcRoute.labels | object | `{}` | Additional GRPCRoute labels. |
| worker_layout.grpcRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the GRPCRoute to. |
| worker_layout.grpcRoute.rules | list | `[]` | Routing rules for the GRPCRoute. |

#### HttpRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_layout.httpRoute.annotations | object | `{}` | Additional HTTPRoute annotations. |
| worker_layout.httpRoute.enabled | bool | `false` | Enable an HTTPRoute resource for this service. |
| worker_layout.httpRoute.hostnames | list | `[]` | Hostnames for the HTTPRoute to match. |
| worker_layout.httpRoute.labels | object | `{}` | Additional HTTPRoute labels. |
| worker_layout.httpRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the HTTPRoute to. |
| worker_layout.httpRoute.rules | list | `[]` | Routing rules for the HTTPRoute. |

#### Image

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_layout.image.digest | string | `""` | Image digest (`sha256:...`). When set it takes precedence over `tag`, pinning the exact image content so the same release can never resolve to a different build - preferred over a mutable tag for anything you deploy to production. |
| worker_layout.image.pullPolicy | string | `"IfNotPresent"` | Image pull policy for the app. |
| worker_layout.image.registry | string | `"ghcr.io"` | Registry to use for the app. |
| worker_layout.image.repository | string | `"mitchou10/maboulangerie/worker-layout"` | Repository to use for the app. |
| worker_layout.image.tag | string | `""` | Tag to use for the app. Overrides the image tag whose default is the chart appVersion. |

#### Ingress

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_layout.ingress.annotations | object | `{}` | Additional ingress annotations. |
| worker_layout.ingress.className | string | `""` | Defines which ingress controller will implement the resource. |
| worker_layout.ingress.enabled | bool | `false` | Whether or not ingress should be enabled. |
| worker_layout.ingress.hosts[0].name | string | `"domain.local"` | Name of the host record. |
| worker_layout.ingress.hosts[0].paths | list | `[{"backend":{"portNumber":null,"serviceName":""},"path":"/","pathType":"Prefix"}]` | Paths of the host record to manage routing (avoids repeating the same host for multiple paths/backends). |
| worker_layout.ingress.hosts[0].paths[0].backend.portNumber | string | `nil` | Port used by the backend service linked to the path (leave null to use the app service port). |
| worker_layout.ingress.hosts[0].paths[0].backend.serviceName | string | `""` | Name of the backend service linked to the path (leave empty to use the app service). |
| worker_layout.ingress.hosts[0].paths[0].path | string | `"/"` | Path of the host record to manage routing. |
| worker_layout.ingress.hosts[0].paths[0].pathType | string | `"Prefix"` | Path type of the host record. |
| worker_layout.ingress.labels | object | `{}` | Additional ingress labels. |
| worker_layout.ingress.tls | list | `[]` | Enable TLS configuration. |

#### Metrics

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_layout.metrics.enabled | bool | `false` | Deploy metrics service. |
| worker_layout.metrics.service.annotations | object | `{}` | Metrics service annotations. |
| worker_layout.metrics.service.labels | object | `{}` | Metrics service labels. |
| worker_layout.metrics.service.port | int | `9000` | Metrics service port. |
| worker_layout.metrics.service.portName | string | `"metrics"` | Metrics service port name. |
| worker_layout.metrics.service.targetPort | int | `9000` | Metrics service target port. |
| worker_layout.metrics.service.type | string | `"ClusterIP"` | Type of metrics service to create. |
| worker_layout.metrics.serviceMonitor.annotations | object | `{}` | Prometheus ServiceMonitor annotations. |
| worker_layout.metrics.serviceMonitor.enabled | bool | `false` | Enable a prometheus ServiceMonitor. |
| worker_layout.metrics.serviceMonitor.endpoints[0].basicAuth.password | string | `""` | The secret in the service monitor namespace that contains the password for authentication. |
| worker_layout.metrics.serviceMonitor.endpoints[0].basicAuth.username | string | `""` | The secret in the service monitor namespace that contains the username for authentication. |
| worker_layout.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.key | string | `""` | Secret key to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| worker_layout.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.name | string | `""` | Secret name to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| worker_layout.metrics.serviceMonitor.endpoints[0].honorLabels | bool | `false` | When true, honorLabels preserves the metric’s labels when they collide with the target’s labels. |
| worker_layout.metrics.serviceMonitor.endpoints[0].interval | string | `"30s"` | Prometheus ServiceMonitor interval. |
| worker_layout.metrics.serviceMonitor.endpoints[0].metricRelabelings | list | `[]` | Prometheus MetricRelabelConfigs to apply to samples before ingestion. |
| worker_layout.metrics.serviceMonitor.endpoints[0].path | string | `"/metrics"` | Path used by the Prometheus ServiceMonitor to scrape metrics. |
| worker_layout.metrics.serviceMonitor.endpoints[0].relabelings | list | `[]` | Prometheus RelabelConfigs to apply to samples before scraping. |
| worker_layout.metrics.serviceMonitor.endpoints[0].scheme | string | `""` | Prometheus ServiceMonitor scheme. |
| worker_layout.metrics.serviceMonitor.endpoints[0].scrapeTimeout | string | `"10s"` | Prometheus ServiceMonitor scrapeTimeout. If empty, Prometheus uses the global scrape timeout unless it is less than the target's scrape interval value in which the latter is used. |
| worker_layout.metrics.serviceMonitor.endpoints[0].selector | object | `{}` | Prometheus ServiceMonitor selector. |
| worker_layout.metrics.serviceMonitor.endpoints[0].tlsConfig | object | `{}` | Prometheus ServiceMonitor tlsConfig. |
| worker_layout.metrics.serviceMonitor.labels | object | `{}` | Prometheus ServiceMonitor labels. |

#### NetworkPolicy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_layout.networkPolicy.annotations | object | `{}` | Annotations to be added to the app NetworkPolicy. |
| worker_layout.networkPolicy.create | bool | `false` | Create NetworkPolicy object for the app. The policy always selects this component's pods only (via its selector labels), never the whole namespace. |
| worker_layout.networkPolicy.egress | list | `[]` | Egress rules for the NetworkPolicy object. |
| worker_layout.networkPolicy.ingress | list | `[]` | Ingress rules for the NetworkPolicy object. |
| worker_layout.networkPolicy.labels | object | `{}` | Labels to be added to the app NetworkPolicy. |
| worker_layout.networkPolicy.policyTypes | list | `["Ingress"]` | Policy types used in the NetworkPolicy object. |

#### Pdb

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_layout.pdb.annotations | object | `{}` | Annotations to be added to app pdb. |
| worker_layout.pdb.enabled | bool | `false` | Deploy a PodDisruptionBudget for the app |
| worker_layout.pdb.labels | object | `{}` | Labels to be added to app pdb. |
| worker_layout.pdb.maxUnavailable | string | `""` | Number of pods that are unavailable after eviction as number or percentage (eg.: 50%). Has higher precedence over `worker_layout.pdb.minAvailable`. |
| worker_layout.pdb.minAvailable | string | `""` | Number of pods that are available after eviction as number or percentage (eg.: 50%). One of `minAvailable` / `maxUnavailable` must be set when `pdb.enabled` is true - a budget of 0 is the same as having no budget at all, so leaving both empty fails at render time. |

#### Probes

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_layout.probes.livenessProbe | string | `nil` |  |
| worker_layout.probes.readinessProbe | string | `nil` |  |
| worker_layout.probes.startupProbe | string | `nil` |  |

#### Resources

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_layout.resources.limits.memory | string | `"2Gi"` | Memory limit for the app. |
| worker_layout.resources.requests.cpu | string | `"500m"` | CPU request for the app. ONNX Runtime uses several threads and a page takes about a second. |
| worker_layout.resources.requests.memory | string | `"1Gi"` | Memory request for the app. The ONNX model (124 MB) and a full A4 page peak around 930 MB (measured outside a container). |

#### Service

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_layout.service.enabled | bool | `false` | Whether or not to create a Service for the app. Set to `false` for components that don't accept traffic (e.g. a queue consumer with no `containerPort`). |
| worker_layout.service.extraPorts | list | `[]` | Extra service ports. |
| worker_layout.service.nodePort | int | `null` (allocated by Kubernetes) | Port used when type is `NodePort` to expose the service on the given node port. Left empty, Kubernetes allocates one from the configured node-port range, which avoids two releases of this chart colliding on the same hardcoded port. |
| worker_layout.service.port | int | `80` | Port used by the service. |
| worker_layout.service.portName | string | `"http"` | Port name used by the service. |
| worker_layout.service.protocol | string | `"TCP"` | Protocol used by the service. |
| worker_layout.service.type | string | `"ClusterIP"` | Type of service to create for the app. |

#### ServiceAccount

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_layout.serviceAccount.annotations | object | `{}` | Annotations applied to created service account. |
| worker_layout.serviceAccount.automountServiceAccountToken | bool | `false` | Should the service account access token be automount in the pod. |
| worker_layout.serviceAccount.clusterRole.create | bool | `false` | Should the clusterRole be created. |
| worker_layout.serviceAccount.clusterRole.rules | list | `[]` | ClusterRole rules associated with the service account. |
| worker_layout.serviceAccount.create | bool | `false` | Create a service account. |
| worker_layout.serviceAccount.enabled | bool | `false` | Enable the service account. |
| worker_layout.serviceAccount.name | string | `""` | Service account name. |
| worker_layout.serviceAccount.role.create | bool | `false` | Should the role be created. |
| worker_layout.serviceAccount.role.rules | list | `[]` | Role rules associated with the service account. |

#### Strategy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_layout.strategy.rollingUpdate.maxSurge | int | `1` | The maximum number of pods that can be scheduled above the desired number of pods. |
| worker_layout.strategy.rollingUpdate.maxUnavailable | int | `1` | The maximum number of pods that can be unavailable during the update process. |
| worker_layout.strategy.type | string | `"RollingUpdate"` | Strategy type used to replace old Pods by new ones, can be `Recreate` or `RollingUpdate`. Only applied when `deploymentType` is "Deployment". |

### WorkerOcr

#### General

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_ocr.affinity | object | `{}` | Affinity used for app pod. |
| worker_ocr.args | list | `[]` | Worker_ocr container command args. |
| worker_ocr.automountServiceAccountToken | bool | `false` | Mount the ServiceAccount token into the app pods. Defaults to false so a compromised container holds no API credentials; the API server does not need the token unless the app actually talks to the Kubernetes API. Applied at pod level so it holds even when `serviceAccount.name` points at an SA that automounts. |
| worker_ocr.command | list | `[]` | Worker_ocr container command. |
| worker_ocr.containerPort | string | `nil` | Worker_ocr container port number. Set to `null`/`0` (and disable `service`/probes) for components that don't listen on any port (e.g. a queue consumer). |
| worker_ocr.containerPortName | string | `"http"` | Worker_ocr container port name. |
| worker_ocr.deploymentType | string | `"Deployment"` | Workload kind to deploy the app as. One of "Deployment", "StatefulSet" or "DaemonSet" (validated at render time - an unknown value fails instead of producing a release with no workload). Use the top-level `jobs` / `cronjobs` maps for one-off or scheduled workloads. Some values only apply to certain kinds: `replicaCount`/`autoscaling` and `strategy` are Deployment-only (`autoscaling` also works on a StatefulSet), `volumeClaims`/`extraVolumeClaims` are StatefulSet-only, and `updateStrategy` covers StatefulSet and DaemonSet. |
| worker_ocr.dnsConfig | object | `{}` | Pod DNS configuration, merged with `dnsPolicy` by the kubelet. |
| worker_ocr.dnsPolicy | string | `""` (`ClusterFirstWithHostNet` when `hostNetwork` is true) | Pod DNS policy. Left empty, it defaults to `ClusterFirstWithHostNet` when `hostNetwork` is true (otherwise a hostNetwork pod silently stops resolving cluster DNS) and to the Kubernetes default `ClusterFirst` when it isn't. |
| worker_ocr.enableServiceLinks | bool | `false` | Inject the legacy `{SVC}_SERVICE_HOST`/`_PORT` environment variables for every Service in the namespace. Defaults to false: the variables are rarely used, leak the namespace's topology into every container, and can collide with the app's own configuration. Set to true only for an app that genuinely reads them. |
| worker_ocr.enabled | bool | `false` | Déploie le worker OCR (service `OCR`) : il lit une image d'un S3 avec les modèles PaddleOCR (ONNX Runtime) et rend le texte et les boîtes. Désactivé par défaut : il demande un S3 et une clé de worker (voir `envSecret`). Voir worker/ocr/README.md. |
| worker_ocr.env | object | `{}` | Map or array of environment variables to inject into the app container (`valueFrom` supported). |
| worker_ocr.envCm | object | `{"AWS_REGION":"us-east-1","CELERY_BROKER_URL":"redis://maboulangerie-redis:6379/0","CELERY_RESULT_BACKEND":"redis://maboulangerie-redis:6379/1","MABOULANGERIE_URL":"http://maboulangerie-backend","S3_BUCKET":"maboulangerie","S3_ENDPOINT_URL":""}` | Map of environment variables to inject into a configmap loaded by the app container (`valueFrom` not supported). |
| worker_ocr.envFrom | list | `[]` | Worker_ocr container env variables loaded from configmap or secret reference. List or map (merged with `global.envFrom` above, global entries first); see `global.envFrom` for both forms. |
| worker_ocr.envSecret | object | `{}` | Map of environment variables to inject into a secret loaded by the app container (`valueFrom` not supported). Values placed here are stored in plain text in the values file AND in the Helm release secret, so use it for non-sensitive-but-secret-shaped config only. For real credentials prefer referencing a Secret you manage elsewhere via `envFrom`, or have an operator materialise it (see the `VaultStaticSecret` example under `extraObjects`). |
| worker_ocr.extraContainers | list | `[]` | Extra containers to add to the app pod as sidecars. |
| worker_ocr.extraPorts | list | `[]` | Worker_ocr extra container ports. |
| worker_ocr.extraVolumeClaims | list | `[]` | Additional volumeClaims to add, concatenated with `volumeClaims` above at render time. |
| worker_ocr.extraVolumeMounts | list | `[]` | Additional volumeMounts to add, concatenated with `volumeMounts` above at render time. |
| worker_ocr.extraVolumes | list | `[]` | Additional volumes to add, concatenated with `volumes` above at render time (e.g. to mount a cert or config from a values override without repeating the chart's own volumes). |
| worker_ocr.hostAliases | list | `[]` | Host aliases that will be injected at pod-level into /etc/hosts. |
| worker_ocr.hostNetwork | bool | `false` | Share the host network namespace. Container ports then bind directly on the node, so they must not collide with anything else running there. |
| worker_ocr.hostPID | bool | `false` | Share the host PID namespace (lets the container see and signal host processes). |
| worker_ocr.imagePullSecrets | list | `[]` | Image credentials configuration. |
| worker_ocr.initContainers | list | `[]` | Init containers to add to the app pod. |
| worker_ocr.nodeSelector | object | `{}` | Default node selector for app. |
| worker_ocr.podAnnotations | object | `{}` | Annotations for the app deployed pods. |
| worker_ocr.podLabels | object | `{}` | Labels for the app deployed pods. |
| worker_ocr.podSecurityContext | object | `{"fsGroup":1000,"fsGroupChangePolicy":"OnRootMismatch","runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000,"seccompProfile":{"type":"RuntimeDefault"}}` | Pod-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard. Rendered via `toYaml`, so any `PodSecurityContext` field is accepted. Adjust the UID/GID to whatever your image actually ships with - `runAsNonRoot` makes the kubelet refuse to start a container that would run as root, which is the intended failure mode rather than something to switch off. Set to `null` to omit the block entirely. |
| worker_ocr.priorityClassName | string | `""` | PriorityClass to schedule the pods with (e.g. `system-node-critical` for a node agent that must not be evicted under pressure). |
| worker_ocr.replicaCount | int | `1` | The number of application controller pods to run. Ignored when `deploymentType` is "DaemonSet" (one pod per node) or when `autoscaling.enabled` is true. |
| worker_ocr.revisionHistoryLimit | int | `10` | Revision history limit for the app. |
| worker_ocr.securityContext | object | `{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]},"privileged":false,"readOnlyRootFilesystem":true,"runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000}` | Container-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard: no privilege escalation, no capabilities, immutable root filesystem. Rendered via `toYaml`, so any `SecurityContext` field is accepted. Note `readOnlyRootFilesystem` requires the app to write only to mounted volumes - the default `volumes`/`volumeMounts` below provide an `emptyDir` on /tmp for that reason. Set to `null` to omit the block entirely. |
| worker_ocr.terminationGracePeriodSeconds | int | `null` (Kubernetes default of 30) | Grace period, in seconds, given to the pod to shut down cleanly before it is killed. |
| worker_ocr.tolerations | list | `[]` | Default tolerations for app. |
| worker_ocr.topologySpreadConstraints | list | `[]` | Topology spread constraints used to spread the pods across failure domains. |
| worker_ocr.updateStrategy | object | `{}` | Update strategy applied when `deploymentType` is "StatefulSet" or "DaemonSet" (ignored for a Deployment, which uses `strategy` above). Rendered verbatim via `toYaml`, so it takes the native `StatefulSetUpdateStrategy`/`DaemonSetUpdateStrategy` shape of the selected kind; left empty, Kubernetes applies its own default (`RollingUpdate` for both). |
| worker_ocr.volumeClaims | list | `[]` | List of volumeClaims to add, rendered as the StatefulSet's `volumeClaimTemplates`. Requires `deploymentType: "StatefulSet"` - setting it on a Deployment or DaemonSet fails at render time rather than being silently dropped (use `volumes`/`extraVolumes` there instead). |
| worker_ocr.volumeMounts | list | `[{"mountPath":"/tmp","name":"tmp"}]` | List of mounts to add (normally used with `volumes` or `volumeClaims`). Prefer this for mounts the chart itself always needs; use `extraVolumeMounts` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to the `/tmp` mount backing the hardened `readOnlyRootFilesystem` default (see `volumes` above). |
| worker_ocr.volumes | list | `[{"emptyDir":{},"name":"tmp"}]` | List of volumes to add. Prefer this for volumes the chart itself always needs (e.g. security-hardening `emptyDir`s); use `extraVolumes` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to a `/tmp` `emptyDir`, which is what makes the default `securityContext.readOnlyRootFilesystem: true` usable - drop it only if you also relax that. Helm replaces lists wholesale rather than merging them, so overriding this key means restating the entries you want to keep. |

#### Autoscaling

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_ocr.autoscaling.enabled | bool | `false` | Enable Horizontal Pod Autoscaler for the app. |
| worker_ocr.autoscaling.maxReplicas | int | `3` | Maximum number of replicas for the app. |
| worker_ocr.autoscaling.minReplicas | int | `1` | Minimum number of replicas for the app. |
| worker_ocr.autoscaling.targetCPUUtilizationPercentage | int | `80` | Average CPU utilization percentage for the app. |
| worker_ocr.autoscaling.targetMemoryUtilizationPercentage | int | `80` | Average memory utilization percentage for the app. |

#### GrpcRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_ocr.grpcRoute.annotations | object | `{}` | Additional GRPCRoute annotations. |
| worker_ocr.grpcRoute.enabled | bool | `false` | Enable a GRPCRoute resource for this service. |
| worker_ocr.grpcRoute.hostnames | list | `[]` | Hostnames for the GRPCRoute to match. |
| worker_ocr.grpcRoute.labels | object | `{}` | Additional GRPCRoute labels. |
| worker_ocr.grpcRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the GRPCRoute to. |
| worker_ocr.grpcRoute.rules | list | `[]` | Routing rules for the GRPCRoute. |

#### HttpRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_ocr.httpRoute.annotations | object | `{}` | Additional HTTPRoute annotations. |
| worker_ocr.httpRoute.enabled | bool | `false` | Enable an HTTPRoute resource for this service. |
| worker_ocr.httpRoute.hostnames | list | `[]` | Hostnames for the HTTPRoute to match. |
| worker_ocr.httpRoute.labels | object | `{}` | Additional HTTPRoute labels. |
| worker_ocr.httpRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the HTTPRoute to. |
| worker_ocr.httpRoute.rules | list | `[]` | Routing rules for the HTTPRoute. |

#### Image

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_ocr.image.digest | string | `""` | Image digest (`sha256:...`). When set it takes precedence over `tag`, pinning the exact image content so the same release can never resolve to a different build - preferred over a mutable tag for anything you deploy to production. |
| worker_ocr.image.pullPolicy | string | `"IfNotPresent"` | Image pull policy for the app. |
| worker_ocr.image.registry | string | `"ghcr.io"` | Registry to use for the app. |
| worker_ocr.image.repository | string | `"mitchou10/maboulangerie/worker-ocr"` | Repository to use for the app. |
| worker_ocr.image.tag | string | `""` | Tag to use for the app. Overrides the image tag whose default is the chart appVersion. |

#### Ingress

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_ocr.ingress.annotations | object | `{}` | Additional ingress annotations. |
| worker_ocr.ingress.className | string | `""` | Defines which ingress controller will implement the resource. |
| worker_ocr.ingress.enabled | bool | `false` | Whether or not ingress should be enabled. |
| worker_ocr.ingress.hosts[0].name | string | `"domain.local"` | Name of the host record. |
| worker_ocr.ingress.hosts[0].paths | list | `[{"backend":{"portNumber":null,"serviceName":""},"path":"/","pathType":"Prefix"}]` | Paths of the host record to manage routing (avoids repeating the same host for multiple paths/backends). |
| worker_ocr.ingress.hosts[0].paths[0].backend.portNumber | string | `nil` | Port used by the backend service linked to the path (leave null to use the app service port). |
| worker_ocr.ingress.hosts[0].paths[0].backend.serviceName | string | `""` | Name of the backend service linked to the path (leave empty to use the app service). |
| worker_ocr.ingress.hosts[0].paths[0].path | string | `"/"` | Path of the host record to manage routing. |
| worker_ocr.ingress.hosts[0].paths[0].pathType | string | `"Prefix"` | Path type of the host record. |
| worker_ocr.ingress.labels | object | `{}` | Additional ingress labels. |
| worker_ocr.ingress.tls | list | `[]` | Enable TLS configuration. |

#### Metrics

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_ocr.metrics.enabled | bool | `false` | Deploy metrics service. |
| worker_ocr.metrics.service.annotations | object | `{}` | Metrics service annotations. |
| worker_ocr.metrics.service.labels | object | `{}` | Metrics service labels. |
| worker_ocr.metrics.service.port | int | `9000` | Metrics service port. |
| worker_ocr.metrics.service.portName | string | `"metrics"` | Metrics service port name. |
| worker_ocr.metrics.service.targetPort | int | `9000` | Metrics service target port. |
| worker_ocr.metrics.service.type | string | `"ClusterIP"` | Type of metrics service to create. |
| worker_ocr.metrics.serviceMonitor.annotations | object | `{}` | Prometheus ServiceMonitor annotations. |
| worker_ocr.metrics.serviceMonitor.enabled | bool | `false` | Enable a prometheus ServiceMonitor. |
| worker_ocr.metrics.serviceMonitor.endpoints[0].basicAuth.password | string | `""` | The secret in the service monitor namespace that contains the password for authentication. |
| worker_ocr.metrics.serviceMonitor.endpoints[0].basicAuth.username | string | `""` | The secret in the service monitor namespace that contains the username for authentication. |
| worker_ocr.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.key | string | `""` | Secret key to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| worker_ocr.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.name | string | `""` | Secret name to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| worker_ocr.metrics.serviceMonitor.endpoints[0].honorLabels | bool | `false` | When true, honorLabels preserves the metric’s labels when they collide with the target’s labels. |
| worker_ocr.metrics.serviceMonitor.endpoints[0].interval | string | `"30s"` | Prometheus ServiceMonitor interval. |
| worker_ocr.metrics.serviceMonitor.endpoints[0].metricRelabelings | list | `[]` | Prometheus MetricRelabelConfigs to apply to samples before ingestion. |
| worker_ocr.metrics.serviceMonitor.endpoints[0].path | string | `"/metrics"` | Path used by the Prometheus ServiceMonitor to scrape metrics. |
| worker_ocr.metrics.serviceMonitor.endpoints[0].relabelings | list | `[]` | Prometheus RelabelConfigs to apply to samples before scraping. |
| worker_ocr.metrics.serviceMonitor.endpoints[0].scheme | string | `""` | Prometheus ServiceMonitor scheme. |
| worker_ocr.metrics.serviceMonitor.endpoints[0].scrapeTimeout | string | `"10s"` | Prometheus ServiceMonitor scrapeTimeout. If empty, Prometheus uses the global scrape timeout unless it is less than the target's scrape interval value in which the latter is used. |
| worker_ocr.metrics.serviceMonitor.endpoints[0].selector | object | `{}` | Prometheus ServiceMonitor selector. |
| worker_ocr.metrics.serviceMonitor.endpoints[0].tlsConfig | object | `{}` | Prometheus ServiceMonitor tlsConfig. |
| worker_ocr.metrics.serviceMonitor.labels | object | `{}` | Prometheus ServiceMonitor labels. |

#### NetworkPolicy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_ocr.networkPolicy.annotations | object | `{}` | Annotations to be added to the app NetworkPolicy. |
| worker_ocr.networkPolicy.create | bool | `false` | Create NetworkPolicy object for the app. The policy always selects this component's pods only (via its selector labels), never the whole namespace. |
| worker_ocr.networkPolicy.egress | list | `[]` | Egress rules for the NetworkPolicy object. |
| worker_ocr.networkPolicy.ingress | list | `[]` | Ingress rules for the NetworkPolicy object. |
| worker_ocr.networkPolicy.labels | object | `{}` | Labels to be added to the app NetworkPolicy. |
| worker_ocr.networkPolicy.policyTypes | list | `["Ingress"]` | Policy types used in the NetworkPolicy object. |

#### Pdb

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_ocr.pdb.annotations | object | `{}` | Annotations to be added to app pdb. |
| worker_ocr.pdb.enabled | bool | `false` | Deploy a PodDisruptionBudget for the app |
| worker_ocr.pdb.labels | object | `{}` | Labels to be added to app pdb. |
| worker_ocr.pdb.maxUnavailable | string | `""` | Number of pods that are unavailable after eviction as number or percentage (eg.: 50%). Has higher precedence over `worker_ocr.pdb.minAvailable`. |
| worker_ocr.pdb.minAvailable | string | `""` | Number of pods that are available after eviction as number or percentage (eg.: 50%). One of `minAvailable` / `maxUnavailable` must be set when `pdb.enabled` is true - a budget of 0 is the same as having no budget at all, so leaving both empty fails at render time. |

#### Probes

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_ocr.probes.livenessProbe | string | `nil` |  |
| worker_ocr.probes.readinessProbe | string | `nil` |  |
| worker_ocr.probes.startupProbe | string | `nil` |  |

#### Resources

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_ocr.resources.limits.memory | string | `"2Gi"` | Memory limit for the app. |
| worker_ocr.resources.requests.cpu | string | `"500m"` | CPU request for the app. ONNX Runtime uses several threads and a page takes a few seconds. |
| worker_ocr.resources.requests.memory | string | `"768Mi"` | Memory request for the app. The ONNX models and a full A4 page at 150 dpi peak around 680 MB (measured outside a container). |

#### Service

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_ocr.service.enabled | bool | `false` | Whether or not to create a Service for the app. Set to `false` for components that don't accept traffic (e.g. a queue consumer with no `containerPort`). |
| worker_ocr.service.extraPorts | list | `[]` | Extra service ports. |
| worker_ocr.service.nodePort | int | `null` (allocated by Kubernetes) | Port used when type is `NodePort` to expose the service on the given node port. Left empty, Kubernetes allocates one from the configured node-port range, which avoids two releases of this chart colliding on the same hardcoded port. |
| worker_ocr.service.port | int | `80` | Port used by the service. |
| worker_ocr.service.portName | string | `"http"` | Port name used by the service. |
| worker_ocr.service.protocol | string | `"TCP"` | Protocol used by the service. |
| worker_ocr.service.type | string | `"ClusterIP"` | Type of service to create for the app. |

#### ServiceAccount

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_ocr.serviceAccount.annotations | object | `{}` | Annotations applied to created service account. |
| worker_ocr.serviceAccount.automountServiceAccountToken | bool | `false` | Should the service account access token be automount in the pod. |
| worker_ocr.serviceAccount.clusterRole.create | bool | `false` | Should the clusterRole be created. |
| worker_ocr.serviceAccount.clusterRole.rules | list | `[]` | ClusterRole rules associated with the service account. |
| worker_ocr.serviceAccount.create | bool | `false` | Create a service account. |
| worker_ocr.serviceAccount.enabled | bool | `false` | Enable the service account. |
| worker_ocr.serviceAccount.name | string | `""` | Service account name. |
| worker_ocr.serviceAccount.role.create | bool | `false` | Should the role be created. |
| worker_ocr.serviceAccount.role.rules | list | `[]` | Role rules associated with the service account. |

#### Strategy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_ocr.strategy.rollingUpdate.maxSurge | int | `1` | The maximum number of pods that can be scheduled above the desired number of pods. |
| worker_ocr.strategy.rollingUpdate.maxUnavailable | int | `1` | The maximum number of pods that can be unavailable during the update process. |
| worker_ocr.strategy.type | string | `"RollingUpdate"` | Strategy type used to replace old Pods by new ones, can be `Recreate` or `RollingUpdate`. Only applied when `deploymentType` is "Deployment". |

### WorkerPages

#### General

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_pages.affinity | object | `{}` | Affinity used for app pod. |
| worker_pages.args | list | `[]` | Worker_pages container command args. |
| worker_pages.automountServiceAccountToken | bool | `false` | Mount the ServiceAccount token into the app pods. Defaults to false so a compromised container holds no API credentials; the API server does not need the token unless the app actually talks to the Kubernetes API. Applied at pod level so it holds even when `serviceAccount.name` points at an SA that automounts. |
| worker_pages.command | list | `[]` | Worker_pages container command. |
| worker_pages.containerPort | string | `nil` | Worker_pages container port number. Set to `null`/`0` (and disable `service`/probes) for components that don't listen on any port (e.g. a queue consumer). |
| worker_pages.containerPortName | string | `"http"` | Worker_pages container port name. |
| worker_pages.deploymentType | string | `"Deployment"` | Workload kind to deploy the app as. One of "Deployment", "StatefulSet" or "DaemonSet" (validated at render time - an unknown value fails instead of producing a release with no workload). Use the top-level `jobs` / `cronjobs` maps for one-off or scheduled workloads. Some values only apply to certain kinds: `replicaCount`/`autoscaling` and `strategy` are Deployment-only (`autoscaling` also works on a StatefulSet), `volumeClaims`/`extraVolumeClaims` are StatefulSet-only, and `updateStrategy` covers StatefulSet and DaemonSet. |
| worker_pages.dnsConfig | object | `{}` | Pod DNS configuration, merged with `dnsPolicy` by the kubelet. |
| worker_pages.dnsPolicy | string | `""` (`ClusterFirstWithHostNet` when `hostNetwork` is true) | Pod DNS policy. Left empty, it defaults to `ClusterFirstWithHostNet` when `hostNetwork` is true (otherwise a hostNetwork pod silently stops resolving cluster DNS) and to the Kubernetes default `ClusterFirst` when it isn't. |
| worker_pages.enableServiceLinks | bool | `false` | Inject the legacy `{SVC}_SERVICE_HOST`/`_PORT` environment variables for every Service in the namespace. Defaults to false: the variables are rarely used, leak the namespace's topology into every container, and can collide with the app's own configuration. Set to true only for an app that genuinely reads them. |
| worker_pages.enabled | bool | `false` | Déploie le worker « pages » (service `Pages`, queue Celery `pages`) : il rend les pages d'un document S3 en JPEG avec LiteParse. Désactivé par défaut : il demande un S3 et une clé de worker (voir `envSecret`). Voir worker/pages/README.md. |
| worker_pages.env | object | `{}` | Map or array of environment variables to inject into the app container (`valueFrom` supported). |
| worker_pages.envCm | object | `{"AWS_REGION":"us-east-1","CELERY_BROKER_URL":"redis://maboulangerie-redis:6379/0","CELERY_RESULT_BACKEND":"redis://maboulangerie-redis:6379/1","MABOULANGERIE_URL":"http://maboulangerie-backend","S3_BUCKET":"maboulangerie","S3_ENDPOINT_URL":""}` | Map of environment variables to inject into a configmap loaded by the app container (`valueFrom` not supported). |
| worker_pages.envFrom | list | `[]` | Worker_pages container env variables loaded from configmap or secret reference. List or map (merged with `global.envFrom` above, global entries first); see `global.envFrom` for both forms. |
| worker_pages.envSecret | object | `{}` | Map of environment variables to inject into a secret loaded by the app container (`valueFrom` not supported). Values placed here are stored in plain text in the values file AND in the Helm release secret, so use it for non-sensitive-but-secret-shaped config only. For real credentials prefer referencing a Secret you manage elsewhere via `envFrom`, or have an operator materialise it (see the `VaultStaticSecret` example under `extraObjects`). |
| worker_pages.extraContainers | list | `[]` | Extra containers to add to the app pod as sidecars. |
| worker_pages.extraPorts | list | `[]` | Worker_pages extra container ports. |
| worker_pages.extraVolumeClaims | list | `[]` | Additional volumeClaims to add, concatenated with `volumeClaims` above at render time. |
| worker_pages.extraVolumeMounts | list | `[]` | Additional volumeMounts to add, concatenated with `volumeMounts` above at render time. |
| worker_pages.extraVolumes | list | `[]` | Additional volumes to add, concatenated with `volumes` above at render time (e.g. to mount a cert or config from a values override without repeating the chart's own volumes). |
| worker_pages.hostAliases | list | `[]` | Host aliases that will be injected at pod-level into /etc/hosts. |
| worker_pages.hostNetwork | bool | `false` | Share the host network namespace. Container ports then bind directly on the node, so they must not collide with anything else running there. |
| worker_pages.hostPID | bool | `false` | Share the host PID namespace (lets the container see and signal host processes). |
| worker_pages.imagePullSecrets | list | `[]` | Image credentials configuration. |
| worker_pages.initContainers | list | `[]` | Init containers to add to the app pod. |
| worker_pages.nodeSelector | object | `{}` | Default node selector for app. |
| worker_pages.podAnnotations | object | `{}` | Annotations for the app deployed pods. |
| worker_pages.podLabels | object | `{}` | Labels for the app deployed pods. |
| worker_pages.podSecurityContext | object | `{"fsGroup":1000,"fsGroupChangePolicy":"OnRootMismatch","runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000,"seccompProfile":{"type":"RuntimeDefault"}}` | Pod-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard. Rendered via `toYaml`, so any `PodSecurityContext` field is accepted. Adjust the UID/GID to whatever your image actually ships with - `runAsNonRoot` makes the kubelet refuse to start a container that would run as root, which is the intended failure mode rather than something to switch off. Set to `null` to omit the block entirely. |
| worker_pages.priorityClassName | string | `""` | PriorityClass to schedule the pods with (e.g. `system-node-critical` for a node agent that must not be evicted under pressure). |
| worker_pages.replicaCount | int | `1` | The number of application controller pods to run. Ignored when `deploymentType` is "DaemonSet" (one pod per node) or when `autoscaling.enabled` is true. |
| worker_pages.revisionHistoryLimit | int | `10` | Revision history limit for the app. |
| worker_pages.securityContext | object | `{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]},"privileged":false,"readOnlyRootFilesystem":true,"runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000}` | Container-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard: no privilege escalation, no capabilities, immutable root filesystem. Rendered via `toYaml`, so any `SecurityContext` field is accepted. Note `readOnlyRootFilesystem` requires the app to write only to mounted volumes - the default `volumes`/`volumeMounts` below provide an `emptyDir` on /tmp for that reason. Set to `null` to omit the block entirely. |
| worker_pages.terminationGracePeriodSeconds | int | `null` (Kubernetes default of 30) | Grace period, in seconds, given to the pod to shut down cleanly before it is killed. |
| worker_pages.tolerations | list | `[]` | Default tolerations for app. |
| worker_pages.topologySpreadConstraints | list | `[]` | Topology spread constraints used to spread the pods across failure domains. |
| worker_pages.updateStrategy | object | `{}` | Update strategy applied when `deploymentType` is "StatefulSet" or "DaemonSet" (ignored for a Deployment, which uses `strategy` above). Rendered verbatim via `toYaml`, so it takes the native `StatefulSetUpdateStrategy`/`DaemonSetUpdateStrategy` shape of the selected kind; left empty, Kubernetes applies its own default (`RollingUpdate` for both). |
| worker_pages.volumeClaims | list | `[]` | List of volumeClaims to add, rendered as the StatefulSet's `volumeClaimTemplates`. Requires `deploymentType: "StatefulSet"` - setting it on a Deployment or DaemonSet fails at render time rather than being silently dropped (use `volumes`/`extraVolumes` there instead). |
| worker_pages.volumeMounts | list | `[{"mountPath":"/tmp","name":"tmp"}]` | List of mounts to add (normally used with `volumes` or `volumeClaims`). Prefer this for mounts the chart itself always needs; use `extraVolumeMounts` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to the `/tmp` mount backing the hardened `readOnlyRootFilesystem` default (see `volumes` above). |
| worker_pages.volumes | list | `[{"emptyDir":{},"name":"tmp"}]` | List of volumes to add. Prefer this for volumes the chart itself always needs (e.g. security-hardening `emptyDir`s); use `extraVolumes` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to a `/tmp` `emptyDir`, which is what makes the default `securityContext.readOnlyRootFilesystem: true` usable - drop it only if you also relax that. Helm replaces lists wholesale rather than merging them, so overriding this key means restating the entries you want to keep. |

#### Autoscaling

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_pages.autoscaling.enabled | bool | `false` | Enable Horizontal Pod Autoscaler for the app. |
| worker_pages.autoscaling.maxReplicas | int | `3` | Maximum number of replicas for the app. |
| worker_pages.autoscaling.minReplicas | int | `1` | Minimum number of replicas for the app. |
| worker_pages.autoscaling.targetCPUUtilizationPercentage | int | `80` | Average CPU utilization percentage for the app. |
| worker_pages.autoscaling.targetMemoryUtilizationPercentage | int | `80` | Average memory utilization percentage for the app. |

#### GrpcRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_pages.grpcRoute.annotations | object | `{}` | Additional GRPCRoute annotations. |
| worker_pages.grpcRoute.enabled | bool | `false` | Enable a GRPCRoute resource for this service. |
| worker_pages.grpcRoute.hostnames | list | `[]` | Hostnames for the GRPCRoute to match. |
| worker_pages.grpcRoute.labels | object | `{}` | Additional GRPCRoute labels. |
| worker_pages.grpcRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the GRPCRoute to. |
| worker_pages.grpcRoute.rules | list | `[]` | Routing rules for the GRPCRoute. |

#### HttpRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_pages.httpRoute.annotations | object | `{}` | Additional HTTPRoute annotations. |
| worker_pages.httpRoute.enabled | bool | `false` | Enable an HTTPRoute resource for this service. |
| worker_pages.httpRoute.hostnames | list | `[]` | Hostnames for the HTTPRoute to match. |
| worker_pages.httpRoute.labels | object | `{}` | Additional HTTPRoute labels. |
| worker_pages.httpRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the HTTPRoute to. |
| worker_pages.httpRoute.rules | list | `[]` | Routing rules for the HTTPRoute. |

#### Image

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_pages.image.digest | string | `""` | Image digest (`sha256:...`). When set it takes precedence over `tag`, pinning the exact image content so the same release can never resolve to a different build - preferred over a mutable tag for anything you deploy to production. |
| worker_pages.image.pullPolicy | string | `"IfNotPresent"` | Image pull policy for the app. |
| worker_pages.image.registry | string | `"ghcr.io"` | Registry to use for the app. |
| worker_pages.image.repository | string | `"mitchou10/maboulangerie/worker-pages"` | Repository to use for the app. |
| worker_pages.image.tag | string | `""` | Tag to use for the app. Overrides the image tag whose default is the chart appVersion. |

#### Ingress

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_pages.ingress.annotations | object | `{}` | Additional ingress annotations. |
| worker_pages.ingress.className | string | `""` | Defines which ingress controller will implement the resource. |
| worker_pages.ingress.enabled | bool | `false` | Whether or not ingress should be enabled. |
| worker_pages.ingress.hosts[0].name | string | `"domain.local"` | Name of the host record. |
| worker_pages.ingress.hosts[0].paths | list | `[{"backend":{"portNumber":null,"serviceName":""},"path":"/","pathType":"Prefix"}]` | Paths of the host record to manage routing (avoids repeating the same host for multiple paths/backends). |
| worker_pages.ingress.hosts[0].paths[0].backend.portNumber | string | `nil` | Port used by the backend service linked to the path (leave null to use the app service port). |
| worker_pages.ingress.hosts[0].paths[0].backend.serviceName | string | `""` | Name of the backend service linked to the path (leave empty to use the app service). |
| worker_pages.ingress.hosts[0].paths[0].path | string | `"/"` | Path of the host record to manage routing. |
| worker_pages.ingress.hosts[0].paths[0].pathType | string | `"Prefix"` | Path type of the host record. |
| worker_pages.ingress.labels | object | `{}` | Additional ingress labels. |
| worker_pages.ingress.tls | list | `[]` | Enable TLS configuration. |

#### Metrics

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_pages.metrics.enabled | bool | `false` | Deploy metrics service. |
| worker_pages.metrics.service.annotations | object | `{}` | Metrics service annotations. |
| worker_pages.metrics.service.labels | object | `{}` | Metrics service labels. |
| worker_pages.metrics.service.port | int | `9000` | Metrics service port. |
| worker_pages.metrics.service.portName | string | `"metrics"` | Metrics service port name. |
| worker_pages.metrics.service.targetPort | int | `9000` | Metrics service target port. |
| worker_pages.metrics.service.type | string | `"ClusterIP"` | Type of metrics service to create. |
| worker_pages.metrics.serviceMonitor.annotations | object | `{}` | Prometheus ServiceMonitor annotations. |
| worker_pages.metrics.serviceMonitor.enabled | bool | `false` | Enable a prometheus ServiceMonitor. |
| worker_pages.metrics.serviceMonitor.endpoints[0].basicAuth.password | string | `""` | The secret in the service monitor namespace that contains the password for authentication. |
| worker_pages.metrics.serviceMonitor.endpoints[0].basicAuth.username | string | `""` | The secret in the service monitor namespace that contains the username for authentication. |
| worker_pages.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.key | string | `""` | Secret key to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| worker_pages.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.name | string | `""` | Secret name to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| worker_pages.metrics.serviceMonitor.endpoints[0].honorLabels | bool | `false` | When true, honorLabels preserves the metric’s labels when they collide with the target’s labels. |
| worker_pages.metrics.serviceMonitor.endpoints[0].interval | string | `"30s"` | Prometheus ServiceMonitor interval. |
| worker_pages.metrics.serviceMonitor.endpoints[0].metricRelabelings | list | `[]` | Prometheus MetricRelabelConfigs to apply to samples before ingestion. |
| worker_pages.metrics.serviceMonitor.endpoints[0].path | string | `"/metrics"` | Path used by the Prometheus ServiceMonitor to scrape metrics. |
| worker_pages.metrics.serviceMonitor.endpoints[0].relabelings | list | `[]` | Prometheus RelabelConfigs to apply to samples before scraping. |
| worker_pages.metrics.serviceMonitor.endpoints[0].scheme | string | `""` | Prometheus ServiceMonitor scheme. |
| worker_pages.metrics.serviceMonitor.endpoints[0].scrapeTimeout | string | `"10s"` | Prometheus ServiceMonitor scrapeTimeout. If empty, Prometheus uses the global scrape timeout unless it is less than the target's scrape interval value in which the latter is used. |
| worker_pages.metrics.serviceMonitor.endpoints[0].selector | object | `{}` | Prometheus ServiceMonitor selector. |
| worker_pages.metrics.serviceMonitor.endpoints[0].tlsConfig | object | `{}` | Prometheus ServiceMonitor tlsConfig. |
| worker_pages.metrics.serviceMonitor.labels | object | `{}` | Prometheus ServiceMonitor labels. |

#### NetworkPolicy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_pages.networkPolicy.annotations | object | `{}` | Annotations to be added to the app NetworkPolicy. |
| worker_pages.networkPolicy.create | bool | `false` | Create NetworkPolicy object for the app. The policy always selects this component's pods only (via its selector labels), never the whole namespace. |
| worker_pages.networkPolicy.egress | list | `[]` | Egress rules for the NetworkPolicy object. |
| worker_pages.networkPolicy.ingress | list | `[]` | Ingress rules for the NetworkPolicy object. |
| worker_pages.networkPolicy.labels | object | `{}` | Labels to be added to the app NetworkPolicy. |
| worker_pages.networkPolicy.policyTypes | list | `["Ingress"]` | Policy types used in the NetworkPolicy object. |

#### Pdb

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_pages.pdb.annotations | object | `{}` | Annotations to be added to app pdb. |
| worker_pages.pdb.enabled | bool | `false` | Deploy a PodDisruptionBudget for the app |
| worker_pages.pdb.labels | object | `{}` | Labels to be added to app pdb. |
| worker_pages.pdb.maxUnavailable | string | `""` | Number of pods that are unavailable after eviction as number or percentage (eg.: 50%). Has higher precedence over `worker_pages.pdb.minAvailable`. |
| worker_pages.pdb.minAvailable | string | `""` | Number of pods that are available after eviction as number or percentage (eg.: 50%). One of `minAvailable` / `maxUnavailable` must be set when `pdb.enabled` is true - a budget of 0 is the same as having no budget at all, so leaving both empty fails at render time. |

#### Probes

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_pages.probes.livenessProbe | string | `nil` |  |
| worker_pages.probes.readinessProbe | string | `nil` |  |
| worker_pages.probes.startupProbe | string | `nil` |  |

#### Resources

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_pages.resources.limits.memory | string | `"2Gi"` | Memory limit for the app. 1.4 GB were measured at 300 dpi on 25 pages, and Office documents add LibreOffice (about 300-500 MB): raise it if you allow either. |
| worker_pages.resources.requests.cpu | string | `"250m"` | CPU request for the app. |
| worker_pages.resources.requests.memory | string | `"768Mi"` | Memory request for the app. A 25-page A4 scan at 150 dpi peaks around 550 MB (pages are kept in memory until the end of the task, and memory grows with the page count and the dpi). |

#### Service

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_pages.service.enabled | bool | `false` | Whether or not to create a Service for the app. Set to `false` for components that don't accept traffic (e.g. a queue consumer with no `containerPort`). |
| worker_pages.service.extraPorts | list | `[]` | Extra service ports. |
| worker_pages.service.nodePort | int | `null` (allocated by Kubernetes) | Port used when type is `NodePort` to expose the service on the given node port. Left empty, Kubernetes allocates one from the configured node-port range, which avoids two releases of this chart colliding on the same hardcoded port. |
| worker_pages.service.port | int | `80` | Port used by the service. |
| worker_pages.service.portName | string | `"http"` | Port name used by the service. |
| worker_pages.service.protocol | string | `"TCP"` | Protocol used by the service. |
| worker_pages.service.type | string | `"ClusterIP"` | Type of service to create for the app. |

#### ServiceAccount

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_pages.serviceAccount.annotations | object | `{}` | Annotations applied to created service account. |
| worker_pages.serviceAccount.automountServiceAccountToken | bool | `false` | Should the service account access token be automount in the pod. |
| worker_pages.serviceAccount.clusterRole.create | bool | `false` | Should the clusterRole be created. |
| worker_pages.serviceAccount.clusterRole.rules | list | `[]` | ClusterRole rules associated with the service account. |
| worker_pages.serviceAccount.create | bool | `false` | Create a service account. |
| worker_pages.serviceAccount.enabled | bool | `false` | Enable the service account. |
| worker_pages.serviceAccount.name | string | `""` | Service account name. |
| worker_pages.serviceAccount.role.create | bool | `false` | Should the role be created. |
| worker_pages.serviceAccount.role.rules | list | `[]` | Role rules associated with the service account. |

#### Strategy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_pages.strategy.rollingUpdate.maxSurge | int | `1` | The maximum number of pods that can be scheduled above the desired number of pods. |
| worker_pages.strategy.rollingUpdate.maxUnavailable | int | `1` | The maximum number of pods that can be unavailable during the update process. |
| worker_pages.strategy.type | string | `"RollingUpdate"` | Strategy type used to replace old Pods by new ones, can be `Recreate` or `RollingUpdate`. Only applied when `deploymentType` is "Deployment". |

### WorkerPromptGuard

#### General

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_prompt_guard.affinity | object | `{}` | Affinity used for app pod. |
| worker_prompt_guard.args | list | `[]` | Worker_prompt_guard container command args. |
| worker_prompt_guard.automountServiceAccountToken | bool | `false` | Mount the ServiceAccount token into the app pods. Defaults to false so a compromised container holds no API credentials; the API server does not need the token unless the app actually talks to the Kubernetes API. Applied at pod level so it holds even when `serviceAccount.name` points at an SA that automounts. |
| worker_prompt_guard.command | list | `[]` | Worker_prompt_guard container command. |
| worker_prompt_guard.containerPort | string | `nil` | Worker_prompt_guard container port number. Set to `null`/`0` (and disable `service`/probes) for components that don't listen on any port (e.g. a queue consumer). |
| worker_prompt_guard.containerPortName | string | `"http"` | Worker_prompt_guard container port name. |
| worker_prompt_guard.deploymentType | string | `"Deployment"` | Workload kind to deploy the app as. One of "Deployment", "StatefulSet" or "DaemonSet" (validated at render time - an unknown value fails instead of producing a release with no workload). Use the top-level `jobs` / `cronjobs` maps for one-off or scheduled workloads. Some values only apply to certain kinds: `replicaCount`/`autoscaling` and `strategy` are Deployment-only (`autoscaling` also works on a StatefulSet), `volumeClaims`/`extraVolumeClaims` are StatefulSet-only, and `updateStrategy` covers StatefulSet and DaemonSet. |
| worker_prompt_guard.dnsConfig | object | `{}` | Pod DNS configuration, merged with `dnsPolicy` by the kubelet. |
| worker_prompt_guard.dnsPolicy | string | `""` (`ClusterFirstWithHostNet` when `hostNetwork` is true) | Pod DNS policy. Left empty, it defaults to `ClusterFirstWithHostNet` when `hostNetwork` is true (otherwise a hostNetwork pod silently stops resolving cluster DNS) and to the Kubernetes default `ClusterFirst` when it isn't. |
| worker_prompt_guard.enableServiceLinks | bool | `false` | Inject the legacy `{SVC}_SERVICE_HOST`/`_PORT` environment variables for every Service in the namespace. Defaults to false: the variables are rarely used, leak the namespace's topology into every container, and can collide with the app's own configuration. Set to true only for an app that genuinely reads them. |
| worker_prompt_guard.enabled | bool | `false` | Déploie le worker prompt guard (service `Prompt guard`, queue Celery `prompt-guard`) : il dit si un texte contient une injection de prompt, en français comme dans d'autres langues (Galvanize 3, un modèle ONNX de 563 Mo exécuté dans le worker, sur CPU). Désactivé par défaut : il demande une clé de worker (voir `envSecret`), pas de S3. Voir worker/prompt-guard/README.md. |
| worker_prompt_guard.env | object | `{}` | Map or array of environment variables to inject into the app container (`valueFrom` supported). |
| worker_prompt_guard.envCm | object | `{"CELERY_BROKER_URL":"redis://maboulangerie-redis:6379/0","CELERY_RESULT_BACKEND":"redis://maboulangerie-redis:6379/1","MABOULANGERIE_URL":"http://maboulangerie-backend"}` | Map of environment variables to inject into a configmap loaded by the app container (`valueFrom` not supported). |
| worker_prompt_guard.envFrom | list | `[]` | Worker_prompt_guard container env variables loaded from configmap or secret reference. List or map (merged with `global.envFrom` above, global entries first); see `global.envFrom` for both forms. |
| worker_prompt_guard.envSecret | object | `{}` | Map of environment variables to inject into a secret loaded by the app container (`valueFrom` not supported). Values placed here are stored in plain text in the values file AND in the Helm release secret, so use it for non-sensitive-but-secret-shaped config only. For real credentials prefer referencing a Secret you manage elsewhere via `envFrom`, or have an operator materialise it (see the `VaultStaticSecret` example under `extraObjects`). |
| worker_prompt_guard.extraContainers | list | `[]` | Extra containers to add to the app pod as sidecars. |
| worker_prompt_guard.extraPorts | list | `[]` | Worker_prompt_guard extra container ports. |
| worker_prompt_guard.extraVolumeClaims | list | `[]` | Additional volumeClaims to add, concatenated with `volumeClaims` above at render time. |
| worker_prompt_guard.extraVolumeMounts | list | `[]` | Additional volumeMounts to add, concatenated with `volumeMounts` above at render time. |
| worker_prompt_guard.extraVolumes | list | `[]` | Additional volumes to add, concatenated with `volumes` above at render time (e.g. to mount a cert or config from a values override without repeating the chart's own volumes). |
| worker_prompt_guard.hostAliases | list | `[]` | Host aliases that will be injected at pod-level into /etc/hosts. |
| worker_prompt_guard.hostNetwork | bool | `false` | Share the host network namespace. Container ports then bind directly on the node, so they must not collide with anything else running there. |
| worker_prompt_guard.hostPID | bool | `false` | Share the host PID namespace (lets the container see and signal host processes). |
| worker_prompt_guard.imagePullSecrets | list | `[]` | Image credentials configuration. |
| worker_prompt_guard.initContainers | list | `[]` | Init containers to add to the app pod. |
| worker_prompt_guard.nodeSelector | object | `{}` | Default node selector for app. |
| worker_prompt_guard.podAnnotations | object | `{}` | Annotations for the app deployed pods. |
| worker_prompt_guard.podLabels | object | `{}` | Labels for the app deployed pods. |
| worker_prompt_guard.podSecurityContext | object | `{"fsGroup":1000,"fsGroupChangePolicy":"OnRootMismatch","runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000,"seccompProfile":{"type":"RuntimeDefault"}}` | Pod-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard. Rendered via `toYaml`, so any `PodSecurityContext` field is accepted. Adjust the UID/GID to whatever your image actually ships with - `runAsNonRoot` makes the kubelet refuse to start a container that would run as root, which is the intended failure mode rather than something to switch off. Set to `null` to omit the block entirely. |
| worker_prompt_guard.priorityClassName | string | `""` | PriorityClass to schedule the pods with (e.g. `system-node-critical` for a node agent that must not be evicted under pressure). |
| worker_prompt_guard.replicaCount | int | `1` | The number of application controller pods to run. Ignored when `deploymentType` is "DaemonSet" (one pod per node) or when `autoscaling.enabled` is true. |
| worker_prompt_guard.revisionHistoryLimit | int | `10` | Revision history limit for the app. |
| worker_prompt_guard.securityContext | object | `{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]},"privileged":false,"readOnlyRootFilesystem":true,"runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000}` | Container-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard: no privilege escalation, no capabilities, immutable root filesystem. Rendered via `toYaml`, so any `SecurityContext` field is accepted. Note `readOnlyRootFilesystem` requires the app to write only to mounted volumes - the default `volumes`/`volumeMounts` below provide an `emptyDir` on /tmp for that reason. Set to `null` to omit the block entirely. |
| worker_prompt_guard.terminationGracePeriodSeconds | int | `null` (Kubernetes default of 30) | Grace period, in seconds, given to the pod to shut down cleanly before it is killed. |
| worker_prompt_guard.tolerations | list | `[]` | Default tolerations for app. |
| worker_prompt_guard.topologySpreadConstraints | list | `[]` | Topology spread constraints used to spread the pods across failure domains. |
| worker_prompt_guard.updateStrategy | object | `{}` | Update strategy applied when `deploymentType` is "StatefulSet" or "DaemonSet" (ignored for a Deployment, which uses `strategy` above). Rendered verbatim via `toYaml`, so it takes the native `StatefulSetUpdateStrategy`/`DaemonSetUpdateStrategy` shape of the selected kind; left empty, Kubernetes applies its own default (`RollingUpdate` for both). |
| worker_prompt_guard.volumeClaims | list | `[]` | List of volumeClaims to add, rendered as the StatefulSet's `volumeClaimTemplates`. Requires `deploymentType: "StatefulSet"` - setting it on a Deployment or DaemonSet fails at render time rather than being silently dropped (use `volumes`/`extraVolumes` there instead). |
| worker_prompt_guard.volumeMounts | list | `[{"mountPath":"/tmp","name":"tmp"}]` | List of mounts to add (normally used with `volumes` or `volumeClaims`). Prefer this for mounts the chart itself always needs; use `extraVolumeMounts` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to the `/tmp` mount backing the hardened `readOnlyRootFilesystem` default (see `volumes` above). |
| worker_prompt_guard.volumes | list | `[{"emptyDir":{},"name":"tmp"}]` | List of volumes to add. Prefer this for volumes the chart itself always needs (e.g. security-hardening `emptyDir`s); use `extraVolumes` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to a `/tmp` `emptyDir`, which is what makes the default `securityContext.readOnlyRootFilesystem: true` usable - drop it only if you also relax that. Helm replaces lists wholesale rather than merging them, so overriding this key means restating the entries you want to keep. |

#### Autoscaling

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_prompt_guard.autoscaling.enabled | bool | `false` | Enable Horizontal Pod Autoscaler for the app. |
| worker_prompt_guard.autoscaling.maxReplicas | int | `3` | Maximum number of replicas for the app. |
| worker_prompt_guard.autoscaling.minReplicas | int | `1` | Minimum number of replicas for the app. |
| worker_prompt_guard.autoscaling.targetCPUUtilizationPercentage | int | `80` | Average CPU utilization percentage for the app. |
| worker_prompt_guard.autoscaling.targetMemoryUtilizationPercentage | int | `80` | Average memory utilization percentage for the app. |

#### GrpcRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_prompt_guard.grpcRoute.annotations | object | `{}` | Additional GRPCRoute annotations. |
| worker_prompt_guard.grpcRoute.enabled | bool | `false` | Enable a GRPCRoute resource for this service. |
| worker_prompt_guard.grpcRoute.hostnames | list | `[]` | Hostnames for the GRPCRoute to match. |
| worker_prompt_guard.grpcRoute.labels | object | `{}` | Additional GRPCRoute labels. |
| worker_prompt_guard.grpcRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the GRPCRoute to. |
| worker_prompt_guard.grpcRoute.rules | list | `[]` | Routing rules for the GRPCRoute. |

#### HttpRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_prompt_guard.httpRoute.annotations | object | `{}` | Additional HTTPRoute annotations. |
| worker_prompt_guard.httpRoute.enabled | bool | `false` | Enable an HTTPRoute resource for this service. |
| worker_prompt_guard.httpRoute.hostnames | list | `[]` | Hostnames for the HTTPRoute to match. |
| worker_prompt_guard.httpRoute.labels | object | `{}` | Additional HTTPRoute labels. |
| worker_prompt_guard.httpRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the HTTPRoute to. |
| worker_prompt_guard.httpRoute.rules | list | `[]` | Routing rules for the HTTPRoute. |

#### Image

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_prompt_guard.image.digest | string | `""` | Image digest (`sha256:...`). When set it takes precedence over `tag`, pinning the exact image content so the same release can never resolve to a different build - preferred over a mutable tag for anything you deploy to production. |
| worker_prompt_guard.image.pullPolicy | string | `"IfNotPresent"` | Image pull policy for the app. |
| worker_prompt_guard.image.registry | string | `"ghcr.io"` | Registry to use for the app. |
| worker_prompt_guard.image.repository | string | `"mitchou10/maboulangerie/worker-prompt-guard"` | Repository to use for the app. |
| worker_prompt_guard.image.tag | string | `""` | Tag to use for the app. Overrides the image tag whose default is the chart appVersion. |

#### Ingress

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_prompt_guard.ingress.annotations | object | `{}` | Additional ingress annotations. |
| worker_prompt_guard.ingress.className | string | `""` | Defines which ingress controller will implement the resource. |
| worker_prompt_guard.ingress.enabled | bool | `false` | Whether or not ingress should be enabled. |
| worker_prompt_guard.ingress.hosts[0].name | string | `"domain.local"` | Name of the host record. |
| worker_prompt_guard.ingress.hosts[0].paths | list | `[{"backend":{"portNumber":null,"serviceName":""},"path":"/","pathType":"Prefix"}]` | Paths of the host record to manage routing (avoids repeating the same host for multiple paths/backends). |
| worker_prompt_guard.ingress.hosts[0].paths[0].backend.portNumber | string | `nil` | Port used by the backend service linked to the path (leave null to use the app service port). |
| worker_prompt_guard.ingress.hosts[0].paths[0].backend.serviceName | string | `""` | Name of the backend service linked to the path (leave empty to use the app service). |
| worker_prompt_guard.ingress.hosts[0].paths[0].path | string | `"/"` | Path of the host record to manage routing. |
| worker_prompt_guard.ingress.hosts[0].paths[0].pathType | string | `"Prefix"` | Path type of the host record. |
| worker_prompt_guard.ingress.labels | object | `{}` | Additional ingress labels. |
| worker_prompt_guard.ingress.tls | list | `[]` | Enable TLS configuration. |

#### Metrics

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_prompt_guard.metrics.enabled | bool | `false` | Deploy metrics service. |
| worker_prompt_guard.metrics.service.annotations | object | `{}` | Metrics service annotations. |
| worker_prompt_guard.metrics.service.labels | object | `{}` | Metrics service labels. |
| worker_prompt_guard.metrics.service.port | int | `9000` | Metrics service port. |
| worker_prompt_guard.metrics.service.portName | string | `"metrics"` | Metrics service port name. |
| worker_prompt_guard.metrics.service.targetPort | int | `9000` | Metrics service target port. |
| worker_prompt_guard.metrics.service.type | string | `"ClusterIP"` | Type of metrics service to create. |
| worker_prompt_guard.metrics.serviceMonitor.annotations | object | `{}` | Prometheus ServiceMonitor annotations. |
| worker_prompt_guard.metrics.serviceMonitor.enabled | bool | `false` | Enable a prometheus ServiceMonitor. |
| worker_prompt_guard.metrics.serviceMonitor.endpoints[0].basicAuth.password | string | `""` | The secret in the service monitor namespace that contains the password for authentication. |
| worker_prompt_guard.metrics.serviceMonitor.endpoints[0].basicAuth.username | string | `""` | The secret in the service monitor namespace that contains the username for authentication. |
| worker_prompt_guard.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.key | string | `""` | Secret key to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| worker_prompt_guard.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.name | string | `""` | Secret name to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| worker_prompt_guard.metrics.serviceMonitor.endpoints[0].honorLabels | bool | `false` | When true, honorLabels preserves the metric’s labels when they collide with the target’s labels. |
| worker_prompt_guard.metrics.serviceMonitor.endpoints[0].interval | string | `"30s"` | Prometheus ServiceMonitor interval. |
| worker_prompt_guard.metrics.serviceMonitor.endpoints[0].metricRelabelings | list | `[]` | Prometheus MetricRelabelConfigs to apply to samples before ingestion. |
| worker_prompt_guard.metrics.serviceMonitor.endpoints[0].path | string | `"/metrics"` | Path used by the Prometheus ServiceMonitor to scrape metrics. |
| worker_prompt_guard.metrics.serviceMonitor.endpoints[0].relabelings | list | `[]` | Prometheus RelabelConfigs to apply to samples before scraping. |
| worker_prompt_guard.metrics.serviceMonitor.endpoints[0].scheme | string | `""` | Prometheus ServiceMonitor scheme. |
| worker_prompt_guard.metrics.serviceMonitor.endpoints[0].scrapeTimeout | string | `"10s"` | Prometheus ServiceMonitor scrapeTimeout. If empty, Prometheus uses the global scrape timeout unless it is less than the target's scrape interval value in which the latter is used. |
| worker_prompt_guard.metrics.serviceMonitor.endpoints[0].selector | object | `{}` | Prometheus ServiceMonitor selector. |
| worker_prompt_guard.metrics.serviceMonitor.endpoints[0].tlsConfig | object | `{}` | Prometheus ServiceMonitor tlsConfig. |
| worker_prompt_guard.metrics.serviceMonitor.labels | object | `{}` | Prometheus ServiceMonitor labels. |

#### NetworkPolicy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_prompt_guard.networkPolicy.annotations | object | `{}` | Annotations to be added to the app NetworkPolicy. |
| worker_prompt_guard.networkPolicy.create | bool | `false` | Create NetworkPolicy object for the app. The policy always selects this component's pods only (via its selector labels), never the whole namespace. |
| worker_prompt_guard.networkPolicy.egress | list | `[]` | Egress rules for the NetworkPolicy object. |
| worker_prompt_guard.networkPolicy.ingress | list | `[]` | Ingress rules for the NetworkPolicy object. |
| worker_prompt_guard.networkPolicy.labels | object | `{}` | Labels to be added to the app NetworkPolicy. |
| worker_prompt_guard.networkPolicy.policyTypes | list | `["Ingress"]` | Policy types used in the NetworkPolicy object. |

#### Pdb

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_prompt_guard.pdb.annotations | object | `{}` | Annotations to be added to app pdb. |
| worker_prompt_guard.pdb.enabled | bool | `false` | Deploy a PodDisruptionBudget for the app |
| worker_prompt_guard.pdb.labels | object | `{}` | Labels to be added to app pdb. |
| worker_prompt_guard.pdb.maxUnavailable | string | `""` | Number of pods that are unavailable after eviction as number or percentage (eg.: 50%). Has higher precedence over `worker_prompt_guard.pdb.minAvailable`. |
| worker_prompt_guard.pdb.minAvailable | string | `""` | Number of pods that are available after eviction as number or percentage (eg.: 50%). One of `minAvailable` / `maxUnavailable` must be set when `pdb.enabled` is true - a budget of 0 is the same as having no budget at all, so leaving both empty fails at render time. |

#### Probes

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_prompt_guard.probes.livenessProbe | string | `nil` |  |
| worker_prompt_guard.probes.readinessProbe | string | `nil` |  |
| worker_prompt_guard.probes.startupProbe | string | `nil` |  |

#### Resources

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_prompt_guard.resources.limits.memory | string | `"2Gi"` | Memory limit for the app. |
| worker_prompt_guard.resources.requests.cpu | string | `"500m"` | CPU request for the app. ONNX Runtime uses several threads; a window of 512 tokens takes about 15 ms. |
| worker_prompt_guard.resources.requests.memory | string | `"1Gi"` | Memory request for the app. The ONNX model is 563 MB (full precision): count about 1 GB once loaded. |

#### Service

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_prompt_guard.service.enabled | bool | `false` | Whether or not to create a Service for the app. Set to `false` for components that don't accept traffic (e.g. a queue consumer with no `containerPort`). |
| worker_prompt_guard.service.extraPorts | list | `[]` | Extra service ports. |
| worker_prompt_guard.service.nodePort | int | `null` (allocated by Kubernetes) | Port used when type is `NodePort` to expose the service on the given node port. Left empty, Kubernetes allocates one from the configured node-port range, which avoids two releases of this chart colliding on the same hardcoded port. |
| worker_prompt_guard.service.port | int | `80` | Port used by the service. |
| worker_prompt_guard.service.portName | string | `"http"` | Port name used by the service. |
| worker_prompt_guard.service.protocol | string | `"TCP"` | Protocol used by the service. |
| worker_prompt_guard.service.type | string | `"ClusterIP"` | Type of service to create for the app. |

#### ServiceAccount

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_prompt_guard.serviceAccount.annotations | object | `{}` | Annotations applied to created service account. |
| worker_prompt_guard.serviceAccount.automountServiceAccountToken | bool | `false` | Should the service account access token be automount in the pod. |
| worker_prompt_guard.serviceAccount.clusterRole.create | bool | `false` | Should the clusterRole be created. |
| worker_prompt_guard.serviceAccount.clusterRole.rules | list | `[]` | ClusterRole rules associated with the service account. |
| worker_prompt_guard.serviceAccount.create | bool | `false` | Create a service account. |
| worker_prompt_guard.serviceAccount.enabled | bool | `false` | Enable the service account. |
| worker_prompt_guard.serviceAccount.name | string | `""` | Service account name. |
| worker_prompt_guard.serviceAccount.role.create | bool | `false` | Should the role be created. |
| worker_prompt_guard.serviceAccount.role.rules | list | `[]` | Role rules associated with the service account. |

#### Strategy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_prompt_guard.strategy.rollingUpdate.maxSurge | int | `1` | The maximum number of pods that can be scheduled above the desired number of pods. |
| worker_prompt_guard.strategy.rollingUpdate.maxUnavailable | int | `1` | The maximum number of pods that can be unavailable during the update process. |
| worker_prompt_guard.strategy.type | string | `"RollingUpdate"` | Strategy type used to replace old Pods by new ones, can be `Recreate` or `RollingUpdate`. Only applied when `deploymentType` is "Deployment". |

### WorkerSpreadsheet

#### General

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_spreadsheet.affinity | object | `{}` | Affinity used for app pod. |
| worker_spreadsheet.args | list | `[]` | Worker_spreadsheet container command args. |
| worker_spreadsheet.automountServiceAccountToken | bool | `false` | Mount the ServiceAccount token into the app pods. Defaults to false so a compromised container holds no API credentials; the API server does not need the token unless the app actually talks to the Kubernetes API. Applied at pod level so it holds even when `serviceAccount.name` points at an SA that automounts. |
| worker_spreadsheet.command | list | `[]` | Worker_spreadsheet container command. |
| worker_spreadsheet.containerPort | string | `nil` | Worker_spreadsheet container port number. Set to `null`/`0` (and disable `service`/probes) for components that don't listen on any port (e.g. a queue consumer). |
| worker_spreadsheet.containerPortName | string | `"http"` | Worker_spreadsheet container port name. |
| worker_spreadsheet.deploymentType | string | `"Deployment"` | Workload kind to deploy the app as. One of "Deployment", "StatefulSet" or "DaemonSet" (validated at render time - an unknown value fails instead of producing a release with no workload). Use the top-level `jobs` / `cronjobs` maps for one-off or scheduled workloads. Some values only apply to certain kinds: `replicaCount`/`autoscaling` and `strategy` are Deployment-only (`autoscaling` also works on a StatefulSet), `volumeClaims`/`extraVolumeClaims` are StatefulSet-only, and `updateStrategy` covers StatefulSet and DaemonSet. |
| worker_spreadsheet.dnsConfig | object | `{}` | Pod DNS configuration, merged with `dnsPolicy` by the kubelet. |
| worker_spreadsheet.dnsPolicy | string | `""` (`ClusterFirstWithHostNet` when `hostNetwork` is true) | Pod DNS policy. Left empty, it defaults to `ClusterFirstWithHostNet` when `hostNetwork` is true (otherwise a hostNetwork pod silently stops resolving cluster DNS) and to the Kubernetes default `ClusterFirst` when it isn't. |
| worker_spreadsheet.enableServiceLinks | bool | `false` | Inject the legacy `{SVC}_SERVICE_HOST`/`_PORT` environment variables for every Service in the namespace. Defaults to false: the variables are rarely used, leak the namespace's topology into every container, and can collide with the app's own configuration. Set to true only for an app that genuinely reads them. |
| worker_spreadsheet.enabled | bool | `false` | Déploie le worker spreadsheet (service `Spreadsheet`, queue Celery `spreadsheet`) : il profile des fichiers tabulaires (csv, xlsx, xls, ods) d'un S3, y exécute du SQL (DuckDB, en lecture seule) et dessine des graphiques. Désactivé par défaut : il demande un S3 et une clé de worker (voir `envSecret`). Voir worker/spreadsheet/README.md. |
| worker_spreadsheet.env | object | `{}` | Map or array of environment variables to inject into the app container (`valueFrom` supported). |
| worker_spreadsheet.envCm | object | `{"AWS_REGION":"us-east-1","CELERY_BROKER_URL":"redis://maboulangerie-redis:6379/0","CELERY_RESULT_BACKEND":"redis://maboulangerie-redis:6379/1","MABOULANGERIE_URL":"http://maboulangerie-backend","S3_BUCKET":"maboulangerie","S3_ENDPOINT_URL":""}` | Map of environment variables to inject into a configmap loaded by the app container (`valueFrom` not supported). |
| worker_spreadsheet.envFrom | list | `[]` | Worker_spreadsheet container env variables loaded from configmap or secret reference. List or map (merged with `global.envFrom` above, global entries first); see `global.envFrom` for both forms. |
| worker_spreadsheet.envSecret | object | `{}` | Map of environment variables to inject into a secret loaded by the app container (`valueFrom` not supported). Values placed here are stored in plain text in the values file AND in the Helm release secret, so use it for non-sensitive-but-secret-shaped config only. For real credentials prefer referencing a Secret you manage elsewhere via `envFrom`, or have an operator materialise it (see the `VaultStaticSecret` example under `extraObjects`). |
| worker_spreadsheet.extraContainers | list | `[]` | Extra containers to add to the app pod as sidecars. |
| worker_spreadsheet.extraPorts | list | `[]` | Worker_spreadsheet extra container ports. |
| worker_spreadsheet.extraVolumeClaims | list | `[]` | Additional volumeClaims to add, concatenated with `volumeClaims` above at render time. |
| worker_spreadsheet.extraVolumeMounts | list | `[]` | Additional volumeMounts to add, concatenated with `volumeMounts` above at render time. |
| worker_spreadsheet.extraVolumes | list | `[]` | Additional volumes to add, concatenated with `volumes` above at render time (e.g. to mount a cert or config from a values override without repeating the chart's own volumes). |
| worker_spreadsheet.hostAliases | list | `[]` | Host aliases that will be injected at pod-level into /etc/hosts. |
| worker_spreadsheet.hostNetwork | bool | `false` | Share the host network namespace. Container ports then bind directly on the node, so they must not collide with anything else running there. |
| worker_spreadsheet.hostPID | bool | `false` | Share the host PID namespace (lets the container see and signal host processes). |
| worker_spreadsheet.imagePullSecrets | list | `[]` | Image credentials configuration. |
| worker_spreadsheet.initContainers | list | `[]` | Init containers to add to the app pod. |
| worker_spreadsheet.nodeSelector | object | `{}` | Default node selector for app. |
| worker_spreadsheet.podAnnotations | object | `{}` | Annotations for the app deployed pods. |
| worker_spreadsheet.podLabels | object | `{}` | Labels for the app deployed pods. |
| worker_spreadsheet.podSecurityContext | object | `{"fsGroup":1000,"fsGroupChangePolicy":"OnRootMismatch","runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000,"seccompProfile":{"type":"RuntimeDefault"}}` | Pod-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard. Rendered via `toYaml`, so any `PodSecurityContext` field is accepted. Adjust the UID/GID to whatever your image actually ships with - `runAsNonRoot` makes the kubelet refuse to start a container that would run as root, which is the intended failure mode rather than something to switch off. Set to `null` to omit the block entirely. |
| worker_spreadsheet.priorityClassName | string | `""` | PriorityClass to schedule the pods with (e.g. `system-node-critical` for a node agent that must not be evicted under pressure). |
| worker_spreadsheet.replicaCount | int | `1` | The number of application controller pods to run. Ignored when `deploymentType` is "DaemonSet" (one pod per node) or when `autoscaling.enabled` is true. |
| worker_spreadsheet.revisionHistoryLimit | int | `10` | Revision history limit for the app. |
| worker_spreadsheet.securityContext | object | `{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]},"privileged":false,"readOnlyRootFilesystem":true,"runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000}` | Container-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard: no privilege escalation, no capabilities, immutable root filesystem. Rendered via `toYaml`, so any `SecurityContext` field is accepted. Note `readOnlyRootFilesystem` requires the app to write only to mounted volumes - the default `volumes`/`volumeMounts` below provide an `emptyDir` on /tmp for that reason. Set to `null` to omit the block entirely. |
| worker_spreadsheet.terminationGracePeriodSeconds | int | `null` (Kubernetes default of 30) | Grace period, in seconds, given to the pod to shut down cleanly before it is killed. |
| worker_spreadsheet.tolerations | list | `[]` | Default tolerations for app. |
| worker_spreadsheet.topologySpreadConstraints | list | `[]` | Topology spread constraints used to spread the pods across failure domains. |
| worker_spreadsheet.updateStrategy | object | `{}` | Update strategy applied when `deploymentType` is "StatefulSet" or "DaemonSet" (ignored for a Deployment, which uses `strategy` above). Rendered verbatim via `toYaml`, so it takes the native `StatefulSetUpdateStrategy`/`DaemonSetUpdateStrategy` shape of the selected kind; left empty, Kubernetes applies its own default (`RollingUpdate` for both). |
| worker_spreadsheet.volumeClaims | list | `[]` | List of volumeClaims to add, rendered as the StatefulSet's `volumeClaimTemplates`. Requires `deploymentType: "StatefulSet"` - setting it on a Deployment or DaemonSet fails at render time rather than being silently dropped (use `volumes`/`extraVolumes` there instead). |
| worker_spreadsheet.volumeMounts | list | `[{"mountPath":"/tmp","name":"tmp"}]` | List of mounts to add (normally used with `volumes` or `volumeClaims`). Prefer this for mounts the chart itself always needs; use `extraVolumeMounts` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to the `/tmp` mount backing the hardened `readOnlyRootFilesystem` default (see `volumes` above). |
| worker_spreadsheet.volumes | list | `[{"emptyDir":{},"name":"tmp"}]` | List of volumes to add. Prefer this for volumes the chart itself always needs (e.g. security-hardening `emptyDir`s); use `extraVolumes` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to a `/tmp` `emptyDir`, which is what makes the default `securityContext.readOnlyRootFilesystem: true` usable - drop it only if you also relax that. Helm replaces lists wholesale rather than merging them, so overriding this key means restating the entries you want to keep. |

#### Autoscaling

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_spreadsheet.autoscaling.enabled | bool | `false` | Enable Horizontal Pod Autoscaler for the app. |
| worker_spreadsheet.autoscaling.maxReplicas | int | `3` | Maximum number of replicas for the app. |
| worker_spreadsheet.autoscaling.minReplicas | int | `1` | Minimum number of replicas for the app. |
| worker_spreadsheet.autoscaling.targetCPUUtilizationPercentage | int | `80` | Average CPU utilization percentage for the app. |
| worker_spreadsheet.autoscaling.targetMemoryUtilizationPercentage | int | `80` | Average memory utilization percentage for the app. |

#### GrpcRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_spreadsheet.grpcRoute.annotations | object | `{}` | Additional GRPCRoute annotations. |
| worker_spreadsheet.grpcRoute.enabled | bool | `false` | Enable a GRPCRoute resource for this service. |
| worker_spreadsheet.grpcRoute.hostnames | list | `[]` | Hostnames for the GRPCRoute to match. |
| worker_spreadsheet.grpcRoute.labels | object | `{}` | Additional GRPCRoute labels. |
| worker_spreadsheet.grpcRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the GRPCRoute to. |
| worker_spreadsheet.grpcRoute.rules | list | `[]` | Routing rules for the GRPCRoute. |

#### HttpRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_spreadsheet.httpRoute.annotations | object | `{}` | Additional HTTPRoute annotations. |
| worker_spreadsheet.httpRoute.enabled | bool | `false` | Enable an HTTPRoute resource for this service. |
| worker_spreadsheet.httpRoute.hostnames | list | `[]` | Hostnames for the HTTPRoute to match. |
| worker_spreadsheet.httpRoute.labels | object | `{}` | Additional HTTPRoute labels. |
| worker_spreadsheet.httpRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the HTTPRoute to. |
| worker_spreadsheet.httpRoute.rules | list | `[]` | Routing rules for the HTTPRoute. |

#### Image

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_spreadsheet.image.digest | string | `""` | Image digest (`sha256:...`). When set it takes precedence over `tag`, pinning the exact image content so the same release can never resolve to a different build - preferred over a mutable tag for anything you deploy to production. |
| worker_spreadsheet.image.pullPolicy | string | `"IfNotPresent"` | Image pull policy for the app. |
| worker_spreadsheet.image.registry | string | `"ghcr.io"` | Registry to use for the app. |
| worker_spreadsheet.image.repository | string | `"mitchou10/maboulangerie/worker-spreadsheet"` | Repository to use for the app. |
| worker_spreadsheet.image.tag | string | `""` | Tag to use for the app. Overrides the image tag whose default is the chart appVersion. |

#### Ingress

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_spreadsheet.ingress.annotations | object | `{}` | Additional ingress annotations. |
| worker_spreadsheet.ingress.className | string | `""` | Defines which ingress controller will implement the resource. |
| worker_spreadsheet.ingress.enabled | bool | `false` | Whether or not ingress should be enabled. |
| worker_spreadsheet.ingress.hosts[0].name | string | `"domain.local"` | Name of the host record. |
| worker_spreadsheet.ingress.hosts[0].paths | list | `[{"backend":{"portNumber":null,"serviceName":""},"path":"/","pathType":"Prefix"}]` | Paths of the host record to manage routing (avoids repeating the same host for multiple paths/backends). |
| worker_spreadsheet.ingress.hosts[0].paths[0].backend.portNumber | string | `nil` | Port used by the backend service linked to the path (leave null to use the app service port). |
| worker_spreadsheet.ingress.hosts[0].paths[0].backend.serviceName | string | `""` | Name of the backend service linked to the path (leave empty to use the app service). |
| worker_spreadsheet.ingress.hosts[0].paths[0].path | string | `"/"` | Path of the host record to manage routing. |
| worker_spreadsheet.ingress.hosts[0].paths[0].pathType | string | `"Prefix"` | Path type of the host record. |
| worker_spreadsheet.ingress.labels | object | `{}` | Additional ingress labels. |
| worker_spreadsheet.ingress.tls | list | `[]` | Enable TLS configuration. |

#### Metrics

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_spreadsheet.metrics.enabled | bool | `false` | Deploy metrics service. |
| worker_spreadsheet.metrics.service.annotations | object | `{}` | Metrics service annotations. |
| worker_spreadsheet.metrics.service.labels | object | `{}` | Metrics service labels. |
| worker_spreadsheet.metrics.service.port | int | `9000` | Metrics service port. |
| worker_spreadsheet.metrics.service.portName | string | `"metrics"` | Metrics service port name. |
| worker_spreadsheet.metrics.service.targetPort | int | `9000` | Metrics service target port. |
| worker_spreadsheet.metrics.service.type | string | `"ClusterIP"` | Type of metrics service to create. |
| worker_spreadsheet.metrics.serviceMonitor.annotations | object | `{}` | Prometheus ServiceMonitor annotations. |
| worker_spreadsheet.metrics.serviceMonitor.enabled | bool | `false` | Enable a prometheus ServiceMonitor. |
| worker_spreadsheet.metrics.serviceMonitor.endpoints[0].basicAuth.password | string | `""` | The secret in the service monitor namespace that contains the password for authentication. |
| worker_spreadsheet.metrics.serviceMonitor.endpoints[0].basicAuth.username | string | `""` | The secret in the service monitor namespace that contains the username for authentication. |
| worker_spreadsheet.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.key | string | `""` | Secret key to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| worker_spreadsheet.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.name | string | `""` | Secret name to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| worker_spreadsheet.metrics.serviceMonitor.endpoints[0].honorLabels | bool | `false` | When true, honorLabels preserves the metric’s labels when they collide with the target’s labels. |
| worker_spreadsheet.metrics.serviceMonitor.endpoints[0].interval | string | `"30s"` | Prometheus ServiceMonitor interval. |
| worker_spreadsheet.metrics.serviceMonitor.endpoints[0].metricRelabelings | list | `[]` | Prometheus MetricRelabelConfigs to apply to samples before ingestion. |
| worker_spreadsheet.metrics.serviceMonitor.endpoints[0].path | string | `"/metrics"` | Path used by the Prometheus ServiceMonitor to scrape metrics. |
| worker_spreadsheet.metrics.serviceMonitor.endpoints[0].relabelings | list | `[]` | Prometheus RelabelConfigs to apply to samples before scraping. |
| worker_spreadsheet.metrics.serviceMonitor.endpoints[0].scheme | string | `""` | Prometheus ServiceMonitor scheme. |
| worker_spreadsheet.metrics.serviceMonitor.endpoints[0].scrapeTimeout | string | `"10s"` | Prometheus ServiceMonitor scrapeTimeout. If empty, Prometheus uses the global scrape timeout unless it is less than the target's scrape interval value in which the latter is used. |
| worker_spreadsheet.metrics.serviceMonitor.endpoints[0].selector | object | `{}` | Prometheus ServiceMonitor selector. |
| worker_spreadsheet.metrics.serviceMonitor.endpoints[0].tlsConfig | object | `{}` | Prometheus ServiceMonitor tlsConfig. |
| worker_spreadsheet.metrics.serviceMonitor.labels | object | `{}` | Prometheus ServiceMonitor labels. |

#### NetworkPolicy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_spreadsheet.networkPolicy.annotations | object | `{}` | Annotations to be added to the app NetworkPolicy. |
| worker_spreadsheet.networkPolicy.create | bool | `false` | Create NetworkPolicy object for the app. The policy always selects this component's pods only (via its selector labels), never the whole namespace. |
| worker_spreadsheet.networkPolicy.egress | list | `[]` | Egress rules for the NetworkPolicy object. |
| worker_spreadsheet.networkPolicy.ingress | list | `[]` | Ingress rules for the NetworkPolicy object. |
| worker_spreadsheet.networkPolicy.labels | object | `{}` | Labels to be added to the app NetworkPolicy. |
| worker_spreadsheet.networkPolicy.policyTypes | list | `["Ingress"]` | Policy types used in the NetworkPolicy object. |

#### Pdb

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_spreadsheet.pdb.annotations | object | `{}` | Annotations to be added to app pdb. |
| worker_spreadsheet.pdb.enabled | bool | `false` | Deploy a PodDisruptionBudget for the app |
| worker_spreadsheet.pdb.labels | object | `{}` | Labels to be added to app pdb. |
| worker_spreadsheet.pdb.maxUnavailable | string | `""` | Number of pods that are unavailable after eviction as number or percentage (eg.: 50%). Has higher precedence over `worker_spreadsheet.pdb.minAvailable`. |
| worker_spreadsheet.pdb.minAvailable | string | `""` | Number of pods that are available after eviction as number or percentage (eg.: 50%). One of `minAvailable` / `maxUnavailable` must be set when `pdb.enabled` is true - a budget of 0 is the same as having no budget at all, so leaving both empty fails at render time. |

#### Probes

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_spreadsheet.probes.livenessProbe | string | `nil` |  |
| worker_spreadsheet.probes.readinessProbe | string | `nil` |  |
| worker_spreadsheet.probes.startupProbe | string | `nil` |  |

#### Resources

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_spreadsheet.resources.limits.memory | string | `"2Gi"` | Memory limit for the app. |
| worker_spreadsheet.resources.requests.cpu | string | `"250m"` | CPU request for the app. Profiling reads the file twice, a query uses 2 threads. |
| worker_spreadsheet.resources.requests.memory | string | `"512Mi"` | Memory request for the app. Profiling a file of 500 000 rows peaks around 260 MB (measured in a container); a query may use up to `QUERY_MEMORY_LIMIT` (512MB by default) on top of that. |

#### Service

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_spreadsheet.service.enabled | bool | `false` | Whether or not to create a Service for the app. Set to `false` for components that don't accept traffic (e.g. a queue consumer with no `containerPort`). |
| worker_spreadsheet.service.extraPorts | list | `[]` | Extra service ports. |
| worker_spreadsheet.service.nodePort | int | `null` (allocated by Kubernetes) | Port used when type is `NodePort` to expose the service on the given node port. Left empty, Kubernetes allocates one from the configured node-port range, which avoids two releases of this chart colliding on the same hardcoded port. |
| worker_spreadsheet.service.port | int | `80` | Port used by the service. |
| worker_spreadsheet.service.portName | string | `"http"` | Port name used by the service. |
| worker_spreadsheet.service.protocol | string | `"TCP"` | Protocol used by the service. |
| worker_spreadsheet.service.type | string | `"ClusterIP"` | Type of service to create for the app. |

#### ServiceAccount

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_spreadsheet.serviceAccount.annotations | object | `{}` | Annotations applied to created service account. |
| worker_spreadsheet.serviceAccount.automountServiceAccountToken | bool | `false` | Should the service account access token be automount in the pod. |
| worker_spreadsheet.serviceAccount.clusterRole.create | bool | `false` | Should the clusterRole be created. |
| worker_spreadsheet.serviceAccount.clusterRole.rules | list | `[]` | ClusterRole rules associated with the service account. |
| worker_spreadsheet.serviceAccount.create | bool | `false` | Create a service account. |
| worker_spreadsheet.serviceAccount.enabled | bool | `false` | Enable the service account. |
| worker_spreadsheet.serviceAccount.name | string | `""` | Service account name. |
| worker_spreadsheet.serviceAccount.role.create | bool | `false` | Should the role be created. |
| worker_spreadsheet.serviceAccount.role.rules | list | `[]` | Role rules associated with the service account. |

#### Strategy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_spreadsheet.strategy.rollingUpdate.maxSurge | int | `1` | The maximum number of pods that can be scheduled above the desired number of pods. |
| worker_spreadsheet.strategy.rollingUpdate.maxUnavailable | int | `1` | The maximum number of pods that can be unavailable during the update process. |
| worker_spreadsheet.strategy.type | string | `"RollingUpdate"` | Strategy type used to replace old Pods by new ones, can be `Recreate` or `RollingUpdate`. Only applied when `deploymentType` is "Deployment". |

### WorkerStt

#### General

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_stt.affinity | object | `{}` | Affinity used for app pod. |
| worker_stt.args | list | `[]` | Worker_stt container command args. |
| worker_stt.automountServiceAccountToken | bool | `false` | Mount the ServiceAccount token into the app pods. Defaults to false so a compromised container holds no API credentials; the API server does not need the token unless the app actually talks to the Kubernetes API. Applied at pod level so it holds even when `serviceAccount.name` points at an SA that automounts. |
| worker_stt.command | list | `[]` | Worker_stt container command. |
| worker_stt.containerPort | string | `nil` | Worker_stt container port number. Set to `null`/`0` (and disable `service`/probes) for components that don't listen on any port (e.g. a queue consumer). |
| worker_stt.containerPortName | string | `"http"` | Worker_stt container port name. |
| worker_stt.deploymentType | string | `"Deployment"` | Workload kind to deploy the app as. One of "Deployment", "StatefulSet" or "DaemonSet" (validated at render time - an unknown value fails instead of producing a release with no workload). Use the top-level `jobs` / `cronjobs` maps for one-off or scheduled workloads. Some values only apply to certain kinds: `replicaCount`/`autoscaling` and `strategy` are Deployment-only (`autoscaling` also works on a StatefulSet), `volumeClaims`/`extraVolumeClaims` are StatefulSet-only, and `updateStrategy` covers StatefulSet and DaemonSet. |
| worker_stt.dnsConfig | object | `{}` | Pod DNS configuration, merged with `dnsPolicy` by the kubelet. |
| worker_stt.dnsPolicy | string | `""` (`ClusterFirstWithHostNet` when `hostNetwork` is true) | Pod DNS policy. Left empty, it defaults to `ClusterFirstWithHostNet` when `hostNetwork` is true (otherwise a hostNetwork pod silently stops resolving cluster DNS) and to the Kubernetes default `ClusterFirst` when it isn't. |
| worker_stt.enableServiceLinks | bool | `false` | Inject the legacy `{SVC}_SERVICE_HOST`/`_PORT` environment variables for every Service in the namespace. Defaults to false: the variables are rarely used, leak the namespace's topology into every container, and can collide with the app's own configuration. Set to true only for an app that genuinely reads them. |
| worker_stt.enabled | bool | `false` | Déploie le worker stt (service `Stt`, queue Celery `stt`) : il transcrit des fichiers audio d'un S3 en texte avec Whistle, un modèle de 16,9 Mo (anglais, allemand, français, espagnol, italien, néerlandais, polonais) exécuté dans le worker, sur CPU : l'audio ne quitte pas la plateforme. Désactivé par défaut : il demande un S3 et une clé de worker (voir `envCm` et `envSecret`). Voir worker/stt/README.md. |
| worker_stt.env | object | `{}` | Map or array of environment variables to inject into the app container (`valueFrom` supported). |
| worker_stt.envCm | object | `{"AWS_REGION":"us-east-1","CELERY_BROKER_URL":"redis://maboulangerie-redis:6379/0","CELERY_RESULT_BACKEND":"redis://maboulangerie-redis:6379/1","MABOULANGERIE_URL":"http://maboulangerie-backend","S3_BUCKET":"maboulangerie","S3_ENDPOINT_URL":"","STT_MAX_DURATION_SECONDS":"3600"}` | Map of environment variables to inject into a configmap loaded by the app container (`valueFrom` not supported). |
| worker_stt.envFrom | list | `[]` | Worker_stt container env variables loaded from configmap or secret reference. List or map (merged with `global.envFrom` above, global entries first); see `global.envFrom` for both forms. |
| worker_stt.envSecret | object | `{}` | Map of environment variables to inject into a secret loaded by the app container (`valueFrom` not supported). Values placed here are stored in plain text in the values file AND in the Helm release secret, so use it for non-sensitive-but-secret-shaped config only. For real credentials prefer referencing a Secret you manage elsewhere via `envFrom`, or have an operator materialise it (see the `VaultStaticSecret` example under `extraObjects`). |
| worker_stt.extraContainers | list | `[]` | Extra containers to add to the app pod as sidecars. |
| worker_stt.extraPorts | list | `[]` | Worker_stt extra container ports. |
| worker_stt.extraVolumeClaims | list | `[]` | Additional volumeClaims to add, concatenated with `volumeClaims` above at render time. |
| worker_stt.extraVolumeMounts | list | `[]` | Additional volumeMounts to add, concatenated with `volumeMounts` above at render time. |
| worker_stt.extraVolumes | list | `[]` | Additional volumes to add, concatenated with `volumes` above at render time (e.g. to mount a cert or config from a values override without repeating the chart's own volumes). |
| worker_stt.hostAliases | list | `[]` | Host aliases that will be injected at pod-level into /etc/hosts. |
| worker_stt.hostNetwork | bool | `false` | Share the host network namespace. Container ports then bind directly on the node, so they must not collide with anything else running there. |
| worker_stt.hostPID | bool | `false` | Share the host PID namespace (lets the container see and signal host processes). |
| worker_stt.imagePullSecrets | list | `[]` | Image credentials configuration. |
| worker_stt.initContainers | list | `[]` | Init containers to add to the app pod. |
| worker_stt.nodeSelector | object | `{}` | Default node selector for app. |
| worker_stt.podAnnotations | object | `{}` | Annotations for the app deployed pods. |
| worker_stt.podLabels | object | `{}` | Labels for the app deployed pods. |
| worker_stt.podSecurityContext | object | `{"fsGroup":1000,"fsGroupChangePolicy":"OnRootMismatch","runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000,"seccompProfile":{"type":"RuntimeDefault"}}` | Pod-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard. Rendered via `toYaml`, so any `PodSecurityContext` field is accepted. Adjust the UID/GID to whatever your image actually ships with - `runAsNonRoot` makes the kubelet refuse to start a container that would run as root, which is the intended failure mode rather than something to switch off. Set to `null` to omit the block entirely. |
| worker_stt.priorityClassName | string | `""` | PriorityClass to schedule the pods with (e.g. `system-node-critical` for a node agent that must not be evicted under pressure). |
| worker_stt.replicaCount | int | `1` | The number of application controller pods to run. Ignored when `deploymentType` is "DaemonSet" (one pod per node) or when `autoscaling.enabled` is true. |
| worker_stt.revisionHistoryLimit | int | `10` | Revision history limit for the app. |
| worker_stt.securityContext | object | `{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]},"privileged":false,"readOnlyRootFilesystem":true,"runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000}` | Container-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard: no privilege escalation, no capabilities, immutable root filesystem. Rendered via `toYaml`, so any `SecurityContext` field is accepted. Note `readOnlyRootFilesystem` requires the app to write only to mounted volumes - the default `volumes`/`volumeMounts` below provide an `emptyDir` on /tmp for that reason. Set to `null` to omit the block entirely. |
| worker_stt.terminationGracePeriodSeconds | int | `null` (Kubernetes default of 30) | Grace period, in seconds, given to the pod to shut down cleanly before it is killed. |
| worker_stt.tolerations | list | `[]` | Default tolerations for app. |
| worker_stt.topologySpreadConstraints | list | `[]` | Topology spread constraints used to spread the pods across failure domains. |
| worker_stt.updateStrategy | object | `{}` | Update strategy applied when `deploymentType` is "StatefulSet" or "DaemonSet" (ignored for a Deployment, which uses `strategy` above). Rendered verbatim via `toYaml`, so it takes the native `StatefulSetUpdateStrategy`/`DaemonSetUpdateStrategy` shape of the selected kind; left empty, Kubernetes applies its own default (`RollingUpdate` for both). |
| worker_stt.volumeClaims | list | `[]` | List of volumeClaims to add, rendered as the StatefulSet's `volumeClaimTemplates`. Requires `deploymentType: "StatefulSet"` - setting it on a Deployment or DaemonSet fails at render time rather than being silently dropped (use `volumes`/`extraVolumes` there instead). |
| worker_stt.volumeMounts | list | `[{"mountPath":"/tmp","name":"tmp"}]` | List of mounts to add (normally used with `volumes` or `volumeClaims`). Prefer this for mounts the chart itself always needs; use `extraVolumeMounts` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to the `/tmp` mount backing the hardened `readOnlyRootFilesystem` default (see `volumes` above). |
| worker_stt.volumes | list | `[{"emptyDir":{},"name":"tmp"}]` | List of volumes to add. Prefer this for volumes the chart itself always needs (e.g. security-hardening `emptyDir`s); use `extraVolumes` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to a `/tmp` `emptyDir`, which is what makes the default `securityContext.readOnlyRootFilesystem: true` usable - drop it only if you also relax that. Helm replaces lists wholesale rather than merging them, so overriding this key means restating the entries you want to keep. |

#### Autoscaling

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_stt.autoscaling.enabled | bool | `false` | Enable Horizontal Pod Autoscaler for the app. |
| worker_stt.autoscaling.maxReplicas | int | `3` | Maximum number of replicas for the app. |
| worker_stt.autoscaling.minReplicas | int | `1` | Minimum number of replicas for the app. |
| worker_stt.autoscaling.targetCPUUtilizationPercentage | int | `80` | Average CPU utilization percentage for the app. |
| worker_stt.autoscaling.targetMemoryUtilizationPercentage | int | `80` | Average memory utilization percentage for the app. |

#### GrpcRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_stt.grpcRoute.annotations | object | `{}` | Additional GRPCRoute annotations. |
| worker_stt.grpcRoute.enabled | bool | `false` | Enable a GRPCRoute resource for this service. |
| worker_stt.grpcRoute.hostnames | list | `[]` | Hostnames for the GRPCRoute to match. |
| worker_stt.grpcRoute.labels | object | `{}` | Additional GRPCRoute labels. |
| worker_stt.grpcRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the GRPCRoute to. |
| worker_stt.grpcRoute.rules | list | `[]` | Routing rules for the GRPCRoute. |

#### HttpRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_stt.httpRoute.annotations | object | `{}` | Additional HTTPRoute annotations. |
| worker_stt.httpRoute.enabled | bool | `false` | Enable an HTTPRoute resource for this service. |
| worker_stt.httpRoute.hostnames | list | `[]` | Hostnames for the HTTPRoute to match. |
| worker_stt.httpRoute.labels | object | `{}` | Additional HTTPRoute labels. |
| worker_stt.httpRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the HTTPRoute to. |
| worker_stt.httpRoute.rules | list | `[]` | Routing rules for the HTTPRoute. |

#### Image

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_stt.image.digest | string | `""` | Image digest (`sha256:...`). When set it takes precedence over `tag`, pinning the exact image content so the same release can never resolve to a different build - preferred over a mutable tag for anything you deploy to production. |
| worker_stt.image.pullPolicy | string | `"IfNotPresent"` | Image pull policy for the app. |
| worker_stt.image.registry | string | `"ghcr.io"` | Registry to use for the app. |
| worker_stt.image.repository | string | `"mitchou10/maboulangerie/worker-stt"` | Repository to use for the app. |
| worker_stt.image.tag | string | `""` | Tag to use for the app. Overrides the image tag whose default is the chart appVersion. |

#### Ingress

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_stt.ingress.annotations | object | `{}` | Additional ingress annotations. |
| worker_stt.ingress.className | string | `""` | Defines which ingress controller will implement the resource. |
| worker_stt.ingress.enabled | bool | `false` | Whether or not ingress should be enabled. |
| worker_stt.ingress.hosts[0].name | string | `"domain.local"` | Name of the host record. |
| worker_stt.ingress.hosts[0].paths | list | `[{"backend":{"portNumber":null,"serviceName":""},"path":"/","pathType":"Prefix"}]` | Paths of the host record to manage routing (avoids repeating the same host for multiple paths/backends). |
| worker_stt.ingress.hosts[0].paths[0].backend.portNumber | string | `nil` | Port used by the backend service linked to the path (leave null to use the app service port). |
| worker_stt.ingress.hosts[0].paths[0].backend.serviceName | string | `""` | Name of the backend service linked to the path (leave empty to use the app service). |
| worker_stt.ingress.hosts[0].paths[0].path | string | `"/"` | Path of the host record to manage routing. |
| worker_stt.ingress.hosts[0].paths[0].pathType | string | `"Prefix"` | Path type of the host record. |
| worker_stt.ingress.labels | object | `{}` | Additional ingress labels. |
| worker_stt.ingress.tls | list | `[]` | Enable TLS configuration. |

#### Metrics

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_stt.metrics.enabled | bool | `false` | Deploy metrics service. |
| worker_stt.metrics.service.annotations | object | `{}` | Metrics service annotations. |
| worker_stt.metrics.service.labels | object | `{}` | Metrics service labels. |
| worker_stt.metrics.service.port | int | `9000` | Metrics service port. |
| worker_stt.metrics.service.portName | string | `"metrics"` | Metrics service port name. |
| worker_stt.metrics.service.targetPort | int | `9000` | Metrics service target port. |
| worker_stt.metrics.service.type | string | `"ClusterIP"` | Type of metrics service to create. |
| worker_stt.metrics.serviceMonitor.annotations | object | `{}` | Prometheus ServiceMonitor annotations. |
| worker_stt.metrics.serviceMonitor.enabled | bool | `false` | Enable a prometheus ServiceMonitor. |
| worker_stt.metrics.serviceMonitor.endpoints[0].basicAuth.password | string | `""` | The secret in the service monitor namespace that contains the password for authentication. |
| worker_stt.metrics.serviceMonitor.endpoints[0].basicAuth.username | string | `""` | The secret in the service monitor namespace that contains the username for authentication. |
| worker_stt.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.key | string | `""` | Secret key to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| worker_stt.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.name | string | `""` | Secret name to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| worker_stt.metrics.serviceMonitor.endpoints[0].honorLabels | bool | `false` | When true, honorLabels preserves the metric’s labels when they collide with the target’s labels. |
| worker_stt.metrics.serviceMonitor.endpoints[0].interval | string | `"30s"` | Prometheus ServiceMonitor interval. |
| worker_stt.metrics.serviceMonitor.endpoints[0].metricRelabelings | list | `[]` | Prometheus MetricRelabelConfigs to apply to samples before ingestion. |
| worker_stt.metrics.serviceMonitor.endpoints[0].path | string | `"/metrics"` | Path used by the Prometheus ServiceMonitor to scrape metrics. |
| worker_stt.metrics.serviceMonitor.endpoints[0].relabelings | list | `[]` | Prometheus RelabelConfigs to apply to samples before scraping. |
| worker_stt.metrics.serviceMonitor.endpoints[0].scheme | string | `""` | Prometheus ServiceMonitor scheme. |
| worker_stt.metrics.serviceMonitor.endpoints[0].scrapeTimeout | string | `"10s"` | Prometheus ServiceMonitor scrapeTimeout. If empty, Prometheus uses the global scrape timeout unless it is less than the target's scrape interval value in which the latter is used. |
| worker_stt.metrics.serviceMonitor.endpoints[0].selector | object | `{}` | Prometheus ServiceMonitor selector. |
| worker_stt.metrics.serviceMonitor.endpoints[0].tlsConfig | object | `{}` | Prometheus ServiceMonitor tlsConfig. |
| worker_stt.metrics.serviceMonitor.labels | object | `{}` | Prometheus ServiceMonitor labels. |

#### NetworkPolicy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_stt.networkPolicy.annotations | object | `{}` | Annotations to be added to the app NetworkPolicy. |
| worker_stt.networkPolicy.create | bool | `false` | Create NetworkPolicy object for the app. The policy always selects this component's pods only (via its selector labels), never the whole namespace. |
| worker_stt.networkPolicy.egress | list | `[]` | Egress rules for the NetworkPolicy object. |
| worker_stt.networkPolicy.ingress | list | `[]` | Ingress rules for the NetworkPolicy object. |
| worker_stt.networkPolicy.labels | object | `{}` | Labels to be added to the app NetworkPolicy. |
| worker_stt.networkPolicy.policyTypes | list | `["Ingress"]` | Policy types used in the NetworkPolicy object. |

#### Pdb

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_stt.pdb.annotations | object | `{}` | Annotations to be added to app pdb. |
| worker_stt.pdb.enabled | bool | `false` | Deploy a PodDisruptionBudget for the app |
| worker_stt.pdb.labels | object | `{}` | Labels to be added to app pdb. |
| worker_stt.pdb.maxUnavailable | string | `""` | Number of pods that are unavailable after eviction as number or percentage (eg.: 50%). Has higher precedence over `worker_stt.pdb.minAvailable`. |
| worker_stt.pdb.minAvailable | string | `""` | Number of pods that are available after eviction as number or percentage (eg.: 50%). One of `minAvailable` / `maxUnavailable` must be set when `pdb.enabled` is true - a budget of 0 is the same as having no budget at all, so leaving both empty fails at render time. |

#### Probes

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_stt.probes.livenessProbe | string | `nil` |  |
| worker_stt.probes.readinessProbe | string | `nil` |  |
| worker_stt.probes.startupProbe | string | `nil` |  |

#### Resources

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_stt.resources.limits.memory | string | `"1Gi"` | Memory limit for the app. |
| worker_stt.resources.requests.cpu | string | `"100m"` | CPU request for the app. Almost all the time is spent waiting for the model. |
| worker_stt.resources.requests.memory | string | `"256Mi"` | Memory request for the app. The worker runs no model: it cuts the images and waits for the API. A few large crops at once peak around 170 MB (measured in a container). |

#### Service

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_stt.service.enabled | bool | `false` | Whether or not to create a Service for the app. Set to `false` for components that don't accept traffic (e.g. a queue consumer with no `containerPort`). |
| worker_stt.service.extraPorts | list | `[]` | Extra service ports. |
| worker_stt.service.nodePort | int | `null` (allocated by Kubernetes) | Port used when type is `NodePort` to expose the service on the given node port. Left empty, Kubernetes allocates one from the configured node-port range, which avoids two releases of this chart colliding on the same hardcoded port. |
| worker_stt.service.port | int | `80` | Port used by the service. |
| worker_stt.service.portName | string | `"http"` | Port name used by the service. |
| worker_stt.service.protocol | string | `"TCP"` | Protocol used by the service. |
| worker_stt.service.type | string | `"ClusterIP"` | Type of service to create for the app. |

#### ServiceAccount

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_stt.serviceAccount.annotations | object | `{}` | Annotations applied to created service account. |
| worker_stt.serviceAccount.automountServiceAccountToken | bool | `false` | Should the service account access token be automount in the pod. |
| worker_stt.serviceAccount.clusterRole.create | bool | `false` | Should the clusterRole be created. |
| worker_stt.serviceAccount.clusterRole.rules | list | `[]` | ClusterRole rules associated with the service account. |
| worker_stt.serviceAccount.create | bool | `false` | Create a service account. |
| worker_stt.serviceAccount.enabled | bool | `false` | Enable the service account. |
| worker_stt.serviceAccount.name | string | `""` | Service account name. |
| worker_stt.serviceAccount.role.create | bool | `false` | Should the role be created. |
| worker_stt.serviceAccount.role.rules | list | `[]` | Role rules associated with the service account. |

#### Strategy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_stt.strategy.rollingUpdate.maxSurge | int | `1` | The maximum number of pods that can be scheduled above the desired number of pods. |
| worker_stt.strategy.rollingUpdate.maxUnavailable | int | `1` | The maximum number of pods that can be unavailable during the update process. |
| worker_stt.strategy.type | string | `"RollingUpdate"` | Strategy type used to replace old Pods by new ones, can be `Recreate` or `RollingUpdate`. Only applied when `deploymentType` is "Deployment". |

### WorkerTables

#### General

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tables.affinity | object | `{}` | Affinity used for app pod. |
| worker_tables.args | list | `[]` | Worker_tables container command args. |
| worker_tables.automountServiceAccountToken | bool | `false` | Mount the ServiceAccount token into the app pods. Defaults to false so a compromised container holds no API credentials; the API server does not need the token unless the app actually talks to the Kubernetes API. Applied at pod level so it holds even when `serviceAccount.name` points at an SA that automounts. |
| worker_tables.command | list | `[]` | Worker_tables container command. |
| worker_tables.containerPort | string | `nil` | Worker_tables container port number. Set to `null`/`0` (and disable `service`/probes) for components that don't listen on any port (e.g. a queue consumer). |
| worker_tables.containerPortName | string | `"http"` | Worker_tables container port name. |
| worker_tables.deploymentType | string | `"Deployment"` | Workload kind to deploy the app as. One of "Deployment", "StatefulSet" or "DaemonSet" (validated at render time - an unknown value fails instead of producing a release with no workload). Use the top-level `jobs` / `cronjobs` maps for one-off or scheduled workloads. Some values only apply to certain kinds: `replicaCount`/`autoscaling` and `strategy` are Deployment-only (`autoscaling` also works on a StatefulSet), `volumeClaims`/`extraVolumeClaims` are StatefulSet-only, and `updateStrategy` covers StatefulSet and DaemonSet. |
| worker_tables.dnsConfig | object | `{}` | Pod DNS configuration, merged with `dnsPolicy` by the kubelet. |
| worker_tables.dnsPolicy | string | `""` (`ClusterFirstWithHostNet` when `hostNetwork` is true) | Pod DNS policy. Left empty, it defaults to `ClusterFirstWithHostNet` when `hostNetwork` is true (otherwise a hostNetwork pod silently stops resolving cluster DNS) and to the Kubernetes default `ClusterFirst` when it isn't. |
| worker_tables.enableServiceLinks | bool | `false` | Inject the legacy `{SVC}_SERVICE_HOST`/`_PORT` environment variables for every Service in the namespace. Defaults to false: the variables are rarely used, leak the namespace's topology into every container, and can collide with the app's own configuration. Set to true only for an app that genuinely reads them. |
| worker_tables.enabled | bool | `false` | Déploie le worker tables (service `Tables`, queue Celery `tables`) : il transforme les tableaux trouvés par le worker layout en cellules, grille de textes et HTML, avec SLANet+ et PP-OCR de PaddleOCR (ONNX Runtime). Désactivé par défaut : il demande un S3 et une clé de worker (voir `envSecret`). Voir worker/tables/README.md. |
| worker_tables.env | object | `{}` | Map or array of environment variables to inject into the app container (`valueFrom` supported). |
| worker_tables.envCm | object | `{"AWS_REGION":"us-east-1","CELERY_BROKER_URL":"redis://maboulangerie-redis:6379/0","CELERY_RESULT_BACKEND":"redis://maboulangerie-redis:6379/1","MABOULANGERIE_URL":"http://maboulangerie-backend","S3_BUCKET":"maboulangerie","S3_ENDPOINT_URL":""}` | Map of environment variables to inject into a configmap loaded by the app container (`valueFrom` not supported). |
| worker_tables.envFrom | list | `[]` | Worker_tables container env variables loaded from configmap or secret reference. List or map (merged with `global.envFrom` above, global entries first); see `global.envFrom` for both forms. |
| worker_tables.envSecret | object | `{}` | Map of environment variables to inject into a secret loaded by the app container (`valueFrom` not supported). Values placed here are stored in plain text in the values file AND in the Helm release secret, so use it for non-sensitive-but-secret-shaped config only. For real credentials prefer referencing a Secret you manage elsewhere via `envFrom`, or have an operator materialise it (see the `VaultStaticSecret` example under `extraObjects`). |
| worker_tables.extraContainers | list | `[]` | Extra containers to add to the app pod as sidecars. |
| worker_tables.extraPorts | list | `[]` | Worker_tables extra container ports. |
| worker_tables.extraVolumeClaims | list | `[]` | Additional volumeClaims to add, concatenated with `volumeClaims` above at render time. |
| worker_tables.extraVolumeMounts | list | `[]` | Additional volumeMounts to add, concatenated with `volumeMounts` above at render time. |
| worker_tables.extraVolumes | list | `[]` | Additional volumes to add, concatenated with `volumes` above at render time (e.g. to mount a cert or config from a values override without repeating the chart's own volumes). |
| worker_tables.hostAliases | list | `[]` | Host aliases that will be injected at pod-level into /etc/hosts. |
| worker_tables.hostNetwork | bool | `false` | Share the host network namespace. Container ports then bind directly on the node, so they must not collide with anything else running there. |
| worker_tables.hostPID | bool | `false` | Share the host PID namespace (lets the container see and signal host processes). |
| worker_tables.imagePullSecrets | list | `[]` | Image credentials configuration. |
| worker_tables.initContainers | list | `[]` | Init containers to add to the app pod. |
| worker_tables.nodeSelector | object | `{}` | Default node selector for app. |
| worker_tables.podAnnotations | object | `{}` | Annotations for the app deployed pods. |
| worker_tables.podLabels | object | `{}` | Labels for the app deployed pods. |
| worker_tables.podSecurityContext | object | `{"fsGroup":1000,"fsGroupChangePolicy":"OnRootMismatch","runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000,"seccompProfile":{"type":"RuntimeDefault"}}` | Pod-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard. Rendered via `toYaml`, so any `PodSecurityContext` field is accepted. Adjust the UID/GID to whatever your image actually ships with - `runAsNonRoot` makes the kubelet refuse to start a container that would run as root, which is the intended failure mode rather than something to switch off. Set to `null` to omit the block entirely. |
| worker_tables.priorityClassName | string | `""` | PriorityClass to schedule the pods with (e.g. `system-node-critical` for a node agent that must not be evicted under pressure). |
| worker_tables.replicaCount | int | `1` | The number of application controller pods to run. Ignored when `deploymentType` is "DaemonSet" (one pod per node) or when `autoscaling.enabled` is true. |
| worker_tables.revisionHistoryLimit | int | `10` | Revision history limit for the app. |
| worker_tables.securityContext | object | `{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]},"privileged":false,"readOnlyRootFilesystem":true,"runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000}` | Container-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard: no privilege escalation, no capabilities, immutable root filesystem. Rendered via `toYaml`, so any `SecurityContext` field is accepted. Note `readOnlyRootFilesystem` requires the app to write only to mounted volumes - the default `volumes`/`volumeMounts` below provide an `emptyDir` on /tmp for that reason. Set to `null` to omit the block entirely. |
| worker_tables.terminationGracePeriodSeconds | int | `null` (Kubernetes default of 30) | Grace period, in seconds, given to the pod to shut down cleanly before it is killed. |
| worker_tables.tolerations | list | `[]` | Default tolerations for app. |
| worker_tables.topologySpreadConstraints | list | `[]` | Topology spread constraints used to spread the pods across failure domains. |
| worker_tables.updateStrategy | object | `{}` | Update strategy applied when `deploymentType` is "StatefulSet" or "DaemonSet" (ignored for a Deployment, which uses `strategy` above). Rendered verbatim via `toYaml`, so it takes the native `StatefulSetUpdateStrategy`/`DaemonSetUpdateStrategy` shape of the selected kind; left empty, Kubernetes applies its own default (`RollingUpdate` for both). |
| worker_tables.volumeClaims | list | `[]` | List of volumeClaims to add, rendered as the StatefulSet's `volumeClaimTemplates`. Requires `deploymentType: "StatefulSet"` - setting it on a Deployment or DaemonSet fails at render time rather than being silently dropped (use `volumes`/`extraVolumes` there instead). |
| worker_tables.volumeMounts | list | `[{"mountPath":"/tmp","name":"tmp"}]` | List of mounts to add (normally used with `volumes` or `volumeClaims`). Prefer this for mounts the chart itself always needs; use `extraVolumeMounts` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to the `/tmp` mount backing the hardened `readOnlyRootFilesystem` default (see `volumes` above). |
| worker_tables.volumes | list | `[{"emptyDir":{},"name":"tmp"}]` | List of volumes to add. Prefer this for volumes the chart itself always needs (e.g. security-hardening `emptyDir`s); use `extraVolumes` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to a `/tmp` `emptyDir`, which is what makes the default `securityContext.readOnlyRootFilesystem: true` usable - drop it only if you also relax that. Helm replaces lists wholesale rather than merging them, so overriding this key means restating the entries you want to keep. |

#### Autoscaling

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tables.autoscaling.enabled | bool | `false` | Enable Horizontal Pod Autoscaler for the app. |
| worker_tables.autoscaling.maxReplicas | int | `3` | Maximum number of replicas for the app. |
| worker_tables.autoscaling.minReplicas | int | `1` | Minimum number of replicas for the app. |
| worker_tables.autoscaling.targetCPUUtilizationPercentage | int | `80` | Average CPU utilization percentage for the app. |
| worker_tables.autoscaling.targetMemoryUtilizationPercentage | int | `80` | Average memory utilization percentage for the app. |

#### GrpcRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tables.grpcRoute.annotations | object | `{}` | Additional GRPCRoute annotations. |
| worker_tables.grpcRoute.enabled | bool | `false` | Enable a GRPCRoute resource for this service. |
| worker_tables.grpcRoute.hostnames | list | `[]` | Hostnames for the GRPCRoute to match. |
| worker_tables.grpcRoute.labels | object | `{}` | Additional GRPCRoute labels. |
| worker_tables.grpcRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the GRPCRoute to. |
| worker_tables.grpcRoute.rules | list | `[]` | Routing rules for the GRPCRoute. |

#### HttpRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tables.httpRoute.annotations | object | `{}` | Additional HTTPRoute annotations. |
| worker_tables.httpRoute.enabled | bool | `false` | Enable an HTTPRoute resource for this service. |
| worker_tables.httpRoute.hostnames | list | `[]` | Hostnames for the HTTPRoute to match. |
| worker_tables.httpRoute.labels | object | `{}` | Additional HTTPRoute labels. |
| worker_tables.httpRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the HTTPRoute to. |
| worker_tables.httpRoute.rules | list | `[]` | Routing rules for the HTTPRoute. |

#### Image

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tables.image.digest | string | `""` | Image digest (`sha256:...`). When set it takes precedence over `tag`, pinning the exact image content so the same release can never resolve to a different build - preferred over a mutable tag for anything you deploy to production. |
| worker_tables.image.pullPolicy | string | `"IfNotPresent"` | Image pull policy for the app. |
| worker_tables.image.registry | string | `"ghcr.io"` | Registry to use for the app. |
| worker_tables.image.repository | string | `"mitchou10/maboulangerie/worker-tables"` | Repository to use for the app. |
| worker_tables.image.tag | string | `""` | Tag to use for the app. Overrides the image tag whose default is the chart appVersion. |

#### Ingress

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tables.ingress.annotations | object | `{}` | Additional ingress annotations. |
| worker_tables.ingress.className | string | `""` | Defines which ingress controller will implement the resource. |
| worker_tables.ingress.enabled | bool | `false` | Whether or not ingress should be enabled. |
| worker_tables.ingress.hosts[0].name | string | `"domain.local"` | Name of the host record. |
| worker_tables.ingress.hosts[0].paths | list | `[{"backend":{"portNumber":null,"serviceName":""},"path":"/","pathType":"Prefix"}]` | Paths of the host record to manage routing (avoids repeating the same host for multiple paths/backends). |
| worker_tables.ingress.hosts[0].paths[0].backend.portNumber | string | `nil` | Port used by the backend service linked to the path (leave null to use the app service port). |
| worker_tables.ingress.hosts[0].paths[0].backend.serviceName | string | `""` | Name of the backend service linked to the path (leave empty to use the app service). |
| worker_tables.ingress.hosts[0].paths[0].path | string | `"/"` | Path of the host record to manage routing. |
| worker_tables.ingress.hosts[0].paths[0].pathType | string | `"Prefix"` | Path type of the host record. |
| worker_tables.ingress.labels | object | `{}` | Additional ingress labels. |
| worker_tables.ingress.tls | list | `[]` | Enable TLS configuration. |

#### Metrics

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tables.metrics.enabled | bool | `false` | Deploy metrics service. |
| worker_tables.metrics.service.annotations | object | `{}` | Metrics service annotations. |
| worker_tables.metrics.service.labels | object | `{}` | Metrics service labels. |
| worker_tables.metrics.service.port | int | `9000` | Metrics service port. |
| worker_tables.metrics.service.portName | string | `"metrics"` | Metrics service port name. |
| worker_tables.metrics.service.targetPort | int | `9000` | Metrics service target port. |
| worker_tables.metrics.service.type | string | `"ClusterIP"` | Type of metrics service to create. |
| worker_tables.metrics.serviceMonitor.annotations | object | `{}` | Prometheus ServiceMonitor annotations. |
| worker_tables.metrics.serviceMonitor.enabled | bool | `false` | Enable a prometheus ServiceMonitor. |
| worker_tables.metrics.serviceMonitor.endpoints[0].basicAuth.password | string | `""` | The secret in the service monitor namespace that contains the password for authentication. |
| worker_tables.metrics.serviceMonitor.endpoints[0].basicAuth.username | string | `""` | The secret in the service monitor namespace that contains the username for authentication. |
| worker_tables.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.key | string | `""` | Secret key to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| worker_tables.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.name | string | `""` | Secret name to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| worker_tables.metrics.serviceMonitor.endpoints[0].honorLabels | bool | `false` | When true, honorLabels preserves the metric’s labels when they collide with the target’s labels. |
| worker_tables.metrics.serviceMonitor.endpoints[0].interval | string | `"30s"` | Prometheus ServiceMonitor interval. |
| worker_tables.metrics.serviceMonitor.endpoints[0].metricRelabelings | list | `[]` | Prometheus MetricRelabelConfigs to apply to samples before ingestion. |
| worker_tables.metrics.serviceMonitor.endpoints[0].path | string | `"/metrics"` | Path used by the Prometheus ServiceMonitor to scrape metrics. |
| worker_tables.metrics.serviceMonitor.endpoints[0].relabelings | list | `[]` | Prometheus RelabelConfigs to apply to samples before scraping. |
| worker_tables.metrics.serviceMonitor.endpoints[0].scheme | string | `""` | Prometheus ServiceMonitor scheme. |
| worker_tables.metrics.serviceMonitor.endpoints[0].scrapeTimeout | string | `"10s"` | Prometheus ServiceMonitor scrapeTimeout. If empty, Prometheus uses the global scrape timeout unless it is less than the target's scrape interval value in which the latter is used. |
| worker_tables.metrics.serviceMonitor.endpoints[0].selector | object | `{}` | Prometheus ServiceMonitor selector. |
| worker_tables.metrics.serviceMonitor.endpoints[0].tlsConfig | object | `{}` | Prometheus ServiceMonitor tlsConfig. |
| worker_tables.metrics.serviceMonitor.labels | object | `{}` | Prometheus ServiceMonitor labels. |

#### NetworkPolicy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tables.networkPolicy.annotations | object | `{}` | Annotations to be added to the app NetworkPolicy. |
| worker_tables.networkPolicy.create | bool | `false` | Create NetworkPolicy object for the app. The policy always selects this component's pods only (via its selector labels), never the whole namespace. |
| worker_tables.networkPolicy.egress | list | `[]` | Egress rules for the NetworkPolicy object. |
| worker_tables.networkPolicy.ingress | list | `[]` | Ingress rules for the NetworkPolicy object. |
| worker_tables.networkPolicy.labels | object | `{}` | Labels to be added to the app NetworkPolicy. |
| worker_tables.networkPolicy.policyTypes | list | `["Ingress"]` | Policy types used in the NetworkPolicy object. |

#### Pdb

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tables.pdb.annotations | object | `{}` | Annotations to be added to app pdb. |
| worker_tables.pdb.enabled | bool | `false` | Deploy a PodDisruptionBudget for the app |
| worker_tables.pdb.labels | object | `{}` | Labels to be added to app pdb. |
| worker_tables.pdb.maxUnavailable | string | `""` | Number of pods that are unavailable after eviction as number or percentage (eg.: 50%). Has higher precedence over `worker_tables.pdb.minAvailable`. |
| worker_tables.pdb.minAvailable | string | `""` | Number of pods that are available after eviction as number or percentage (eg.: 50%). One of `minAvailable` / `maxUnavailable` must be set when `pdb.enabled` is true - a budget of 0 is the same as having no budget at all, so leaving both empty fails at render time. |

#### Probes

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tables.probes.livenessProbe | string | `nil` |  |
| worker_tables.probes.readinessProbe | string | `nil` |  |
| worker_tables.probes.startupProbe | string | `nil` |  |

#### Resources

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tables.resources.limits.memory | string | `"1Gi"` | Memory limit for the app. |
| worker_tables.resources.requests.cpu | string | `"500m"` | CPU request for the app. ONNX Runtime uses several threads and a table takes a few seconds. |
| worker_tables.resources.requests.memory | string | `"512Mi"` | Memory request for the app. The models are small (SLANet+ 7 MB, PP-OCR); a full page peaks around 380 MB (measured in a container). |

#### Service

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tables.service.enabled | bool | `false` | Whether or not to create a Service for the app. Set to `false` for components that don't accept traffic (e.g. a queue consumer with no `containerPort`). |
| worker_tables.service.extraPorts | list | `[]` | Extra service ports. |
| worker_tables.service.nodePort | int | `null` (allocated by Kubernetes) | Port used when type is `NodePort` to expose the service on the given node port. Left empty, Kubernetes allocates one from the configured node-port range, which avoids two releases of this chart colliding on the same hardcoded port. |
| worker_tables.service.port | int | `80` | Port used by the service. |
| worker_tables.service.portName | string | `"http"` | Port name used by the service. |
| worker_tables.service.protocol | string | `"TCP"` | Protocol used by the service. |
| worker_tables.service.type | string | `"ClusterIP"` | Type of service to create for the app. |

#### ServiceAccount

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tables.serviceAccount.annotations | object | `{}` | Annotations applied to created service account. |
| worker_tables.serviceAccount.automountServiceAccountToken | bool | `false` | Should the service account access token be automount in the pod. |
| worker_tables.serviceAccount.clusterRole.create | bool | `false` | Should the clusterRole be created. |
| worker_tables.serviceAccount.clusterRole.rules | list | `[]` | ClusterRole rules associated with the service account. |
| worker_tables.serviceAccount.create | bool | `false` | Create a service account. |
| worker_tables.serviceAccount.enabled | bool | `false` | Enable the service account. |
| worker_tables.serviceAccount.name | string | `""` | Service account name. |
| worker_tables.serviceAccount.role.create | bool | `false` | Should the role be created. |
| worker_tables.serviceAccount.role.rules | list | `[]` | Role rules associated with the service account. |

#### Strategy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tables.strategy.rollingUpdate.maxSurge | int | `1` | The maximum number of pods that can be scheduled above the desired number of pods. |
| worker_tables.strategy.rollingUpdate.maxUnavailable | int | `1` | The maximum number of pods that can be unavailable during the update process. |
| worker_tables.strategy.type | string | `"RollingUpdate"` | Strategy type used to replace old Pods by new ones, can be `Recreate` or `RollingUpdate`. Only applied when `deploymentType` is "Deployment". |

### WorkerTts

#### General

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tts.affinity | object | `{}` | Affinity used for app pod. |
| worker_tts.args | list | `[]` | Worker_tts container command args. |
| worker_tts.automountServiceAccountToken | bool | `false` | Mount the ServiceAccount token into the app pods. Defaults to false so a compromised container holds no API credentials; the API server does not need the token unless the app actually talks to the Kubernetes API. Applied at pod level so it holds even when `serviceAccount.name` points at an SA that automounts. |
| worker_tts.command | list | `[]` | Worker_tts container command. |
| worker_tts.containerPort | string | `nil` | Worker_tts container port number. Set to `null`/`0` (and disable `service`/probes) for components that don't listen on any port (e.g. a queue consumer). |
| worker_tts.containerPortName | string | `"http"` | Worker_tts container port name. |
| worker_tts.deploymentType | string | `"Deployment"` | Workload kind to deploy the app as. One of "Deployment", "StatefulSet" or "DaemonSet" (validated at render time - an unknown value fails instead of producing a release with no workload). Use the top-level `jobs` / `cronjobs` maps for one-off or scheduled workloads. Some values only apply to certain kinds: `replicaCount`/`autoscaling` and `strategy` are Deployment-only (`autoscaling` also works on a StatefulSet), `volumeClaims`/`extraVolumeClaims` are StatefulSet-only, and `updateStrategy` covers StatefulSet and DaemonSet. |
| worker_tts.dnsConfig | object | `{}` | Pod DNS configuration, merged with `dnsPolicy` by the kubelet. |
| worker_tts.dnsPolicy | string | `""` (`ClusterFirstWithHostNet` when `hostNetwork` is true) | Pod DNS policy. Left empty, it defaults to `ClusterFirstWithHostNet` when `hostNetwork` is true (otherwise a hostNetwork pod silently stops resolving cluster DNS) and to the Kubernetes default `ClusterFirst` when it isn't. |
| worker_tts.enableServiceLinks | bool | `false` | Inject the legacy `{SVC}_SERVICE_HOST`/`_PORT` environment variables for every Service in the namespace. Defaults to false: the variables are rarely used, leak the namespace's topology into every container, and can collide with the app's own configuration. Set to true only for an app that genuinely reads them. |
| worker_tts.enabled | bool | `false` | Déploie le worker tts (service `Tts`, queue Celery `tts`) : il lit un texte français à voix haute avec Kitten TTS, un modèle de 17 Mo exécuté dans le worker, sur CPU, et écrit l'audio dans le dossier du S3 que la tâche indique : le texte ne quitte pas la plateforme. Désactivé par défaut : il demande un S3 et une clé de worker (voir `envCm` et `envSecret`). Voir worker/tts/README.md. |
| worker_tts.env | object | `{}` | Map or array of environment variables to inject into the app container (`valueFrom` supported). |
| worker_tts.envCm | object | `{"AWS_REGION":"us-east-1","CELERY_BROKER_URL":"redis://maboulangerie-redis:6379/0","CELERY_RESULT_BACKEND":"redis://maboulangerie-redis:6379/1","MABOULANGERIE_URL":"http://maboulangerie-backend","S3_BUCKET":"maboulangerie","S3_ENDPOINT_URL":"","TTS_MAX_CHARACTERS":"5000"}` | Map of environment variables to inject into a configmap loaded by the app container (`valueFrom` not supported). |
| worker_tts.envFrom | list | `[]` | Worker_tts container env variables loaded from configmap or secret reference. List or map (merged with `global.envFrom` above, global entries first); see `global.envFrom` for both forms. |
| worker_tts.envSecret | object | `{}` | Map of environment variables to inject into a secret loaded by the app container (`valueFrom` not supported). Values placed here are stored in plain text in the values file AND in the Helm release secret, so use it for non-sensitive-but-secret-shaped config only. For real credentials prefer referencing a Secret you manage elsewhere via `envFrom`, or have an operator materialise it (see the `VaultStaticSecret` example under `extraObjects`). |
| worker_tts.extraContainers | list | `[]` | Extra containers to add to the app pod as sidecars. |
| worker_tts.extraPorts | list | `[]` | Worker_tts extra container ports. |
| worker_tts.extraVolumeClaims | list | `[]` | Additional volumeClaims to add, concatenated with `volumeClaims` above at render time. |
| worker_tts.extraVolumeMounts | list | `[]` | Additional volumeMounts to add, concatenated with `volumeMounts` above at render time. |
| worker_tts.extraVolumes | list | `[]` | Additional volumes to add, concatenated with `volumes` above at render time (e.g. to mount a cert or config from a values override without repeating the chart's own volumes). |
| worker_tts.hostAliases | list | `[]` | Host aliases that will be injected at pod-level into /etc/hosts. |
| worker_tts.hostNetwork | bool | `false` | Share the host network namespace. Container ports then bind directly on the node, so they must not collide with anything else running there. |
| worker_tts.hostPID | bool | `false` | Share the host PID namespace (lets the container see and signal host processes). |
| worker_tts.imagePullSecrets | list | `[]` | Image credentials configuration. |
| worker_tts.initContainers | list | `[]` | Init containers to add to the app pod. |
| worker_tts.nodeSelector | object | `{}` | Default node selector for app. |
| worker_tts.podAnnotations | object | `{}` | Annotations for the app deployed pods. |
| worker_tts.podLabels | object | `{}` | Labels for the app deployed pods. |
| worker_tts.podSecurityContext | object | `{"fsGroup":1000,"fsGroupChangePolicy":"OnRootMismatch","runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000,"seccompProfile":{"type":"RuntimeDefault"}}` | Pod-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard. Rendered via `toYaml`, so any `PodSecurityContext` field is accepted. Adjust the UID/GID to whatever your image actually ships with - `runAsNonRoot` makes the kubelet refuse to start a container that would run as root, which is the intended failure mode rather than something to switch off. Set to `null` to omit the block entirely. |
| worker_tts.priorityClassName | string | `""` | PriorityClass to schedule the pods with (e.g. `system-node-critical` for a node agent that must not be evicted under pressure). |
| worker_tts.replicaCount | int | `1` | The number of application controller pods to run. Ignored when `deploymentType` is "DaemonSet" (one pod per node) or when `autoscaling.enabled` is true. |
| worker_tts.revisionHistoryLimit | int | `10` | Revision history limit for the app. |
| worker_tts.securityContext | object | `{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]},"privileged":false,"readOnlyRootFilesystem":true,"runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000}` | Container-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard: no privilege escalation, no capabilities, immutable root filesystem. Rendered via `toYaml`, so any `SecurityContext` field is accepted. Note `readOnlyRootFilesystem` requires the app to write only to mounted volumes - the default `volumes`/`volumeMounts` below provide an `emptyDir` on /tmp for that reason. Set to `null` to omit the block entirely. |
| worker_tts.terminationGracePeriodSeconds | int | `null` (Kubernetes default of 30) | Grace period, in seconds, given to the pod to shut down cleanly before it is killed. |
| worker_tts.tolerations | list | `[]` | Default tolerations for app. |
| worker_tts.topologySpreadConstraints | list | `[]` | Topology spread constraints used to spread the pods across failure domains. |
| worker_tts.updateStrategy | object | `{}` | Update strategy applied when `deploymentType` is "StatefulSet" or "DaemonSet" (ignored for a Deployment, which uses `strategy` above). Rendered verbatim via `toYaml`, so it takes the native `StatefulSetUpdateStrategy`/`DaemonSetUpdateStrategy` shape of the selected kind; left empty, Kubernetes applies its own default (`RollingUpdate` for both). |
| worker_tts.volumeClaims | list | `[]` | List of volumeClaims to add, rendered as the StatefulSet's `volumeClaimTemplates`. Requires `deploymentType: "StatefulSet"` - setting it on a Deployment or DaemonSet fails at render time rather than being silently dropped (use `volumes`/`extraVolumes` there instead). |
| worker_tts.volumeMounts | list | `[{"mountPath":"/tmp","name":"tmp"}]` | List of mounts to add (normally used with `volumes` or `volumeClaims`). Prefer this for mounts the chart itself always needs; use `extraVolumeMounts` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to the `/tmp` mount backing the hardened `readOnlyRootFilesystem` default (see `volumes` above). |
| worker_tts.volumes | list | `[{"emptyDir":{},"name":"tmp"}]` | List of volumes to add. Prefer this for volumes the chart itself always needs (e.g. security-hardening `emptyDir`s); use `extraVolumes` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to a `/tmp` `emptyDir`, which is what makes the default `securityContext.readOnlyRootFilesystem: true` usable - drop it only if you also relax that. Helm replaces lists wholesale rather than merging them, so overriding this key means restating the entries you want to keep. |

#### Autoscaling

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tts.autoscaling.enabled | bool | `false` | Enable Horizontal Pod Autoscaler for the app. |
| worker_tts.autoscaling.maxReplicas | int | `3` | Maximum number of replicas for the app. |
| worker_tts.autoscaling.minReplicas | int | `1` | Minimum number of replicas for the app. |
| worker_tts.autoscaling.targetCPUUtilizationPercentage | int | `80` | Average CPU utilization percentage for the app. |
| worker_tts.autoscaling.targetMemoryUtilizationPercentage | int | `80` | Average memory utilization percentage for the app. |

#### GrpcRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tts.grpcRoute.annotations | object | `{}` | Additional GRPCRoute annotations. |
| worker_tts.grpcRoute.enabled | bool | `false` | Enable a GRPCRoute resource for this service. |
| worker_tts.grpcRoute.hostnames | list | `[]` | Hostnames for the GRPCRoute to match. |
| worker_tts.grpcRoute.labels | object | `{}` | Additional GRPCRoute labels. |
| worker_tts.grpcRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the GRPCRoute to. |
| worker_tts.grpcRoute.rules | list | `[]` | Routing rules for the GRPCRoute. |

#### HttpRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tts.httpRoute.annotations | object | `{}` | Additional HTTPRoute annotations. |
| worker_tts.httpRoute.enabled | bool | `false` | Enable an HTTPRoute resource for this service. |
| worker_tts.httpRoute.hostnames | list | `[]` | Hostnames for the HTTPRoute to match. |
| worker_tts.httpRoute.labels | object | `{}` | Additional HTTPRoute labels. |
| worker_tts.httpRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the HTTPRoute to. |
| worker_tts.httpRoute.rules | list | `[]` | Routing rules for the HTTPRoute. |

#### Image

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tts.image.digest | string | `""` | Image digest (`sha256:...`). When set it takes precedence over `tag`, pinning the exact image content so the same release can never resolve to a different build - preferred over a mutable tag for anything you deploy to production. |
| worker_tts.image.pullPolicy | string | `"IfNotPresent"` | Image pull policy for the app. |
| worker_tts.image.registry | string | `"ghcr.io"` | Registry to use for the app. |
| worker_tts.image.repository | string | `"mitchou10/maboulangerie/worker-tts"` | Repository to use for the app. |
| worker_tts.image.tag | string | `""` | Tag to use for the app. Overrides the image tag whose default is the chart appVersion. |

#### Ingress

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tts.ingress.annotations | object | `{}` | Additional ingress annotations. |
| worker_tts.ingress.className | string | `""` | Defines which ingress controller will implement the resource. |
| worker_tts.ingress.enabled | bool | `false` | Whether or not ingress should be enabled. |
| worker_tts.ingress.hosts[0].name | string | `"domain.local"` | Name of the host record. |
| worker_tts.ingress.hosts[0].paths | list | `[{"backend":{"portNumber":null,"serviceName":""},"path":"/","pathType":"Prefix"}]` | Paths of the host record to manage routing (avoids repeating the same host for multiple paths/backends). |
| worker_tts.ingress.hosts[0].paths[0].backend.portNumber | string | `nil` | Port used by the backend service linked to the path (leave null to use the app service port). |
| worker_tts.ingress.hosts[0].paths[0].backend.serviceName | string | `""` | Name of the backend service linked to the path (leave empty to use the app service). |
| worker_tts.ingress.hosts[0].paths[0].path | string | `"/"` | Path of the host record to manage routing. |
| worker_tts.ingress.hosts[0].paths[0].pathType | string | `"Prefix"` | Path type of the host record. |
| worker_tts.ingress.labels | object | `{}` | Additional ingress labels. |
| worker_tts.ingress.tls | list | `[]` | Enable TLS configuration. |

#### Metrics

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tts.metrics.enabled | bool | `false` | Deploy metrics service. |
| worker_tts.metrics.service.annotations | object | `{}` | Metrics service annotations. |
| worker_tts.metrics.service.labels | object | `{}` | Metrics service labels. |
| worker_tts.metrics.service.port | int | `9000` | Metrics service port. |
| worker_tts.metrics.service.portName | string | `"metrics"` | Metrics service port name. |
| worker_tts.metrics.service.targetPort | int | `9000` | Metrics service target port. |
| worker_tts.metrics.service.type | string | `"ClusterIP"` | Type of metrics service to create. |
| worker_tts.metrics.serviceMonitor.annotations | object | `{}` | Prometheus ServiceMonitor annotations. |
| worker_tts.metrics.serviceMonitor.enabled | bool | `false` | Enable a prometheus ServiceMonitor. |
| worker_tts.metrics.serviceMonitor.endpoints[0].basicAuth.password | string | `""` | The secret in the service monitor namespace that contains the password for authentication. |
| worker_tts.metrics.serviceMonitor.endpoints[0].basicAuth.username | string | `""` | The secret in the service monitor namespace that contains the username for authentication. |
| worker_tts.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.key | string | `""` | Secret key to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| worker_tts.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.name | string | `""` | Secret name to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| worker_tts.metrics.serviceMonitor.endpoints[0].honorLabels | bool | `false` | When true, honorLabels preserves the metric’s labels when they collide with the target’s labels. |
| worker_tts.metrics.serviceMonitor.endpoints[0].interval | string | `"30s"` | Prometheus ServiceMonitor interval. |
| worker_tts.metrics.serviceMonitor.endpoints[0].metricRelabelings | list | `[]` | Prometheus MetricRelabelConfigs to apply to samples before ingestion. |
| worker_tts.metrics.serviceMonitor.endpoints[0].path | string | `"/metrics"` | Path used by the Prometheus ServiceMonitor to scrape metrics. |
| worker_tts.metrics.serviceMonitor.endpoints[0].relabelings | list | `[]` | Prometheus RelabelConfigs to apply to samples before scraping. |
| worker_tts.metrics.serviceMonitor.endpoints[0].scheme | string | `""` | Prometheus ServiceMonitor scheme. |
| worker_tts.metrics.serviceMonitor.endpoints[0].scrapeTimeout | string | `"10s"` | Prometheus ServiceMonitor scrapeTimeout. If empty, Prometheus uses the global scrape timeout unless it is less than the target's scrape interval value in which the latter is used. |
| worker_tts.metrics.serviceMonitor.endpoints[0].selector | object | `{}` | Prometheus ServiceMonitor selector. |
| worker_tts.metrics.serviceMonitor.endpoints[0].tlsConfig | object | `{}` | Prometheus ServiceMonitor tlsConfig. |
| worker_tts.metrics.serviceMonitor.labels | object | `{}` | Prometheus ServiceMonitor labels. |

#### NetworkPolicy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tts.networkPolicy.annotations | object | `{}` | Annotations to be added to the app NetworkPolicy. |
| worker_tts.networkPolicy.create | bool | `false` | Create NetworkPolicy object for the app. The policy always selects this component's pods only (via its selector labels), never the whole namespace. |
| worker_tts.networkPolicy.egress | list | `[]` | Egress rules for the NetworkPolicy object. |
| worker_tts.networkPolicy.ingress | list | `[]` | Ingress rules for the NetworkPolicy object. |
| worker_tts.networkPolicy.labels | object | `{}` | Labels to be added to the app NetworkPolicy. |
| worker_tts.networkPolicy.policyTypes | list | `["Ingress"]` | Policy types used in the NetworkPolicy object. |

#### Pdb

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tts.pdb.annotations | object | `{}` | Annotations to be added to app pdb. |
| worker_tts.pdb.enabled | bool | `false` | Deploy a PodDisruptionBudget for the app |
| worker_tts.pdb.labels | object | `{}` | Labels to be added to app pdb. |
| worker_tts.pdb.maxUnavailable | string | `""` | Number of pods that are unavailable after eviction as number or percentage (eg.: 50%). Has higher precedence over `worker_tts.pdb.minAvailable`. |
| worker_tts.pdb.minAvailable | string | `""` | Number of pods that are available after eviction as number or percentage (eg.: 50%). One of `minAvailable` / `maxUnavailable` must be set when `pdb.enabled` is true - a budget of 0 is the same as having no budget at all, so leaving both empty fails at render time. |

#### Probes

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tts.probes.livenessProbe | string | `nil` |  |
| worker_tts.probes.readinessProbe | string | `nil` |  |
| worker_tts.probes.startupProbe | string | `nil` |  |

#### Resources

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tts.resources.limits.memory | string | `"1Gi"` | Memory limit for the app. |
| worker_tts.resources.requests.cpu | string | `"100m"` | CPU request for the app. Almost all the time is spent waiting for the model. |
| worker_tts.resources.requests.memory | string | `"256Mi"` | Memory request for the app. The worker runs no model: it cuts the images and waits for the API. A few large crops at once peak around 170 MB (measured in a container). |

#### Service

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tts.service.enabled | bool | `false` | Whether or not to create a Service for the app. Set to `false` for components that don't accept traffic (e.g. a queue consumer with no `containerPort`). |
| worker_tts.service.extraPorts | list | `[]` | Extra service ports. |
| worker_tts.service.nodePort | int | `null` (allocated by Kubernetes) | Port used when type is `NodePort` to expose the service on the given node port. Left empty, Kubernetes allocates one from the configured node-port range, which avoids two releases of this chart colliding on the same hardcoded port. |
| worker_tts.service.port | int | `80` | Port used by the service. |
| worker_tts.service.portName | string | `"http"` | Port name used by the service. |
| worker_tts.service.protocol | string | `"TCP"` | Protocol used by the service. |
| worker_tts.service.type | string | `"ClusterIP"` | Type of service to create for the app. |

#### ServiceAccount

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tts.serviceAccount.annotations | object | `{}` | Annotations applied to created service account. |
| worker_tts.serviceAccount.automountServiceAccountToken | bool | `false` | Should the service account access token be automount in the pod. |
| worker_tts.serviceAccount.clusterRole.create | bool | `false` | Should the clusterRole be created. |
| worker_tts.serviceAccount.clusterRole.rules | list | `[]` | ClusterRole rules associated with the service account. |
| worker_tts.serviceAccount.create | bool | `false` | Create a service account. |
| worker_tts.serviceAccount.enabled | bool | `false` | Enable the service account. |
| worker_tts.serviceAccount.name | string | `""` | Service account name. |
| worker_tts.serviceAccount.role.create | bool | `false` | Should the role be created. |
| worker_tts.serviceAccount.role.rules | list | `[]` | Role rules associated with the service account. |

#### Strategy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_tts.strategy.rollingUpdate.maxSurge | int | `1` | The maximum number of pods that can be scheduled above the desired number of pods. |
| worker_tts.strategy.rollingUpdate.maxUnavailable | int | `1` | The maximum number of pods that can be unavailable during the update process. |
| worker_tts.strategy.type | string | `"RollingUpdate"` | Strategy type used to replace old Pods by new ones, can be `Recreate` or `RollingUpdate`. Only applied when `deploymentType` is "Deployment". |

### WorkerVlm

#### General

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_vlm.affinity | object | `{}` | Affinity used for app pod. |
| worker_vlm.args | list | `[]` | Worker_vlm container command args. |
| worker_vlm.automountServiceAccountToken | bool | `false` | Mount the ServiceAccount token into the app pods. Defaults to false so a compromised container holds no API credentials; the API server does not need the token unless the app actually talks to the Kubernetes API. Applied at pod level so it holds even when `serviceAccount.name` points at an SA that automounts. |
| worker_vlm.command | list | `[]` | Worker_vlm container command. |
| worker_vlm.containerPort | string | `nil` | Worker_vlm container port number. Set to `null`/`0` (and disable `service`/probes) for components that don't listen on any port (e.g. a queue consumer). |
| worker_vlm.containerPortName | string | `"http"` | Worker_vlm container port name. |
| worker_vlm.deploymentType | string | `"Deployment"` | Workload kind to deploy the app as. One of "Deployment", "StatefulSet" or "DaemonSet" (validated at render time - an unknown value fails instead of producing a release with no workload). Use the top-level `jobs` / `cronjobs` maps for one-off or scheduled workloads. Some values only apply to certain kinds: `replicaCount`/`autoscaling` and `strategy` are Deployment-only (`autoscaling` also works on a StatefulSet), `volumeClaims`/`extraVolumeClaims` are StatefulSet-only, and `updateStrategy` covers StatefulSet and DaemonSet. |
| worker_vlm.dnsConfig | object | `{}` | Pod DNS configuration, merged with `dnsPolicy` by the kubelet. |
| worker_vlm.dnsPolicy | string | `""` (`ClusterFirstWithHostNet` when `hostNetwork` is true) | Pod DNS policy. Left empty, it defaults to `ClusterFirstWithHostNet` when `hostNetwork` is true (otherwise a hostNetwork pod silently stops resolving cluster DNS) and to the Kubernetes default `ClusterFirst` when it isn't. |
| worker_vlm.enableServiceLinks | bool | `false` | Inject the legacy `{SVC}_SERVICE_HOST`/`_PORT` environment variables for every Service in the namespace. Defaults to false: the variables are rarely used, leak the namespace's topology into every container, and can collide with the app's own configuration. Set to true only for an app that genuinely reads them. |
| worker_vlm.enabled | bool | `false` | Déploie le worker vlm (service `Vlm`, queue Celery `vlm`) : il fait lire des formules, des tableaux, des graphiques et des images d'un S3 par un modèle de vision, via une API compatible OpenAI (`OPENAI_BASE_URL` : OpenAI, vLLM, Ollama...). Désactivé par défaut : il demande un S3, une clé de worker, un modèle (`VLM_MODEL`) et la clé de son API (voir `envCm` et `envSecret`). Voir worker/vlm/README.md. |
| worker_vlm.env | object | `{}` | Map or array of environment variables to inject into the app container (`valueFrom` supported). |
| worker_vlm.envCm | object | `{"AWS_REGION":"us-east-1","CELERY_BROKER_URL":"redis://maboulangerie-redis:6379/0","CELERY_RESULT_BACKEND":"redis://maboulangerie-redis:6379/1","MABOULANGERIE_URL":"http://maboulangerie-backend","OPENAI_BASE_URL":"","S3_BUCKET":"maboulangerie","S3_ENDPOINT_URL":"","VLM_MODEL":""}` | Map of environment variables to inject into a configmap loaded by the app container (`valueFrom` not supported). |
| worker_vlm.envFrom | list | `[]` | Worker_vlm container env variables loaded from configmap or secret reference. List or map (merged with `global.envFrom` above, global entries first); see `global.envFrom` for both forms. |
| worker_vlm.envSecret | object | `{}` | Map of environment variables to inject into a secret loaded by the app container (`valueFrom` not supported). Values placed here are stored in plain text in the values file AND in the Helm release secret, so use it for non-sensitive-but-secret-shaped config only. For real credentials prefer referencing a Secret you manage elsewhere via `envFrom`, or have an operator materialise it (see the `VaultStaticSecret` example under `extraObjects`). |
| worker_vlm.extraContainers | list | `[]` | Extra containers to add to the app pod as sidecars. |
| worker_vlm.extraPorts | list | `[]` | Worker_vlm extra container ports. |
| worker_vlm.extraVolumeClaims | list | `[]` | Additional volumeClaims to add, concatenated with `volumeClaims` above at render time. |
| worker_vlm.extraVolumeMounts | list | `[]` | Additional volumeMounts to add, concatenated with `volumeMounts` above at render time. |
| worker_vlm.extraVolumes | list | `[]` | Additional volumes to add, concatenated with `volumes` above at render time (e.g. to mount a cert or config from a values override without repeating the chart's own volumes). |
| worker_vlm.hostAliases | list | `[]` | Host aliases that will be injected at pod-level into /etc/hosts. |
| worker_vlm.hostNetwork | bool | `false` | Share the host network namespace. Container ports then bind directly on the node, so they must not collide with anything else running there. |
| worker_vlm.hostPID | bool | `false` | Share the host PID namespace (lets the container see and signal host processes). |
| worker_vlm.imagePullSecrets | list | `[]` | Image credentials configuration. |
| worker_vlm.initContainers | list | `[]` | Init containers to add to the app pod. |
| worker_vlm.nodeSelector | object | `{}` | Default node selector for app. |
| worker_vlm.podAnnotations | object | `{}` | Annotations for the app deployed pods. |
| worker_vlm.podLabels | object | `{}` | Labels for the app deployed pods. |
| worker_vlm.podSecurityContext | object | `{"fsGroup":1000,"fsGroupChangePolicy":"OnRootMismatch","runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000,"seccompProfile":{"type":"RuntimeDefault"}}` | Pod-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard. Rendered via `toYaml`, so any `PodSecurityContext` field is accepted. Adjust the UID/GID to whatever your image actually ships with - `runAsNonRoot` makes the kubelet refuse to start a container that would run as root, which is the intended failure mode rather than something to switch off. Set to `null` to omit the block entirely. |
| worker_vlm.priorityClassName | string | `""` | PriorityClass to schedule the pods with (e.g. `system-node-critical` for a node agent that must not be evicted under pressure). |
| worker_vlm.replicaCount | int | `1` | The number of application controller pods to run. Ignored when `deploymentType` is "DaemonSet" (one pod per node) or when `autoscaling.enabled` is true. |
| worker_vlm.revisionHistoryLimit | int | `10` | Revision history limit for the app. |
| worker_vlm.securityContext | object | `{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]},"privileged":false,"readOnlyRootFilesystem":true,"runAsGroup":1000,"runAsNonRoot":true,"runAsUser":1000}` | Container-level security context. Defaults to a hardened baseline that satisfies the `restricted` Pod Security Standard: no privilege escalation, no capabilities, immutable root filesystem. Rendered via `toYaml`, so any `SecurityContext` field is accepted. Note `readOnlyRootFilesystem` requires the app to write only to mounted volumes - the default `volumes`/`volumeMounts` below provide an `emptyDir` on /tmp for that reason. Set to `null` to omit the block entirely. |
| worker_vlm.terminationGracePeriodSeconds | int | `null` (Kubernetes default of 30) | Grace period, in seconds, given to the pod to shut down cleanly before it is killed. |
| worker_vlm.tolerations | list | `[]` | Default tolerations for app. |
| worker_vlm.topologySpreadConstraints | list | `[]` | Topology spread constraints used to spread the pods across failure domains. |
| worker_vlm.updateStrategy | object | `{}` | Update strategy applied when `deploymentType` is "StatefulSet" or "DaemonSet" (ignored for a Deployment, which uses `strategy` above). Rendered verbatim via `toYaml`, so it takes the native `StatefulSetUpdateStrategy`/`DaemonSetUpdateStrategy` shape of the selected kind; left empty, Kubernetes applies its own default (`RollingUpdate` for both). |
| worker_vlm.volumeClaims | list | `[]` | List of volumeClaims to add, rendered as the StatefulSet's `volumeClaimTemplates`. Requires `deploymentType: "StatefulSet"` - setting it on a Deployment or DaemonSet fails at render time rather than being silently dropped (use `volumes`/`extraVolumes` there instead). |
| worker_vlm.volumeMounts | list | `[{"mountPath":"/tmp","name":"tmp"}]` | List of mounts to add (normally used with `volumes` or `volumeClaims`). Prefer this for mounts the chart itself always needs; use `extraVolumeMounts` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to the `/tmp` mount backing the hardened `readOnlyRootFilesystem` default (see `volumes` above). |
| worker_vlm.volumes | list | `[{"emptyDir":{},"name":"tmp"}]` | List of volumes to add. Prefer this for volumes the chart itself always needs (e.g. security-hardening `emptyDir`s); use `extraVolumes` below for anything you add on top, so overriding one doesn't require repeating the other. Defaults to a `/tmp` `emptyDir`, which is what makes the default `securityContext.readOnlyRootFilesystem: true` usable - drop it only if you also relax that. Helm replaces lists wholesale rather than merging them, so overriding this key means restating the entries you want to keep. |

#### Autoscaling

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_vlm.autoscaling.enabled | bool | `false` | Enable Horizontal Pod Autoscaler for the app. |
| worker_vlm.autoscaling.maxReplicas | int | `3` | Maximum number of replicas for the app. |
| worker_vlm.autoscaling.minReplicas | int | `1` | Minimum number of replicas for the app. |
| worker_vlm.autoscaling.targetCPUUtilizationPercentage | int | `80` | Average CPU utilization percentage for the app. |
| worker_vlm.autoscaling.targetMemoryUtilizationPercentage | int | `80` | Average memory utilization percentage for the app. |

#### GrpcRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_vlm.grpcRoute.annotations | object | `{}` | Additional GRPCRoute annotations. |
| worker_vlm.grpcRoute.enabled | bool | `false` | Enable a GRPCRoute resource for this service. |
| worker_vlm.grpcRoute.hostnames | list | `[]` | Hostnames for the GRPCRoute to match. |
| worker_vlm.grpcRoute.labels | object | `{}` | Additional GRPCRoute labels. |
| worker_vlm.grpcRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the GRPCRoute to. |
| worker_vlm.grpcRoute.rules | list | `[]` | Routing rules for the GRPCRoute. |

#### HttpRoute

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_vlm.httpRoute.annotations | object | `{}` | Additional HTTPRoute annotations. |
| worker_vlm.httpRoute.enabled | bool | `false` | Enable an HTTPRoute resource for this service. |
| worker_vlm.httpRoute.hostnames | list | `[]` | Hostnames for the HTTPRoute to match. |
| worker_vlm.httpRoute.labels | object | `{}` | Additional HTTPRoute labels. |
| worker_vlm.httpRoute.parentRefs | list | `[]` | Parent references (Gateways) to attach the HTTPRoute to. |
| worker_vlm.httpRoute.rules | list | `[]` | Routing rules for the HTTPRoute. |

#### Image

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_vlm.image.digest | string | `""` | Image digest (`sha256:...`). When set it takes precedence over `tag`, pinning the exact image content so the same release can never resolve to a different build - preferred over a mutable tag for anything you deploy to production. |
| worker_vlm.image.pullPolicy | string | `"IfNotPresent"` | Image pull policy for the app. |
| worker_vlm.image.registry | string | `"ghcr.io"` | Registry to use for the app. |
| worker_vlm.image.repository | string | `"mitchou10/maboulangerie/worker-vlm"` | Repository to use for the app. |
| worker_vlm.image.tag | string | `""` | Tag to use for the app. Overrides the image tag whose default is the chart appVersion. |

#### Ingress

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_vlm.ingress.annotations | object | `{}` | Additional ingress annotations. |
| worker_vlm.ingress.className | string | `""` | Defines which ingress controller will implement the resource. |
| worker_vlm.ingress.enabled | bool | `false` | Whether or not ingress should be enabled. |
| worker_vlm.ingress.hosts[0].name | string | `"domain.local"` | Name of the host record. |
| worker_vlm.ingress.hosts[0].paths | list | `[{"backend":{"portNumber":null,"serviceName":""},"path":"/","pathType":"Prefix"}]` | Paths of the host record to manage routing (avoids repeating the same host for multiple paths/backends). |
| worker_vlm.ingress.hosts[0].paths[0].backend.portNumber | string | `nil` | Port used by the backend service linked to the path (leave null to use the app service port). |
| worker_vlm.ingress.hosts[0].paths[0].backend.serviceName | string | `""` | Name of the backend service linked to the path (leave empty to use the app service). |
| worker_vlm.ingress.hosts[0].paths[0].path | string | `"/"` | Path of the host record to manage routing. |
| worker_vlm.ingress.hosts[0].paths[0].pathType | string | `"Prefix"` | Path type of the host record. |
| worker_vlm.ingress.labels | object | `{}` | Additional ingress labels. |
| worker_vlm.ingress.tls | list | `[]` | Enable TLS configuration. |

#### Metrics

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_vlm.metrics.enabled | bool | `false` | Deploy metrics service. |
| worker_vlm.metrics.service.annotations | object | `{}` | Metrics service annotations. |
| worker_vlm.metrics.service.labels | object | `{}` | Metrics service labels. |
| worker_vlm.metrics.service.port | int | `9000` | Metrics service port. |
| worker_vlm.metrics.service.portName | string | `"metrics"` | Metrics service port name. |
| worker_vlm.metrics.service.targetPort | int | `9000` | Metrics service target port. |
| worker_vlm.metrics.service.type | string | `"ClusterIP"` | Type of metrics service to create. |
| worker_vlm.metrics.serviceMonitor.annotations | object | `{}` | Prometheus ServiceMonitor annotations. |
| worker_vlm.metrics.serviceMonitor.enabled | bool | `false` | Enable a prometheus ServiceMonitor. |
| worker_vlm.metrics.serviceMonitor.endpoints[0].basicAuth.password | string | `""` | The secret in the service monitor namespace that contains the password for authentication. |
| worker_vlm.metrics.serviceMonitor.endpoints[0].basicAuth.username | string | `""` | The secret in the service monitor namespace that contains the username for authentication. |
| worker_vlm.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.key | string | `""` | Secret key to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| worker_vlm.metrics.serviceMonitor.endpoints[0].bearerTokenSecret.name | string | `""` | Secret name to mount to read bearer token for scraping targets. The secret needs to be in the same namespace as the service monitor and accessible by the Prometheus Operator. |
| worker_vlm.metrics.serviceMonitor.endpoints[0].honorLabels | bool | `false` | When true, honorLabels preserves the metric’s labels when they collide with the target’s labels. |
| worker_vlm.metrics.serviceMonitor.endpoints[0].interval | string | `"30s"` | Prometheus ServiceMonitor interval. |
| worker_vlm.metrics.serviceMonitor.endpoints[0].metricRelabelings | list | `[]` | Prometheus MetricRelabelConfigs to apply to samples before ingestion. |
| worker_vlm.metrics.serviceMonitor.endpoints[0].path | string | `"/metrics"` | Path used by the Prometheus ServiceMonitor to scrape metrics. |
| worker_vlm.metrics.serviceMonitor.endpoints[0].relabelings | list | `[]` | Prometheus RelabelConfigs to apply to samples before scraping. |
| worker_vlm.metrics.serviceMonitor.endpoints[0].scheme | string | `""` | Prometheus ServiceMonitor scheme. |
| worker_vlm.metrics.serviceMonitor.endpoints[0].scrapeTimeout | string | `"10s"` | Prometheus ServiceMonitor scrapeTimeout. If empty, Prometheus uses the global scrape timeout unless it is less than the target's scrape interval value in which the latter is used. |
| worker_vlm.metrics.serviceMonitor.endpoints[0].selector | object | `{}` | Prometheus ServiceMonitor selector. |
| worker_vlm.metrics.serviceMonitor.endpoints[0].tlsConfig | object | `{}` | Prometheus ServiceMonitor tlsConfig. |
| worker_vlm.metrics.serviceMonitor.labels | object | `{}` | Prometheus ServiceMonitor labels. |

#### NetworkPolicy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_vlm.networkPolicy.annotations | object | `{}` | Annotations to be added to the app NetworkPolicy. |
| worker_vlm.networkPolicy.create | bool | `false` | Create NetworkPolicy object for the app. The policy always selects this component's pods only (via its selector labels), never the whole namespace. |
| worker_vlm.networkPolicy.egress | list | `[]` | Egress rules for the NetworkPolicy object. |
| worker_vlm.networkPolicy.ingress | list | `[]` | Ingress rules for the NetworkPolicy object. |
| worker_vlm.networkPolicy.labels | object | `{}` | Labels to be added to the app NetworkPolicy. |
| worker_vlm.networkPolicy.policyTypes | list | `["Ingress"]` | Policy types used in the NetworkPolicy object. |

#### Pdb

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_vlm.pdb.annotations | object | `{}` | Annotations to be added to app pdb. |
| worker_vlm.pdb.enabled | bool | `false` | Deploy a PodDisruptionBudget for the app |
| worker_vlm.pdb.labels | object | `{}` | Labels to be added to app pdb. |
| worker_vlm.pdb.maxUnavailable | string | `""` | Number of pods that are unavailable after eviction as number or percentage (eg.: 50%). Has higher precedence over `worker_vlm.pdb.minAvailable`. |
| worker_vlm.pdb.minAvailable | string | `""` | Number of pods that are available after eviction as number or percentage (eg.: 50%). One of `minAvailable` / `maxUnavailable` must be set when `pdb.enabled` is true - a budget of 0 is the same as having no budget at all, so leaving both empty fails at render time. |

#### Probes

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_vlm.probes.livenessProbe | string | `nil` |  |
| worker_vlm.probes.readinessProbe | string | `nil` |  |
| worker_vlm.probes.startupProbe | string | `nil` |  |

#### Resources

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_vlm.resources.limits.memory | string | `"1Gi"` | Memory limit for the app. |
| worker_vlm.resources.requests.cpu | string | `"100m"` | CPU request for the app. Almost all the time is spent waiting for the model. |
| worker_vlm.resources.requests.memory | string | `"256Mi"` | Memory request for the app. The worker runs no model: it cuts the images and waits for the API. A few large crops at once peak around 170 MB (measured in a container). |

#### Service

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_vlm.service.enabled | bool | `false` | Whether or not to create a Service for the app. Set to `false` for components that don't accept traffic (e.g. a queue consumer with no `containerPort`). |
| worker_vlm.service.extraPorts | list | `[]` | Extra service ports. |
| worker_vlm.service.nodePort | int | `null` (allocated by Kubernetes) | Port used when type is `NodePort` to expose the service on the given node port. Left empty, Kubernetes allocates one from the configured node-port range, which avoids two releases of this chart colliding on the same hardcoded port. |
| worker_vlm.service.port | int | `80` | Port used by the service. |
| worker_vlm.service.portName | string | `"http"` | Port name used by the service. |
| worker_vlm.service.protocol | string | `"TCP"` | Protocol used by the service. |
| worker_vlm.service.type | string | `"ClusterIP"` | Type of service to create for the app. |

#### ServiceAccount

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_vlm.serviceAccount.annotations | object | `{}` | Annotations applied to created service account. |
| worker_vlm.serviceAccount.automountServiceAccountToken | bool | `false` | Should the service account access token be automount in the pod. |
| worker_vlm.serviceAccount.clusterRole.create | bool | `false` | Should the clusterRole be created. |
| worker_vlm.serviceAccount.clusterRole.rules | list | `[]` | ClusterRole rules associated with the service account. |
| worker_vlm.serviceAccount.create | bool | `false` | Create a service account. |
| worker_vlm.serviceAccount.enabled | bool | `false` | Enable the service account. |
| worker_vlm.serviceAccount.name | string | `""` | Service account name. |
| worker_vlm.serviceAccount.role.create | bool | `false` | Should the role be created. |
| worker_vlm.serviceAccount.role.rules | list | `[]` | Role rules associated with the service account. |

#### Strategy

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| worker_vlm.strategy.rollingUpdate.maxSurge | int | `1` | The maximum number of pods that can be scheduled above the desired number of pods. |
| worker_vlm.strategy.rollingUpdate.maxUnavailable | int | `1` | The maximum number of pods that can be unavailable during the update process. |
| worker_vlm.strategy.type | string | `"RollingUpdate"` | Strategy type used to replace old Pods by new ones, can be `Recreate` or `RollingUpdate`. Only applied when `deploymentType` is "Deployment". |

## Sources

**Source code:**

* <https://github.com/mitchou10/Maboulangerie>

----------------------------------------------
Autogenerated from chart metadata using [helm-docs v1.14.2](https://github.com/norwoodj/helm-docs/releases/v1.14.2)
