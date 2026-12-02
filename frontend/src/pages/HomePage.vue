<script setup lang="ts">
import { computed, onMounted } from "vue";

import { useAuth } from "@/composables/useAuth";
import { useServices } from "@/composables/useServices";

const { isAuthenticated, login } = useAuth();
const { services, fetchServices } = useServices();

// DsfrTiles expects `title`, the backend's Service schema returns `name`.
const serviceTiles = computed(() =>
  services.value.map((service) => ({ title: service.name, description: service.description })),
);

onMounted(fetchServices);
</script>

<template>
  <div class="fr-container fr-my-4w">
    <h1>Maboulangerie</h1>
    <p class="fr-text--lead">
      Maboulangerie est un catalogue de services techniques réutilisables : chacun (OCR, etc.)
      peut être consommé indépendamment par d'autres applications, à l'image d'une boulangerie
      qui propose ses spécialités.
    </p>

    <DsfrButton v-if="!isAuthenticated" label="Se connecter" @click="login" />

    <h2 class="fr-mt-6w">Services disponibles</h2>
    <DsfrTiles :tiles="serviceTiles" />
  </div>
</template>
