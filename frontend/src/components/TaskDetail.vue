<script setup lang="ts">
// Le détail d'une tâche : état et dates, entrée / paramètres / sortie, puis les logs du worker. Tant
// que la tâche n'est pas terminée, elle est relue régulièrement (progression, logs). Utilisé dans la
// fenêtre d'une tâche et dans celle d'un service.
import { ref, watch } from "vue";

import PaginationBar from "@/components/PaginationBar.vue";
import TaskConsumption from "@/components/TaskConsumption.vue";
import TaskTiming from "@/components/TaskTiming.vue";
import TaskStatusBadge from "@/components/TaskStatusBadge.vue";
import {
  LOG_PAGE_SIZE,
  type TaskDetail,
  type Task,
  type TaskLog,
  isActive,
  useTasks,
} from "@/composables/useTasks";
import { usePolling } from "@/composables/usePolling";
import { formatAgo } from "@/utils/time";

const props = defineProps<{ task: Task | null }>();

const { fetchTask, fetchTaskLogs } = useTasks();

// Relue tant que la tâche n'est pas terminée, et seulement tant que l'onglet est visible.
const REFRESH_MS = 2000;
const detail = ref<TaskDetail | null>(null);
const logs = ref<TaskLog[]>([]);
const logTotal = ref(0);
const logPage = ref(0);
const error = ref("");

async function load() {
  const id = props.task?.id;
  if (!id) return;
  try {
    const [task, page] = await Promise.all([fetchTask(id), fetchTaskLogs(id, logPage.value)]);
    // The modal may have moved on to another task while this was loading.
    if (props.task?.id !== id) return;
    detail.value = task;
    logs.value = page.items;
    logTotal.value = page.total;
    error.value = "";
  } catch {
    error.value = "Impossible de charger cette tâche.";
  }
}

const polling = usePolling(load, {
  intervalMs: REFRESH_MS,
  maxIntervalMs: REFRESH_MS * 4,
  keepGoing: () => detail.value !== null && isActive(detail.value),
  signature: () =>
    `${detail.value?.status}|${detail.value?.progress}|${detail.value?.queue?.position}|${logTotal.value}`,
});

watch(
  () => props.task?.id,
  () => {
    polling.stop();
    detail.value = null;
    logs.value = [];
    logPage.value = 0;
    error.value = "";
    if (props.task) polling.reload();
  },
  { immediate: true },
);
watch(logPage, () => polling.reload());

const json = (value: unknown) => JSON.stringify(value, null, 2);
const time = (iso: string) => new Date(iso).toLocaleTimeString("fr-FR");
</script>

<template>
  <div v-if="task">
    <p v-if="error" class="fr-error-text">{{ error }}</p>
    <p v-else-if="!detail" class="fr-text-mention--grey">Chargement…</p>

    <template v-if="detail">
      <section class="fr-mb-3w">
        <h2 class="fr-h6">État</h2>
        <p class="fr-mb-1w"><TaskStatusBadge :status="detail.status" /></p>
        <progress
          class="task-modal__progress"
          max="100"
          :value="detail.progress"
          :aria-label="`Progression : ${detail.progress} %`"
        />
        <p class="fr-mb-1w">
          {{ detail.progress }} %
          <template v-if="detail.progressMessage">— {{ detail.progressMessage }}</template>
        </p>
        <p v-if="detail.error" class="fr-error-text">{{ detail.error }}</p>
        <ul class="fr-text--sm fr-mb-0">
          <li>Créée {{ formatAgo(detail.createdAt) }}</li>
          <li v-if="detail.startedAt">Démarrée {{ formatAgo(detail.startedAt) }}</li>
          <li v-if="detail.finishedAt">Terminée {{ formatAgo(detail.finishedAt) }}</li>
        </ul>
      </section>

      <TaskTiming :task="detail" />

      <TaskConsumption :task="detail" />

      <section class="fr-mb-3w">
        <h2 class="fr-h6">Données</h2>
        <details v-for="[title, value] in [['Entrée', detail.input], ['Paramètres', detail.params], ['Sortie', detail.output]] as const" :key="title">
          <summary>
            {{ title }}
            <span v-if="value === null || value === undefined" class="fr-text-mention--grey">— aucune</span>
          </summary>
          <pre v-if="value !== null && value !== undefined" class="task-modal__json">{{ json(value) }}</pre>
        </details>
      </section>

      <section>
        <h2 class="fr-h6">Logs</h2>
        <p v-if="logs.length === 0" class="fr-text-mention--grey">Aucun log pour l'instant.</p>
        <ol v-else class="task-modal__logs">
          <li v-for="log in logs" :key="log.id" :class="`task-modal__log--${log.level}`">
            <span class="task-modal__time">{{ time(log.createdAt) }}</span>
            <span class="task-modal__level">{{ log.level }}</span>
            <span class="task-modal__message">{{ log.message }}</span>
          </li>
        </ol>
        <PaginationBar v-model="logPage" :total="logTotal" :page-size="LOG_PAGE_SIZE" />
      </section>
    </template>
  </div>
</template>

<style scoped>
.task-modal__progress {
  width: 100%;
  height: 0.5rem;
}

.task-modal__json {
  max-height: 16rem;
  margin: 0.5rem 0;
  padding: 0.75rem;
  overflow: auto;
  border-radius: 0.5rem;
  background: var(--background-alt-grey);
  font-size: 0.8125rem;
}

.task-modal__logs {
  max-height: 20rem;
  margin: 0;
  padding: 0.5rem;
  overflow: auto;
  border-radius: 0.5rem;
  background: var(--background-alt-grey);
  font-family: monospace;
  font-size: 0.8125rem;
  list-style: none;
}

.task-modal__logs li {
  display: flex;
  gap: 0.75rem;
}

.task-modal__time,
.task-modal__level {
  flex: none;
  color: var(--text-mention-grey);
}

.task-modal__level {
  width: 4.5rem;
}

.task-modal__message {
  min-width: 0;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.task-modal__log--warning .task-modal__level {
  color: var(--text-default-warning);
}

.task-modal__log--error .task-modal__level,
.task-modal__log--error .task-modal__message {
  color: var(--text-default-error);
}
</style>
