<script setup lang="ts">
// Les instances d'un service : vivante ou non (dernier heartbeat récent), version, ancienneté du
// dernier battement. Paginé ; ne change pas tout seul, le bouton recharge.
import { onMounted, ref, watch } from "vue";

import PaginationBar from "@/components/PaginationBar.vue";
import { type ServiceInstance, useAdminServices } from "@/composables/useAdminServices";
import { PAGE_SIZE } from "@/composables/useGroups";
import { formatAgo } from "@/utils/time";

const props = defineProps<{ serviceId: string }>();
const emit = defineEmits<{ refreshed: [] }>();

const { fetchInstances } = useAdminServices();

const instances = ref<ServiceInstance[]>([]);
const total = ref(0);
const page = ref(0);
const loading = ref(true);
const error = ref("");

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const result = await fetchInstances(props.serviceId, page.value);
    instances.value = result.items;
    total.value = result.total;
  } catch {
    error.value = "Impossible de charger les instances.";
  } finally {
    loading.value = false;
  }
}

async function onReload() {
  await load();
  emit("refreshed");
}

watch(page, load);
onMounted(load);
</script>

<template>
  <section class="fr-mb-3w">
    <div class="service-instances__header">
      <h2 class="fr-h6 fr-mb-0">Instances</h2>
      <DsfrButton label="Actualiser" secondary size="sm" @click="onReload" />
    </div>

    <DsfrAlert v-if="error" type="error" small :description="error" class="fr-my-2w" />
    <p v-else-if="loading" class="fr-text-mention--grey">Chargement…</p>
    <p v-else-if="instances.length === 0" class="fr-text-mention--grey fr-mt-2w">
      Aucune instance enregistrée. Un worker équipé du SDK et d'une clé d'API apparaîtra ici.
    </p>
    <ul v-else class="service-instances__list">
      <li v-for="instance in instances" :key="instance.instanceId" class="service-instances__item">
        <DsfrBadge
          :label="instance.alive ? 'Vivante' : 'Muette'"
          :type="instance.alive ? 'success' : 'error'"
          small
        />
        <span class="service-instances__id">{{ instance.instanceId }}</span>
        <span v-if="instance.version" class="fr-text--sm fr-text-mention--grey">
          v{{ instance.version }}
        </span>
        <span class="fr-text--sm fr-text-mention--grey">
          dernier battement {{ formatAgo(instance.lastHeartbeatAt) }}
        </span>
      </li>
    </ul>
    <PaginationBar v-model="page" :total="total" :page-size="PAGE_SIZE" />
  </section>
</template>

<style scoped>
.service-instances__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}

.service-instances__list {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  margin: 0.75rem 0 0;
  padding: 0;
  list-style: none;
}

.service-instances__item {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.75rem;
  padding: 0.5rem 0.75rem;
  border-radius: 0.5rem;
  background: var(--background-alt-grey);
}

.service-instances__id {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
