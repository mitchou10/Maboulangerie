<script setup lang="ts">
// Le bloc « Consommation » d'une tâche : énergie, CO₂e, durée mesurée, estimée ou mesurée, répartition
// CPU / RAM / GPU, charge CPU, pic de mémoire. Une tâche sans mesure est « Non mesurée », jamais 0 ;
// un composant que le worker n'a pas mesuré (pas de GPU) est masqué.
import { computed } from "vue";

import EmissionsNote from "@/components/EmissionsNote.vue";
import SplitBar from "@/components/SplitBar.vue";
import { isActive, type TaskDetail } from "@/composables/useTasks";
import { formatDuration } from "@/composables/useTaskStats";
import { UNKNOWN, formatBytes, formatEmissions, formatEnergy, formatPercent } from "@/utils/units";

const props = defineProps<{ task: TaskDetail }>();

const emissions = computed(() => props.task.emissions);

const parts = computed(() => {
  const e = emissions.value;
  if (!e) return [];
  return [
    { name: "CPU", value: e.cpuEnergyKwh },
    { name: "RAM", value: e.ramEnergyKwh },
    { name: "GPU", value: e.gpuEnergyKwh },
  ]
    .filter((part): part is { name: string; value: number } => part.value !== null)
    .map((part) => ({ ...part, text: formatEnergy(part.value) }));
});
</script>

<template>
  <section class="fr-mb-3w">
    <h2 class="fr-h6">Consommation</h2>

    <p v-if="!emissions" class="fr-mb-0">
      <DsfrBadge
        :label="isActive(task) ? 'En cours' : 'Non mesurée'"
        :type="isActive(task) ? 'info' : undefined"
        small
        no-icon
      />
      <span class="fr-text--sm fr-text-mention--grey fr-ml-1w">
        {{
          isActive(task)
            ? "La consommation est connue quand la tâche est terminée."
            : "Le worker n'a pas envoyé de mesure pour cette tâche."
        }}
      </span>
    </p>

    <template v-else>
      <p class="fr-mb-1w">
        <DsfrBadge
          :label="emissions.estimated === null ? 'Nature inconnue' : emissions.estimated ? 'Estimée' : 'Mesurée'"
          :type="emissions.estimated === false ? 'success' : 'info'"
          small
          no-icon
        />
      </p>
      <dl class="task-consumption__facts">
        <div>
          <dt>Énergie</dt>
          <dd>{{ formatEnergy(emissions.energyKwh) }}</dd>
        </div>
        <div>
          <dt>Émissions</dt>
          <dd>{{ formatEmissions(emissions.emissionsKg) }}</dd>
        </div>
        <div>
          <dt>Durée mesurée</dt>
          <dd>{{ emissions.durationSeconds === null ? UNKNOWN : formatDuration(emissions.durationSeconds) }}</dd>
        </div>
        <div v-if="emissions.cpuUtilisationPercent !== null">
          <dt>Charge CPU moyenne</dt>
          <dd>{{ formatPercent(emissions.cpuUtilisationPercent) }}</dd>
        </div>
        <div v-if="emissions.ramPeakBytes !== null">
          <dt>Pic de mémoire</dt>
          <dd>{{ formatBytes(emissions.ramPeakBytes) }}</dd>
        </div>
        <div v-if="emissions.countryIsoCode">
          <dt>Mix électrique</dt>
          <dd>{{ emissions.countryIsoCode }}</dd>
        </div>
      </dl>

      <SplitBar
        v-if="parts.length > 0"
        label="Répartition de l'énergie entre CPU, RAM et GPU"
        :parts="parts"
      />
    </template>

    <p class="fr-text--sm fr-mt-1w fr-mb-0">
      Exécutée par :
      <code v-if="task.workerInstance">{{ task.workerInstance }}</code>
      <span v-else class="fr-text-mention--grey">Non renseigné</span>
    </p>

    <EmissionsNote />
  </section>
</template>

<style scoped>
.task-consumption__facts {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(9rem, 1fr));
  gap: 0.75rem;
  margin: 0 0 1rem;
  padding: 0;
}

.task-consumption__facts div,
.task-consumption__facts dt,
.task-consumption__facts dd {
  margin: 0;
  padding: 0;
}

.task-consumption__facts dt {
  color: var(--text-mention-grey);
  font-size: 0.8125rem;
}

.task-consumption__facts dd {
  margin: 0;
  font-size: 1.25rem;
  font-weight: 700;
}
</style>
