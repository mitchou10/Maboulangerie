import { apiFetch } from "@/utils/api";

// La file de chaque service, maintenant : voir GET /api/queues (backend/app/routers/tasks.py). Les
// nombres sont ceux du service (une file est partagée), jamais le contenu des tâches.

export interface QueueState {
  serviceId: string;
  serviceName: string;
  pending: number;
  running: number;
  // L'attente de la plus ancienne tâche en attente ; null s'il n'y en a pas.
  oldestPendingAgeSeconds: number | null;
  // Les instances qui répondent, et les tâches qu'elles traitent en même temps.
  workers: number;
  concurrency: number;
  // Des tâches attendent depuis longtemps sans worker, ou certaines durent bien plus que d'habitude.
  stalled: boolean;
  stalledRunning: number;
}

type Raw = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any

export function mapQueue(raw: Raw): QueueState {
  return {
    serviceId: raw.service_id,
    serviceName: raw.service_name,
    pending: raw.pending,
    running: raw.running,
    oldestPendingAgeSeconds: raw.oldest_pending_age_seconds ?? null,
    workers: raw.workers,
    concurrency: raw.concurrency,
    stalled: Boolean(raw.stalled),
    stalledRunning: raw.stalled_running ?? 0,
  };
}

// Toutes les files que la personne peut voir, ou celle d'un seul service.
export async function fetchQueues(serviceId?: string): Promise<QueueState[]> {
  const query = serviceId ? `?service_id=${encodeURIComponent(serviceId)}` : "";
  return (await apiFetch<Raw[]>(`/api/queues${query}`)).map(mapQueue);
}

// Des tâches attendent et personne ne peut les prendre : rien ne se passera tant qu'un worker ne
// démarre pas.
export const hasNoWorker = (queue: QueueState) => queue.pending > 0 && queue.workers === 0;

// Ce qui est en train de bouger ou de coincer : il faut continuer à la relire.
export const isBusy = (queue: QueueState) => queue.pending > 0 || queue.running > 0 || queue.stalled;
