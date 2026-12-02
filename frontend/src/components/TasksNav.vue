<script setup lang="ts">
// Les deux vues des tâches : le tableau de bord, et la liste en cards.
import { RouterLink } from "vue-router";
</script>

<template>
  <nav class="tasks-nav" aria-label="Vues des tâches">
    <RouterLink :to="{ name: 'tasks-dashboard' }" class="tasks-nav__item" active-class="tasks-nav__item--active">
      Tableau de bord
    </RouterLink>
    <RouterLink :to="{ name: 'tasks' }" class="tasks-nav__item" active-class="tasks-nav__item--active">
      Liste
    </RouterLink>
  </nav>
</template>

<style scoped>
.tasks-nav {
  display: flex;
  gap: 0.25rem;
  margin-bottom: 1.5rem;
  border-bottom: 1px solid var(--border-default-grey);
}

.tasks-nav__item {
  padding: 0.5rem 1rem;
  border-bottom: 2px solid transparent;
  background-image: none;
  color: var(--text-default-grey);
}

.tasks-nav__item--active {
  border-bottom-color: var(--border-active-blue-france);
  color: var(--text-active-blue-france);
  font-weight: 700;
}
</style>
