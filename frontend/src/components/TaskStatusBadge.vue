<script setup lang="ts">
import { computed } from "vue";

import type { TaskStatus } from "@/composables/useTasks";

const props = defineProps<{ status: TaskStatus }>();

const display: Record<TaskStatus, { label: string; type: "success" | "warning" | "error" | "info" }> = {
  pending: { label: "En attente", type: "info" },
  running: { label: "En cours", type: "warning" },
  succeeded: { label: "Terminée", type: "success" },
  failed: { label: "Échouée", type: "error" },
};

const current = computed(() => display[props.status]);
</script>

<template>
  <DsfrBadge :label="current.label" :type="current.type" small />
</template>
