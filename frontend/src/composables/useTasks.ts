import { computed, ref } from "vue";

import { type Paginated, PAGE_SIZE } from "@/composables/useGroups";
import { apiFetch } from "@/utils/api";

// Les tâches de la personne connectée (ou du groupe, pour sa clé) : voir backend/app/routers/tasks.py.
// Une liste ne montre que l'état ; l'entrée, les paramètres, la sortie et les logs se lisent dans le
// détail d'une tâche.

export type TaskStatus = "pending" | "running" | "succeeded" | "failed";

export interface Task {
  id: string;
  serviceId: string;
  serviceName: string;
  taskName: string;
  status: TaskStatus;
  // 0 à 100, rapportée par le worker.
  progress: number;
  progressMessage: string | null;
  error: string | null;
  createdAt: string;
  startedAt: string | null;
  finishedAt: string | null;
  // Ce que le worker a mesuré (CodeCarbon) ; null quand il n'a rien mesuré : ce n'est pas zéro.
  energyKwh: number | null;
  emissionsKg: number | null;
  // true : énergie modélisée (TDP × charge) ; false : lue sur un compteur ; null : on ne sait pas.
  emissionsEstimated: boolean | null;
  // L'attente (création → vrai démarrage dans le worker) et l'exécution (démarrage → fin), en
  // secondes ; null tant qu'elles n'existent pas (pas démarrée, pas finie), et ce n'est pas zéro.
  waitSeconds: number | null;
  runSeconds: number | null;
}

// Où en est une tâche qui n'est pas finie (voir backend/app/core/task_timing.py). Approximatif : la
// place est « environ » la n-ième, le temps restant une fourchette tirée de l'historique de son
// type de tâche.
export interface TaskQueueInfo {
  // Sa place parmi les tâches en attente du service (1 = la prochaine), et combien elles sont.
  position: number | null;
  length: number | null;
  // Le temps restant, en fourchette ; null si l'historique est trop court ou si aucun worker n'est
  // actif.
  etaLowSeconds: number | null;
  etaHighSeconds: number | null;
  // Plus longue que 95 % des tâches de son type : pas d'estimation, mais à regarder.
  longerThanUsual: boolean;
}

// La mesure complète d'une tâche (voir backend TaskEmissionsRead) : chaque champ vaut null quand le
// worker ne l'a pas donné (pas de GPU, par exemple), et il faut alors le masquer, pas l'écrire 0.
export interface TaskEmissions {
  energyKwh: number;
  emissionsKg: number;
  durationSeconds: number | null;
  cpuEnergyKwh: number | null;
  ramEnergyKwh: number | null;
  gpuEnergyKwh: number | null;
  cpuUtilisationPercent: number | null;
  ramPeakBytes: number | null;
  estimated: boolean | null;
  countryIsoCode: string | null;
}

export interface TaskDetail extends Task {
  input: Record<string, unknown> | null;
  params: Record<string, unknown> | null;
  output: unknown;
  emissions: TaskEmissions | null;
  // L'instance du worker qui l'a exécutée, quand elle est connue.
  workerInstance: string | null;
  // Seulement pour une tâche en attente ou en cours.
  queue: TaskQueueInfo | null;
}

export interface TaskLog {
  id: number;
  level: "debug" | "info" | "warning" | "error";
  message: string;
  createdAt: string;
}

type Raw = Record<string, unknown>;

// Tant qu'une tâche n'est pas terminée, son état change : la page la relit.
export const isActive = (task: Pick<Task, "status">) =>
  task.status === "pending" || task.status === "running";

function mapTask(raw: Raw): Task {
  return {
    id: raw.id as string,
    serviceId: raw.service_id as string,
    serviceName: raw.service_name as string,
    taskName: raw.task_name as string,
    status: raw.status as TaskStatus,
    progress: raw.progress as number,
    progressMessage: raw.progress_message as string | null,
    error: raw.error as string | null,
    createdAt: raw.created_at as string,
    startedAt: raw.started_at as string | null,
    finishedAt: raw.finished_at as string | null,
    energyKwh: (raw.energy_kwh ?? null) as number | null,
    emissionsKg: (raw.emissions_kg ?? null) as number | null,
    emissionsEstimated: (raw.emissions_estimated ?? null) as boolean | null,
    waitSeconds: (raw.wait_seconds ?? null) as number | null,
    runSeconds: (raw.run_seconds ?? null) as number | null,
  };
}

function mapQueue(raw: Raw | null | undefined): TaskQueueInfo | null {
  if (!raw) return null;
  const n = (value: unknown) => (value ?? null) as number | null;
  return {
    position: n(raw.queue_position),
    length: n(raw.queue_length),
    etaLowSeconds: n(raw.eta_low_seconds),
    etaHighSeconds: n(raw.eta_high_seconds),
    longerThanUsual: Boolean(raw.longer_than_usual),
  };
}

function mapEmissions(raw: Raw | null | undefined): TaskEmissions | null {
  if (!raw) return null;
  const n = (value: unknown) => (value ?? null) as number | null;
  return {
    energyKwh: raw.energy_kwh as number,
    emissionsKg: raw.emissions_kg as number,
    durationSeconds: n(raw.duration_seconds),
    cpuEnergyKwh: n(raw.cpu_energy_kwh),
    ramEnergyKwh: n(raw.ram_energy_kwh),
    gpuEnergyKwh: n(raw.gpu_energy_kwh),
    cpuUtilisationPercent: n(raw.cpu_utilisation_percent),
    ramPeakBytes: n(raw.ram_peak_bytes),
    estimated: (raw.estimated ?? null) as boolean | null,
    countryIsoCode: (raw.country_iso_code ?? null) as string | null,
  };
}

// Ce qu'on peut demander à la liste ; `scope: "all"` (admin) = les tâches de tout le monde.
export interface TaskFilters {
  status?: TaskStatus | "";
  serviceId?: string;
  taskName?: string;
  scope?: "mine" | "all";
}

const tasks = ref<Task[]>([]);
const total = ref(0);
const loading = ref(false);

export function useTasks() {
  // Une page de tâches, sans toucher à la liste partagée (pour un panneau qui a la sienne).
  const listTasks = async (
    page = 0,
    filters: TaskFilters = {},
    pageSize = PAGE_SIZE,
  ): Promise<Paginated<Task>> => {
    const query = new URLSearchParams({
      limit: String(pageSize),
      offset: String(page * pageSize),
    });
    if (filters.status) query.set("status", filters.status);
    if (filters.serviceId) query.set("service_id", filters.serviceId);
    if (filters.taskName) query.set("task_name", filters.taskName);
    if (filters.scope) query.set("scope", filters.scope);
    const raw = await apiFetch<{ items: Raw[]; total: number }>(`/api/tasks?${query}`);
    return { items: raw.items.map(mapTask), total: raw.total };
  };

  // `silent` : relecture en arrière-plan (suivi), sans repasser par « Chargement… ».
  const fetchTasks = async (page = 0, status: TaskStatus | "" = "", silent = false) => {
    if (!silent) loading.value = true;
    try {
      const result = await listTasks(page, { status });
      tasks.value = result.items;
      total.value = result.total;
    } finally {
      loading.value = false;
    }
  };

  const fetchTask = async (id: string): Promise<TaskDetail> => {
    const raw = await apiFetch<Raw>(`/api/tasks/${id}`);
    return {
      ...mapTask(raw),
      input: raw.input as Record<string, unknown> | null,
      params: raw.params as Record<string, unknown> | null,
      output: raw.output,
      emissions: mapEmissions(raw.emissions as Raw | null),
      workerInstance: (raw.worker_instance ?? null) as string | null,
      queue: mapQueue(raw.queue as Raw | null),
    };
  };

  const fetchTaskLogs = async (id: string, page = 0): Promise<Paginated<TaskLog>> => {
    const raw = await apiFetch<{ items: Raw[]; total: number }>(
      `/api/tasks/${id}/logs?limit=${PAGE_SIZE * 4}&offset=${page * PAGE_SIZE * 4}`,
    );
    return {
      items: raw.items.map((log) => ({
        id: log.id as number,
        level: log.level as TaskLog["level"],
        message: log.message as string,
        createdAt: log.created_at as string,
      })),
      total: raw.total,
    };
  };

  return {
    tasks,
    total,
    loading: computed(() => loading.value),
    fetchTasks,
    listTasks,
    fetchTask,
    fetchTaskLogs,
  };
}

// Les logs se lisent par pages plus grandes que les cards (une tâche en écrit beaucoup).
export const LOG_PAGE_SIZE = PAGE_SIZE * 4;
