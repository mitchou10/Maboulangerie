import { computed, ref } from "vue";

import { apiFetch } from "@/utils/api";

// No local user table (identity lives in Keycloak): a membership is created/looked up by a raw
// email address, not a user id - see backend/app/routers/groups.py.

export type GroupRole = "admin" | "member";

export interface MyGroup {
  id: string;
  name: string;
  description: string;
  role: GroupRole;
}

export interface Group {
  id: string;
  name: string;
  description: string;
  createdAt: string;
}

export interface Member {
  id: string;
  email: string;
  role: GroupRole;
  createdAt: string;
}

function mapGroup(raw: Record<string, unknown>): Group {
  return {
    id: raw.id as string,
    name: raw.name as string,
    description: raw.description as string,
    createdAt: raw.created_at as string,
  };
}

function mapMyGroup(raw: Record<string, unknown>): MyGroup {
  return {
    id: raw.id as string,
    name: raw.name as string,
    description: raw.description as string,
    role: raw.role as GroupRole,
  };
}

function mapMember(raw: Record<string, unknown>): Member {
  return {
    id: raw.id as string,
    email: raw.email as string,
    role: raw.role as GroupRole,
    createdAt: raw.created_at as string,
  };
}

const myGroups = ref<MyGroup[]>([]);
const allGroups = ref<Group[]>([]);
const loading = ref(false);

export function useGroups() {
  // Groups the current user belongs to, with their role in each - the sidebar's "Groupes" page.
  const fetchMine = async () => {
    loading.value = true;
    try {
      const raw = await apiFetch<Record<string, unknown>[]>("/api/groups/mine");
      myGroups.value = raw.map(mapMyGroup);
    } finally {
      loading.value = false;
    }
  };

  // Every group - platform admin only (see /api/groups), used by the Administration page.
  const fetchAll = async () => {
    loading.value = true;
    try {
      const raw = await apiFetch<Record<string, unknown>[]>("/api/groups");
      allGroups.value = raw.map(mapGroup);
    } finally {
      loading.value = false;
    }
  };

  const createGroup = async (name: string, description: string): Promise<Group> => {
    const created = await apiFetch<Record<string, unknown>>("/api/groups", {
      method: "POST",
      body: JSON.stringify({ name, description }),
    });
    const group = mapGroup(created);
    allGroups.value = [...allGroups.value, group].sort((a, b) => a.name.localeCompare(b.name));
    return group;
  };

  const fetchMembers = async (groupId: string): Promise<Member[]> => {
    const raw = await apiFetch<Record<string, unknown>[]>(`/api/groups/${groupId}/members`);
    return raw.map(mapMember);
  };

  const addMember = async (groupId: string, email: string, role: GroupRole): Promise<Member> => {
    const created = await apiFetch<Record<string, unknown>>(`/api/groups/${groupId}/members`, {
      method: "POST",
      body: JSON.stringify({ email, role }),
    });
    return mapMember(created);
  };

  const removeMember = (groupId: string, memberId: string): Promise<void> =>
    apiFetch<void>(`/api/groups/${groupId}/members/${memberId}`, { method: "DELETE" });

  return {
    myGroups,
    allGroups,
    loading: computed(() => loading.value),
    fetchMine,
    fetchAll,
    createGroup,
    fetchMembers,
    addMember,
    removeMember,
  };
}
