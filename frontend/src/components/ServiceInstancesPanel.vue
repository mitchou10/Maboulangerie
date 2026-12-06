<script setup lang="ts">
// Les instances d'un service : vivante ou non (dernier heartbeat récent), version, ancienneté du
// dernier battement. Paginé ; ne change pas tout seul, le bouton recharge.
import { computed, onMounted, ref, watch } from "vue";

import PaginationBar from "@/components/PaginationBar.vue";
import { type ServiceInstance, useAdminServices } from "@/composables/useAdminServices";
import { PAGE_SIZE } from "@/composables/useGroups";
import { describeCapacity, readHardware, totalCapacity } from "@/utils/hardware";
import { formatAgo } from "@/utils/time";
import { formatBytes } from "@/utils/units";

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

// Ce que les instances vivantes de la page apportent ensemble, d'après ce qu'elles ont annoncé.
const capacity = computed(() =>
  totalCapacity(instances.value.filter((i) => i.alive).map((i) => i.info)),
);
const aliveCount = computed(() => instances.value.filter((i) => i.alive).length);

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
    <p v-if="aliveCount > capacity.unknown" class="fr-text--sm fr-mt-2w fr-mb-0">
      <strong>Capacité annoncée :</strong>
      {{ aliveCount }} instance{{ aliveCount > 1 ? "s" : "" }} vivante{{ aliveCount > 1 ? "s" : "" }},
      {{ capacity.cores }} cœur{{ capacity.cores > 1 ? "s" : "" }},
      {{ formatBytes(capacity.ramBytes) }} de mémoire<template v-if="capacity.gpus > 0">,
      {{ capacity.gpus }} GPU</template>
      <span v-if="capacity.unknown > 0" class="fr-text-mention--grey">
        ({{ capacity.unknown }} sans matériel renseigné)
      </span>
      <span v-if="total > instances.length" class="fr-text-mention--grey">
        — sur les instances de cette page
      </span>
    </p>
    <ul v-if="!loading && !error && instances.length > 0" class="service-instances__list">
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
        <p class="service-instances__hardware fr-text--sm fr-mb-0">
          <template v-if="readHardware(instance.info)">
            <strong>{{ readHardware(instance.info)?.cpuModel ?? "Processeur non renseigné" }}</strong>
            — {{ describeCapacity(readHardware(instance.info)!) }}
            <template v-for="gpu in readHardware(instance.info)?.gpus" :key="gpu.model">
              — GPU {{ gpu.model }}<template v-if="gpu.memoryBytes"> ({{ formatBytes(gpu.memoryBytes) }})</template>
            </template>
          </template>
          <span v-else class="fr-text-mention--grey">Matériel : Non renseigné</span>
        </p>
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

.service-instances__hardware {
  flex-basis: 100%;
}

.service-instances__id {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
