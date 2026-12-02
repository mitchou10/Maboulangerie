<script setup lang="ts">
import { computed } from "vue";

import type { ServiceStatus } from "@/composables/useAdminServices";

const props = defineProps<{ status: ServiceStatus }>();

const display: Record<ServiceStatus, { label: string; type: "success" | "warning" | "error" | "info" }> = {
  healthy: { label: "En bonne santé", type: "success" },
  degraded: { label: "Dégradé", type: "warning" },
  down: { label: "Hors service", type: "error" },
  pending: { label: "En attente d'un worker", type: "info" },
};

const current = computed(() => display[props.status]);
</script>

<template>
  <DsfrBadge :label="current.label" :type="current.type" small />
</template>
