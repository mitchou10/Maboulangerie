<script setup lang="ts">
// Les services que les membres du groupe peuvent utiliser. Tout membre voit la liste ; seul l'admin
// plateforme lie ou délie un service (voir backend/app/routers/groups.py).
import { computed, onMounted, ref, watch } from "vue";

import PaginationBar from "@/components/PaginationBar.vue";
import ServiceStatusBadge from "@/components/ServiceStatusBadge.vue";
import { type AdminService, useAdminServices } from "@/composables/useAdminServices";
import { type AccessibleService, PAGE_SIZE, useGroups } from "@/composables/useGroups";
import { ApiError } from "@/utils/api";

const props = defineProps<{ groupId: string; canEdit: boolean }>();

const { fetchGroupServices, grantService, revokeService } = useGroups();
const { listAllServices } = useAdminServices();

const services = ref<AccessibleService[]>([]);
const total = ref(0);
const page = ref(0);
const loading = ref(true);
const error = ref("");
const allServices = ref<AdminService[]>([]);
const chosen = ref("");
const busy = ref(false);

// Linking a service the group already has changes nothing (the API is idempotent): no need to
// filter the picker.
const options = computed(() => [
  { value: "", text: "Choisir un service…" },
  ...allServices.value.map((service) => ({ value: service.id, text: service.name })),
]);

async function load() {
  loading.value = true;
  try {
    const result = await fetchGroupServices(props.groupId, page.value);
    services.value = result.items;
    total.value = result.total;
  } catch {
    error.value = "Impossible de charger les services de ce groupe.";
  } finally {
    loading.value = false;
  }
}

async function loadPicker() {
  if (!props.canEdit) return;
  try {
    allServices.value = await listAllServices();
  } catch {
    error.value = "Impossible de charger la liste des services.";
  }
}

async function onGrant() {
  if (!chosen.value) return;
  busy.value = true;
  error.value = "";
  try {
    await grantService(props.groupId, chosen.value);
    chosen.value = "";
    await load();
  } catch (cause) {
    error.value = cause instanceof ApiError ? cause.message : "Impossible de lier ce service.";
  } finally {
    busy.value = false;
  }
}

async function onRevoke(serviceId: string) {
  error.value = "";
  try {
    await revokeService(props.groupId, serviceId);
    if (services.value.length === 1 && page.value > 0) page.value -= 1;
    else await load();
  } catch {
    error.value = "Impossible de retirer ce service.";
  }
}

watch(page, load);
onMounted(() => Promise.all([load(), loadPicker()]));
</script>

<template>
  <section class="fr-mb-3w">
    <h2 class="fr-h6">Services accessibles</h2>

    <DsfrAlert v-if="error" type="error" small :description="error" class="fr-mb-2w" />

    <p v-if="loading" class="fr-text-mention--grey">Chargement…</p>
    <p v-else-if="services.length === 0" class="fr-text-mention--grey">
      Les membres de ce groupe n'ont accès à aucun service.
    </p>
    <ul v-else class="group-services__list">
      <li v-for="service in services" :key="service.id" class="group-services__item">
        <span class="group-services__name">{{ service.name }}</span>
        <ServiceStatusBadge :status="service.status" />
        <DsfrButton
          v-if="canEdit"
          :label="`Retirer ${service.name}`"
          tertiary
          size="sm"
          @click="onRevoke(service.id)"
        />
      </li>
    </ul>
    <PaginationBar v-model="page" :total="total" :page-size="PAGE_SIZE" />

    <form v-if="canEdit" class="group-services__form" @submit.prevent="onGrant">
      <DsfrSelect
        v-model="chosen"
        label="Donner accès à un service"
        :options="options"
        class="group-services__select"
      />
      <DsfrButton type="submit" label="Donner l'accès" :disabled="busy || !chosen" />
    </form>
    <p v-else class="fr-hint-text">Seul un administrateur de la plateforme gère ces accès.</p>
  </section>
</template>

<style scoped>
.group-services__list {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  margin: 0 0 1rem;
  padding: 0;
  list-style: none;
}

.group-services__item {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.75rem;
  padding: 0.5rem 0.75rem;
  border-radius: 0.5rem;
  background: var(--background-alt-grey);
}

.group-services__name {
  flex: 1;
  min-width: 0;
}

.group-services__form {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 1rem;
}

.group-services__select {
  flex: 1;
  min-width: 14rem;
}
</style>
