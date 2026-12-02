<script setup lang="ts">
import { onMounted } from "vue";

import { useAuth } from "@/composables/useAuth";

const { isAuthenticated, userName, loading, fetchProfile, login, logout } = useAuth();

onMounted(fetchProfile);
</script>

<template>
  <DsfrHeader service-title="Maboulangerie" />
  <main class="fr-container fr-my-4w">
    <h1>Maboulangerie</h1>
    <p>Application de gestion de boulangerie.</p>

    <template v-if="!loading">
      <p v-if="isAuthenticated">Connecté(e) en tant que {{ userName }}.</p>
      <DsfrButton v-if="isAuthenticated" label="Se déconnecter" secondary @click="logout" />
      <DsfrButton v-else label="Se connecter" @click="login" />
    </template>
  </main>
  <DsfrFooter />
</template>
