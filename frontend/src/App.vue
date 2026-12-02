<script setup lang="ts">
import { onMounted } from "vue";
import { RouterView } from "vue-router";

import AppSidebar from "@/components/AppSidebar.vue";
import { useAuth } from "@/composables/useAuth";
import { useBackendStatus } from "@/composables/useBackendStatus";

const { isAuthenticated, loading } = useAuth();
const { checked, healthy, version: backendVersion, check: checkBackendStatus } = useBackendStatus();

const appVersion = __APP_VERSION__;

onMounted(checkBackendStatus);
</script>

<template>
  <div class="app-shell">
    <DsfrHeader service-title="Maboulangerie" />
    <div class="app-body">
      <AppSidebar v-if="!loading && isAuthenticated" />
      <main class="app-body__content">
        <RouterView />
      </main>
    </div>
    <!-- ecosystem-links="[]" : liens de démo vers d'autres sites gouv, sans rapport avec
         Maboulangerie - les mentions obligatoires (accessibilité, légal...) restent. -->
    <DsfrFooter :ecosystem-links="[]">
      <template #description>
        <span class="version-status">
          Maboulangerie v{{ appVersion }} · API v{{ backendVersion ?? "?" }}
          <span
            v-if="checked"
            class="status-dot"
            :class="healthy ? 'status-dot--success' : 'status-dot--error'"
            :title="healthy ? 'Backend opérationnel' : 'Backend indisponible'"
          />
        </span>
      </template>
    </DsfrFooter>
  </div>
</template>

<style scoped>
/* Pied de page toujours ancré en bas de l'écran (jamais juste après un contenu court) : sans
   cette hauteur minimale, changer de page faisait visuellement "remonter" le footer. */
.app-shell {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
}

.app-body {
  display: flex;
  align-items: stretch;
  flex: 1;
}

.app-body__content {
  flex: 1;
  min-width: 0;
}

.version-status {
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
