<script setup lang="ts">
// Grille de cards de services : statut et instances vivantes (et muettes). Un clic émet `select`.
import ServiceStatusBadge from "@/components/ServiceStatusBadge.vue";
import type { AdminService } from "@/composables/useAdminServices";
import { SERVICE_TYPE_LABELS } from "@/utils/serviceType";

defineProps<{ services: AdminService[] }>();
const emit = defineEmits<{ select: [service: AdminService] }>();
</script>

<template>
  <div class="fr-grid-row fr-grid-row--gutters">
    <div v-for="service in services" :key="service.id" class="fr-col-12 fr-col-md-6 fr-col-lg-4">
      <div class="fr-card fr-enlarge-button service-card">
        <div class="fr-card__body">
          <div class="fr-card__content">
            <h3 class="fr-card__title">
              <button type="button" @click="emit('select', service)">{{ service.name }}</button>
            </h3>
            <p v-if="service.description" class="fr-card__desc">{{ service.description }}</p>
            <p v-if="service.queue" class="fr-card__detail fr-icon-arrow-right-line">
              Queue <code>{{ service.queue }}</code> · {{ SERVICE_TYPE_LABELS[service.type] }}
            </p>
            <div class="fr-card__start">
              <ServiceStatusBadge :status="service.status" />
            </div>
            <div class="fr-card__end">
              <p class="fr-card__detail">
                {{ service.aliveInstances }} instance{{ service.aliveInstances > 1 ? "s" : "" }}
                vivante{{ service.aliveInstances > 1 ? "s" : "" }}
                <template v-if="service.silentInstances > 0">
                  — {{ service.silentInstances }} muette{{ service.silentInstances > 1 ? "s" : "" }}
                </template>
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.service-card {
  height: 100%;
}
</style>
