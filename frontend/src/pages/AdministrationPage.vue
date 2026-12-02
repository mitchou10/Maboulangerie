<script setup lang="ts">
// Administration globale : réservée à l'admin plateforme (voir le router guard). Créer un groupe,
// et gérer les membres de n'importe quel groupe (même ceux dont on n'est pas soi-même membre).
import { onMounted, ref } from "vue";

import GroupMembersPanel from "@/components/GroupMembersPanel.vue";
import { useGroups } from "@/composables/useGroups";
import { ApiError } from "@/utils/api";

const { allGroups, loading, fetchAll, createGroup } = useGroups();

const name = ref("");
const description = ref("");
const error = ref("");
const creating = ref(false);

async function onCreateGroup() {
  if (!name.value.trim()) return;
  creating.value = true;
  error.value = "";
  try {
    await createGroup(name.value.trim(), description.value.trim());
    name.value = "";
    description.value = "";
  } catch (cause) {
    error.value = cause instanceof ApiError ? cause.message : "Le groupe n'a pas pu être créé.";
  } finally {
    creating.value = false;
  }
}

onMounted(fetchAll);
</script>

<template>
  <div class="fr-container fr-my-4w">
    <h1>Administration</h1>

    <section class="fr-mb-4w">
      <h2 class="fr-h4">Créer un groupe</h2>
      <DsfrAlert v-if="error" type="error" small :description="error" class="fr-mb-2w" />
      <form class="administration__create-form" @submit.prevent="onCreateGroup">
        <DsfrInput v-model="name" label="Nom du groupe" label-visible required class="administration__name-input" />
        <DsfrInput
          v-model="description"
          label="Description"
          label-visible
          is-textarea
          class="administration__description-input"
        />
        <DsfrButton type="submit" label="Créer" :disabled="creating" />
      </form>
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

<style scoped>
.administration__create-form {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 1rem;
}

.administration__name-input {
  flex: 1;
  min-width: 14rem;
}

.administration__description-input {
  flex: 2;
  min-width: 18rem;
}
</style>
