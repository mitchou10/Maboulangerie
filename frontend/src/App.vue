<script setup lang="ts">
import { computed, onMounted } from "vue";

import { useAuth } from "@/composables/useAuth";
import { useBackendStatus } from "@/composables/useBackendStatus";
import { useServices } from "@/composables/useServices";

const { isAuthenticated, userName, loading, fetchProfile, login, logout } = useAuth();
const { checked, healthy, version: backendVersion, check: checkBackendStatus } = useBackendStatus();
const { services, fetchServices } = useServices();

const appVersion = __APP_VERSION__;

// DsfrTiles expects `title`, the backend's Service schema returns `name`.
const serviceTiles = computed(() =>
  services.value.map((service) => ({ title: service.name, description: service.description })),
);

onMounted(() => {
  fetchProfile();
  checkBackendStatus();
  fetchServices();
});
</script>

<template>
  <DsfrHeader service-title="Maboulangerie" />
  <main class="fr-container fr-my-4w">
    <h1>Maboulangerie</h1>
    <p class="fr-text--lead">
      Maboulangerie est un catalogue de services techniques réutilisables : chacun (OCR, etc.)
      peut être consommé indépendamment par d'autres applications, à l'image d'une boulangerie
      qui propose ses spécialités.
    </p>

    <template v-if="!loading">
      <p v-if="isAuthenticated">Connecté(e) en tant que {{ userName }}.</p>
      <DsfrButton v-if="isAuthenticated" label="Se déconnecter" secondary @click="logout" />
      <DsfrButton v-else label="Se connecter" @click="login" />
    </template>

    <h2 class="fr-mt-6w">Services disponibles</h2>
    <DsfrTiles :tiles="serviceTiles" />
  </main>
  <DsfrFooter>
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
</template>

<style scoped>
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
