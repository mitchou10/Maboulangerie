<script setup lang="ts">
// L'état de la file d'un service, en texte : combien de tâches attendent et tournent, combien de
// workers répondent, depuis quand attend la plus ancienne. Un service dont des tâches attendent sans
// aucun worker, ou dont des tâches sont probablement bloquées, le dit en toutes lettres : la
// couleur ne porte jamais seule l'information.
import { computed } from "vue";

import { type QueueState, hasNoWorker } from "@/composables/useQueues";
import { formatRough } from "@/utils/duration";

const props = defineProps<{ queue: QueueState | undefined }>();

const noWorker = computed(() => (props.queue ? hasNoWorker(props.queue) : false));
const plural = (n: number, word: string) => `${n} ${word}${n > 1 ? "s" : ""}`;
</script>

<template>
  <div v-if="queue" class="queue-status">
    <ul class="queue-status__badges">
      <li>
        <span class="fr-badge fr-badge--sm fr-badge--no-icon" :class="queue.pending > 0 ? 'fr-badge--warning' : ''">
          {{ queue.pending }} en attente
        </span>
      </li>
      <li>
        <span class="fr-badge fr-badge--sm fr-badge--no-icon" :class="queue.running > 0 ? 'fr-badge--info' : ''">
          {{ queue.running }} en cours
        </span>
      </li>
      <li>
        <span
          class="fr-badge fr-badge--sm fr-badge--no-icon"
          :class="queue.workers > 0 ? 'fr-badge--success' : 'fr-badge--error'"
        >
          {{ plural(queue.workers, "worker") }} actif{{ queue.workers > 1 ? "s" : "" }}
        </span>
      </li>
    </ul>

    <p v-if="queue.oldestPendingAgeSeconds !== null" class="fr-text--xs fr-text-mention--grey fr-mb-0">
      La plus ancienne attend depuis {{ formatRough(queue.oldestPendingAgeSeconds) }}.
    </p>
    <p v-if="queue.workers > 0" class="fr-text--xs fr-text-mention--grey fr-mb-0">
      {{ plural(queue.concurrency, "tâche") }} à la fois au plus.
    </p>

    <p v-if="noWorker" class="queue-status__warning fr-text--sm fr-mb-0" role="alert">
      <span class="fr-icon-warning-fill" aria-hidden="true" />
      <strong>Aucun worker actif.</strong>
      Des tâches attendent et rien ne se passera tant qu'un worker n'est pas démarré.
    </p>
    <p v-if="queue.stalled && !noWorker" class="queue-status__warning fr-text--sm fr-mb-0">
      <span class="fr-icon-warning-fill" aria-hidden="true" />
      <strong>Probablement bloquée.</strong>
      <template v-if="queue.stalledRunning > 0">
        {{ plural(queue.stalledRunning, "tâche") }} tourne{{ queue.stalledRunning > 1 ? "nt" : "" }}
        depuis bien plus longtemps que d'habitude : le worker a peut-être été arrêté en cours de route.
      </template>
      <template v-else>Des tâches attendent depuis longtemps.</template>
    </p>
    <p v-else-if="queue.stalled && noWorker && queue.stalledRunning > 0" class="queue-status__warning fr-text--sm fr-mb-0">
      <span class="fr-icon-warning-fill" aria-hidden="true" />
      {{ plural(queue.stalledRunning, "tâche") }} en cours depuis bien plus longtemps que d'habitude.
    </p>
  </div>
</template>

<style scoped>
.queue-status {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
}

.queue-status__badges {
  display: flex;
  flex-wrap: wrap;
  gap: 0.375rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.queue-status__badges li {
  padding: 0;
}

.queue-status__warning {
  padding: 0.5rem 0.75rem;
  border-left: 4px solid var(--border-plain-warning);
  background: var(--background-contrast-warning);
}
</style>
