import { apiFetch } from "@/utils/api";
import type { Task, TaskStatus } from "@/composables/useTasks";

// Le tableau de bord des tâches : voir GET /api/tasks/stats (backend/app/routers/tasks.py). Les
// chiffres ne révèlent rien de ce qu'une tâche contient.

// L'énergie et le CO₂ des tâches *mesurées* d'un groupe de tâches : une tâche sans mesure n'est pas
// comptée comme zéro, elle est absente, et `measured` dit combien ont été comptées. Ne jamais
// présenter ces totaux comme ceux de toutes les tâches.
export interface EmissionsStats {
  measured: number;
  // Parmi les mesurées, combien ont une énergie estimée plutôt que lue.
  estimated: number;
  energyKwh: number;
  emissionsKg: number;
  cpuEnergyKwh: number;
  ramEnergyKwh: number;
  gpuEnergyKwh: number;
  // Par tâche mesurée ; null tant qu'aucune ne l'est.
  averageEnergyKwh: number | null;
  averageEmissionsKg: number | null;
  averageCpuUtilisationPercent: number | null;
  p95RamPeakBytes: number | null;
  maxRamPeakBytes: number | null;
}

export const noEmissions = (): EmissionsStats => ({
  measured: 0,
  estimated: 0,
  energyKwh: 0,
  emissionsKg: 0,
  cpuEnergyKwh: 0,
  ramEnergyKwh: 0,
  gpuEnergyKwh: 0,
  averageEnergyKwh: null,
  averageEmissionsKg: null,
  averageCpuUtilisationPercent: null,
  p95RamPeakBytes: null,
  maxRamPeakBytes: null,
});

export interface TaskDay {
  // YYYY-MM-DD (UTC).
  day: string;
  total: number;
  succeeded: number;
  failed: number;
  // Des tâches de ce jour qui ont été mesurées.
  energyKwh: number;
  emissionsKg: number;
}

export interface ServiceTaskStats {
  serviceId: string;
  serviceName: string;
  total: number;
  succeeded: number;
  running: number;
  failed: number;
  averageDurationSeconds: number | null;
  p95DurationSeconds: number | null;
  // L'attente : de la création de la tâche à son vrai démarrage dans un worker (toutes celles qui
  // ont démarré). Les durées ci-dessus sont celles de l'exécution.
  averageWaitSeconds: number | null;
  p95WaitSeconds: number | null;
  maxWaitSeconds: number | null;
  emissions: EmissionsStats;
}

// Comment une tâche d'un service a été utilisée : combien de fois, en combien de temps, avec combien
// d'erreurs.
export interface TaskKindStats {
  serviceId: string;
  serviceName: string;
  taskName: string;
  total: number;
  succeeded: number;
  failed: number;
  inProgress: number;
  // failed / (terminées) ; null tant qu'aucune n'est terminée.
  errorRate: number | null;
  averageDurationSeconds: number | null;
  p95DurationSeconds: number | null;
  maxDurationSeconds: number | null;
  averageWaitSeconds: number | null;
  p95WaitSeconds: number | null;
  maxWaitSeconds: number | null;
  lastUsedAt: string;
  emissions: EmissionsStats;
}

export interface TaskStats {
  days: number;
  total: number;
  byStatus: Record<TaskStatus, number>;
  // Parmi les tâches terminées ; null tant qu'aucune ne l'est.
  successRate: number | null;
  averageDurationSeconds: number | null;
  p95DurationSeconds: number | null;
  emissions: EmissionsStats;
  timeline: TaskDay[];
  services: ServiceTaskStats[];
  tasks: TaskKindStats[];
  recentFailures: Task[];
}

type Raw = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any

export function mapTaskSummary(raw: Raw): Task {
  return {
    id: raw.id,
    serviceId: raw.service_id,
    serviceName: raw.service_name,
    taskName: raw.task_name,
    status: raw.status,
    progress: raw.progress,
    progressMessage: raw.progress_message,
    error: raw.error,
    createdAt: raw.created_at,
    startedAt: raw.started_at,
    finishedAt: raw.finished_at,
    energyKwh: raw.energy_kwh ?? null,
    emissionsKg: raw.emissions_kg ?? null,
    emissionsEstimated: raw.emissions_estimated ?? null,
    waitSeconds: raw.wait_seconds ?? null,
    runSeconds: raw.run_seconds ?? null,
  };
}

function mapEmissionsStats(raw: Raw | null | undefined): EmissionsStats {
  if (!raw) return noEmissions();
  return {
    measured: raw.measured,
    estimated: raw.estimated,
    energyKwh: raw.energy_kwh,
    emissionsKg: raw.emissions_kg,
    cpuEnergyKwh: raw.cpu_energy_kwh,
    ramEnergyKwh: raw.ram_energy_kwh,
    gpuEnergyKwh: raw.gpu_energy_kwh,
    averageEnergyKwh: raw.average_energy_kwh ?? null,
    averageEmissionsKg: raw.average_emissions_kg ?? null,
    averageCpuUtilisationPercent: raw.average_cpu_utilisation_percent ?? null,
    p95RamPeakBytes: raw.p95_ram_peak_bytes ?? null,
    maxRamPeakBytes: raw.max_ram_peak_bytes ?? null,
  };
}

// `scope` « all » : toutes les tâches de la plateforme (admin) ; « mine » : les siennes.
export async function fetchTaskStats(days: number, scope: "mine" | "all"): Promise<TaskStats> {
  const raw = await apiFetch<Raw>(`/api/tasks/stats?days=${days}&scope=${scope}`);
  return {
    days: raw.days,
    total: raw.total,
    byStatus: raw.by_status,
    successRate: raw.success_rate,
    averageDurationSeconds: raw.average_duration_seconds,
    p95DurationSeconds: raw.p95_duration_seconds,
    emissions: mapEmissionsStats(raw.emissions),
    timeline: raw.timeline.map((d: Raw) => ({
      day: d.day,
      total: d.total,
      succeeded: d.succeeded,
      failed: d.failed,
      energyKwh: d.energy_kwh ?? 0,
      emissionsKg: d.emissions_kg ?? 0,
    })),
    services: raw.services.map((s: Raw) => ({
      serviceId: s.service_id,
      serviceName: s.service_name,
      total: s.total,
      succeeded: s.succeeded,
      running: s.running,
      failed: s.failed,
      averageDurationSeconds: s.average_duration_seconds,
      p95DurationSeconds: s.p95_duration_seconds,
      averageWaitSeconds: s.average_wait_seconds ?? null,
      p95WaitSeconds: s.p95_wait_seconds ?? null,
      maxWaitSeconds: s.max_wait_seconds ?? null,
      emissions: mapEmissionsStats(s.emissions),
    })),
    tasks: raw.tasks.map((t: Raw) => ({
      serviceId: t.service_id,
      serviceName: t.service_name,
      taskName: t.task_name,
      total: t.total,
      succeeded: t.succeeded,
      failed: t.failed,
      inProgress: t.in_progress,
      errorRate: t.error_rate,
      averageDurationSeconds: t.average_duration_seconds,
      p95DurationSeconds: t.p95_duration_seconds,
      maxDurationSeconds: t.max_duration_seconds,
      averageWaitSeconds: t.average_wait_seconds ?? null,
      p95WaitSeconds: t.p95_wait_seconds ?? null,
      maxWaitSeconds: t.max_wait_seconds ?? null,
      lastUsedAt: t.last_used_at,
      emissions: mapEmissionsStats(t.emissions),
    })),
    recentFailures: raw.recent_failures.map(mapTaskSummary),
  };
}

// Les durées s'écrivent dans `utils/duration` ; re-exportée ici pour ceux qui la lisaient d'ici.
export { formatDuration } from "@/utils/duration";
