<script setup lang="ts">
// Les services enregistrés (workers) avec leur santé et le nombre d'instances voulu ; un clic sur
// une card ouvre la modale du service (instances, clés). Réservé à l'admin plateforme : affiché
// dans l'onglet Services de l'administration et sur la page Services de la barre latérale.
// Pas de création ici : un service apparaît quand un worker s'enregistre (ou par l'API). Les clés
// que les workers présentent pour s'enregistrer se gèrent dans l'onglet « Clés de worker ».
import { computed, onMounted, ref, watch } from "vue";
import { RouterLink } from "vue-router";

import PaginationBar from "@/components/PaginationBar.vue";
import ServiceCardGrid from "@/components/ServiceCardGrid.vue";
import ServiceModal from "@/components/ServiceModal.vue";
import { useAdminServices } from "@/composables/useAdminServices";
import { PAGE_SIZE } from "@/composables/useGroups";
import { usePolling } from "@/composables/usePolling";
import { type QueueState, fetchQueues, isBusy } from "@/composables/useQueues";

const { services, total, loading, fetchServices } = useAdminServices();

const page = ref(0);
// Looked up by id so that saving a change (which patches `services`) updates the open modal.
const selectedId = ref<string | null>(null);
const selected = computed(() => services.value.find((s) => s.id === selectedId.value) ?? null);

// La file de chaque service, relue tant que des tâches attendent ou tournent (et si l'onglet est
// visible). Une erreur de lecture ne casse pas la liste : on garde ce qu'on avait.
const queues = ref<Record<string, QueueState>>({});
const polling = usePolling(
  async () => {
    try {
      queues.value = Object.fromEntries((await fetchQueues()).map((q) => [q.serviceId, q]));
    } catch {
      // gardée telle quelle
    }
  },
  {
    intervalMs: 4000,
    maxIntervalMs: 16000,
    keepGoing: () => Object.values(queues.value).some(isBusy),
    signature: () =>
      JSON.stringify(Object.values(queues.value).map((q) => [q.pending, q.running, q.workers])),
  },
);

watch(page, (value) => fetchServices(value));
onMounted(async () => {
  await fetchServices(page.value);
  polling.reload();
});

async function onDeleted() {
  selectedId.value = null;
  // The last service of a page may be gone: step back rather than show an empty page.
  if (services.value.length === 0 && page.value > 0) page.value -= 1;
  else await fetchServices(page.value);
}
</script>

<template>
  <div class="services-manager">
    <div class="services-manager__toolbar">
      <RouterLink :to="{ name: 'administration-keys' }" class="fr-link fr-icon-lock-line fr-link--icon-left">
        Gérer les clés de worker
      </RouterLink>
    </div>

    <p v-if="loading" class="fr-text-mention--grey">Chargement…</p>
    <p v-else-if="services.length === 0" class="fr-text-mention--grey">
      Aucun service pour l'instant : un service apparaît dès qu'un worker s'enregistre avec une clé
      de worker.
    </p>

    <ServiceCardGrid :services="services" :queues="queues" @select="selectedId = $event.id" />
    <PaginationBar v-model="page" :total="total" :page-size="PAGE_SIZE" />

    <ServiceModal :service="selected" @close="selectedId = null" @deleted="onDeleted" />

  </div>
</template>

<style scoped>
.services-manager__toolbar {
  display: flex;
  justify-content: flex-end;
  margin-bottom: 1rem;
}
</style>
