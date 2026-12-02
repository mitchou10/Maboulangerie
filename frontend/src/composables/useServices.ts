import { ref } from "vue";

import { apiFetch } from "@/utils/api";

// Each entry is a reusable technical service (its own worker), not a bakery business feature -
// "Maboulangerie" is just the project's theme. Fetched from the backend so the frontend never
// hardcodes the catalogue (see backend/app/routers/services.py).

interface Service {
  name: string;
  description: string;
}

const services = ref<Service[]>([]);
const loading = ref(false);

export function useServices() {
  const fetchServices = async () => {
    loading.value = true;
    try {
      services.value = await apiFetch<Service[]>("/api/services");
    } catch {
      services.value = [];
    } finally {
      loading.value = false;
    }
  };

  return {
    services,
    loading,
    fetchServices,
  };
}
