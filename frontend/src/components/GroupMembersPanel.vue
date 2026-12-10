<script setup lang="ts">
// Liste + ajout/retrait des membres d'un groupe. Utilisé à la fois sur la page "Groupes" (pour un
// groupe dont on est l'admin) et sur la page "Administration" (pour n'importe quel groupe, un
// admin plateforme pouvant gérer les membres de tous les groupes côté backend).
import { onMounted, ref, watch } from "vue";

import PaginationBar from "@/components/PaginationBar.vue";
import RateLimitField from "@/components/RateLimitField.vue";
import { type GroupRole, type Member, PAGE_SIZE, useGroups } from "@/composables/useGroups";
import { ApiError } from "@/utils/api";

const props = defineProps<{ groupId: string }>();

const { fetchMembers, addMember, removeMember, setMemberRateLimit } = useGroups();

const members = ref<Member[]>([]);
const total = ref(0);
const page = ref(0);
const loading = ref(true);
const email = ref("");
const role = ref<GroupRole>("member");
const error = ref("");
const editingId = ref<string | null>(null);
const limitError = ref("");
const savingLimit = ref(false);
const submitting = ref(false);

const roleOptions = [
  { value: "member", text: "Membre" },
  { value: "admin", text: "Administrateur du groupe" },
];

async function load() {
  loading.value = true;
  try {
    const result = await fetchMembers(props.groupId, page.value);
    members.value = result.items;
    total.value = result.total;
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
    await addMember(props.groupId, email.value.trim(), role.value);
    email.value = "";
    role.value = "member";
    // New members come last: jump to the last page, where the new one is.
    const lastPage = Math.max(0, Math.ceil((total.value + 1) / PAGE_SIZE) - 1);
    if (page.value === lastPage) await load();
    else page.value = lastPage;
  } catch (cause) {
    error.value = cause instanceof ApiError ? cause.message : "Impossible d'ajouter ce membre.";
  } finally {
    submitting.value = false;
  }
}

const describeLimit = (limit: number | null) =>
  limit === null ? "Illimité" : `${limit} req/min`;

async function onSaveLimit(memberId: string, value: number | null) {
  savingLimit.value = true;
  limitError.value = "";
  try {
    const updated = await setMemberRateLimit(props.groupId, memberId, value);
    members.value = members.value.map((m) => (m.id === memberId ? updated : m));
    editingId.value = null;
  } catch (cause) {
    limitError.value =
      cause instanceof ApiError ? cause.message : "La limite n'a pas pu être enregistrée.";
  } finally {
    savingLimit.value = false;
  }
}

function toggleEdit(memberId: string) {
  limitError.value = "";
  editingId.value = editingId.value === memberId ? null : memberId;
}

async function onRemoveMember(memberId: string) {
  error.value = "";
  try {
    await removeMember(props.groupId, memberId);
    // Removing the only row of the last page leaves it empty: step back one page.
    if (members.value.length === 1 && page.value > 0) page.value -= 1;
    else await load();
  } catch {
    error.value = "Impossible de retirer ce membre.";
  }
}

watch(page, load);
onMounted(load);
</script>

<template>
  <div class="group-members">
    <DsfrAlert v-if="error" type="error" small :description="error" class="fr-mb-2w" />

    <p v-if="loading" class="fr-text-mention--grey">Chargement des membres…</p>
    <template v-else>
      <ul v-if="members.length > 0" class="group-members__list">
        <li v-for="member in members" :key="member.id" class="group-members__entry">
          <div class="group-members__item">
            <span class="group-members__email">{{ member.email }}</span>
            <DsfrBadge
              :label="member.role === 'admin' ? 'Administrateur' : 'Membre'"
              :type="member.role === 'admin' ? 'info' : 'standard'"
              small
            />
            <DsfrBadge :label="describeLimit(member.rateLimit)" type="new" small no-icon />
            <button
              type="button"
              class="group-members__icon-button"
              :aria-label="`Modifier la limite de ${member.email}`"
              :aria-expanded="editingId === member.id"
              @click="toggleEdit(member.id)"
            >
              <span class="fr-icon-timer-line" aria-hidden="true" />
            </button>
            <button
              type="button"
              class="group-members__icon-button group-members__remove"
              :aria-label="`Retirer ${member.email} du groupe`"
              @click="onRemoveMember(member.id)"
            >
              <span class="fr-icon-delete-bin-line" aria-hidden="true" />
            </button>
          </div>
          <div v-if="editingId === member.id" class="group-members__limit">
            <RateLimitField
              label="Limite de ce membre"
              hint="Requêtes par minute — vide : pas de limite personnelle. La limite du groupe s'applique en plus."
              :value="member.rateLimit"
              :error="limitError"
              :saving="savingLimit"
              @save="onSaveLimit(member.id, $event)"
            />
          </div>
        </li>
      </ul>
      <p v-else class="fr-text-mention--grey">Aucun membre pour l'instant.</p>
      <PaginationBar v-model="page" :total="total" :page-size="PAGE_SIZE" />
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

.group-members__icon-button {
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

.group-members__icon-button:hover {
  background: var(--background-alt-grey-hover);
}

.group-members__remove:hover {
  background: var(--background-alt-grey-hover);
  color: var(--text-default-error);
}

.group-members__limit {
  padding: 0.75rem;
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
