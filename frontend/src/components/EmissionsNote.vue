<script setup lang="ts">
// Ce que la consommation affichée veut dire, et ne veut pas dire. À mettre à côté de tout chiffre
// d'énergie ou de CO₂ : ce sont des ordres de grandeur, pas une comptabilité carbone.
</script>

<template>
  <details class="emissions-note fr-text--sm">
    <summary>Que mesure-t-on exactement ?</summary>
    <ul class="fr-mb-0">
      <li>
        L'énergie du <strong>processus de la tâche</strong>, du début à la fin du traitement : pas le
        worker au repos, ni le réseau, ni Redis ou le stockage.
      </li>
      <li>
        En conteneur, la puissance du processeur est le plus souvent <strong>estimée</strong> (sa
        puissance nominale × sa charge) faute de compteur lisible ; la mémoire est toujours modélisée.
        Une valeur « mesurée » est lue sur un compteur du processeur.
      </li>
      <li>
        Une inférence <strong>distante</strong> (par exemple un modèle appelé via une API) n'est pas
        comptée : ce qui se passe chez le fournisseur n'est pas vu.
      </li>
      <li>
        Le CO₂e vient de l'énergie et de l'intensité carbone de l'électricité d'un pays : ce sont des
        <strong>ordres de grandeur</strong>, utiles pour comparer des tâches et suivre un
        changement, pas une valeur certifiée.
      </li>
      <li>Les tâches sans mesure sont laissées de côté, jamais comptées comme zéro.</li>
    </ul>
  </details>
</template>

<style scoped>
.emissions-note {
  margin-top: 0.75rem;
}
</style>
