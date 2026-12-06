// Le matériel qu'un worker annonce en s'enregistrant (`info.hardware`, voir le SDK) : modèle du
// processeur, cœurs, mémoire, GPU, et surtout ce que le conteneur a le droit d'utiliser. Le contenu
// vient d'un worker, donc rien n'est supposé : ce qui n'a pas le bon type est ignoré.
import { UNKNOWN, formatBytes } from "@/utils/units";

export interface Gpu {
  model: string;
  memoryBytes: number | null;
}

export interface Hardware {
  cpuModel: string | null;
  logicalCores: number | null;
  physicalCores: number | null;
  // Ce que le conteneur peut utiliser (null : pas de limite connue, c'est toute la machine).
  limitCores: number | null;
  ramTotalBytes: number | null;
  ramLimitBytes: number | null;
  gpus: Gpu[];
}

const text = (value: unknown) => (typeof value === "string" && value.trim() ? value.trim() : null);
const count = (value: unknown) =>
  typeof value === "number" && Number.isFinite(value) && value > 0 ? value : null;

// Le matériel d'une instance, ou null quand elle n'en a annoncé aucun.
export function readHardware(info: Record<string, unknown> | null | undefined): Hardware | null {
  const raw = info?.hardware;
  if (!raw || typeof raw !== "object") return null;
  const h = raw as Record<string, unknown>;
  const gpus = (Array.isArray(h.gpus) ? h.gpus : []).flatMap((gpu): Gpu[] => {
    const model = gpu && typeof gpu === "object" ? text((gpu as Record<string, unknown>).model) : null;
    return model
      ? [{ model, memoryBytes: count((gpu as Record<string, unknown>).memory_bytes) }]
      : [];
  });
  const hardware: Hardware = {
    cpuModel: text(h.cpu_model),
    logicalCores: count(h.cpu_count_logical),
    physicalCores: count(h.cpu_count_physical),
    limitCores: count(h.cpu_limit_cores),
    ramTotalBytes: count(h.ram_total_bytes),
    ramLimitBytes: count(h.ram_limit_bytes),
    gpus,
  };
  const empty = !hardware.cpuModel && !hardware.logicalCores && !hardware.ramTotalBytes && !gpus.length;
  return empty ? null : hardware;
}

const cores = (n: number) => `${Number.isInteger(n) ? n : String(n).replace(".", ",")} cœur${n > 1 ? "s" : ""}`;

// « 2 cœurs / 4 Go, sur une machine de 32 cœurs et 64 Go » quand le conteneur est limité, sinon
// « 8 cœurs / 16 Go ». Ce qui est inconnu est omis.
export function describeCapacity(h: Hardware): string {
  const machineCores = h.logicalCores;
  const machineRam = h.ramTotalBytes;
  const mine = [
    h.limitCores ? cores(h.limitCores) : machineCores ? cores(machineCores) : null,
    h.ramLimitBytes ? formatBytes(h.ramLimitBytes) : machineRam ? formatBytes(machineRam) : null,
  ].filter(Boolean);
  if (mine.length === 0) return UNKNOWN;
  const limited = Boolean(h.limitCores || h.ramLimitBytes);
  const machine = [machineCores ? cores(machineCores) : null, machineRam ? formatBytes(machineRam) : null].filter(Boolean);
  return limited && machine.length
    ? `${mine.join(" / ")}, sur une machine de ${machine.join(" et ")}`
    : mine.join(" / ");
}

// Ce que des instances apportent ensemble (les limites quand elles existent). Un matériel inconnu
// ne compte pas : `unknown` dit combien d'instances n'en ont pas annoncé.
export function totalCapacity(infos: (Record<string, unknown> | null | undefined)[]) {
  let coresTotal = 0;
  let ramTotal = 0;
  let gpus = 0;
  let unknown = 0;
  for (const info of infos) {
    const h = readHardware(info);
    if (!h) {
      unknown += 1;
      continue;
    }
    coresTotal += h.limitCores ?? h.logicalCores ?? 0;
    ramTotal += h.ramLimitBytes ?? h.ramTotalBytes ?? 0;
    gpus += h.gpus.length;
  }
  return { cores: coresTotal, ramBytes: ramTotal, gpus, unknown };
}
