<script setup lang="ts">
// Liste + ajout/retrait des membres d'un groupe. Utilisé à la fois sur la page "Groupes" (pour un
// groupe dont on est l'admin) et sur la page "Administration" (pour n'importe quel groupe, un
// admin plateforme pouvant gérer les membres de tous les groupes côté backend).
import { onMounted, ref } from "vue";

import { type GroupRole, type Member, useGroups } from "@/composables/useGroups";
import { ApiError } from "@/utils/api";

const props = defineProps<{ groupId: string }>();

const { fetchMembers, addMember, removeMember } = useGroups();

const members = ref<Member[]>([]);
const loading = ref(true);
const email = ref("");
const role = ref<GroupRole>("member");
const error = ref("");
const submitting = ref(false);

const roleOptions = [
  { value: "member", text: "Membre" },
  { value: "admin", text: "Administrateur du groupe" },
];

async function load() {
  loading.value = true;
  try {
    members.value = await fetchMembers(props.groupId);
  } catch {
    error.value = "Impossible de charger les membres de ce groupe.";
  } finally {
    loading.value = false;
  }
}

async function onAddMember() {
  if (!email.value.trim()) return;
  submitting.value = true;
  error.value = "";
  try {
    const member = await addMember(props.groupId, email.value.trim(), role.value);
    members.value = [...members.value, member];
    email.value = "";
    role.value = "member";
  } catch (cause) {
    error.value = cause instanceof ApiError ? cause.message : "Impossible d'ajouter ce membre.";
  } finally {
    submitting.value = false;
  }
}

async function onRemoveMember(memberId: string) {
  error.value = "";
  try {
    await removeMember(props.groupId, memberId);
    members.value = members.value.filter((member) => member.id !== memberId);
  } catch {
    error.value = "Impossible de retirer ce membre.";
  }
}

onMounted(load);
</script>

<template>
  <div class="group-members">
    <DsfrAlert v-if="error" type="error" small :description="error" class="fr-mb-2w" />

    <p v-if="loading" class="fr-text-mention--grey">Chargement des membres…</p>
    <template v-else>
      <ul v-if="members.length > 0" class="group-members__list">
        <li v-for="member in members" :key="member.id" class="group-members__item">
          <span class="group-members__email">{{ member.email }}</span>
          <DsfrBadge
            :label="member.role === 'admin' ? 'Administrateur' : 'Membre'"
            :type="member.role === 'admin' ? 'info' : 'standard'"
            small
          />
          <button
            type="button"
            class="group-members__remove"
            :aria-label="`Retirer ${member.email} du groupe`"
            @click="onRemoveMember(member.id)"
          >
            <VIcon name="ri-delete-bin-line" aria-hidden="true" />
          </button>
        </li>
      </ul>
      <p v-else class="fr-text-mention--grey">Aucun membre pour l'instant.</p>
    </template>

    <form class="group-members__form" @submit.prevent="onAddMember">
      <DsfrInput
        v-model="email"
        type="email"
        label="Adresse e-mail"
        label-visible
        required
        class="group-members__email-input"
      />
      <DsfrSelect v-model="role" label="Rôle" :options="roleOptions" class="group-members__role-select" />
      <DsfrButton type="submit" label="Ajouter" :disabled="submitting" />
    </form>
  </div>
</template>

<style scoped>
.group-members__list {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  margin: 0 0 1rem;
  padding: 0;
  list-style: none;
}

.group-members__item {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.5rem 0.75rem;
  border-radius: 0.5rem;
  background: var(--background-alt-grey);
}

.group-members__email {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.group-members__remove {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 1.75rem;
  height: 1.75rem;
  padding: 0;
  border: none;
  border-radius: 0.375rem;
  background: transparent;
  color: var(--text-mention-grey);
  cursor: pointer;
}

.group-members__remove:hover {
  background: var(--background-alt-grey-hover);
  color: var(--text-default-error);
}

.group-members__form {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 1rem;
}

.group-members__email-input {
  flex: 1;
  min-width: 14rem;
}

.group-members__role-select {
  min-width: 12rem;
}
</style>
