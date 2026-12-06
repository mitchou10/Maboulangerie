import { type Ref, getCurrentScope, onScopeDispose, ref, watch } from "vue";

// L'heure du navigateur, qui avance chaque seconde tant que `enabled()` et que l'onglet est visible :
// de quoi faire avancer « attente : 12 s » entre deux réponses du serveur, sans une requête par
// seconde. À l'arrêt, elle ne bouge plus (une tâche terminée a une durée fixe).
export function useNow(enabled: () => boolean, stepMs = 1000): Ref<number> {
  const now = ref(Date.now());
  let timer: ReturnType<typeof setInterval> | undefined;

  const stop = () => {
    clearInterval(timer);
    timer = undefined;
  };
  const sync = () => {
    const wanted = enabled() && (typeof document === "undefined" || document.visibilityState !== "hidden");
    if (wanted && timer === undefined) {
      now.value = Date.now();
      timer = setInterval(() => (now.value = Date.now()), stepMs);
    } else if (!wanted) stop();
  };

  watch(enabled, sync, { immediate: true });
  if (typeof document !== "undefined") document.addEventListener("visibilitychange", sync);
  if (getCurrentScope()) {
    onScopeDispose(() => {
      stop();
      if (typeof document !== "undefined") document.removeEventListener("visibilitychange", sync);
    });
  }
  return now;
}
