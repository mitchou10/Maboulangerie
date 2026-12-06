<script setup lang="ts">
// L'attente et l'exécution de chaque tâche, côte à côte : moyenne, p95 et max de chacune, et une barre
// empilée qui montre d'un coup d'œil si c'est la file (attente) ou le calcul (exécution) qui
// ralentit. La barre compare les moyennes ; les parts sont aussi écrites. L'attente est celle de
// toutes les tâches qui ont démarré, l'exécution celle des tâches réussies.
import { computed } from "vue";

import { NO_DURATION, formatDuration } from "@/utils/duration";
import { share } from "@/utils/units";

export interface WaitRunRow {
  key: string;
  label: string;
  code?: string;
  averageWaitSeconds: number | null;
  p95WaitSeconds: number | null;
  maxWaitSeconds: number | null;
  averageRunSeconds: number | null;
  p95RunSeconds: number | null;
  maxRunSeconds: number | null;
}

const props = defineProps<{ rows: WaitRunRow[]; caption: string; firstColumn: string }>();

// Les lignes qui ont au moins une des deux durées, celles où l'attente pèse le plus d'abord.
const shown = computed(() =>
  props.rows
    .filter((r) => r.averageWaitSeconds !== null || r.averageRunSeconds !== null)
    .sort((a, b) => (b.averageWaitSeconds ?? 0) - (a.averageWaitSeconds ?? 0)),
);

function parts(row: WaitRunRow) {
  const wait = row.averageWaitSeconds ?? 0;
  const run = row.averageRunSeconds ?? 0;
  return { wait: share(wait, wait + run), run: share(run, wait + run), known: wait + run > 0 };
}

// Ce qui ralentit : la file, le calcul, ou rien de net.
function verdict(row: WaitRunRow): string {
  const p = parts(row);
  if (!p.known) return NO_DURATION;
  if (p.wait >= 60) return `Surtout de l'attente (${Math.round(p.wait)} %)`;
  if (p.run >= 60) return `Surtout de l'exécution (${Math.round(p.run)} %)`;
  return `Attente ${Math.round(p.wait)} % · exécution ${Math.round(p.run)} %`;
}
</script>

<template>
  <div>
    <p v-if="shown.length === 0" class="fr-text-mention--grey">Aucune tâche démarrée sur la période.</p>
    <div v-else class="waitrun__scroll">
      <table class="waitrun__table">
        <caption class="fr-sr-only">{{ caption }}</caption>
        <thead>
          <tr>
            <th scope="col" rowspan="2">{{ firstColumn }}</th>
            <th scope="colgroup" colspan="3">Attente (avant le démarrage)</th>
            <th scope="colgroup" colspan="3">Exécution (dans le worker)</th>
            <th scope="col" rowspan="2">Ce qui ralentit (moyennes)</th>
          </tr>
          <tr>
            <th scope="col">Moyenne</th>
            <th scope="col">p95</th>
            <th scope="col">Max</th>
            <th scope="col">Moyenne</th>
            <th scope="col">p95</th>
            <th scope="col">Max</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in shown" :key="row.key">
            <th scope="row">
              {{ row.label }}<template v-if="row.code"> · <code>{{ row.code }}</code></template>
            </th>
            <td>{{ formatDuration(row.averageWaitSeconds) }}</td>
            <td>{{ formatDuration(row.p95WaitSeconds) }}</td>
            <td>{{ formatDuration(row.maxWaitSeconds) }}</td>
            <td>{{ formatDuration(row.averageRunSeconds) }}</td>
            <td>{{ formatDuration(row.p95RunSeconds) }}</td>
            <td>{{ formatDuration(row.maxRunSeconds) }}</td>
            <td class="waitrun__split">
              <span class="waitrun__track" role="img" :aria-label="verdict(row)">
                <span class="waitrun__wait" :style="{ width: `${parts(row).wait}%` }" />
                <span class="waitrun__run" :style="{ width: `${parts(row).run}%` }" />
              </span>
              <span class="fr-text--xs">{{ verdict(row) }}</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <p class="fr-text--xs fr-text-mention--grey fr-mt-1w">
      <span class="waitrun__key waitrun__wait" /> attente
      <span class="waitrun__key waitrun__run" /> exécution
    </p>
  </div>
</template>

<style scoped>
.waitrun__scroll {
  overflow-x: auto;
}

.waitrun__table {
  width: 100%;
  border-collapse: collapse;
}

.waitrun__table th,
.waitrun__table td {
  padding: 0.5rem;
  border-bottom: 1px solid var(--border-default-grey);
  text-align: left;
  vertical-align: top;
}

.waitrun__split {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  min-width: 12rem;
}

.waitrun__track {
  display: flex;
  height: 0.625rem;
  overflow: hidden;
  border-radius: 0.3125rem;
  background: var(--background-alt-grey);
}

.waitrun__wait {
  background: var(--background-flat-warning);
}

.waitrun__run {
  background: var(--background-flat-blue-france);
}

.waitrun__key {
  display: inline-block;
  width: 0.75rem;
  height: 0.75rem;
  margin: 0 0.25rem 0 0.75rem;
  vertical-align: middle;
}
</style>
