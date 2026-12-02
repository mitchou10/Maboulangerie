<script setup lang="ts">
// Champ "requêtes par minute" : vide = illimité. N'émet `save` que si la valeur a changé et est
// valide (entier >= 1) ; l'appelant fait l'appel API et peut renvoyer une erreur via `error`.
import { computed, ref, watch } from "vue";

const props = defineProps<{
  label: string;
  value: number | null;
  hint?: string;
  error?: string;
  saving?: boolean;
}>();
const emit = defineEmits<{ save: [value: number | null] }>();

const draft = ref(props.value === null ? "" : String(props.value));
watch(
  () => props.value,
  (value) => (draft.value = value === null ? "" : String(value)),
);

const parsed = computed<number | null | "invalid">(() => {
  const text = draft.value.trim();
  if (text === "") return null;
  return /^\d+$/.test(text) && Number(text) >= 1 ? Number(text) : "invalid";
});
const invalid = computed(() => parsed.value === "invalid");
const unchanged = computed(() => parsed.value === props.value);

function onSubmit() {
  if (parsed.value === "invalid" || unchanged.value) return;
  emit("save", parsed.value);
}
</script>

<template>
  <form class="rate-limit-field" @submit.prevent="onSubmit">
    <DsfrInput
      v-model="draft"
      :label="label"
      :hint="hint ?? 'Requêtes par minute — vide : illimité'"
      label-visible
      inputmode="numeric"
      placeholder="Illimité"
      class="rate-limit-field__input"
    />
    <DsfrButton
      type="submit"
      label="Enregistrer"
      secondary
      size="sm"
      :disabled="saving || invalid || unchanged"
    />
    <p v-if="invalid" class="fr-error-text rate-limit-field__message">
      Entrez un entier supérieur ou égal à 1, ou laissez vide.
    </p>
    <p v-else-if="error" class="fr-error-text rate-limit-field__message">{{ error }}</p>
  </form>
</template>

<style scoped>
.rate-limit-field {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 0.75rem;
}

.rate-limit-field__input {
  flex: 1;
  min-width: 12rem;
}

.rate-limit-field__message {
  flex-basis: 100%;
  margin: 0;
}
</style>
