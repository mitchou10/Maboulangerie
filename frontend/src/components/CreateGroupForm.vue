<script setup lang="ts">
// Formulaire de création d'un groupe - réservé à l'admin plateforme (voir AdministrationGroupsTab).
import { ref } from "vue";

import { useGroups } from "@/composables/useGroups";
import { ApiError } from "@/utils/api";

const emit = defineEmits<{ created: [] }>();

const { createGroup } = useGroups();

const name = ref("");
const description = ref("");
const error = ref("");
const creating = ref(false);

async function onSubmit() {
  if (!name.value.trim()) return;
  creating.value = true;
  error.value = "";
  try {
    await createGroup(name.value.trim(), description.value.trim());
    name.value = "";
    description.value = "";
    emit("created");
  } catch (cause) {
    error.value = cause instanceof ApiError ? cause.message : "Le groupe n'a pas pu être créé.";
  } finally {
    creating.value = false;
  }
}
</script>

<template>
  <div class="create-group-form">
    <DsfrAlert v-if="error" type="error" small :description="error" class="fr-mb-2w" />
    <form class="create-group-form__fields" @submit.prevent="onSubmit">
      <DsfrInput v-model="name" label="Nom du groupe" label-visible required class="create-group-form__name" />
      <DsfrInput
        v-model="description"
        label="Description"
        label-visible
        is-textarea
        class="create-group-form__description"
      />
      <DsfrButton type="submit" label="Créer" :disabled="creating" />
    </form>
  </div>
</template>

<style scoped>
.create-group-form__fields {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 1rem;
}

.create-group-form__name {
  flex: 1;
  min-width: 14rem;
}

.create-group-form__description {
  flex: 2;
  min-width: 18rem;
}
</style>
