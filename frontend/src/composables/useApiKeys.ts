import { type Paginated, PAGE_SIZE } from "@/composables/useGroups";
import { apiFetch } from "@/utils/api";

// Clés d'API d'une personne (elle agit comme son propriétaire) ou d'un groupe (son compte de
// service : les services du groupe et son quota). Voir backend/app/routers/api_keys.py. Le backend
// n'en garde qu'un hash : la clé complète n'est renvoyée qu'à la création.

export interface ApiKey {
  id: string;
  label: string;
  prefix: string;
  createdAt: string;
  // null = n'expire jamais.
  expiresAt: string | null;
  lastUsedAt: string | null;
  revokedAt: string | null;
}

export interface CreatedApiKey extends ApiKey {
  key: string;
}

type Raw = Record<string, unknown>;

function mapKey(raw: Raw): ApiKey {
  return {
    id: raw.id as string,
    label: raw.label as string,
    prefix: raw.prefix as string,
    createdAt: raw.created_at as string,
    expiresAt: raw.expires_at as string | null,
    lastUsedAt: raw.last_used_at as string | null,
    revokedAt: raw.revoked_at as string | null,
  };
}

// `groupId` absent : les clés de la personne connectée ; sinon celles du compte de service du groupe.
export function useApiKeys(groupId?: string) {
  const base = groupId ? `/api/groups/${groupId}/api-keys` : "/api/me/api-keys";

  const fetchKeys = async (page = 0): Promise<Paginated<ApiKey>> => {
    const raw = await apiFetch<{ items: Raw[]; total: number }>(
      `${base}?limit=${PAGE_SIZE}&offset=${page * PAGE_SIZE}`,
    );
    return { items: raw.items.map(mapKey), total: raw.total };
  };

  // `expiresInSeconds` null = la clé n'expire jamais.
  const createKey = async (
    label: string,
    expiresInSeconds: number | null,
  ): Promise<CreatedApiKey> => {
    const raw = await apiFetch<Raw>(base, {
      method: "POST",
      body: JSON.stringify({ label, expires_in_seconds: expiresInSeconds }),
    });
    return { ...mapKey(raw), key: raw.key as string };
  };

  const revokeKey = (keyId: string): Promise<void> =>
    apiFetch<void>(`${base}/${keyId}`, { method: "DELETE" });

  return { fetchKeys, createKey, revokeKey };
}
