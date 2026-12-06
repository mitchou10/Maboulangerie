<script setup lang="ts">
// Une barre qui se partage en parts (par exemple l'énergie CPU / RAM / GPU). Les parts sont aussi
// écrites en toutes lettres sous la barre : la couleur ne porte jamais seule l'information.
import { computed } from "vue";

import { share } from "@/utils/units";

const props = defineProps<{
  label: string;
  parts: { name: string; value: number; text: string }[];
}>();

const total = computed(() => props.parts.reduce((sum, part) => sum + part.value, 0));
</script>

<template>
  <div>
    <div class="split-bar" role="img" :aria-label="label">
      <span
        v-for="(part, index) in parts"
        :key="part.name"
        :class="`split-bar__part split-bar__part--${index % 3}`"
        :style="{ width: `${share(part.value, total)}%` }"
      />
    </div>
    <ul class="split-bar__legend fr-text--sm">
      <li v-for="(part, index) in parts" :key="part.name">
        <span :class="`split-bar__key split-bar__part--${index % 3}`" aria-hidden="true" />
        {{ part.name }} : <strong>{{ part.text }}</strong>
        ({{ Math.round(share(part.value, total)) }} %)
      </li>
    </ul>
  </div>
</template>

<style scoped>
.split-bar {
  display: flex;
  height: 0.75rem;
  overflow: hidden;
  border-radius: 0.375rem;
  background: var(--background-alt-grey);
}

.split-bar__part--0 {
  background: var(--background-flat-blue-france);
}

.split-bar__part--1 {
  background: var(--background-flat-green-emeraude);
}

.split-bar__part--2 {
  background: var(--background-flat-purple-glycine);
}

.split-bar__legend {
  display: flex;
  flex-wrap: wrap;
  gap: 0.25rem 1.25rem;
  margin: 0.5rem 0 0;
  padding: 0;
  list-style: none;
}

.split-bar__key {
  display: inline-block;
  width: 0.75rem;
  height: 0.75rem;
  margin-right: 0.25rem;
  vertical-align: middle;
}
</style>
