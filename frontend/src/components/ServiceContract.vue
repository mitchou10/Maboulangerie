<script setup lang="ts">
// Les tâches d'un service et leur contrat (JSON Schema), tels que ses workers les ont déclarés :
// ce qu'une tâche prend en entrée (`input`), en paramètres (`params`) et rend (sortie).
import type { TaskDefinition } from "@/composables/useAdminServices";

defineProps<{ tasks: TaskDefinition[] }>();

const parts = (task: TaskDefinition) =>
  [
    ["Entrée", task.inputSchema],
    ["Paramètres", task.paramsSchema],
    ["Sortie", task.outputSchema],
  ] as const;
</script>

<template>
  <section class="service-contract">
    <h2 class="fr-h6">Tâches</h2>
    <p v-if="tasks.length === 0" class="fr-text-mention--grey">
      Aucune tâche déclarée par les workers de ce service.
    </p>
    <div v-for="task in tasks" :key="task.name" class="service-contract__task">
      <h3 class="fr-text--lg fr-mb-1v">
        <code>{{ task.name }}</code>
      </h3>
      <p v-if="task.description" class="fr-text--sm fr-text-mention--grey fr-mb-1w">
        {{ task.description }}
      </p>
      <details v-for="[title, schema] in parts(task)" :key="title">
        <summary>
          {{ title }}
          <span v-if="!schema" class="fr-text-mention--grey">— non déclarée</span>
        </summary>
        <pre v-if="schema" class="service-contract__schema">{{ JSON.stringify(schema, null, 2) }}</pre>
      </details>
    </div>
  </section>
</template>

<style scoped>
.service-contract__task {
  margin-bottom: 1rem;
}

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
