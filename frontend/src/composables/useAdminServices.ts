import { computed, ref } from "vue";

import { type Paginated, PAGE_SIZE } from "@/composables/useGroups";
import { apiFetch } from "@/utils/api";
import type { ServiceType } from "@/utils/serviceType";

// Registry of services (workers) - platform admin only, see backend/app/routers/admin_services.py.
// A service appears when a worker registers for it; nobody sets how many instances it has. It is
// "healthy" when its instances answer, "degraded" when some that registered went silent, "down"
// when none answers, "pending" while no worker has registered.

export type ServiceStatus = "healthy" | "degraded" | "down" | "pending";

// Une tâche d'un service : de quoi la désigner, et ce qu'elle prend et rend (JSON Schema ; null
// tant qu'un worker ne l'a pas déclaré).
export interface TaskDefinition {
  name: string;
  description: string;
  inputSchema: Record<string, unknown> | null;
  paramsSchema: Record<string, unknown> | null;
  outputSchema: Record<string, unknown> | null;
}

export function mapTaskDefinition(raw: Record<string, unknown>): TaskDefinition {
  return {
    name: raw.name as string,
    description: raw.description as string,
    inputSchema: raw.input_schema as Record<string, unknown> | null,
    paramsSchema: raw.params_schema as Record<string, unknown> | null,
    outputSchema: raw.output_schema as Record<string, unknown> | null,
  };
}

export interface AdminService {
  id: string;
  name: string;
  description: string;
  // La queue que consomment ses workers ; elle n'appartient qu'à ce service. null tant qu'aucun
  // worker n'en a déclaré.
  queue: string | null;
  type: ServiceType;
  // Les tâches que ses workers ont déclarées, chacune avec son contrat en JSON Schema.
  tasks: TaskDefinition[];
  aliveInstances: number;
  // Registered but no longer answering (not yet forgotten).
  silentInstances: number;
  status: ServiceStatus;
  registeredAt: string | null;
  lastSeenAt: string | null;
  createdAt: string;
}

export interface ServiceInstance {
  instanceId: string;
  version: string;
  info: Record<string, unknown>;
  startedAt: string;
  lastHeartbeatAt: string;
  alive: boolean;
}

// A key workers register with; limited to one service when `serviceName` is set.
export interface WorkerKey {
  id: string;
  label: string;
  serviceName: string | null;
  prefix: string;
  createdAt: string;
  // After this the key can no longer register new instances (their heartbeat goes on); null = never.
  expiresAt: string | null;
  lastUsedAt: string | null;
  revokedAt: string | null;
}

// A group that may use a service (see backend/app/routers/admin_services.py).
export interface ServiceGroup {
  id: string;
  name: string;
  description: string;
}

// The full key, returned once when it is created.
export interface CreatedWorkerKey extends WorkerKey {
  key: string;
}

type Raw = Record<string, unknown>;
interface RawPage {
  items: Raw[];
  total: number;
}

const pageQuery = (page: number) => `?limit=${PAGE_SIZE}&offset=${page * PAGE_SIZE}`;

function mapService(raw: Raw): AdminService {
  return {
    id: raw.id as string,
    name: raw.name as string,
    description: raw.description as string,
    queue: raw.queue as string | null,
    type: raw.type as ServiceType,
    tasks: (raw.tasks as Raw[]).map(mapTaskDefinition),
    aliveInstances: raw.alive_instances as number,
    silentInstances: raw.silent_instances as number,
    status: raw.status as ServiceStatus,
    registeredAt: raw.registered_at as string | null,
    lastSeenAt: raw.last_seen_at as string | null,
    createdAt: raw.created_at as string,
  };
}

function mapInstance(raw: Raw): ServiceInstance {
  return {
    instanceId: raw.instance_id as string,
    version: raw.version as string,
    info: raw.info as Record<string, unknown>,
    startedAt: raw.started_at as string,
    lastHeartbeatAt: raw.last_heartbeat_at as string,
    alive: raw.alive as boolean,
  };
}

function mapKey(raw: Raw): WorkerKey {
  return {
    id: raw.id as string,
    label: raw.label as string,
    serviceName: raw.service_name as string | null,
    prefix: raw.prefix as string,
    createdAt: raw.created_at as string,
    expiresAt: raw.expires_at as string | null,
    lastUsedAt: raw.last_used_at as string | null,
    revokedAt: raw.revoked_at as string | null,
  };
}

const services = ref<AdminService[]>([]);
const total = ref(0);
const loading = ref(false);

export function useAdminServices() {
  const fetchServices = async (page = 0) => {
    loading.value = true;
    try {
      const raw = await apiFetch<RawPage>(`/api/admin/services${pageQuery(page)}`);
      services.value = raw.items.map(mapService);
      total.value = raw.total;
    } finally {
      loading.value = false;
    }
  };

  // Re-reads one service (its status moves as workers come and go).
  const refreshService = async (id: string): Promise<void> => {
    const fresh = mapService(await apiFetch<Raw>(`/api/admin/services/${id}`));
    services.value = services.value.map((s) => (s.id === id ? fresh : s));
  };

  const deleteService = async (id: string): Promise<void> => {
    await apiFetch<void>(`/api/admin/services/${id}`, { method: "DELETE" });
    services.value = services.value.filter((s) => s.id !== id);
    total.value = Math.max(0, total.value - 1);
  };

  const fetchInstances = async (id: string, page = 0): Promise<Paginated<ServiceInstance>> => {
    const raw = await apiFetch<RawPage>(`/api/admin/services/${id}/instances${pageQuery(page)}`);
    return { items: raw.items.map(mapInstance), total: raw.total };
  };

  const fetchServiceGroups = async (id: string, page = 0): Promise<Paginated<ServiceGroup>> => {
    const raw = await apiFetch<RawPage>(`/api/admin/services/${id}/groups${pageQuery(page)}`);
    return {
      items: raw.items.map((g) => ({
        id: g.id as string,
        name: g.name as string,
        description: g.description as string,
      })),
      total: raw.total,
    };
  };

  // Every service, for a picker: does not touch the paginated list shown on the services page.
  const listAllServices = async (): Promise<AdminService[]> => {
    const raw = await apiFetch<RawPage>("/api/admin/services?limit=100&offset=0");
    return raw.items.map(mapService);
  };

  const fetchKeys = async (page = 0): Promise<Paginated<WorkerKey>> => {
    const raw = await apiFetch<RawPage>(`/api/admin/worker-keys${pageQuery(page)}`);
    return { items: raw.items.map(mapKey), total: raw.total };
  };

  // `expiresInSeconds` null = the key never expires.
  const createKey = async (
    label: string,
    serviceName: string,
    expiresInSeconds: number | null,
  ): Promise<CreatedWorkerKey> => {
    const raw = await apiFetch<Raw>("/api/admin/worker-keys", {
      method: "POST",
      body: JSON.stringify({
        label,
        service_name: serviceName || null,
        expires_in_seconds: expiresInSeconds,
      }),
    });
    return { ...mapKey(raw), key: raw.key as string };
  };

  const revokeKey = (keyId: string): Promise<void> =>
    apiFetch<void>(`/api/admin/worker-keys/${keyId}`, { method: "DELETE" });

  return {
    services,
    total,
    loading: computed(() => loading.value),
    fetchServices,
    refreshService,
    deleteService,
    fetchInstances,
    fetchServiceGroups,
    listAllServices,
    fetchKeys,
    createKey,
    revokeKey,
  };
}
