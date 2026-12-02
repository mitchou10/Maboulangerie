import { computed, ref } from "vue";

import { apiFetch } from "@/utils/api";

// BFF auth: the browser never talks to Keycloak directly. The "Se connecter" button redirects to
// /api/auth/login (backend), which starts the OAuth2+PKCE flow and comes back via
// /api/auth/callback. The session is carried by an HttpOnly cookie set by the backend - the
// frontend never holds the token itself.

interface UserProfile {
  userId: string;
  email: string;
  firstName: string;
  lastName: string;
  roles: string[];
  isAdmin: boolean;
}

const profile = ref<UserProfile | null>(null);
const loading = ref(false);

const displayName = computed(() => {
  if (!profile.value) return "";
  const { firstName, lastName, email } = profile.value;
  if (firstName || lastName) return [firstName, lastName].filter(Boolean).join(" ");
  return email;
});

export function useAuth() {
  // On app mount, /api/auth/me tells us whether a session is already active (the HttpOnly
  // cookie is sent automatically by the browser). A silent 401 means "not logged in", not an
  // error to surface.
  const fetchProfile = async () => {
    loading.value = true;
    try {
      const raw = await apiFetch<Record<string, unknown>>("/api/auth/me");
      // The API returns snake_case (user_id, is_admin, …) but the frontend uses camelCase: map
      // the keys by hand.
      profile.value = {
        userId: raw.user_id as string,
        email: raw.email as string,
        firstName: raw.first_name as string,
        lastName: raw.last_name as string,
        roles: raw.roles as string[],
        isAdmin: raw.is_admin as boolean,
      };
    } catch {
      profile.value = null;
    } finally {
      loading.value = false;
    }
  };

  const login = () => {
    // Redirects the browser to the backend, which redirects it in turn to Keycloak.
    window.location.href = `${import.meta.env.VITE_API_BASE_URL ?? ""}/api/auth/login?redirect=${encodeURIComponent(window.location.pathname)}`;
  };

  const logout = async () => {
    try {
      const data = await apiFetch<{ redirectUrl: string }>("/api/auth/logout", { method: "POST" });
      // The backend returns the Keycloak logout URL (RP-initiated logout): the browser goes
      // there too, to also close the SSO session.
      window.location.href = data.redirectUrl;
    } catch {
      // On failure, at least degrade the local state.
      profile.value = null;
    }
  };

  return {
    isAuthenticated: computed(() => profile.value !== null),
    userName: displayName,
    isAdmin: computed(() => profile.value?.isAdmin ?? false),
    profile: computed(() => profile.value),
    loading: computed(() => loading.value),
    fetchProfile,
    login,
    logout,
  };
}
