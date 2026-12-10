<script setup lang="ts">
// Modale d'un service : état, instances (enregistrées par les workers eux-mêmes), groupes ayant
// accès et suppression. Le contenu est remonté à chaque ouverture (v-if), donc tout est rechargé.
// Le nombre d'instances n'est réglé nulle part : c'est celui des instances enregistrées.
import { ref, watch } from "vue";

import QueueStatus from "@/components/QueueStatus.vue";
import ServiceContract from "@/components/ServiceContract.vue";
import ServiceGroupsPanel from "@/components/ServiceGroupsPanel.vue";
import ServiceInstancesPanel from "@/components/ServiceInstancesPanel.vue";
import ServiceTasksPanel from "@/components/ServiceTasksPanel.vue";
import ServiceStatusBadge from "@/components/ServiceStatusBadge.vue";
import TaskDetail from "@/components/TaskDetail.vue";
import { type AdminService, useAdminServices } from "@/composables/useAdminServices";
import { usePolling } from "@/composables/usePolling";
import { type QueueState, fetchQueues, isBusy } from "@/composables/useQueues";
import type { Task } from "@/composables/useTasks";
import { SERVICE_TYPE_LABELS } from "@/utils/serviceType";

const props = defineProps<{ service: AdminService | null }>();
const emit = defineEmits<{ close: []; deleted: [] }>();

const { refreshService, deleteService } = useAdminServices();

const error = ref("");
const confirmingDelete = ref(false);

// One section at a time. In "Tâches", a click on an execution opens its detail and logs in place of
// the list, with a way back.
type TabId = "general" | "tasks" | "groups";
const tabs: { id: TabId; label: string }[] = [
  { id: "general", label: "Général" },
  { id: "tasks", label: "Tâches" },
  { id: "groups", label: "Groupes" },
];
const tab = ref<TabId>("general");
const openedTask = ref<Task | null>(null);

// La file du service ouvert, relue tant qu'il y a quelque chose à suivre.
const queue = ref<QueueState | undefined>();
const polling = usePolling(
  async () => {
    const id = props.service?.id;
    if (!id) return;
    try {
      const [found] = await fetchQueues(id);
      if (props.service?.id === id) queue.value = found;
    } catch {
      // On garde la dernière file connue.
    }
  },
  {
    intervalMs: 4000,
    maxIntervalMs: 16000,
    keepGoing: () => (queue.value ? isBusy(queue.value) : false),
    signature: () => JSON.stringify(queue.value),
  },
);

watch(
  () => props.service?.id,
  () => {
    queue.value = undefined;
    if (props.service) polling.reload();
    else polling.stop();
    error.value = "";
    confirmingDelete.value = false;
    tab.value = "general";
    openedTask.value = null;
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
        · Type : {{ SERVICE_TYPE_LABELS[service.type] }}
      </p>

      <div class="service-modal__tabs" role="tablist" aria-label="Sections du service">
        <button
          v-for="item in tabs"
          :id="`service-tab-${item.id}`"
          :key="item.id"
          type="button"
          role="tab"
          class="service-modal__tab"
          :class="{ 'service-modal__tab--active': tab === item.id }"
          :aria-selected="tab === item.id"
          :aria-controls="`service-panel-${item.id}`"
          @click="tab = item.id"
        >
          {{ item.label }}
        </button>
      </div>

      <div
        :id="`service-panel-${tab}`"
        role="tabpanel"
        :aria-labelledby="`service-tab-${tab}`"
        class="service-modal__panel"
      >
        <template v-if="tab === 'general'">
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

          <section class="fr-mb-3w">
            <h2 class="fr-h6">File d'attente</h2>
            <QueueStatus v-if="queue" :queue="queue" />
            <p v-else class="fr-text-mention--grey fr-mb-0">Chargement…</p>
          </section>

          <ServiceInstancesPanel
            :key="`instances-${service.id}`"
            :service-id="service.id"
            @refreshed="onInstancesRefreshed"
          />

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

        <template v-else-if="tab === 'tasks'">
          <template v-if="openedTask">
            <DsfrButton
              label="Retour aux tâches du service"
              icon="fr-icon-arrow-left-line"
              tertiary
              size="sm"
              class="fr-mb-2w"
              @click="openedTask = null"
            />
            <h2 class="fr-h6"><code>{{ openedTask.taskName }}</code></h2>
            <TaskDetail :task="openedTask" />
          </template>
          <template v-else>
            <ServiceContract class="fr-mb-3w" :tasks="service.tasks" :service-id="service.id" />
            <h2 class="fr-h6">Exécutions</h2>
            <ServiceTasksPanel
              :key="`tasks-${service.id}`"
              :service-id="service.id"
              :task-names="service.tasks.map((t) => t.name)"
              @select="openedTask = $event"
            />
          </template>
        </template>

        <ServiceGroupsPanel v-else :key="`groups-${service.id}`" :service-id="service.id" />
      </div>
    </template>
  </DsfrModal>
</template>

<style scoped>
.service-modal__tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 0.25rem;
  border-bottom: 1px solid var(--border-default-grey);
}

.service-modal__tab {
  padding: 0.5rem 1rem;
  border: 0;
  border-bottom: 2px solid transparent;
  background: none;
  color: var(--text-default-grey);
  font: inherit;
  cursor: pointer;
}

.service-modal__tab:hover {
  background: var(--background-alt-grey);
}

.service-modal__tab--active {
  border-bottom-color: var(--border-active-blue-france);
  color: var(--text-active-blue-france);
  font-weight: 700;
}

.service-modal__panel {
  padding-top: 1.5rem;
}

.service-modal__danger-actions {
  display: flex;
  gap: 0.5rem;
}
</style>
