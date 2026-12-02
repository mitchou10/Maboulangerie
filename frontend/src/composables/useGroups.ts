import { computed, ref } from "vue";

import type { ServiceStatus } from "@/composables/useAdminServices";
import { apiFetch } from "@/utils/api";

// No local user table (identity lives in Keycloak): a membership is created/looked up by a raw
// email address, not a user id - see backend/app/routers/groups.py.

export type GroupRole = "admin" | "member";

export interface MyGroup {
  id: string;
  name: string;
  description: string;
  role: GroupRole;
  // Requests per minute, null = unlimited. `rateLimit` is the caller's own limit in the group,
  // `groupRateLimit` the one shared by every member (which always applies on top).
  rateLimit: number | null;
  groupRateLimit: number | null;
}

export interface Group {
  id: string;
  name: string;
  description: string;
  rateLimit: number | null;
  createdAt: string;
}

export interface Member {
  id: string;
  email: string;
  role: GroupRole;
  rateLimit: number | null;
  createdAt: string;
}

// Every list endpoint is paginated (limit/offset) and answers { items, total, limit, offset }.
export const PAGE_SIZE = 12;

export interface Paginated<T> {
  items: T[];
  total: number;
}

interface RawPage {
  items: Record<string, unknown>[];
  total: number;
}

const pageQuery = (page: number) => `?limit=${PAGE_SIZE}&offset=${page * PAGE_SIZE}`;

// A service the members of a group may use. Members see whether it works, not how it is scaled.
export interface AccessibleService {
  id: string;
  name: string;
  description: string;
  status: ServiceStatus;
}

function mapGroup(raw: Record<string, unknown>): Group {
  return {
    id: raw.id as string,
    name: raw.name as string,
    description: raw.description as string,
    rateLimit: raw.rate_limit as number | null,
    createdAt: raw.created_at as string,
  };
}

function mapMyGroup(raw: Record<string, unknown>): MyGroup {
  return {
    id: raw.id as string,
    name: raw.name as string,
    description: raw.description as string,
    role: raw.role as GroupRole,
    rateLimit: raw.rate_limit as number | null,
    groupRateLimit: raw.group_rate_limit as number | null,
  };
}

function mapMember(raw: Record<string, unknown>): Member {
  return {
    id: raw.id as string,
    email: raw.email as string,
    role: raw.role as GroupRole,
    rateLimit: raw.rate_limit as number | null,
    createdAt: raw.created_at as string,
  };
}

const myGroups = ref<MyGroup[]>([]);
const myGroupsTotal = ref(0);
const allGroups = ref<Group[]>([]);
const allGroupsTotal = ref(0);
const loading = ref(false);

export function useGroups() {
  // Groups the current user belongs to, with their role in each - the sidebar's "Groupes" page.
  const fetchMine = async (page = 0) => {
    loading.value = true;
    try {
      const raw = await apiFetch<RawPage>(`/api/groups/mine${pageQuery(page)}`);
      myGroups.value = raw.items.map(mapMyGroup);
      myGroupsTotal.value = raw.total;
    } finally {
      loading.value = false;
    }
  };

  // Every group - platform admin only (see /api/groups), used by the Administration page.
  const fetchAll = async (page = 0) => {
    loading.value = true;
    try {
      const raw = await apiFetch<RawPage>(`/api/groups${pageQuery(page)}`);
      allGroups.value = raw.items.map(mapGroup);
      allGroupsTotal.value = raw.total;
    } finally {
      loading.value = false;
    }
  };

  const createGroup = async (name: string, description: string): Promise<Group> => {
    const created = await apiFetch<Record<string, unknown>>("/api/groups", {
      method: "POST",
      body: JSON.stringify({ name, description }),
    });
    allGroupsTotal.value += 1;
    return mapGroup(created);
  };

  const fetchMembers = async (groupId: string, page = 0): Promise<Paginated<Member>> => {
    const raw = await apiFetch<RawPage>(`/api/groups/${groupId}/members${pageQuery(page)}`);
    return { items: raw.items.map(mapMember), total: raw.total };
  };

  const addMember = async (groupId: string, email: string, role: GroupRole): Promise<Member> => {
    const created = await apiFetch<Record<string, unknown>>(`/api/groups/${groupId}/members`, {
      method: "POST",
      body: JSON.stringify({ email, role }),
    });
    return mapMember(created);
  };

  // Platform admin only. Both lists are patched in place so an open modal reflects the change.
  const setGroupRateLimit = async (groupId: string, rateLimit: number | null): Promise<void> => {
    await apiFetch(`/api/groups/${groupId}/rate-limit`, {
      method: "PATCH",
      body: JSON.stringify({ rate_limit: rateLimit }),
    });
    allGroups.value = allGroups.value.map((g) => (g.id === groupId ? { ...g, rateLimit } : g));
    myGroups.value = myGroups.value.map((g) =>
      g.id === groupId ? { ...g, groupRateLimit: rateLimit } : g,
    );
  };

  // Group admin (or platform admin). The group's own limit still applies on top of it.
  const setMemberRateLimit = async (
    groupId: string,
    memberId: string,
    rateLimit: number | null,
  ): Promise<Member> =>
    mapMember(
      await apiFetch<Record<string, unknown>>(
        `/api/groups/${groupId}/members/${memberId}/rate-limit`,
        { method: "PATCH", body: JSON.stringify({ rate_limit: rateLimit }) },
      ),
    );

  const fetchGroupServices = async (
    groupId: string,
    page = 0,
  ): Promise<Paginated<AccessibleService>> => {
    const raw = await apiFetch<RawPage>(`/api/groups/${groupId}/services${pageQuery(page)}`);
    return {
      items: raw.items.map((s) => ({
        id: s.id as string,
        name: s.name as string,
        description: s.description as string,
        status: s.status as ServiceStatus,
      })),
      total: raw.total,
    };
  };

  // Platform admin only: the members of the group may use the service (idempotent).
  const grantService = (groupId: string, serviceId: string): Promise<void> =>
    apiFetch<void>(`/api/groups/${groupId}/services/${serviceId}`, { method: "PUT" });

  const revokeService = (groupId: string, serviceId: string): Promise<void> =>
    apiFetch<void>(`/api/groups/${groupId}/services/${serviceId}`, { method: "DELETE" });

  const removeMember = (groupId: string, memberId: string): Promise<void> =>
    apiFetch<void>(`/api/groups/${groupId}/members/${memberId}`, { method: "DELETE" });

  return {
    myGroups,
    myGroupsTotal,
    allGroups,
    allGroupsTotal,
    loading: computed(() => loading.value),
    fetchMine,
    fetchAll,
    createGroup,
    fetchMembers,
    addMember,
    removeMember,
    fetchGroupServices,
    grantService,
    revokeService,
    setGroupRateLimit,
    setMemberRateLimit,
  };
}
