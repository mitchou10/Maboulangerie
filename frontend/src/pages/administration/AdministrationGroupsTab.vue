<script setup lang="ts">
// Onglet "Groupes" de l'administration : créer un groupe, gérer les membres de n'importe lequel
// (même ceux dont on n'est pas soi-même membre - voir app/routers/groups.py côté backend), depuis
// la modale ouverte au clic sur sa card.
import { computed, onMounted, ref, watch } from "vue";

import CreateGroupForm from "@/components/CreateGroupForm.vue";
import GroupCardGrid, { type GroupCardItem } from "@/components/GroupCardGrid.vue";
import GroupMembersModal from "@/components/GroupMembersModal.vue";
import PaginationBar from "@/components/PaginationBar.vue";
import { PAGE_SIZE, useGroups } from "@/composables/useGroups";

const { allGroups, allGroupsTotal, loading, fetchAll } = useGroups();

const page = ref(0);
const groups = computed<GroupCardItem[]>(() =>
  allGroups.value.map((g) => ({
    id: g.id,
    name: g.name,
    description: g.description,
    rateLimit: g.rateLimit,
  })),
);
// Looked up by id so that saving a limit (which patches `allGroups`) updates the open modal.
const selectedId = ref<string | null>(null);
const selected = computed(() => groups.value.find((g) => g.id === selectedId.value) ?? null);

watch(page, (value) => fetchAll(value));
onMounted(() => fetchAll(page.value));

// A new group sorts anywhere in the list: back to page 1 and reload.
function onCreated() {
  if (page.value === 0) fetchAll(0);
  else page.value = 0;
}
</script>

<template>
  <div class="administration-groups-tab">
    <section class="fr-mb-4w">
      <h2 class="fr-h4">Créer un groupe</h2>
      <CreateGroupForm @created="onCreated" />
    </section>

    <h2 class="fr-h4">Tous les groupes</h2>
    <p v-if="loading" class="fr-text-mention--grey">Chargement…</p>
    <p v-else-if="allGroups.length === 0" class="fr-text-mention--grey">Aucun groupe pour l'instant.</p>

    <GroupCardGrid :groups="groups" @select="selectedId = $event.id" />
    <PaginationBar v-model="page" :total="allGroupsTotal" :page-size="PAGE_SIZE" />

    <GroupMembersModal :group="selected" can-manage @close="selectedId = null" />
  </div>
</template>
