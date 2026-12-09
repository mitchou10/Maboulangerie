<script setup lang="ts">
// Un bloc de code à copier, pour les pages de tutoriel. `label` dit de quoi il s'agit
// (« Python », « Shell »...), il est lu par les lecteurs d'écran.
defineProps<{ code: string; label?: string }>();
</script>

<template>
  <figure class="code-block">
    <figcaption v-if="label" class="code-block__label">{{ label }}</figcaption>
    <pre tabindex="0"><code>{{ code }}</code></pre>
  </figure>
</template>

<style scoped>
.code-block {
  margin: 0.75rem 0 1.25rem;
}

.code-block__label {
  font-size: 0.75rem;
  font-weight: 600;
  text-transform: uppercase;
  color: var(--text-mention-grey);
  margin-bottom: 0.25rem;
}

pre {
  margin: 0;
  padding: 0.875rem 1rem;
  overflow-x: auto;
  background: var(--background-alt-grey);
  border: 1px solid var(--border-default-grey);
  border-radius: 0.375rem;
  font-size: 0.8125rem;
  line-height: 1.5;
}

code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  white-space: pre;
}
</style>
