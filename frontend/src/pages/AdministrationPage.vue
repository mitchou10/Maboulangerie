<script setup lang="ts">
// Administration globale : réservée à l'admin plateforme (voir le router guard). Chaque aspect
// (Groupes, Services, Clés de worker, et d'autres à venir) est un onglet - une vraie route, pas un simple état local, pour
// pouvoir s'y lier et revenir dessus après un rechargement.
import { RouterLink, RouterView, useRoute } from "vue-router";

interface AdministrationTab {
  to: { name: string };
  label: string;
}

const tabs: AdministrationTab[] = [
  { to: { name: "administration-groups" }, label: "Groupes" },
  { to: { name: "administration-services" }, label: "Services" },
  { to: { name: "administration-keys" }, label: "Clés de worker" },
];

const route = useRoute();
</script>

<template>
  <div class="fr-container fr-my-4w">
    <h1>Administration</h1>

    <div class="fr-tabs">
      <ul class="fr-tabs__list" role="tablist" aria-label="Sections de l'administration">
        <li v-for="tab in tabs" :key="tab.label" role="presentation">
          <RouterLink
            :to="tab.to"
            class="fr-tabs__tab"
            role="tab"
            :aria-selected="route.name === tab.to.name"
          >
            {{ tab.label }}
          </RouterLink>
        </li>
      </ul>
      <div class="fr-tabs__panel fr-tabs__panel--selected" role="tabpanel" tabindex="0">
        <RouterView />
      </div>
    </div>
  </div>
</template>
