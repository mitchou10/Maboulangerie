<script setup lang="ts">
// Ce qu'un service prend en entrée et rend en sortie, en JSON Schema (déclaré par ses workers).
defineProps<{
  inputSchema: Record<string, unknown> | null;
  outputSchema: Record<string, unknown> | null;
}>();
</script>

<template>
  <section class="service-contract">
    <h2 class="fr-h6">Contrat</h2>
    <p v-if="!inputSchema && !outputSchema" class="fr-text-mention--grey">
      Aucun schéma déclaré par les workers de ce service.
    </p>
    <template v-else>
      <details v-for="[title, schema] in [['Entrée', inputSchema], ['Sortie', outputSchema]] as const" :key="title">
        <summary>
          {{ title }}
          <span v-if="!schema" class="fr-text-mention--grey">— non déclarée</span>
        </summary>
        <pre v-if="schema" class="service-contract__schema">{{ JSON.stringify(schema, null, 2) }}</pre>
      </details>
    </template>
  </section>
</template>

<style scoped>
.service-contract__schema {
  max-height: 16rem;
  margin: 0.5rem 0;
  padding: 0.75rem;
  overflow: auto;
  border-radius: 0.5rem;
  background: var(--background-alt-grey);
  font-size: 0.8125rem;
}
</style>
