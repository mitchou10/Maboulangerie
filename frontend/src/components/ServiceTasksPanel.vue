<script setup lang="ts">
// Les tâches exécutées par un service, de tout le monde : liste paginée, filtrable par tâche et par
// état, relue tant que certaines ne sont pas terminées. Un clic émet `select` (le détail et les logs
// s'ouvrent dans la fenêtre du service). Réservé à l'admin plateforme.
import { onMounted, ref, watch } from "vue";

import PaginationBar from "@/components/PaginationBar.vue";
import TaskStatusBadge from "@/components/TaskStatusBadge.vue";
import { usePolling } from "@/composables/usePolling";
import { type Task, type TaskStatus, isActive, useTasks } from "@/composables/useTasks";
import { formatAgo } from "@/utils/time";

const props = defineProps<{ serviceId: string; taskNames: string[] }>();
const emit = defineEmits<{ select: [task: Task] }>();

// Dans une fenêtre, des pages plus courtes que les cards de la page Tâches.
const PAGE_SIZE = 6;
const REFRESH_MS = 3000;
const { listTasks } = useTasks();

const tasks = ref<Task[]>([]);
const total = ref(0);
const page = ref(0);
const loading = ref(true);
const error = ref("");
const taskName = ref("");
const status = ref<TaskStatus | "">("");
const statusOptions = [
  { value: "", text: "Tous les états" },
  { value: "pending", text: "En attente" },
  { value: "running", text: "En cours" },
  { value: "succeeded", text: "Terminées" },
  { value: "failed", text: "Échouées" },
];
const taskOptions = () => [
  { value: "", text: "Toutes les tâches" },
  ...props.taskNames.map((name) => ({ value: name, text: name })),
];

async function load(silent = false) {
  if (!silent) loading.value = true;
  try {
    const result = await listTasks(
      page.value,
      { scope: "all", serviceId: props.serviceId, taskName: taskName.value, status: status.value },
      PAGE_SIZE,
    );
    tasks.value = result.items;
    total.value = result.total;
    error.value = "";
  } catch {
    error.value = "Impossible de charger les tâches de ce service.";
  } finally {
    loading.value = false;
  }
}

const polling = usePolling(load, {
  intervalMs: REFRESH_MS,
  keepGoing: () => tasks.value.some(isActive),
  signature: () => tasks.value.map((t) => `${t.id}:${t.status}:${t.progress}`).join(","),
});

watch([taskName, status], () => {
  // Another filter: back to the first page (which also reloads).
  if (page.value === 0) polling.reload();
  else page.value = 0;
});
watch(page, () => polling.reload());
onMounted(() => polling.reload());

function duration(task: Task): string {
  if (!task.startedAt || !task.finishedAt) return "";
  const seconds = Math.max(
    0,
    Math.round((new Date(task.finishedAt).getTime() - new Date(task.startedAt).getTime()) / 1000),
  );
  return seconds < 60 ? `${seconds} s` : `${Math.floor(seconds / 60)} min ${String(seconds % 60).padStart(2, "0")} s`;
}
</script>

<template>
  <section class="fr-mb-3w">
    <h2 class="fr-h6">Tâches exécutées</h2>

    <div class="service-tasks__filters">
      <DsfrSelect v-model="taskName" label="Tâche" :options="taskOptions()" />
      <DsfrSelect v-model="status" label="État" :options="statusOptions" />
    </div>

    <p v-if="error" class="fr-error-text">{{ error }}</p>
    <p v-else-if="loading" class="fr-text-mention--grey">Chargement…</p>
    <p v-else-if="tasks.length === 0" class="fr-text-mention--grey">
      {{ taskName || status ? "Aucune tâche avec ces critères." : "Ce service n'a encore exécuté aucune tâche." }}
    </p>

    <ul v-else class="service-tasks__list">
      <li v-for="task in tasks" :key="task.id">
        <button type="button" class="service-tasks__item" @click="emit('select', task)">
          <TaskStatusBadge :status="task.status" />
          <code>{{ task.taskName }}</code>
          <progress
            class="service-tasks__progress"
            max="100"
            :value="task.progress"
            :aria-label="`Progression : ${task.progress} %`"
          />
          <span class="fr-text--sm">{{ task.progress }} %</span>
          <span class="fr-text--sm fr-text-mention--grey service-tasks__when">
            {{ formatAgo(task.createdAt) }}<template v-if="duration(task)"> · {{ duration(task) }}</template>
          </span>
          <span v-if="task.error" class="fr-text--sm fr-error-text service-tasks__error">{{ task.error }}</span>
        </button>
      </li>
    </ul>
    <PaginationBar v-model="page" :total="total" :page-size="PAGE_SIZE" />
  </section>
</template>

<style scoped>
.service-tasks__filters {
  display: flex;
  flex-wrap: wrap;
  gap: 1rem;
  margin-bottom: 1rem;
}

.service-tasks__filters > * {
  min-width: 12rem;
}

.service-tasks__list {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.service-tasks__item {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.75rem;
  width: 100%;
  padding: 0.5rem 0.75rem;
  border: 0;
  border-radius: 0.5rem;
  background: var(--background-alt-grey);
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.service-tasks__item:hover {
  background: var(--background-alt-grey-hover);
}

.service-tasks__progress {
  width: 6rem;
  height: 0.5rem;
}

.service-tasks__when {
  margin-left: auto;
}

.service-tasks__error {
  flex-basis: 100%;
  margin: 0;
}
</style>
