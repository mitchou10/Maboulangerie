<script setup lang="ts">
// Grille de cards de groupes ; un clic sur une card émet `select` (la page ouvre alors la modale
// GroupMembersModal). `role` n'est fourni que sur "Mes groupes" : l'administration, elle, voit
// tous les groupes sans y être membre.
import type { GroupRole } from "@/composables/useGroups";

export interface GroupCardItem {
  id: string;
  name: string;
  description: string;
  role?: GroupRole;
  // Requests per minute shared by the whole group, null = unlimited.
  rateLimit: number | null;
  // The caller's own limit in this group ("Mes groupes" only).
  memberRateLimit?: number | null;
}

defineProps<{ groups: GroupCardItem[] }>();
const emit = defineEmits<{ select: [group: GroupCardItem] }>();
</script>

<template>
  <div class="fr-grid-row fr-grid-row--gutters">
    <div v-for="group in groups" :key="group.id" class="fr-col-12 fr-col-md-6 fr-col-lg-4">
      <div class="fr-card fr-enlarge-button group-card">
        <div class="fr-card__body">
          <div class="fr-card__content">
            <h3 class="fr-card__title">
              <button type="button" @click="emit('select', group)">{{ group.name }}</button>
            </h3>
            <p v-if="group.description" class="fr-card__desc">{{ group.description }}</p>
            <div v-if="group.role" class="fr-card__start">
              <DsfrBadge
                :label="group.role === 'admin' ? 'Administrateur du groupe' : 'Membre'"
                :type="group.role === 'admin' ? 'info' : 'standard'"
                small
              />
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.group-card {
  height: 100%;
}
</style>
