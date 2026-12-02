<script setup lang="ts">
// Les groupes dont les membres peuvent utiliser ce service. En lecture seule ici : le lien se fait
// depuis la modale du groupe (onglet Groupes de l'administration).
import { onMounted, ref, watch } from "vue";

import PaginationBar from "@/components/PaginationBar.vue";
import { type ServiceGroup, useAdminServices } from "@/composables/useAdminServices";
import { PAGE_SIZE } from "@/composables/useGroups";

const props = defineProps<{ serviceId: string }>();

const { fetchServiceGroups } = useAdminServices();

const groups = ref<ServiceGroup[]>([]);
const total = ref(0);
const page = ref(0);
const loading = ref(true);
const error = ref("");

async function load() {
  loading.value = true;
  try {
    const result = await fetchServiceGroups(props.serviceId, page.value);
    groups.value = result.items;
    total.value = result.total;
  } catch {
    error.value = "Impossible de charger les groupes.";
  } finally {
    loading.value = false;
  }
}

watch(page, load);
onMounted(load);
</script>

<template>
  <section class="fr-mb-3w">
    <h2 class="fr-h6">Groupes ayant accès</h2>

    <DsfrAlert v-if="error" type="error" small :description="error" />
    <p v-else-if="loading" class="fr-text-mention--grey">Chargement…</p>
    <p v-else-if="groups.length === 0" class="fr-text-mention--grey">
      Aucun groupe n'a accès à ce service. Liez-le depuis la modale d'un groupe (Administration →
      Groupes).
    </p>
    <ul v-else class="service-groups__list">
      <li v-for="group in groups" :key="group.id" class="service-groups__item">
        <strong>{{ group.name }}</strong>
        <span v-if="group.description" class="fr-text--sm fr-text-mention--grey">
          {{ group.description }}
        </span>
      </li>
    </ul>
    <PaginationBar v-model="page" :total="total" :page-size="PAGE_SIZE" />
  </section>
</template>

<style scoped>
.service-groups__list {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.service-groups__item {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 0.75rem;
  padding: 0.5rem 0.75rem;
  border-radius: 0.5rem;
  background: var(--background-alt-grey);
}
</style>
