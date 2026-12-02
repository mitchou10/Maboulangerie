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
}

export interface TaskDetail extends Task {
  input: Record<string, unknown> | null;
  params: Record<string, unknown> | null;
  output: unknown;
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
