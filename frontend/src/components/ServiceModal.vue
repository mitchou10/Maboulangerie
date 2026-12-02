<script setup lang="ts">
// Modale d'un service : état, instances (enregistrées par les workers eux-mêmes), groupes ayant
// accès et suppression. Le contenu est remonté à chaque ouverture (v-if), donc tout est rechargé.
// Le nombre d'instances n'est réglé nulle part : c'est celui des instances enregistrées.
import { ref, watch } from "vue";

import ServiceContract from "@/components/ServiceContract.vue";
import ServiceGroupsPanel from "@/components/ServiceGroupsPanel.vue";
import ServiceInstancesPanel from "@/components/ServiceInstancesPanel.vue";
import ServiceStatusBadge from "@/components/ServiceStatusBadge.vue";
import { type AdminService, useAdminServices } from "@/composables/useAdminServices";

const props = defineProps<{ service: AdminService | null }>();
const emit = defineEmits<{ close: []; deleted: [] }>();

const { refreshService, deleteService } = useAdminServices();

const error = ref("");
const confirmingDelete = ref(false);

watch(
  () => props.service?.id,
  () => {
    error.value = "";
    confirmingDelete.value = false;
  },
);

async function onDelete() {
  if (!props.service) return;
  try {
    await deleteService(props.service.id);
    emit("deleted");
  } catch {
    error.value = "Le service n'a pas pu être supprimé.";
  }
}

// The status follows the instances: re-read it after the instances are reloaded.
function onInstancesRefreshed() {
  if (props.service) refreshService(props.service.id).catch(() => undefined);
}
</script>

<template>
  <DsfrModal
    :opened="service !== null"
    :title="service?.name ?? ''"
    size="lg"
    close-button-label="Fermer"
    @close="emit('close')"
  >
    <template v-if="service">
      <p v-if="service.description" class="fr-text-mention--grey">{{ service.description }}</p>
      <p class="fr-text--sm fr-mb-2w">
        Queue :
        <code v-if="service.queue">{{ service.queue }}</code>
        <span v-else class="fr-text-mention--grey">pas encore déclarée par un worker</span>
      </p>

      <ServiceContract
        class="fr-mb-3w"
        :input-schema="service.inputSchema"
        :output-schema="service.outputSchema"
      />

      <section class="fr-mb-3w">
        <h2 class="fr-h6">État</h2>
        <p class="fr-mb-1w">
          <ServiceStatusBadge :status="service.status" />
        </p>
        <p class="fr-mb-0">
          {{ service.aliveInstances }} instance{{ service.aliveInstances > 1 ? "s" : "" }}
          vivante{{ service.aliveInstances > 1 ? "s" : "" }}<template v-if="service.silentInstances > 0">,
            <strong>{{ service.silentInstances }} muette{{ service.silentInstances > 1 ? "s" : "" }}</strong>
          </template>.
        </p>
        <p class="fr-hint-text">
          Les instances s'enregistrent d'elles-mêmes : le nombre n'est pas fixé ici. Une instance
          muette (sans battement depuis plus de 90 s) est oubliée au bout de 15 minutes.
        </p>
        <p v-if="error" class="fr-error-text">{{ error }}</p>
      </section>

      <ServiceInstancesPanel
        :key="`instances-${service.id}`"
        :service-id="service.id"
        @refreshed="onInstancesRefreshed"
      />
      <ServiceGroupsPanel :key="`groups-${service.id}`" :service-id="service.id" />

      <section class="service-modal__danger">
        <template v-if="!confirmingDelete">
          <DsfrButton label="Supprimer ce service" tertiary size="sm" @click="confirmingDelete = true" />
        </template>
        <template v-else>
          <p class="fr-mb-1w">
            Supprimer « {{ service.name }} » retire ses instances et ses liens avec les groupes ; un
            worker qui s'enregistre à nouveau le recréera.
          </p>
          <div class="service-modal__danger-actions">
            <DsfrButton label="Confirmer la suppression" size="sm" @click="onDelete" />
            <DsfrButton label="Annuler" tertiary size="sm" @click="confirmingDelete = false" />
          </div>
        </template>
      </section>
    </template>
  </DsfrModal>
</template>

<style scoped>
.service-modal__danger-actions {
  display: flex;
  gap: 0.5rem;
}
</style>
