<script setup lang="ts">
// "Mes groupes" : les groupes dont on est membre, et pour ceux où l'on est admin, la gestion de
// ses membres (voir GroupMembersPanel.vue). Créer un groupe est réservé à l'admin plateforme,
// depuis la page Administration.
import { onMounted } from "vue";

import GroupMembersPanel from "@/components/GroupMembersPanel.vue";
import { useGroups } from "@/composables/useGroups";

const { myGroups, loading, fetchMine } = useGroups();

onMounted(fetchMine);
</script>

<template>
  <div class="fr-container fr-my-4w">
    <h1>Mes groupes</h1>

    <p v-if="loading" class="fr-text-mention--grey">Chargement…</p>
    <p v-else-if="myGroups.length === 0" class="fr-text-mention--grey">
      Vous n'appartenez à aucun groupe pour l'instant.
    </p>

    <section v-for="group in myGroups" :key="group.id" class="groups-page__group fr-mb-4w">
      <div class="groups-page__header">
        <h2 class="fr-h4 fr-mb-1v">{{ group.name }}</h2>
        <DsfrBadge
          :label="group.role === 'admin' ? 'Administrateur du groupe' : 'Membre'"
          :type="group.role === 'admin' ? 'info' : 'standard'"
          small
        />
      </div>
      <p v-if="group.description" class="fr-text--sm fr-text-mention--grey">{{ group.description }}</p>

      <GroupMembersPanel v-if="group.role === 'admin'" :group-id="group.id" />
    </section>
  </div>
</template>

<style scoped>
.groups-page__header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.75rem;
}
</style>
