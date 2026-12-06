<script setup lang="ts">
// Grille de cards de tâches : service et tâche, état, progression et dates. Un clic émet `select`.
import TaskStatusBadge from "@/components/TaskStatusBadge.vue";
import type { Task } from "@/composables/useTasks";
import { formatAgo } from "@/utils/time";
import { formatEmissions, formatEnergy } from "@/utils/units";

defineProps<{ tasks: Task[] }>();
const emit = defineEmits<{ select: [task: Task] }>();

// Durée d'une tâche terminée : « 2 s », « 3 min 05 s ».
function duration(task: Task): string | null {
  if (!task.startedAt || !task.finishedAt) return null;
  const seconds = Math.max(
    0,
    Math.round((new Date(task.finishedAt).getTime() - new Date(task.startedAt).getTime()) / 1000),
  );
  if (seconds < 60) return `${seconds} s`;
  return `${Math.floor(seconds / 60)} min ${String(seconds % 60).padStart(2, "0")} s`;
}
</script>

<template>
  <div class="fr-grid-row fr-grid-row--gutters">
    <div v-for="task in tasks" :key="task.id" class="fr-col-12 fr-col-md-6 fr-col-lg-4">
      <div class="fr-card fr-enlarge-button task-card">
        <div class="fr-card__body">
          <div class="fr-card__content">
            <h3 class="fr-card__title">
              <button type="button" @click="emit('select', task)">
                {{ task.serviceName }} · {{ task.taskName }}
              </button>
            </h3>
            <div class="fr-card__desc">
              <progress
                class="task-card__progress"
                max="100"
                :value="task.progress"
                :aria-label="`Progression : ${task.progress} %`"
              />
              <p class="fr-text--sm fr-mb-0">
                {{ task.progress }} %
                <template v-if="task.progressMessage">— {{ task.progressMessage }}</template>
              </p>
              <p v-if="task.error" class="fr-text--sm fr-error-text fr-mb-0">{{ task.error }}</p>
              <p v-if="task.energyKwh !== null" class="fr-text--xs fr-text-mention--grey fr-mb-0 fr-mt-1v">
                {{ task.emissionsEstimated === false ? "" : "≈ " }}{{ formatEnergy(task.energyKwh) }}
                · {{ formatEmissions(task.emissionsKg) }}
              </p>
            </div>
            <div class="fr-card__start">
              <TaskStatusBadge :status="task.status" />
            </div>
            <div class="fr-card__end">
              <p class="fr-card__detail">
                Créée {{ formatAgo(task.createdAt) }}
                <template v-if="duration(task)">— durée {{ duration(task) }}</template>
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.task-card {
  height: 100%;
}

.task-card__progress {
  width: 100%;
  height: 0.5rem;
}
</style>
