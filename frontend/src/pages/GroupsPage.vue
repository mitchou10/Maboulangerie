<script setup lang="ts">
// "Mes groupes" : les groupes dont on est membre, en cards. Un clic ouvre la modale du groupe ;
// pour ceux où l'on est admin, on peut y gérer les membres (voir GroupMembersPanel.vue). Créer un
// groupe est réservé à l'admin plateforme, depuis la page Administration.
import { computed, onMounted, ref, watch } from "vue";

import GroupCardGrid, { type GroupCardItem } from "@/components/GroupCardGrid.vue";
import GroupMembersModal from "@/components/GroupMembersModal.vue";
import PaginationBar from "@/components/PaginationBar.vue";
import { PAGE_SIZE, useGroups } from "@/composables/useGroups";

const { myGroups, myGroupsTotal, loading, fetchMine } = useGroups();

const page = ref(0);
const groups = computed<GroupCardItem[]>(() =>
  myGroups.value.map((g) => ({
    id: g.id,
    name: g.name,
    description: g.description,
    role: g.role,
    rateLimit: g.groupRateLimit,
    memberRateLimit: g.rateLimit,
  })),
);
// Looked up by id so that saving a limit (which patches `myGroups`) updates the open modal.
const selectedId = ref<string | null>(null);
const selected = computed(() => groups.value.find((g) => g.id === selectedId.value) ?? null);
const canManage = computed(() => selected.value?.role === "admin");

watch(page, (value) => fetchMine(value));
onMounted(() => fetchMine(page.value));
</script>

<template>
  <div class="fr-container fr-my-4w">
    <h1>Mes groupes</h1>

    <p v-if="loading" class="fr-text-mention--grey">Chargement…</p>
    <p v-else-if="myGroups.length === 0" class="fr-text-mention--grey">
      Vous n'appartenez à aucun groupe pour l'instant.
    </p>

    <GroupCardGrid :groups="groups" @select="selectedId = $event.id" />
    <PaginationBar v-model="page" :total="myGroupsTotal" :page-size="PAGE_SIZE" />

    <GroupMembersModal :group="selected" :can-manage="canManage" @close="selectedId = null" />
  </div>
</template>
