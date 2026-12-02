<script setup lang="ts">
// Les tâches d'un service et leur contrat (JSON Schema), tels que ses workers les ont déclarés :
// ce qu'une tâche prend en entrée (`input`), en paramètres (`params`) et rend (sortie).
import { computed, ref, watch } from "vue";

import PaginationBar from "@/components/PaginationBar.vue";
import { taskCurl } from "@/utils/taskExample";
import type { TaskDefinition } from "@/composables/useAdminServices";

const PAGE_SIZE = 4;
const props = defineProps<{ tasks: TaskDefinition[]; serviceId?: string }>();

// Paginée côté client : les tâches déclarées arrivent déjà avec le service.
const page = ref(0);
const shown = computed(() =>
  props.tasks.slice(page.value * PAGE_SIZE, (page.value + 1) * PAGE_SIZE),
);
watch(
  () => props.tasks.length,
  () => (page.value = 0),
);

const parts = (task: TaskDefinition) =>
  [
    ["Entrée", task.inputSchema],
    ["Paramètres", task.paramsSchema],
    ["Sortie", task.outputSchema],
  ] as const;

const curl = (task: TaskDefinition) =>
  taskCurl(
    window.location.origin,
    props.serviceId ?? "<ID_DU_SERVICE>",
    task.name,
    task.inputSchema,
    task.paramsSchema,
  );

const copy = (text: string) => navigator.clipboard?.writeText(text);
</script>

<template>
  <section class="service-contract">
    <h2 class="fr-h6">Tâches disponibles ({{ tasks.length }})</h2>
    <p v-if="tasks.length === 0" class="fr-text-mention--grey">
      Aucune tâche déclarée par les workers de ce service.
    </p>
    <div class="fr-grid-row fr-grid-row--gutters">
      <div v-for="task in shown" :key="task.name" class="fr-col-12 fr-col-md-6">
        <div class="fr-card service-contract__card">
          <div class="fr-card__body">
            <div class="fr-card__content">
              <h3 class="fr-card__title">
                <code>{{ task.name }}</code>
              </h3>
              <p v-if="task.description" class="fr-card__desc">
                {{ task.description }}
              </p>
              <div class="fr-card__desc">
                <details v-for="[title, schema] in parts(task)" :key="title">
                  <summary>
                    {{ title }}
                    <span v-if="!schema" class="fr-text-mention--grey"
                      >— non déclarée</span
                    >
                  </summary>
                  <pre v-if="schema" class="service-contract__schema">{{
                    JSON.stringify(schema, null, 2)
                  }}</pre>
                </details>
                <details class="service-contract__curl">
                  <summary>Exemple curl</summary>
                  <pre class="service-contract__schema">{{ curl(task) }}</pre>
                  <button
                    type="button"
                    class="fr-btn fr-btn--sm fr-btn--tertiary"
                    @click="copy(curl(task))"
                  >
                    Copier
                  </button>
                </details>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
    <PaginationBar
      v-model="page"
      :total="tasks.length"
      :page-size="PAGE_SIZE"
    />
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
