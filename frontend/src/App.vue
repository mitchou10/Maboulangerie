<script setup lang="ts">
import { RouterView } from "vue-router";

import AppSidebar from "@/components/AppSidebar.vue";
import { useAuth } from "@/composables/useAuth";

const { isAuthenticated, loading } = useAuth();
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
  </div>
</template>

<style scoped>
/* Le contenu occupe toute la hauteur de l'écran, même quand la page est courte. */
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
</style>

<style>
/* Layout pleine largeur (barre latérale) : le header n'est plus centré dans le conteneur DSFR,
   le logo République Française se colle à gauche de l'écran. */
.fr-header > .fr-header__body > .fr-container {
  max-width: none;
  margin-left: 0;
  margin-right: 0;
}
</style>
