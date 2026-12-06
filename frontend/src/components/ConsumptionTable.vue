<script setup lang="ts">
// La consommation par service ou par tâche, classée de la plus gourmande à la moins gourmande : une
// barre proportionnelle à la part du total (avec le pourcentage écrit), la moyenne par tâche, ce qui
// domine (CPU, RAM ou GPU), la charge CPU et le pic de mémoire typique (utile pour régler les
// limites des pods). Seules les tâches mesurées sont comptées, et la colonne « Mesurées » le dit.
import { computed } from "vue";

import type { EmissionsStats } from "@/composables/useTaskStats";
import {
  UNKNOWN,
  formatBytes,
  formatEmissions,
  formatEnergy,
  formatPercent,
  share,
} from "@/utils/units";

export interface ConsumptionRow {
  key: string;
  label: string;
  // Le nom de la tâche, en code, quand la ligne est une tâche d'un service.
  code?: string;
  // Toutes les tâches de la période (mesurées ou non).
  total: number;
  emissions: EmissionsStats;
}

const props = defineProps<{ rows: ConsumptionRow[]; caption: string; firstColumn: string }>();

const sorted = computed(() =>
  [...props.rows]
    .filter((row) => row.emissions.measured > 0)
    .sort((a, b) => b.emissions.energyKwh - a.emissions.energyKwh),
);
const unmeasured = computed(() => props.rows.length - sorted.value.length);
const grandTotal = computed(() => sorted.value.reduce((sum, row) => sum + row.emissions.energyKwh, 0));

// Le composant qui pèse le plus dans l'énergie de la ligne, quand il en prend plus de la moitié.
function dominant(e: EmissionsStats): string {
  const parts = [
    { name: "CPU", value: e.cpuEnergyKwh },
    { name: "RAM", value: e.ramEnergyKwh },
    { name: "GPU", value: e.gpuEnergyKwh },
  ];
  const sum = parts.reduce((total, part) => total + part.value, 0);
  const top = parts.reduce((best, part) => (part.value > best.value ? part : best));
  return sum > 0 && top.value / sum > 0.5 ? `${top.name} (${Math.round((top.value / sum) * 100)} %)` : UNKNOWN;
}
</script>

<template>
  <div>
    <p v-if="sorted.length === 0" class="fr-text-mention--grey">
      Aucune tâche mesurée sur la période.
    </p>
    <div v-else class="consumption__scroll">
      <table class="consumption__table">
        <caption class="fr-sr-only">{{ caption }}</caption>
        <thead>
          <tr>
            <th scope="col">{{ firstColumn }}</th>
            <th scope="col">Mesurées</th>
            <th scope="col">Énergie totale</th>
            <th scope="col">Moyenne par tâche</th>
            <th scope="col">Domine</th>
            <th scope="col">Charge CPU</th>
            <th scope="col">Pic mémoire (p95)</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in sorted" :key="row.key">
            <th scope="row">
              {{ row.label }}<template v-if="row.code"> · <code>{{ row.code }}</code></template>
            </th>
            <td>
              {{ row.emissions.measured }} / {{ row.total }}
              <span v-if="row.emissions.estimated > 0" class="fr-text--xs fr-text-mention--grey">
                ({{ row.emissions.estimated }} estimée{{ row.emissions.estimated > 1 ? "s" : "" }})
              </span>
            </td>
            <td class="consumption__energy">
              <strong>{{ formatEnergy(row.emissions.energyKwh) }}</strong>
              <span class="fr-text--xs fr-text-mention--grey">
                {{ formatEmissions(row.emissions.emissionsKg) }} ·
                {{ Math.round(share(row.emissions.energyKwh, grandTotal)) }} % du total
              </span>
              <span class="consumption__track" aria-hidden="true">
                <span
                  class="consumption__fill"
                  :style="{ width: `${share(row.emissions.energyKwh, grandTotal)}%` }"
                />
              </span>
            </td>
            <td>
              {{ formatEnergy(row.emissions.averageEnergyKwh) }}
              <span class="fr-text--xs fr-text-mention--grey">
                {{ formatEmissions(row.emissions.averageEmissionsKg) }}
              </span>
            </td>
            <td>{{ dominant(row.emissions) }}</td>
            <td>{{ formatPercent(row.emissions.averageCpuUtilisationPercent) }}</td>
            <td>{{ formatBytes(row.emissions.p95RamPeakBytes) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p v-if="unmeasured > 0" class="fr-text--sm fr-text-mention--grey fr-mt-1w">
      {{ unmeasured }} sans aucune tâche mesurée sur la période (non listé{{ unmeasured > 1 ? "s" : "" }}, et non compté{{
        unmeasured > 1 ? "s" : ""
      }} comme zéro).
    </p>
  </div>
</template>

<style scoped>
.consumption__scroll {
  overflow-x: auto;
}

.consumption__table {
  width: 100%;
  border-collapse: collapse;
}

.consumption__table th,
.consumption__table td {
  padding: 0.5rem;
  border-bottom: 1px solid var(--border-default-grey);
  text-align: left;
  vertical-align: top;
}

.consumption__energy {
  display: flex;
  flex-direction: column;
  gap: 0.125rem;
  min-width: 11rem;
}

.consumption__track {
  display: block;
  height: 0.5rem;
  overflow: hidden;
  border-radius: 0.25rem;
  background: var(--background-alt-grey);
}

.consumption__fill {
  display: block;
  height: 100%;
  background: var(--background-flat-green-emeraude);
}
</style>
