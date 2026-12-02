import { computed, ref } from "vue";

import type { ServiceStatus } from "@/composables/useAdminServices";
import { PAGE_SIZE } from "@/composables/useGroups";
import { apiFetch } from "@/utils/api";

// The services the caller may use, through the groups they belong to
// (see GET /api/services/mine in backend/app/routers/services.py).

export interface MyService {
  id: string;
  name: string;
  description: string;
  status: ServiceStatus;
  inputSchema: Record<string, unknown> | null;
  outputSchema: Record<string, unknown> | null;
  // Names of the caller's groups that give access to it.
  groups: string[];
}

const myServices = ref<MyService[]>([]);
const total = ref(0);
const loading = ref(false);

export function useMyServices() {
  const fetchMine = async (page = 0) => {
    loading.value = true;
    try {
      const raw = await apiFetch<{ items: Record<string, unknown>[]; total: number }>(
        `/api/services/mine?limit=${PAGE_SIZE}&offset=${page * PAGE_SIZE}`,
      );
      myServices.value = raw.items.map((s) => ({
        id: s.id as string,
        name: s.name as string,
        description: s.description as string,
        status: s.status as ServiceStatus,
        inputSchema: s.input_schema as Record<string, unknown> | null,
        outputSchema: s.output_schema as Record<string, unknown> | null,
        groups: s.groups as string[],
      }));
      total.value = raw.total;
    } finally {
      loading.value = false;
    }
  };

  return { myServices, total, loading: computed(() => loading.value), fetchMine };
}
