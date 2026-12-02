<script setup lang="ts">
// Modale d'un groupe : sa description, les services que ses membres peuvent utiliser et, si l'on
// peut le gérer (admin du groupe ou admin plateforme), l'ajout/retrait de ses membres. La modale reste montée et seul `opened` change
// (DsfrModal n'appelle showModal() qu'au changement de cette prop) ; le panneau, lui, est remonté
// à chaque ouverture (v-if), donc la liste est toujours rechargée.
import { computed, ref, watch } from "vue";

import type { GroupCardItem } from "@/components/GroupCardGrid.vue";
import GroupMembersPanel from "@/components/GroupMembersPanel.vue";
import ApiKeysPanel from "@/components/ApiKeysPanel.vue";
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
type TabId = "general" | "services" | "members" | "keys";
const tab = ref<TabId>("general");
// Membres et clés d'API : réservés à ceux qui administrent le groupe.
const tabs = computed<{ id: TabId; label: string }[]>(() => [
  { id: "general", label: "Général" },
  { id: "services", label: "Services" },
  ...(props.canManage
    ? [
        { id: "members" as const, label: "Membres" },
        { id: "keys" as const, label: "Clés d'API" },
      ]
    : []),
]);
watch(
  () => props.group?.id,
  () => {
    limitError.value = "";
    tab.value = "general";
  },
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
      <div class="group-modal__tabs" role="tablist" aria-label="Sections du groupe">
        <button
          v-for="item in tabs"
          :key="item.id"
          :id="`group-tab-${item.id}`"
          type="button"
          role="tab"
          class="group-modal__tab"
          :class="{ 'group-modal__tab--active': tab === item.id }"
          :aria-selected="tab === item.id"
          :aria-controls="`group-panel-${item.id}`"
          @click="tab = item.id"
        >
          {{ item.label }}
        </button>
      </div>

      <div
        :id="`group-panel-${tab}`"
        role="tabpanel"
        :aria-labelledby="`group-tab-${tab}`"
        class="group-modal__panel"
      >
        <template v-if="tab === 'general'">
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
            <p v-if="!isAdmin" class="fr-hint-text">
              Seul un administrateur de la plateforme peut la modifier.
            </p>
          </section>

          <p v-if="group.memberRateLimit !== undefined" class="fr-mb-0">
            Votre limite personnelle :
            <strong>{{ group.memberRateLimit === null ? "aucune" : `${group.memberRateLimit} requêtes par minute` }}</strong>
            (la limite du groupe s'applique en plus).
          </p>
        </template>

        <GroupServicesPanel
          v-else-if="tab === 'services'"
          :key="`services-${group.id}`"
          :group-id="group.id"
          :can-edit="isAdmin"
        />

        <GroupMembersPanel v-else-if="tab === 'members'" :key="group.id" :group-id="group.id" />

        <ApiKeysPanel v-else-if="tab === 'keys'" :key="`keys-${group.id}`" :group-id="group.id" />
      </div>
    </template>
  </DsfrModal>
</template>

<style scoped>
.group-modal__tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 0.25rem;
  border-bottom: 1px solid var(--border-default-grey);
}

.group-modal__tab {
  padding: 0.5rem 1rem;
  border: 0;
  border-bottom: 2px solid transparent;
  background: none;
  color: var(--text-default-grey);
  font: inherit;
  cursor: pointer;
}

.group-modal__tab:hover {
  background: var(--background-alt-grey);
}

.group-modal__tab--active {
  border-bottom-color: var(--border-active-blue-france);
  color: var(--text-active-blue-france);
  font-weight: 700;
}

.group-modal__panel {
  padding-top: 1.5rem;
}
</style>
