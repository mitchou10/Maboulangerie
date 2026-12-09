<script setup lang="ts">
// "Mon profil" : ce que la plateforme sait de la personne connectée, et rien d'autre - son
// identité, ses rôles (Keycloak, puis ceux de la plateforme) et ses groupes (Keycloak, puis ceux
// de Maboulangerie, avec son rôle dans chacun). Lecture seule.
import { computed, onMounted } from "vue";

import { useAuth } from "@/composables/useAuth";
import { useGroups } from "@/composables/useGroups";

const { profile, isAdmin } = useAuth();
const { myGroups, loading: groupsLoading, fetchMine } = useGroups();

const fullName = computed(() =>
  [profile.value?.firstName, profile.value?.lastName].filter(Boolean).join(" "),
);

onMounted(() => fetchMine(0));
</script>

<template>
  <div v-if="profile" class="fr-container fr-my-4w">
    <h1>Mon profil</h1>

    <section aria-labelledby="profile-identity">
      <h2 id="profile-identity" class="fr-h4">Informations</h2>
      <dl class="profile__list">
        <dt>Nom</dt>
        <dd>{{ fullName || "Non renseigné" }}</dd>
        <dt>E-mail</dt>
        <dd>
          {{ profile.email || "Non renseigné" }}
          <DsfrBadge
            v-if="profile.email"
            :label="profile.emailVerified ? 'Vérifié' : 'Non vérifié'"
            :type="profile.emailVerified ? 'success' : 'warning'"
            small
            no-icon
          />
        </dd>
        <dt>Identifiant</dt>
        <dd class="profile__mono">{{ profile.userId }}</dd>
      </dl>
    </section>

    <section aria-labelledby="profile-roles" class="fr-mt-4w">
      <h2 id="profile-roles" class="fr-h4">Rôles</h2>
      <dl class="profile__list">
        <dt>Plateforme</dt>
        <dd>
          <DsfrBadge v-if="isAdmin" label="Administrateur" type="info" small no-icon />
          <span v-else class="fr-text-mention--grey">Utilisateur</span>
        </dd>
        <dt>Keycloak (client)</dt>
        <dd>
          <ul v-if="profile.roles.length" class="profile__tags">
            <li v-for="role in profile.roles" :key="role"><DsfrTag :label="role" /></li>
          </ul>
          <span v-else class="fr-text-mention--grey">Aucun</span>
        </dd>
        <dt>Keycloak (realm)</dt>
        <dd>
          <ul v-if="profile.realmRoles.length" class="profile__tags">
            <li v-for="role in profile.realmRoles" :key="role"><DsfrTag :label="role" /></li>
          </ul>
          <span v-else class="fr-text-mention--grey">Aucun</span>
        </dd>
      </dl>
    </section>

    <section aria-labelledby="profile-groups" class="fr-mt-4w">
      <h2 id="profile-groups" class="fr-h4">Groupes</h2>
      <dl class="profile__list">
        <dt>Keycloak</dt>
        <dd>
          <ul v-if="profile.keycloakGroups.length" class="profile__tags">
            <li v-for="group in profile.keycloakGroups" :key="group">
              <DsfrTag :label="group" />
            </li>
          </ul>
          <span v-else class="fr-text-mention--grey">Aucun</span>
        </dd>
        <dt>Maboulangerie</dt>
        <dd>
          <span v-if="groupsLoading" class="fr-text-mention--grey">Chargement…</span>
          <ul v-else-if="myGroups.length" class="profile__tags">
            <li v-for="group in myGroups" :key="group.id" class="profile__group">
              <DsfrTag :label="group.name" />
              <DsfrBadge
                :label="group.role === 'admin' ? 'Admin du groupe' : 'Membre'"
                :type="group.role === 'admin' ? 'info' : 'new'"
                small
                no-icon
              />
            </li>
          </ul>
          <span v-else class="fr-text-mention--grey">Aucun</span>
        </dd>
      </dl>
    </section>
  </div>
</template>

<style scoped>
.profile__list {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: 0.75rem 2rem;
  margin: 0;
  align-items: start;
}

.profile__list dt {
  font-weight: 600;
}

.profile__list dd {
  margin: 0;
}

.profile__mono {
  font-family: monospace;
  word-break: break-all;
}

.profile__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.profile__group {
  display: inline-flex;
  align-items: center;
  gap: 0.375rem;
}
</style>
