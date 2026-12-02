<script setup lang="ts">
// Fenêtre d'une tâche : son détail (données, logs), voir TaskDetail.
import TaskDetail from "@/components/TaskDetail.vue";
import type { Task } from "@/composables/useTasks";

defineProps<{ task: Task | null }>();
const emit = defineEmits<{ close: [] }>();
</script>

<template>
  <DsfrModal
    :opened="task !== null"
    :title="task ? `${task.serviceName} · ${task.taskName}` : ''"
    size="lg"
    close-button-label="Fermer"
    @close="emit('close')"
  >
    <TaskDetail :task="task" />
  </DsfrModal>
</template>
