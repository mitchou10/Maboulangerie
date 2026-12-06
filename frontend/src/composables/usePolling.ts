import { getCurrentScope, onScopeDispose } from "vue";

// Relire des données tant que l'écran en a besoin, et pas plus :
//  - il s'arrête quand l'onglet est caché et reprend (tout de suite) quand il redevient visible ;
//  - il s'arrête quand `keepGoing()` dit que plus rien ne bouge (toutes les tâches affichées sont
//    terminées) ;
//  - il ralentit quand rien ne change d'une lecture à l'autre (`signature` identique), jusqu'à
//    `maxIntervalMs`, et repart à la vitesse normale dès que quelque chose change.
// C'est du polling simple : aucune infrastructure de plus (un flux serveur viendrait si la charge
// l'imposait). Le décompte d'un temps écoulé ne passe pas par là : voir `useNow`.

export interface PollingOptions {
  // Entre deux lectures tant que ça bouge.
  intervalMs?: number;
  // Le plus lent qu'il devienne quand rien ne change.
  maxIntervalMs?: number;
  // Vrai tant qu'il reste quelque chose à suivre ; évalué après chaque lecture.
  keepGoing: () => boolean;
  // Ce qui a été lu, en une chaîne : la même d'une lecture à l'autre veut dire « rien n'a changé ».
  signature?: () => string;
}

const SLOWDOWN = 1.5;

export function usePolling(
  // `silent` : relecture en arrière-plan, sans repasser par « Chargement… ».
  load: (silent: boolean) => Promise<unknown>,
  options: PollingOptions,
) {
  const base = options.intervalMs ?? 3000;
  const ceiling = Math.max(base, options.maxIntervalMs ?? base * 4);
  let timer: ReturnType<typeof setTimeout> | undefined;
  let delay = base;
  let last: string | undefined;
  let stopped = false;
  let running = false;

  const visible = () => typeof document === "undefined" || document.visibilityState !== "hidden";

  function clear() {
    clearTimeout(timer);
    timer = undefined;
  }

  function schedule() {
    clear();
    if (stopped || !visible() || !options.keepGoing()) return;
    timer = setTimeout(() => void run(true), delay);
  }

  async function run(silent: boolean) {
    clear();
    if (running) return;
    running = true;
    try {
      await load(silent);
    } finally {
      running = false;
    }
    const now = options.signature?.();
    if (now !== undefined && now === last) delay = Math.min(ceiling, Math.round(delay * SLOWDOWN));
    else delay = base;
    last = now;
    schedule();
  }

  function onVisibility() {
    if (stopped) return;
    if (!visible()) clear();
    else if (timer === undefined && !running && options.keepGoing()) void run(true);
  }

  if (typeof document !== "undefined") document.addEventListener("visibilitychange", onVisibility);

  // Arrête les lectures ; un nouveau `reload()` les relance (une autre tâche, un autre filtre).
  function stop() {
    stopped = true;
    clear();
  }

  if (getCurrentScope()) {
    onScopeDispose(() => {
      stop();
      if (typeof document !== "undefined") document.removeEventListener("visibilitychange", onVisibility);
    });
  }

  return {
    // Lit maintenant (premier chargement, changement de filtre), puis continue tant qu'il le faut.
    reload: (silent = false) => {
      stopped = false;
      return run(silent);
    },
    stop,
  };
}
