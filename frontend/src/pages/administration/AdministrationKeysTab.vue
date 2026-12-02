<script setup lang="ts">
// Onglet "Clés de worker" de l'administration : les clés avec lesquelles les workers s'enregistrent
// et envoient leur heartbeat (voir WorkerKeysPanel).
import WorkerKeysPanel from "@/components/WorkerKeysPanel.vue";
</script>

<template>
  <div>
    <p class="fr-text-mention--grey">
      Un worker présente une clé pour s'enregistrer (le service est créé à la première fois) puis
      pour signaler qu'il est vivant. Une clé peut être limitée à un service. Elle est valable 1 heure
      par défaut : passé ce délai elle ne permet plus d'enregistrer de nouvelle instance, mais les
      instances déjà enregistrées continuent d'envoyer leur heartbeat (seule la révocation les coupe).
    </p>
    <WorkerKeysPanel />
  </div>
</template>
