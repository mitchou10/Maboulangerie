<script setup lang="ts">
// "Tâches" de la barre latérale : les demandes faites aux services, en cards paginées. Un clic ouvre
// le détail (données, logs). Tant qu'une tâche de la page n'est pas terminée, la liste est relue.
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";

import PaginationBar from "@/components/PaginationBar.vue";
import TaskCardGrid from "@/components/TaskCardGrid.vue";
import TaskModal from "@/components/TaskModal.vue";
import TasksNav from "@/components/TasksNav.vue";
import { PAGE_SIZE } from "@/composables/useGroups";
import { type TaskStatus, isActive, useTasks } from "@/composables/useTasks";

const REFRESH_MS = 3000;
const { tasks, total, loading, fetchTasks } = useTasks();

const page = ref(0);
const status = ref<TaskStatus | "">("");
const statusOptions = [
  { value: "", text: "Toutes" },
  { value: "pending", text: "En attente" },
  { value: "running", text: "En cours" },
  { value: "succeeded", text: "Terminées" },
  { value: "failed", text: "Échouées" },
];
const error = ref("");
// Looked up by id so that the open modal follows the refreshed list.
const selectedId = ref<string | null>(null);
const selected = computed(() => tasks.value.find((t) => t.id === selectedId.value) ?? null);
let timer: ReturnType<typeof setTimeout> | undefined;

async function load(silent = false) {
  clearTimeout(timer);
  try {
    await fetchTasks(page.value, status.value, silent);
    error.value = "";
  } catch {
    error.value = "Impossible de charger les tâches.";
  }
  if (tasks.value.some(isActive)) timer = setTimeout(() => load(true), REFRESH_MS);
}

watch(status, () => {
  // Another filter: back to the first page (which also reloads).
  if (page.value === 0) load();
  else page.value = 0;
});
watch(page, () => load());
onMounted(() => load());
onBeforeUnmount(() => clearTimeout(timer));
</script>

<template>
  <div class="fr-container fr-my-4w">
    <h1>Tâches</h1>
    <TasksNav />

    <div class="tasks-page__filters">
      <DsfrSelect v-model="status" label="État" :options="statusOptions" />
    </div>

    <p v-if="error" class="fr-error-text">{{ error }}</p>
    <p v-else-if="loading" class="fr-text-mention--grey">Chargement…</p>
    <p v-else-if="tasks.length === 0" class="fr-text-mention--grey">
      {{ status ? "Aucune tâche dans cet état." : "Aucune tâche pour l'instant." }}
    </p>

    <TaskCardGrid :tasks="tasks" @select="selectedId = $event.id" />
    <PaginationBar v-model="page" :total="total" :page-size="PAGE_SIZE" />

    <TaskModal :task="selected" @close="selectedId = null" />
  </div>
</template>

<style scoped>
.tasks-page__filters {
  max-width: 16rem;
  margin-bottom: 1.5rem;
}
</style>
