<script setup lang="ts">
// Modale d'un groupe : sa description, les services que ses membres peuvent utiliser et, si l'on
// peut le gérer (admin du groupe ou admin plateforme), l'ajout/retrait de ses membres. La modale reste montée et seul `opened` change
// (DsfrModal n'appelle showModal() qu'au changement de cette prop) ; le panneau, lui, est remonté
// à chaque ouverture (v-if), donc la liste est toujours rechargée.
import { ref, watch } from "vue";

import type { GroupCardItem } from "@/components/GroupCardGrid.vue";
import GroupMembersPanel from "@/components/GroupMembersPanel.vue";
import GroupServicesPanel from "@/components/GroupServicesPanel.vue";
import RateLimitField from "@/components/RateLimitField.vue";
import { useAuth } from "@/composables/useAuth";
import { useGroups } from "@/composables/useGroups";
import { ApiError } from "@/utils/api";

const props = defineProps<{ group: GroupCardItem | null; canManage: boolean }>();
const emit = defineEmits<{ close: [] }>();

const { isAdmin } = useAuth();
const { setGroupRateLimit } = useGroups();

const limitError = ref("");
const saving = ref(false);
watch(
  () => props.group?.id,
  () => (limitError.value = ""),
);

async function onSaveGroupLimit(value: number | null) {
  if (!props.group) return;
  saving.value = true;
  limitError.value = "";
  try {
    await setGroupRateLimit(props.group.id, value);
  } catch (cause) {
    limitError.value =
      cause instanceof ApiError ? cause.message : "La limite n'a pas pu être enregistrée.";
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <DsfrModal
    :opened="group !== null"
    :title="group?.name ?? ''"
    size="lg"
    close-button-label="Fermer"
    @close="emit('close')"
  >
    <p v-if="group?.description" class="fr-text-mention--grey">{{ group.description }}</p>

    <template v-if="group">
      <section class="fr-mb-3w">
        <h2 class="fr-h6">Limite de requêtes du groupe</h2>
        <RateLimitField
          v-if="isAdmin"
          label="Requêtes par minute, tous membres confondus"
          :value="group.rateLimit"
          :error="limitError"
          :saving="saving"
          @save="onSaveGroupLimit"
        />
        <p v-else class="fr-mb-0">
          <template v-if="group.rateLimit !== null">
            {{ group.rateLimit }} requêtes par minute, partagées entre tous les membres.
          </template>
          <template v-else>Aucune limite pour ce groupe.</template>
        </p>
        <p v-if="!isAdmin" class="fr-hint-text">Seul un administrateur de la plateforme peut la modifier.</p>
      </section>

      <p v-if="group.memberRateLimit !== undefined" class="fr-mb-3w">
        Votre limite personnelle :
        <strong>{{ group.memberRateLimit === null ? "aucune" : `${group.memberRateLimit} requêtes par minute` }}</strong>
        (la limite du groupe s'applique en plus).
      </p>
      <GroupServicesPanel :key="`services-${group.id}`" :group-id="group.id" :can-edit="isAdmin" />

      <GroupMembersPanel v-if="canManage" :key="group.id" :group-id="group.id" />
      <p v-else class="fr-text-mention--grey">
        Seul un administrateur du groupe peut en gérer les membres.
      </p>
    </template>
  </DsfrModal>
</template>
