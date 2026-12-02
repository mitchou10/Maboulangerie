import { computed, ref } from "vue";

import { apiFetch } from "@/utils/api";

// Polled once on mount from the landing page: lets a reader at a glance confirm the backend is
// reachable, and which version is actually deployed (useful when frontend and backend release
// independently, see .github/releases/).

interface HealthResponse {
  status: string;
  version: string;
}

const checked = ref(false);
const healthy = ref(false);
const version = ref<string | null>(null);

export function useBackendStatus() {
  const check = async () => {
    try {
      const health = await apiFetch<HealthResponse>("/health");
      healthy.value = health.status === "ok";
      version.value = health.version;
    } catch {
      healthy.value = false;
      version.value = null;
    } finally {
      checked.value = true;
    }
  };

  return {
    checked: computed(() => checked.value),
    healthy: computed(() => healthy.value),
    version: computed(() => version.value),
    check,
  };
}
