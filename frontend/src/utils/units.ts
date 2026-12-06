// Les unités de consommation : une tâche de 200 ms consomme des fractions de mWh, pas des kWh, et une
// plateforme en consomme des kWh sur un mois. L'unité suit donc l'échelle de la valeur. Une valeur
// qui manque (`null`) n'est jamais écrite « 0 » : ce n'est pas une mesure.

export const UNKNOWN = "—";

const number = new Intl.NumberFormat("fr-FR", { maximumSignificantDigits: 3 });

const usable = (value: number | null | undefined): value is number =>
  value !== null && value !== undefined && Number.isFinite(value);

// Choisit la plus grande unité dont la valeur reste d'au moins 1 (« 0,25 mWh », « 1,2 Wh »).
function scale(value: number, units: [string, number][]): string {
  for (const [unit, size] of units) {
    if (Math.abs(value) >= size) return `${number.format(value / size)} ${unit}`;
  }
  const [unit, size] = units[units.length - 1];
  return `${number.format(value / size)} ${unit}`;
}

// De l'énergie, donnée en kWh : « 0,25 mWh », « 3,4 Wh », « 1,2 kWh ».
export function formatEnergy(kwh: number | null | undefined): string {
  if (!usable(kwh)) return UNKNOWN;
  if (kwh === 0) return "0 Wh";
  return scale(kwh, [
    ["kWh", 1],
    ["Wh", 1e-3],
    ["mWh", 1e-6],
    ["µWh", 1e-9],
  ]);
}

// Des émissions, données en kg de CO₂e : « 12 mgCO₂e », « 3,4 gCO₂e », « 1,2 kgCO₂e ».
export function formatEmissions(kg: number | null | undefined): string {
  if (!usable(kg)) return UNKNOWN;
  if (kg === 0) return "0 gCO₂e";
  return scale(kg, [
    ["kgCO₂e", 1],
    ["gCO₂e", 1e-3],
    ["mgCO₂e", 1e-6],
    ["µgCO₂e", 1e-9],
  ]);
}

// Une taille mémoire : « 512 Mo », « 1,5 Go ».
export function formatBytes(bytes: number | null | undefined): string {
  if (!usable(bytes)) return UNKNOWN;
  return scale(bytes, [
    ["Go", 1024 ** 3],
    ["Mo", 1024 ** 2],
    ["Ko", 1024],
    ["o", 1],
  ]);
}

export function formatPercent(value: number | null | undefined): string {
  return usable(value) ? `${Math.round(value)} %` : UNKNOWN;
}

// La part de `value` dans `total`, de 0 à 100 (0 quand il n'y a rien à partager).
export function share(value: number, total: number): number {
  return total > 0 ? Math.min(100, (value / total) * 100) : 0;
}
