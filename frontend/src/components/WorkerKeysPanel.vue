<script setup lang="ts">
// Clés de worker : celle qu'on met dans MABOULANGERIE_API_KEY d'un worker pour qu'il s'enregistre.
// Une clé peut être limitée à un nom de service ; sinon elle vaut pour n'importe lequel. La clé
// complète n'est affichée qu'à la création (le backend n'en garde qu'un hash) : on la montre ici,
// avec la configuration à copier côté worker, jusqu'à ce qu'on la masque. La même clé sert à
// l'enregistrement et à tous les heartbeats ; "utilisée il y a…" suit donc l'activité du worker.
import { computed, onMounted, ref, watch } from "vue";

import PaginationBar from "@/components/PaginationBar.vue";
import { type WorkerKey, useAdminServices } from "@/composables/useAdminServices";
import { PAGE_SIZE } from "@/composables/useGroups";
import { API_BASE_URL, ApiError } from "@/utils/api";
import { formatAgo, formatIn } from "@/utils/time";

const { fetchKeys, createKey, revokeKey } = useAdminServices();

const keys = ref<WorkerKey[]>([]);
const total = ref(0);
const page = ref(0);
const loading = ref(true);
const error = ref("");
const label = ref("");
const serviceName = ref("");
// Short by default: a key is meant to enrol workers now, not to sit around valid for long.
const validity = ref("3600");
const validityOptions = [
  { value: "3600", text: "1 heure" },
  { value: "86400", text: "24 heures" },
  { value: "604800", text: "7 jours" },
  { value: "2592000", text: "30 jours" },
  { value: "never", text: "Sans expiration" },
];
const creating = ref(false);
const justCreated = ref<{ key: string; serviceName: string | null } | null>(null);
const copied = ref<"key" | "config" | null>(null);

// What to put in the worker's environment: the SDK reads exactly these variables.
const config = computed(() => {
  if (!justCreated.value) return "";
  const url = API_BASE_URL || window.location.origin;
  return [
    `MABOULANGERIE_URL=${url}`,
    `MABOULANGERIE_API_KEY=${justCreated.value.key}`,
    `MABOULANGERIE_SERVICE=${justCreated.value.serviceName ?? "<nom du service>"}`,
  ].join("\n");
});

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
      serviceName.value.trim(),
      validity.value === "never" ? null : Number(validity.value),
    );
    justCreated.value = { key: created.key, serviceName: created.serviceName };
    copied.value = null;
    label.value = "";
    serviceName.value = "";
    validity.value = "3600";
    if (page.value === 0) await load();
    else page.value = 0;
  } catch (cause) {
    error.value = cause instanceof ApiError ? cause.message : "La clé n'a pas pu être créée.";
  } finally {
    creating.value = false;
  }
}

function isExpired(key: WorkerKey): boolean {
  return key.expiresAt !== null && new Date(key.expiresAt).getTime() <= Date.now();
}

function describeExpiry(key: WorkerKey): string {
  if (key.expiresAt === null) return "n'expire pas";
  return isExpired(key) ? "expirée" : `expire ${formatIn(key.expiresAt)}`;
}

async function onRevoke(key: WorkerKey) {
  error.value = "";
  try {
    await revokeKey(key.id);
    await load();
  } catch {
    error.value = "Impossible de révoquer cette clé.";
  }
}

async function onCopy(what: "key" | "config") {
  if (!justCreated.value) return;
  await navigator.clipboard.writeText(what === "key" ? justCreated.value.key : config.value);
  copied.value = what;
}

watch(page, load);
onMounted(load);
</script>

<template>
  <section class="fr-mb-3w">
    <h2 class="fr-h6">Clés de worker</h2>

    <DsfrAlert v-if="error" type="error" small :description="error" class="fr-mb-2w" />

    <div v-if="justCreated" class="service-keys__created fr-mb-2w" role="status">
      <p class="fr-mb-1w">
        <strong>Copiez cette clé maintenant : elle ne sera plus jamais affichée.</strong>
      </p>
      <code class="service-keys__secret">{{ justCreated.key }}</code>
      <p class="fr-mt-2w fr-mb-1w">À mettre dans l'environnement du worker :</p>
      <pre class="service-keys__config">{{ config }}</pre>
      <div class="service-keys__actions">
        <DsfrButton
          :label="copied === 'key' ? 'Clé copiée' : 'Copier la clé'"
          secondary
          size="sm"
          @click="onCopy('key')"
        />
        <DsfrButton
          :label="copied === 'config' ? 'Configuration copiée' : 'Copier la configuration'"
          secondary
          size="sm"
          @click="onCopy('config')"
        />
        <DsfrButton label="Masquer" tertiary size="sm" @click="justCreated = null" />
      </div>
    </div>

    <p v-if="loading" class="fr-text-mention--grey">Chargement…</p>
    <p v-else-if="keys.length === 0" class="fr-text-mention--grey">
      Aucune clé : un worker ne peut pas s'enregistrer sans.
    </p>
    <ul v-else class="service-keys__list">
      <li v-for="key in keys" :key="key.id" class="service-keys__item">
        <code>{{ key.prefix }}…</code>
        <span class="service-keys__label">
          {{ key.label || "Sans nom" }}
          <span class="fr-text--sm fr-text-mention--grey">
            — {{ key.serviceName ? `service ${key.serviceName}` : "tous les services" }}
          </span>
        </span>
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

    <form class="service-keys__form" @submit.prevent="onCreate">
      <DsfrInput
        v-model="label"
        label="Nom de la clé"
        hint="Par exemple : production"
        label-visible
        class="service-keys__input"
      />
      <DsfrSelect
        v-model="validity"
        label="Validité"
        :options="validityOptions"
        class="service-keys__validity"
      />
      <DsfrInput
        v-model="serviceName"
        label="Service (facultatif)"
        hint="Vide : valable pour tous les services"
        label-visible
        class="service-keys__input"
      />
      <DsfrButton type="submit" label="Créer une clé" :disabled="creating" />
    </form>
  </section>
</template>

<style scoped>
.service-keys__created {
  padding: 1rem;
  border-radius: 0.5rem;
  background: var(--background-contrast-success);
}

.service-keys__secret {
  display: block;
  overflow-wrap: anywhere;
  user-select: all;
}

.service-keys__config {
  margin: 0;
  overflow-x: auto;
  user-select: all;
}

.service-keys__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-top: 0.75rem;
}

.service-keys__list {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  margin: 0 0 1rem;
  padding: 0;
  list-style: none;
}

.service-keys__item {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.75rem;
  padding: 0.5rem 0.75rem;
  border-radius: 0.5rem;
  background: var(--background-alt-grey);
}

.service-keys__label {
  flex: 1;
  min-width: 0;
}

.service-keys__form {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 1rem;
}

.service-keys__validity {
  min-width: 12rem;
}

.service-keys__input {
  flex: 1;
  min-width: 14rem;
}
</style>
