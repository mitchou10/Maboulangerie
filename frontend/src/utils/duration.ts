// Les durées à l'écran : « 850 ms », « 4,2 s », « 3 min 05 s », « 2 h 04 min ». Une durée qui n'existe
// pas encore (`null` : tâche pas démarrée, pas finie) s'écrit « — », jamais « 0 s ».

export const NO_DURATION = "—";

const usable = (seconds: number | null | undefined): seconds is number =>
  seconds !== null && seconds !== undefined && Number.isFinite(seconds) && seconds >= 0;

export function formatDuration(seconds: number | null | undefined): string {
  if (!usable(seconds)) return NO_DURATION;
  if (seconds < 1) return `${Math.round(seconds * 1000)} ms`;
  if (seconds < 59.5) return `${seconds.toFixed(1).replace(".", ",")} s`;
  const total = Math.round(seconds);
  if (total < 3600) {
    return `${Math.floor(total / 60)} min ${String(total % 60).padStart(2, "0")} s`;
  }
  const hours = Math.floor(total / 3600);
  return `${hours} h ${String(Math.floor((total % 3600) / 60)).padStart(2, "0")} min`;
}

// Une durée ronde, pour une fourchette de temps restant : « 20 s », « 1 min », « 2 h 05 min ». Pas de
// décimale : une estimation n'a pas cette précision.
export function formatRough(seconds: number): string {
  if (!usable(seconds)) return NO_DURATION;
  if (seconds < 1) return "moins d'une seconde";
  if (seconds < 60) return `${Math.round(seconds)} s`;
  if (seconds < 3600) {
    const minutes = Math.floor(seconds / 60);
    const rest = Math.round(seconds % 60);
    return rest === 0 || minutes >= 10 ? `${minutes} min` : `${minutes} min ${String(rest).padStart(2, "0")} s`;
  }
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.round((seconds % 3600) / 60);
  return minutes === 0 ? `${hours} h` : `${hours} h ${String(minutes).padStart(2, "0")} min`;
}

// « entre 20 s et 1 min », ou « environ 20 s » quand les deux bornes se confondent. Jamais une
// promesse : le mot « environ » ou « entre » est toujours là.
export function formatRange(low: number | null | undefined, high: number | null | undefined): string | null {
  if (!usable(low) || !usable(high)) return null;
  const a = formatRough(low);
  const b = formatRough(Math.max(low, high));
  return a === b ? `environ ${a}` : `entre ${a} et ${b}`;
}
