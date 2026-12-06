<script setup lang="ts">
// Tableau de bord des tâches : où elles en sont, ce qui échoue, combien de temps elles prennent,
// l'activité jour par jour et service par service. L'admin plateforme peut passer de ses tâches à
// celles de tout le monde. Tant que des tâches tournent, les chiffres sont relus.
import { computed, onMounted, ref, watch } from "vue";

import ConsumptionTable, { type ConsumptionRow } from "@/components/ConsumptionTable.vue";
import EmissionsNote from "@/components/EmissionsNote.vue";
import QueueStatus from "@/components/QueueStatus.vue";
import TaskModal from "@/components/TaskModal.vue";
import TasksNav from "@/components/TasksNav.vue";
import TaskStatusBadge from "@/components/TaskStatusBadge.vue";
import WaitRunTable, { type WaitRunRow } from "@/components/WaitRunTable.vue";
import { useAuth } from "@/composables/useAuth";
import { usePolling } from "@/composables/usePolling";
import { type QueueState, fetchQueues, hasNoWorker, isBusy } from "@/composables/useQueues";
import { type TaskStats, fetchTaskStats } from "@/composables/useTaskStats";
import { formatDuration } from "@/utils/duration";
import type { Task } from "@/composables/useTasks";
import { formatAgo } from "@/utils/time";
import { formatEmissions, formatEnergy, share } from "@/utils/units";

const REFRESH_MS = 5000;
const { isAdmin } = useAuth();

const days = ref("7");
const dayOptions = [
  { value: "7", text: "7 derniers jours" },
  { value: "30", text: "30 derniers jours" },
  { value: "90", text: "90 derniers jours" },
];
const scope = ref("mine");
const scopeOptions = [
  { value: "mine", text: "Mes tâches" },
  { value: "all", text: "Toutes les tâches" },
];
const stats = ref<TaskStats | null>(null);
const error = ref("");
const selected = ref<Task | null>(null);
const queues = ref<QueueState[]>([]);

async function load() {
  try {
    // La file de maintenant ne suit pas la période choisie : elle est lue à part.
    const [fresh, line] = await Promise.all([
      fetchTaskStats(Number(days.value), scope.value as "mine" | "all"),
      fetchQueues().catch(() => queues.value),
    ]);
    stats.value = fresh;
    queues.value = line;
    error.value = "";
  } catch {
    error.value = "Impossible de charger le tableau de bord.";
  }
}

// Relu tant que des tâches sont en attente ou en cours, et seulement si l'onglet est visible.
const polling = usePolling(load, {
  intervalMs: REFRESH_MS,
  maxIntervalMs: REFRESH_MS * 4,
  keepGoing: () =>
    (stats.value ? stats.value.byStatus.pending + stats.value.byStatus.running > 0 : false) ||
    queues.value.some(isBusy),
  signature: () =>
    JSON.stringify([stats.value?.byStatus, queues.value.map((q) => [q.pending, q.running, q.workers])]),
});

watch([days, scope], () => polling.reload());
onMounted(() => polling.reload());

const percent = (rate: number | null) => (rate === null ? "—" : `${Math.round(rate * 100)} %`);

// Hauteur d'une barre : relative au plus chargé des jours affichés.
const busiest = computed(() => Math.max(1, ...(stats.value?.timeline.map((d) => d.total) ?? [0])));
const bar = (count: number) => `${(count / busiest.value) * 100}%`;
// Une étiquette sur trois à partir de 30 jours, pour que l'axe reste lisible.
const showLabel = (index: number) => (stats.value?.days ?? 0) <= 14 || index % 7 === 0;

// La consommation : les tâches terminées sont celles qui peuvent avoir une mesure.
const finished = computed(() => (stats.value ? stats.value.byStatus.succeeded + stats.value.byStatus.failed : 0));
const measuredShare = computed(() =>
  stats.value && finished.value > 0 ? Math.round(share(stats.value.emissions.measured, finished.value)) : null,
);
const busiestCo2 = computed(() => Math.max(0, ...(stats.value?.timeline.map((d) => d.emissionsKg) ?? [0])));
const co2Bar = (kg: number) => `${share(kg, busiestCo2.value)}%`;
const taskRows = computed<ConsumptionRow[]>(() =>
  (stats.value?.tasks ?? []).map((t) => ({
    key: `${t.serviceId}/${t.taskName}`,
    label: t.serviceName,
    code: t.taskName,
    total: t.total,
    emissions: t.emissions,
  })),
);
const serviceRows = computed<ConsumptionRow[]>(() =>
  (stats.value?.services ?? []).map((s) => ({
    key: s.serviceId,
    label: s.serviceName,
    total: s.total,
    emissions: s.emissions,
  })),
);

// La file de maintenant : les services qui ont de l'attente, du travail en cours, ou qui coincent.
const busyQueues = computed(() => queues.value.filter(isBusy));
const waitRunRows = computed<WaitRunRow[]>(() =>
  (stats.value?.tasks ?? []).map((t) => ({
    key: `${t.serviceId}/${t.taskName}`,
    label: t.serviceName,
    code: t.taskName,
    averageWaitSeconds: t.averageWaitSeconds,
    p95WaitSeconds: t.p95WaitSeconds,
    maxWaitSeconds: t.maxWaitSeconds,
    averageRunSeconds: t.averageDurationSeconds,
    p95RunSeconds: t.p95DurationSeconds,
    maxRunSeconds: t.maxDurationSeconds,
  })),
);
// Annoncé aux lecteurs d'écran quand les nombres changent, jamais à chaque relecture.
const announcement = computed(() =>
  stats.value
    ? `${stats.value.byStatus.pending} tâches en attente, ${stats.value.byStatus.running} en cours.`
    : "",
);
const dayLabel = (iso: string) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString("fr-FR", { day: "2-digit", month: "2-digit", timeZone: "UTC" });
</script>

<template>
  <div class="fr-container fr-my-4w">
    <h1>Tâches</h1>
    <TasksNav />

    <div class="dashboard__filters">
      <DsfrSelect v-model="days" label="Période" :options="dayOptions" />
      <DsfrSelect v-if="isAdmin" v-model="scope" label="Périmètre" :options="scopeOptions" />
    </div>

    <p v-if="error" class="fr-error-text">{{ error }}</p>
    <p v-else-if="!stats" class="fr-text-mention--grey">Chargement…</p>

    <template v-else>
      <p v-if="stats.total === 0" class="fr-text-mention--grey">
        Aucune tâche sur cette période.
      </p>

      <p class="fr-sr-only" aria-live="polite" role="status">{{ announcement }}</p>

      <section aria-labelledby="queue-title" class="fr-mb-4w">
        <h2 id="queue-title" class="fr-h5">File en ce moment</h2>
        <p v-if="busyQueues.length === 0" class="fr-text-mention--grey">
          Rien n'attend ni ne tourne : toutes les files sont vides.
        </p>
        <ul v-else class="dashboard__queues">
          <li v-for="queue in busyQueues" :key="queue.serviceId" class="dashboard__queue">
            <strong>{{ queue.serviceName }}</strong>
            <QueueStatus :queue="queue" />
          </li>
        </ul>
      </section>

      <section aria-label="Chiffres clés" class="dashboard__tiles fr-mb-4w">
        <div class="dashboard__tile">
          <span class="dashboard__value">{{ stats.total }}</span>
          <span class="dashboard__label">tâches</span>
        </div>
        <div class="dashboard__tile">
          <span class="dashboard__value">{{ stats.byStatus.pending + stats.byStatus.running }}</span>
          <span class="dashboard__label">
            en cours ({{ stats.byStatus.pending }} en attente)
          </span>
        </div>
        <div class="dashboard__tile">
          <span class="dashboard__value">{{ stats.byStatus.succeeded }}</span>
          <span class="dashboard__label">terminées</span>
        </div>
        <div class="dashboard__tile dashboard__tile--failed">
          <span class="dashboard__value">{{ stats.byStatus.failed }}</span>
          <span class="dashboard__label">échouées</span>
        </div>
        <div class="dashboard__tile">
          <span class="dashboard__value">{{ percent(stats.successRate) }}</span>
          <span class="dashboard__label">de réussite</span>
        </div>
        <div class="dashboard__tile">
          <span class="dashboard__value">{{ formatDuration(stats.averageDurationSeconds) }}</span>
          <span class="dashboard__label">durée moyenne (p95 {{ formatDuration(stats.p95DurationSeconds) }})</span>
        </div>
      </section>

      <section class="fr-mb-4w">
        <h2 class="fr-h5">Activité par jour</h2>
        <ol class="dashboard__chart" aria-label="Tâches créées par jour">
          <li
            v-for="(day, index) in stats.timeline"
            :key="day.day"
            class="dashboard__day"
            :title="`${dayLabel(day.day)} : ${day.total} tâche(s), ${day.succeeded} terminée(s), ${day.failed} échouée(s)`"
          >
            <span class="dashboard__count">{{ day.total || "" }}</span>
            <span class="dashboard__bar">
              <span
                class="dashboard__segment dashboard__segment--other"
                :style="{ height: bar(day.total - day.succeeded - day.failed) }"
              />
              <span class="dashboard__segment dashboard__segment--ok" :style="{ height: bar(day.succeeded) }" />
              <span class="dashboard__segment dashboard__segment--ko" :style="{ height: bar(day.failed) }" />
            </span>
            <span class="dashboard__axis">{{ showLabel(index) ? dayLabel(day.day) : "" }}</span>
          </li>
        </ol>
        <p class="fr-text--xs fr-text-mention--grey">
          <span class="dashboard__key dashboard__segment--ok" /> terminées
          <span class="dashboard__key dashboard__segment--ko" /> échouées
          <span class="dashboard__key dashboard__segment--other" /> en attente ou en cours
        </p>
      </section>

      <section class="fr-mb-4w" aria-labelledby="consumption-title">
        <h2 id="consumption-title" class="fr-h5">Consommation</h2>
        <p v-if="stats.emissions.measured === 0" class="fr-text-mention--grey">
          Aucune tâche mesurée sur cette période : les workers doivent avoir l'extra
          <code>carbon</code> du SDK.
        </p>
        <template v-else>
          <div class="dashboard__tiles fr-mb-2w">
            <div class="dashboard__tile">
              <span class="dashboard__value">{{ formatEnergy(stats.emissions.energyKwh) }}</span>
              <span class="dashboard__label">d'énergie, tâches mesurées seulement</span>
            </div>
            <div class="dashboard__tile">
              <span class="dashboard__value">{{ formatEmissions(stats.emissions.emissionsKg) }}</span>
              <span class="dashboard__label">émises, ordre de grandeur</span>
            </div>
            <div class="dashboard__tile">
              <span class="dashboard__value">{{ measuredShare === null ? "—" : `${measuredShare} %` }}</span>
              <span class="dashboard__label">
                des tâches terminées sont mesurées ({{ stats.emissions.measured }} sur {{ finished }})
              </span>
            </div>
            <div class="dashboard__tile">
              <span class="dashboard__value">{{ formatEnergy(stats.emissions.averageEnergyKwh) }}</span>
              <span class="dashboard__label">
                par tâche en moyenne ({{ stats.emissions.estimated }} sur
                {{ stats.emissions.measured }} estimées)
              </span>
            </div>
          </div>

          <h3 class="fr-h6">Émissions par jour</h3>
          <ol class="dashboard__chart dashboard__chart--short" aria-label="Émissions de CO₂e par jour">
            <li
              v-for="(day, index) in stats.timeline"
              :key="day.day"
              class="dashboard__day"
              :title="`${dayLabel(day.day)} : ${formatEmissions(day.emissionsKg)}, ${formatEnergy(day.energyKwh)}`"
            >
              <span class="dashboard__bar">
                <span class="dashboard__segment dashboard__segment--co2" :style="{ height: co2Bar(day.emissionsKg) }" />
              </span>
              <span class="dashboard__axis">{{ showLabel(index) ? dayLabel(day.day) : "" }}</span>
            </li>
          </ol>
          <details class="fr-text--sm fr-mb-2w">
            <summary>Voir les valeurs jour par jour</summary>
            <table class="dashboard__table">
              <caption class="fr-sr-only">Énergie et émissions des tâches mesurées, par jour</caption>
              <thead>
                <tr>
                  <th scope="col">Jour</th>
                  <th scope="col">Tâches</th>
                  <th scope="col">Énergie</th>
                  <th scope="col">Émissions</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="day in stats.timeline" :key="day.day">
                  <th scope="row">{{ dayLabel(day.day) }}</th>
                  <td>{{ day.total }}</td>
                  <td>{{ formatEnergy(day.energyKwh) }}</td>
                  <td>{{ formatEmissions(day.emissionsKg) }}</td>
                </tr>
              </tbody>
            </table>
          </details>

          <h3 class="fr-h6">Les plus gourmandes, par tâche</h3>
          <ConsumptionTable
            :rows="taskRows"
            first-column="Service · tâche"
            caption="Consommation de chaque tâche de chaque service, de la plus gourmande à la moins gourmande"
          />
          <h3 class="fr-h6 fr-mt-3w">Par service</h3>
          <ConsumptionTable
            :rows="serviceRows"
            first-column="Service"
            caption="Consommation de chaque service, du plus gourmand au moins gourmand"
          />
        </template>
        <EmissionsNote />
      </section>

      <section class="fr-mb-4w" aria-labelledby="waitrun-title">
        <h2 id="waitrun-title" class="fr-h5">Attente et exécution</h2>
        <p class="fr-text--sm fr-text-mention--grey">
          Si c'est l'attente qui domine, la file est trop longue pour les workers disponibles ; si
          c'est l'exécution, c'est le traitement lui-même qui est lent.
        </p>
        <WaitRunTable
          :rows="waitRunRows"
          first-column="Service · tâche"
          caption="Temps d'attente et d'exécution de chaque tâche de chaque service"
        />
      </section>

      <section class="fr-mb-4w">
        <h2 class="fr-h5">Par tâche</h2>
        <p v-if="stats.tasks.length === 0" class="fr-text-mention--grey">Aucune activité.</p>
        <div v-else class="dashboard__scroll">
          <table class="dashboard__table">
            <caption class="fr-sr-only">
              Utilisation, durée et erreurs de chaque tâche de chaque service
            </caption>
            <thead>
              <tr>
                <th scope="col">Service · tâche</th>
                <th scope="col">Utilisations</th>
                <th scope="col">Terminées</th>
                <th scope="col">Erreurs</th>
                <th scope="col">Taux d'erreur</th>
                <th scope="col">Durée moyenne</th>
                <th scope="col">p95</th>
                <th scope="col">Max</th>
                <th scope="col">Dernière</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="kind in stats.tasks" :key="`${kind.serviceId}/${kind.taskName}`">
                <th scope="row">{{ kind.serviceName }} · <code>{{ kind.taskName }}</code></th>
                <td>
                  {{ kind.total }}
                  <span v-if="kind.inProgress > 0" class="fr-text--xs fr-text-mention--grey">
                    ({{ kind.inProgress }} en cours)
                  </span>
                </td>
                <td>{{ kind.succeeded }}</td>
                <td :class="{ dashboard__bad: kind.failed > 0 }">{{ kind.failed }}</td>
                <td :class="{ dashboard__bad: (kind.errorRate ?? 0) > 0 }">{{ percent(kind.errorRate) }}</td>
                <td>{{ formatDuration(kind.averageDurationSeconds) }}</td>
                <td>{{ formatDuration(kind.p95DurationSeconds) }}</td>
                <td>{{ formatDuration(kind.maxDurationSeconds) }}</td>
                <td>{{ formatAgo(kind.lastUsedAt) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <div class="fr-grid-row fr-grid-row--gutters">
        <section class="fr-col-12 fr-col-lg-7">
          <h2 class="fr-h5">Par service</h2>
          <p v-if="stats.services.length === 0" class="fr-text-mention--grey">Aucune activité.</p>
          <div v-else class="dashboard__scroll">
            <table class="dashboard__table">
              <thead>
                <tr>
                  <th scope="col">Service</th>
                  <th scope="col">Utilisations</th>
                  <th scope="col">Terminées</th>
                  <th scope="col">Erreurs</th>
                  <th scope="col">Durée moyenne</th>
                  <th scope="col">p95</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="service in stats.services" :key="service.serviceId">
                  <th scope="row">{{ service.serviceName }}</th>
                  <td>{{ service.total }}</td>
                  <td>{{ service.succeeded }}</td>
                  <td :class="{ dashboard__bad: service.failed > 0 }">{{ service.failed }}</td>
                  <td>{{ formatDuration(service.averageDurationSeconds) }}</td>
                  <td>{{ formatDuration(service.p95DurationSeconds) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <section class="fr-col-12 fr-col-lg-5">
          <h2 class="fr-h5">Derniers échecs</h2>
          <p v-if="stats.recentFailures.length === 0" class="fr-text-mention--grey">
            Aucun échec sur la période.
          </p>
          <ul v-else class="dashboard__failures">
            <li v-for="task in stats.recentFailures" :key="task.id">
              <button type="button" class="dashboard__failure" @click="selected = task">
                <TaskStatusBadge :status="task.status" />
                <strong>{{ task.serviceName }} · {{ task.taskName }}</strong>
                <span class="fr-text--sm">{{ task.error }}</span>
                <span class="fr-text--xs fr-text-mention--grey">
                  {{ task.finishedAt ? formatAgo(task.finishedAt) : "" }} — voir le détail et les logs
                </span>
              </button>
            </li>
          </ul>
        </section>
      </div>
    </template>

    <TaskModal :task="selected" @close="selected = null" />
  </div>
</template>

<style scoped>
.dashboard__queues {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(16rem, 1fr));
  gap: 0.75rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.dashboard__queue {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  padding: 0.75rem;
  border-radius: 0.5rem;
  background: var(--background-alt-grey);
}

.dashboard__filters {
  display: flex;
  flex-wrap: wrap;
  gap: 1rem;
  margin-bottom: 1.5rem;
}

.dashboard__filters > * {
  min-width: 14rem;
}

.dashboard__tiles {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(10rem, 1fr));
  gap: 1rem;
}

.dashboard__tile {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  padding: 1rem;
  border-radius: 0.5rem;
  background: var(--background-alt-grey);
}

.dashboard__tile--failed .dashboard__value {
  color: var(--text-default-error);
}

.dashboard__value {
  font-size: 1.75rem;
  font-weight: 700;
  line-height: 1.1;
}

.dashboard__label {
  color: var(--text-mention-grey);
  font-size: 0.875rem;
}

.dashboard__chart {
  display: flex;
  align-items: stretch;
  gap: 0.25rem;
  height: 12rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.dashboard__day {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
  align-items: center;
}

.dashboard__bar {
  display: flex;
  flex: 1;
  flex-direction: column-reverse;
  justify-content: flex-start;
  width: 100%;
  max-width: 3rem;
  border-bottom: 1px solid var(--border-default-grey);
}

.dashboard__segment--ok {
  background: var(--background-flat-success);
}

.dashboard__segment--ko {
  background: var(--background-flat-error);
}

.dashboard__segment--other {
  background: var(--background-flat-warning);
}

.dashboard__segment--co2 {
  background: var(--background-flat-green-emeraude);
}

.dashboard__chart--short {
  height: 8rem;
}

.dashboard__count,
.dashboard__axis {
  min-height: 1.25rem;
  font-size: 0.75rem;
  white-space: nowrap;
}

.dashboard__key {
  display: inline-block;
  width: 0.75rem;
  height: 0.75rem;
  margin: 0 0.25rem 0 0.75rem;
  vertical-align: middle;
}

.dashboard__scroll {
  overflow-x: auto;
}

.dashboard__table {
  width: 100%;
  border-collapse: collapse;
}

.dashboard__table th,
.dashboard__table td {
  padding: 0.5rem;
  border-bottom: 1px solid var(--border-default-grey);
  text-align: left;
}

.dashboard__bad {
  color: var(--text-default-error);
  font-weight: 700;
}

.dashboard__failures {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.dashboard__failure {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 0.25rem;
  width: 100%;
  padding: 0.75rem;
  border: 0;
  border-radius: 0.5rem;
  background: var(--background-alt-grey);
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.dashboard__failure:hover {
  background: var(--background-alt-grey-hover);
}
</style>
