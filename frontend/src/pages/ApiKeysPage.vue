<script setup lang="ts">
// "Clés d'API" de la barre latérale : les clés personnelles de la personne connectée. Celles du
// compte de service d'un groupe se gèrent dans la fenêtre du groupe.
import ApiKeysPanel from "@/components/ApiKeysPanel.vue";
</script>

<template>
  <div class="fr-container fr-my-4w">
    <h1>Clés d'API</h1>
    <ApiKeysPanel />
  </div>
</template>
