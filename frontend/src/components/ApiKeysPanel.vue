<script setup lang="ts">
// Clés d'API : sans `groupId`, celles de la personne connectée (elle agit comme elle) ; avec, celles
// du compte de service du groupe (les services du groupe et son quota). La clé complète n'est
// affichée qu'à la création : le backend n'en garde qu'un hash, personne ne peut la retrouver.
import { onMounted, ref, watch } from "vue";

import PaginationBar from "@/components/PaginationBar.vue";
import { type ApiKey, useApiKeys } from "@/composables/useApiKeys";
import { PAGE_SIZE } from "@/composables/useGroups";
import { ApiError } from "@/utils/api";
import { formatAgo, formatIn } from "@/utils/time";

const props = defineProps<{ groupId?: string }>();

const { fetchKeys, createKey, revokeKey } = useApiKeys(props.groupId);

const keys = ref<ApiKey[]>([]);
const total = ref(0);
const page = ref(0);
const loading = ref(true);
const error = ref("");
const label = ref("");
const validity = ref("2592000");
const validityOptions = [
  { value: "86400", text: "24 heures" },
  { value: "604800", text: "7 jours" },
  { value: "2592000", text: "30 jours" },
  { value: "31536000", text: "1 an" },
  { value: "never", text: "Sans expiration" },
];
const creating = ref(false);
const justCreated = ref<string | null>(null);
const copied = ref(false);

async function load() {
  loading.value = true;
  try {
    const result = await fetchKeys(page.value);
    keys.value = result.items;
    total.value = result.total;
  } catch {
    error.value = "Impossible de charger les clés.";
  } finally {
    loading.value = false;
  }
}

async function onCreate() {
  creating.value = true;
  error.value = "";
  try {
    const created = await createKey(
      label.value.trim(),
      validity.value === "never" ? null : Number(validity.value),
    );
    justCreated.value = created.key;
    copied.value = false;
    label.value = "";
    validity.value = "2592000";
    if (page.value === 0) await load();
    else page.value = 0;
  } catch (cause) {
    error.value = cause instanceof ApiError ? cause.message : "La clé n'a pas pu être créée.";
  } finally {
    creating.value = false;
  }
}

function isExpired(key: ApiKey): boolean {
  return key.expiresAt !== null && new Date(key.expiresAt).getTime() <= Date.now();
}

function describeExpiry(key: ApiKey): string {
  if (key.expiresAt === null) return "n'expire pas";
  return isExpired(key) ? "expirée" : `expire ${formatIn(key.expiresAt)}`;
}

async function onRevoke(key: ApiKey) {
  error.value = "";
  try {
    await revokeKey(key.id);
    await load();
  } catch {
    error.value = "Impossible de révoquer cette clé.";
  }
}

async function onCopy() {
  if (!justCreated.value) return;
  await navigator.clipboard.writeText(justCreated.value);
  copied.value = true;
}

watch(page, load);
onMounted(load);
</script>

<template>
  <section class="fr-mb-3w">
    <h2 class="fr-h6">{{ groupId ? "Clés du compte de service" : "Mes clés d'API" }}</h2>
    <p class="fr-text--sm fr-text-mention--grey">
      <template v-if="groupId">
        Une clé de groupe donne accès aux services du groupe et consomme son quota, sans compte
        personnel.
      </template>
      <template v-else>
        Une clé vous représente : elle donne accès aux services de vos groupes, avec vos quotas.
      </template>
      À envoyer dans l'en-tête <code>X-API-Key</code>.
    </p>

    <DsfrAlert v-if="error" type="error" small :description="error" class="fr-mb-2w" />

    <div v-if="justCreated" class="api-keys__created fr-mb-2w" role="status">
      <p class="fr-mb-1w">
        <strong>Copiez cette clé maintenant : elle ne sera plus jamais affichée.</strong>
      </p>
      <code class="api-keys__secret">{{ justCreated }}</code>
      <div class="api-keys__actions">
        <DsfrButton
          :label="copied ? 'Clé copiée' : 'Copier la clé'"
          secondary
          size="sm"
          @click="onCopy"
        />
        <DsfrButton label="Masquer" tertiary size="sm" @click="justCreated = null" />
      </div>
    </div>

    <p v-if="loading" class="fr-text-mention--grey">Chargement…</p>
    <p v-else-if="keys.length === 0" class="fr-text-mention--grey">Aucune clé.</p>
    <ul v-else class="api-keys__list">
      <li v-for="key in keys" :key="key.id" class="api-keys__item">
        <code>{{ key.prefix }}…</code>
        <span class="api-keys__label">{{ key.label || "Sans nom" }}</span>
        <span class="fr-text--sm fr-text-mention--grey">
          {{ key.lastUsedAt ? `utilisée ${formatAgo(key.lastUsedAt)}` : "jamais utilisée" }}
        </span>
        <span class="fr-text--sm fr-text-mention--grey">{{ describeExpiry(key) }}</span>
        <DsfrBadge v-if="key.revokedAt" label="Révoquée" type="error" small />
        <DsfrBadge v-else-if="isExpired(key)" label="Expirée" type="warning" small />
        <DsfrButton v-if="!key.revokedAt" label="Révoquer" tertiary size="sm" @click="onRevoke(key)" />
      </li>
    </ul>
    <PaginationBar v-model="page" :total="total" :page-size="PAGE_SIZE" />

    <form class="api-keys__form" @submit.prevent="onCreate">
      <DsfrInput
        v-model="label"
        label="Nom de la clé"
        hint="Par exemple : script de facturation"
        label-visible
        class="api-keys__input"
      />
      <DsfrSelect
        v-model="validity"
        label="Validité"
        :options="validityOptions"
        class="api-keys__validity"
      />
      <DsfrButton type="submit" label="Créer une clé" :disabled="creating" />
    </form>
  </section>
</template>

<style scoped>
.api-keys__created {
  padding: 1rem;
  border-radius: 0.5rem;
  background: var(--background-contrast-success);
}

.api-keys__secret {
  display: block;
  overflow-wrap: anywhere;
  user-select: all;
}

.api-keys__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-top: 0.75rem;
}

.api-keys__list {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  margin: 0 0 1rem;
  padding: 0;
  list-style: none;
}

.api-keys__item {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.75rem;
  padding: 0.5rem 0.75rem;
  border-radius: 0.5rem;
  background: var(--background-alt-grey);
}

.api-keys__label {
  flex: 1;
  min-width: 0;
}

.api-keys__form {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 1rem;
}

.api-keys__validity {
  min-width: 12rem;
}

.api-keys__input {
  flex: 1;
  min-width: 14rem;
}
</style>
