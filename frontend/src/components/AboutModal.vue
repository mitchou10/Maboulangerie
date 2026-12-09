<script setup lang="ts">
// "À propos" : versions du frontend et de l'API, et état du backend. Remplace l'ancien pied de
// page, trop volumineux pour ce qu'il affichait. L'état est relu à chaque ouverture : la modale
// reste montée et seul `opened` change (voir GroupMembersModal).
import { watch } from "vue";

import { useBackendStatus } from "@/composables/useBackendStatus";

const props = defineProps<{ opened: boolean }>();
const emit = defineEmits<{ close: [] }>();

const { checked, healthy, version: backendVersion, check } = useBackendStatus();
const appVersion = __APP_VERSION__;

watch(
  () => props.opened,
  (opened) => {
    if (opened) check();
  },
);
</script>

<template>
  <DsfrModal :opened="opened" title="À propos" close-button-label="Fermer" @close="emit('close')">
    <dl class="about__list">
      <dt>Application</dt>
      <dd>Maboulangerie v{{ appVersion }}</dd>
      <dt>API</dt>
      <dd>v{{ backendVersion ?? "?" }}</dd>
      <dt>État du backend</dt>
      <dd class="about__status">
        <template v-if="checked">
          <span
            class="status-dot"
            :class="healthy ? 'status-dot--success' : 'status-dot--error'"
            aria-hidden="true"
          />
          {{ healthy ? "Opérationnel" : "Indisponible" }}
        </template>
        <template v-else>Vérification…</template>
      </dd>
    </dl>
  </DsfrModal>
</template>

<style scoped>
.about__list {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: 0.5rem 1.5rem;
  margin: 0;
}

.about__list dt {
  font-weight: 600;
}

.about__list dd {
  margin: 0;
}

.about__status {
  display: inline-flex;
  align-items: center;
  gap: 0.375rem;
}

.status-dot {
  display: inline-block;
  width: 0.625rem;
  height: 0.625rem;
  border-radius: 50%;
  flex-shrink: 0;
}

.status-dot--success {
  background-color: var(--background-flat-success, #18753c);
}

.status-dot--error {
  background-color: var(--background-flat-error, #ce0500);
}
</style>
