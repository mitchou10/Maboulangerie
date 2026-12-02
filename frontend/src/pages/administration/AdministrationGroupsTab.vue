<script setup lang="ts">
// Onglet "Groupes" de l'administration : créer un groupe, gérer les membres de n'importe lequel
// (même ceux dont on n'est pas soi-même membre - voir app/routers/groups.py côté backend).
import { onMounted } from "vue";

import CreateGroupForm from "@/components/CreateGroupForm.vue";
import GroupMembersPanel from "@/components/GroupMembersPanel.vue";
import { useGroups } from "@/composables/useGroups";

const { allGroups, loading, fetchAll } = useGroups();

onMounted(fetchAll);
</script>

<template>
  <div class="administration-groups-tab">
    <section class="fr-mb-4w">
      <h2 class="fr-h4">Créer un groupe</h2>
      <CreateGroupForm @created="fetchAll" />
    </section>

    <h2 class="fr-h4">Tous les groupes</h2>
    <p v-if="loading" class="fr-text-mention--grey">Chargement…</p>
    <p v-else-if="allGroups.length === 0" class="fr-text-mention--grey">Aucun groupe pour l'instant.</p>

    <section v-for="group in allGroups" :key="group.id" class="fr-mb-4w">
      <h3 class="fr-h5 fr-mb-1v">{{ group.name }}</h3>
      <p v-if="group.description" class="fr-text--sm fr-text-mention--grey">{{ group.description }}</p>
      <GroupMembersPanel :group-id="group.id" />
    </section>
  </div>
</template>
