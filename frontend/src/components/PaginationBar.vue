<script setup lang="ts">
// Barre de pagination réutilisable : `page` est indexée à partir de 0, comme l'offset de l'API
// (offset = page * pageSize). Rien n'est affiché s'il n'y a qu'une seule page.
import { computed } from "vue";

const props = defineProps<{ total: number; pageSize: number }>();
const page = defineModel<number>({ default: 0 });

const pages = computed(() =>
  Array.from({ length: Math.ceil(props.total / props.pageSize) }, (_, index) => ({
    label: String(index + 1),
    title: `Page ${index + 1}`,
    href: "#",
  })),
);
</script>

<template>
  <DsfrPagination
    v-if="pages.length > 1"
    v-model:current-page="page"
    :pages="pages"
    class="fr-my-2w"
  />
</template>
