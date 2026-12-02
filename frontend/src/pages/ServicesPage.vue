<script setup lang="ts">
// "Services" de la barre latérale. L'admin plateforme y gère les services (santé, instances,
// clés, groupes) ; les autres y voient ceux auxquels leurs groupes donnent accès.
import { onMounted, ref, watch } from "vue";

import PaginationBar from "@/components/PaginationBar.vue";
import ServiceContract from "@/components/ServiceContract.vue";
import ServicesManager from "@/components/ServicesManager.vue";
import ServiceStatusBadge from "@/components/ServiceStatusBadge.vue";
import { useAuth } from "@/composables/useAuth";
import { PAGE_SIZE } from "@/composables/useGroups";
import { useMyServices } from "@/composables/useMyServices";
import { SERVICE_TYPE_LABELS } from "@/utils/serviceType";

const { isAdmin } = useAuth();
const { myServices, total, loading, fetchMine } = useMyServices();

const page = ref(0);
watch(page, (value) => fetchMine(value));
onMounted(() => {
  if (!isAdmin.value) fetchMine(page.value);
});
</script>

<template>
  <div class="fr-container fr-my-4w">
    <h1>Services</h1>

    <ServicesManager v-if="isAdmin" />
    <template v-else>
      <p v-if="loading" class="fr-text-mention--grey">Chargement…</p>
      <p v-else-if="myServices.length === 0" class="fr-text-mention--grey">
        Aucun service pour l'instant : l'accès aux services passe par vos groupes.
      </p>

      <div class="fr-grid-row fr-grid-row--gutters">
        <div v-for="service in myServices" :key="service.id" class="fr-col-12 fr-col-md-6 fr-col-lg-4">
          <div class="fr-card services-page__card">
            <div class="fr-card__body">
              <div class="fr-card__content">
                <h3 class="fr-card__title">{{ service.name }}</h3>
                <p v-if="service.description" class="fr-card__desc">{{ service.description }}</p>
                <p class="fr-card__detail">Type : {{ SERVICE_TYPE_LABELS[service.type] }}</p>
                <details v-if="service.tasks.length > 0" class="fr-mb-1w">
                  <summary>
                    {{ service.tasks.length }} tâche{{ service.tasks.length > 1 ? "s" : "" }} (JSON Schema)
                  </summary>
                  <ServiceContract :tasks="service.tasks" :service-id="service.id" />
                </details>
                <div class="fr-card__start">
                  <ServiceStatusBadge :status="service.status" />
                </div>
                <div class="fr-card__end">
                  <p class="fr-card__detail">Via {{ service.groups.join(", ") }}</p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
      <PaginationBar v-model="page" :total="total" :page-size="PAGE_SIZE" />
    </template>
  </div>
</template>

<style scoped>
.services-page__card {
  height: 100%;
}
</style>
