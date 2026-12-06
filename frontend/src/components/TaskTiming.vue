<script setup lang="ts">
// L'attente et l'exécution d'une tâche, séparées : « Attente » va de la création au vrai démarrage dans
// un worker, « Exécution » du démarrage à la fin. Tant que la tâche avance, le temps écoulé défile
// dans le navigateur (une horloge locale entre deux lectures du serveur, pas une requête par
// seconde). Une tâche en attente dit sa place dans la file (« environ » : c'est une approximation) et,
// quand le backend sait, le temps restant en fourchette, jamais en promesse.
import { computed } from "vue";

import { useNow } from "@/composables/useNow";
import { type TaskDetail, isActive } from "@/composables/useTasks";
import { NO_DURATION, formatDuration, formatRange } from "@/utils/duration";

const props = defineProps<{ task: TaskDetail }>();

const active = computed(() => isActive(props.task));
const now = useNow(() => active.value);

// Le temps écoulé depuis une date, jamais négatif (l'horloge du navigateur peut avancer ou retarder
// un peu sur celle du serveur).
const since = (iso: string | null) =>
  iso ? Math.max(0, (now.value - new Date(iso).getTime()) / 1000) : null;

const wait = computed(() =>
  props.task.status === "pending" ? since(props.task.createdAt) : props.task.waitSeconds,
);
const run = computed(() =>
  props.task.status === "running" ? since(props.task.startedAt) : props.task.runSeconds,
);

const ordinal = (n: number) => (n === 1 ? "1ʳᵉ" : `${n}ᵉ`);
const position = computed(() => {
  const queue = props.task.queue;
  if (props.task.status !== "pending" || !queue?.position || !queue.length) return null;
  return queue.position === 1
    ? `La prochaine du service (1ʳᵉ sur ${queue.length}).`
    : `Environ la ${ordinal(queue.position)} sur ${queue.length} dans la file du service.`;
});

const range = computed(() =>
  formatRange(props.task.queue?.etaLowSeconds, props.task.queue?.etaHighSeconds),
);

// Ce que la région vocale annonce : l'état et la place, jamais les secondes qui défilent.
const announcement = computed(() => {
  const labels = {
    pending: "La tâche est en attente",
    running: "La tâche est en cours",
    succeeded: "La tâche est terminée",
    failed: "La tâche a échoué",
  };
  return [labels[props.task.status], position.value].filter(Boolean).join(". ");
});
</script>

<template>
  <section class="fr-mb-3w" aria-labelledby="task-timing-title">
    <h2 id="task-timing-title" class="fr-h6">Attente et exécution</h2>

    <dl class="task-timing__facts">
      <div>
        <dt>Attente</dt>
        <dd>{{ formatDuration(wait) }}</dd>
        <dd class="task-timing__hint">De la création au vrai démarrage dans un worker.</dd>
      </div>
      <div>
        <dt>Exécution</dt>
        <dd>{{ run === null ? NO_DURATION : formatDuration(run) }}</dd>
        <dd class="task-timing__hint">Du démarrage à la fin du traitement.</dd>
      </div>
    </dl>

    <p v-if="position" class="fr-mb-1w">{{ position }}</p>

    <template v-if="active && task.queue">
      <p v-if="task.queue.longerThanUsual" class="fr-mb-0">
        <DsfrBadge label="Plus long que d'habitude" type="warning" small no-icon />
        <span class="fr-text--sm fr-text-mention--grey fr-ml-1w">
          Cette tâche dure déjà plus que 95 % des tâches de son type : pas d'estimation.
        </span>
      </p>
      <p v-else-if="range" class="fr-mb-0">
        Temps restant : <strong>{{ range }}</strong>
        <span class="fr-text--sm fr-text-mention--grey">
          (estimation d'après les tâches précédentes de ce type, pas une promesse)
        </span>
      </p>
      <p v-else class="fr-text--sm fr-text-mention--grey fr-mb-0">
        Estimation indisponible : l'historique de ce type de tâche est trop court, ou aucun worker
        n'est actif.
      </p>
    </template>

    <p class="fr-sr-only" aria-live="polite" role="status">{{ announcement }}</p>
  </section>
</template>

<style scoped>
.task-timing__facts {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr));
  gap: 0.75rem;
  margin: 0 0 1rem;
  padding: 0;
}

.task-timing__facts div,
.task-timing__facts dt,
.task-timing__facts dd {
  margin: 0;
  padding: 0;
}

.task-timing__facts dt {
  color: var(--text-mention-grey);
  font-size: 0.8125rem;
}

.task-timing__facts dd:not(.task-timing__hint) {
  font-size: 1.25rem;
  font-weight: 700;
}

.task-timing__hint {
  color: var(--text-mention-grey);
  font-size: 0.75rem;
}
</style>
